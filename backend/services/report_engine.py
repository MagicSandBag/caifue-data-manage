from sqlalchemy.orm import Session
from models.prompt_template import PromptTemplate
from models.ai_settings import AISettings
from services.stats import compute_course_stats, compute_recorded_course_stats, compute_overall_stats
from ai.client import call_ai
from models.course import Course
from models.channel import Channel


def build_report_title(
    scope: str,
    course_id: int = None,
    channel_id: int = None,
    course_type: str = None,
    db: Session = None,
) -> str:
    """Return the canonical title used by saved reports, downloads, and Feishu docs."""
    if scope == "single_course" and course_id and db:
        course = db.query(Course).filter(Course.id == course_id).first()
        if course:
            label = "录播" if course.type == "recorded" else "直播"
            return f"【{label}】{course.name}"
        return "【课程】未知课程"

    if scope == "overall":
        label = {
            "live": "【直播】综合数据",
            "recorded": "【录播】综合数据",
        }.get(course_type, "【综合】综合数据")
        if channel_id and db:
            channel = db.query(Channel).filter(Channel.id == channel_id).first()
            if channel:
                return f"{label} - {channel.name}"
        return label

    return "学情报告"


def _course_stats(course, db: Session) -> dict:
    if course.type == "recorded":
        return compute_recorded_course_stats(course.id, db)
    return compute_course_stats(course.id, db)


def _stat_attended(stats: dict) -> int:
    return stats.get("total_attended", stats.get("attend_count", stats.get("live_attended", 0)))


def _stat_completed(stats: dict) -> int:
    return stats.get("total_complete", stats.get("complete_count", stats.get("live_60", 0)))


def _stat_no_study(stats: dict) -> int:
    return stats.get("no_study", stats.get("no_study_count", 0))


def _rate(count: int, total: int) -> float:
    return round(count / total * 100, 1) if total else 0.0


def _build_course_lines(stats: dict) -> list[str]:
    if stats.get("course_type") == "recorded":
        return [
            f"- 课程类型：录播课",
            f"- 应到人数：{stats.get('expected', 0)}",
            f"- 到课人数（进度≥10%）：{stats.get('attend_count', 0)}，到课率：{stats.get('attend_rate', 0)}%",
            f"- 完课人数（进度≥90%）：{stats.get('complete_count', 0)}，完课率：{stats.get('complete_rate', 0)}%",
            f"- 平均观看进度：{stats.get('avg_progress', 0)}%",
            f"- 平均观看时长：{stats.get('avg_watch_fmt', '0')}",
            f"- 停留人数（进行中）：{stats.get('staying_count', 0)}",
            f"- 未学习人数：{stats.get('no_study_count', 0)}",
        ]
    return [
        f"- 课程类型：直播课",
        f"- 开课日期：{stats.get('live_date', '-')}",
        f"- 应到人数：{stats.get('expected', 0)}",
        f"- 直播到课人数：{stats.get('live_attended', 0)}，到课率：{stats.get('attend_rate', 0)}%",
        f"- 直播总时长：{stats.get('live_total_duration_fmt', '-')}",
        f"- 平均停留时长：{stats.get('avg_stay_fmt', '-')}",
        f"- 听满30分钟：{stats.get('live_30', 0)} 人",
        f"- 听满60分钟：{stats.get('live_60', 0)} 人，完听率：{stats.get('complete_rate', 0)}%",
        f"- 互动人数：{stats.get('interactive', 0)}",
        f"- 回放观看：{stats.get('replay_watchers', 0)} 人，回放完听：{stats.get('replay_complete', 0)} 人",
        f"- 直播+回放总到课率：{stats.get('total_attend_rate', 0)}%",
        f"- 直播+回放总完课率：{stats.get('total_complete_rate', 0)}%",
        f"- 未学习人数：{stats.get('no_study', 0)}",
    ]


def _build_data_text(
    scope: str,
    course_id: int = None,
    db: Session = None,
    channel_id: int = None,
    report_type: str = None,
    course_type: str = None,
) -> str:
    """将统计数据自动拼接成可读的文本，作为提示词的数据上下文。"""
    if scope == "single_course" and course_id:
        course = db.query(Course).filter(Course.id == course_id).first()
        if not course:
            return "暂无课程数据。"
        channel = db.query(Channel).filter(Channel.id == course.channel_id).first() if course.channel_id else None
        stats = _course_stats(course, db)
        if not stats:
            return "暂无课程数据。"

        lines = [f"## 课程数据：{stats.get('course_name', '未知')}"]
        if channel:
            lines.append(f"- 所属渠道：{channel.name}")
        lines.extend(_build_course_lines(stats))
        return "\n".join(lines)

    elif scope == "overall":
        from models.student import Student
        from services.stats import student_is_active

        query = db.query(Course)
        channel = None
        if channel_id:
            channel = db.query(Channel).filter(Channel.id == channel_id).first()
            query = query.filter(Course.channel_id == channel_id)
        if course_type in ("live", "recorded"):
            query = query.filter(Course.type == course_type)

        courses = query.order_by(Course.live_date.asc(), Course.time_slot.asc()).all()
        course_stats = []
        for course in courses:
            stats = _course_stats(course, db)
            if stats:
                stats["course_name"] = course.name
                stats["course_type"] = course.type
                course_stats.append(stats)

        if channel_id:
            students = db.query(Student).filter(Student.channel_id == channel_id).all()
        else:
            students = db.query(Student).all()
        total_students = sum(1 for student in students if student_is_active(student))

        expected_total = sum(item.get("expected", 0) for item in course_stats)
        attended_total = sum(_stat_attended(item) for item in course_stats)
        completed_total = sum(_stat_completed(item) for item in course_stats)
        no_study_total = sum(_stat_no_study(item) for item in course_stats)
        label = {
            "live": "所有直播课",
            "recorded": "所有录播课",
        }.get(course_type, "大综合")
        lines = [
            f"## {label}学情数据",
            f"- 渠道：{channel.name if channel else '全部渠道'}",
            f"- 课程范围：{label}",
            f"- 课程数：{len(courses)}",
            f"- 有数据课程数：{len(course_stats)}",
            f"- 在读学员数：{total_students}",
            f"- 累计应到人次：{expected_total}",
            f"- 累计到课/参与人次：{attended_total}，综合到课率：{_rate(attended_total, expected_total)}%",
            f"- 累计完课人次：{completed_total}，综合完课率：{_rate(completed_total, expected_total)}%",
            f"- 累计未学习人次：{no_study_total}",
        ]
        if not course_stats:
            lines.append("- 当前范围暂无可分析课程数据。")
        else:
            lines.append("\n## 课程明细")
            for item in course_stats:
                lines.append(f"\n### {item.get('course_name', '未知课程')}")
                lines.extend(_build_course_lines(item))
        return "\n".join(lines)

    return "暂无数据。"


async def generate_report(
    scope: str, course_id: int = None, student_id: int = None,
    prompt_template_id: int = None, channel_id: int = None,
    report_type: str = None, course_type: str = None, db: Session = None
) -> dict:
    """生成报告：自动拼接统计数据 + 提示词模板 → AI 生成。"""
    settings = db.query(AISettings).filter(AISettings.is_active == True).first()
    if not settings:
        raise ValueError("未配置 AI 接口")

    template = None
    if prompt_template_id:
        template = db.query(PromptTemplate).filter(PromptTemplate.id == prompt_template_id).first()
    if not template:
        template = db.query(PromptTemplate).filter(
            PromptTemplate.type == scope, PromptTemplate.is_default == True
        ).first()
    if not template:
        template = db.query(PromptTemplate).filter(PromptTemplate.type == scope).first()
    if not template:
        raise ValueError(f"未找到 {scope} 类型的提示词模板，请先在「提示词管理」中创建")

    # 自动拼接数据上下文 + 用户提示词
    data_text = _build_data_text(
        scope,
        course_id=course_id,
        db=db,
        channel_id=channel_id,
        report_type=report_type,
        course_type=course_type,
    )
    prompt = f"{data_text}\n\n---\n\n{template.content}"

    content = await call_ai(settings.base_url, settings.api_key, settings.model, prompt)

    title = build_report_title(
        scope,
        course_id=course_id,
        channel_id=channel_id,
        course_type=course_type,
        db=db,
    )

    return {
        "title": title,
        "content": content,
        "data_text": data_text,
        "scope": scope,
        "course_id": course_id,
        "student_id": student_id,
    }
