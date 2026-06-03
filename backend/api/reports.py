import asyncio
import io
import re
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from database import get_db, SessionLocal
from models.feishu_settings import FeishuSettings
from models.report import Report
from schemas.report import ReportGenerateRequest, ReportOut, ReportPushFeishuResponse
from services.feishu import create_report_document
from services.report_engine import generate_report

router = APIRouter(prefix="/api/reports", tags=["报告生成"])


def _strip_thinking(content: str) -> str:
    """去除 AI 返回内容中的思考过程（<think...</think 或开头的非报告文本）。"""
    # 方式1：移除 <think...</think 块
    content = re.sub(r'<think[\s\S]*?</think\s*>', '', content).strip()
    # 方式2：如果内容不以 # 开头，截取第一个 # 标题开始的部分
    if content and not content.startswith('#'):
        m = re.search(r'\n(#[^\n])', content)
        if m:
            content = content[m.start() + 1:]
    return content.strip()


def _run_generation_sync(report_id: int, scope: str, course_id: int = None,
                         student_id: int = None, prompt_template_id: int = None,
                         channel_id: int = None, report_type: str = None,
                         course_type: str = None):
    """同步包装：在新事件循环中执行 AI 报告生成（由 FastAPI 线程池调度）。"""
    db = SessionLocal()
    try:
        result = asyncio.run(generate_report(
            scope=scope, course_id=course_id,
            student_id=student_id, prompt_template_id=prompt_template_id,
            channel_id=channel_id, report_type=report_type, course_type=course_type,
            db=db,
        ))
        report = db.query(Report).filter(Report.id == report_id).first()
        if report:
            report.title = result["title"]
            report.content = _strip_thinking(result["content"])
            report.data_text = result.get("data_text", "")
            report.status = "completed"
            db.commit()
    except Exception as e:
        report = db.query(Report).filter(Report.id == report_id).first()
        if report:
            report.status = "failed"
            report.error_msg = str(e)
            db.commit()
    finally:
        db.close()


@router.post("/generate", response_model=ReportOut)
def create_report(req: ReportGenerateRequest, background_tasks: BackgroundTasks,
                  db: Session = Depends(get_db)):
    """创建报告记录，由 FastAPI BackgroundTasks 在线程池中异步生成。"""
    title_prefix = "单课学情报告" if req.scope == "single_course" else "综合学情报告"
    report = Report(
        title=f"{title_prefix}（生成中...）",
        scope=req.scope,
        status="generating",
        course_id=req.course_id,
        student_id=req.student_id,
        prompt_template_id=req.prompt_template_id,
    )
    db.add(report)
    db.commit()
    db.refresh(report)

    # FastAPI BackgroundTasks + 同步函数 → 自动在线程池中运行
    background_tasks.add_task(
        _run_generation_sync,
        report.id, req.scope, req.course_id, req.student_id, req.prompt_template_id,
        req.channel_id, req.report_type, req.course_type,
    )

    return report


@router.get("", response_model=list[ReportOut])
def list_reports(db: Session = Depends(get_db)):
    """获取所有报告列表（按创建时间倒序）。"""
    return db.query(Report).order_by(Report.created_at.desc()).all()


@router.get("/{report_id}", response_model=ReportOut)
def get_report(report_id: int, db: Session = Depends(get_db)):
    """获取单个报告详情。"""
    report = db.query(Report).filter(Report.id == report_id).first()
    if not report:
        raise HTTPException(404, "报告不存在")
    return report


@router.post("/{report_id}/push-feishu", response_model=ReportPushFeishuResponse)
def push_report_to_feishu(report_id: int, db: Session = Depends(get_db)):
    report = db.query(Report).filter(Report.id == report_id).first()
    if not report:
        raise HTTPException(404, "报告不存在")
    if report.status != "completed":
        raise HTTPException(400, "报告尚未生成完成")
    if not report.content:
        raise HTTPException(400, "报告内容为空")

    settings = db.query(FeishuSettings).filter(FeishuSettings.is_active == True).first()
    if not settings or not settings.app_id or not settings.app_secret:
        raise HTTPException(400, "请先在系统设置中完成飞书配置")

    try:
        result = create_report_document(
            settings.app_id,
            settings.app_secret,
            settings.folder_token,
            report.title,
            report.content,
        )
    except Exception as exc:
        raise HTTPException(502, str(exc)) from exc

    return ReportPushFeishuResponse(
        success=True,
        message="已推送到飞书文档",
        document_id=result.document_id,
        url=result.url,
    )


@router.get("/{report_id}/download")
def download_report(report_id: int, format: str = "md", db: Session = Depends(get_db)):
    """下载报告文件，支持 md / txt 格式。"""
    report = db.query(Report).filter(Report.id == report_id).first()
    if not report:
        raise HTTPException(404, "报告不存在")
    if report.status != "completed":
        raise HTTPException(400, "报告尚未生成完成")
    if not report.content:
        raise HTTPException(400, "报告内容为空")

    ext = "md" if format == "md" else "txt"
    filename = f"{report.title}.{ext}"
    content_bytes = report.content.encode("utf-8")

    return StreamingResponse(
        io.BytesIO(content_bytes),
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{filename}"},
    )
