import os
import uuid
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from sqlalchemy.orm import Session
from database import get_db
from models.student import Student
from models.student_record import StudentRecord
from models.import_log import ImportLog
from models.course import Course
from schemas.data_import import ImportParseResponse, ParsedRow
from importers.xlsx_parser import parse_xlsx, match_students
from importers.csv_parser import parse_csv, match_csv_students
from services.stats import student_is_delayed, student_is_refunded

router = APIRouter(prefix="/api/import", tags=["数据导入"])

UPLOAD_DIR = os.path.join(os.path.dirname(__file__), '..', '..', 'uploads')
TEMP_DIR = os.path.join(UPLOAD_DIR, 'temp')
os.makedirs(TEMP_DIR, exist_ok=True)

file_store: dict[str, str] = {}


# ─── 直播数据导入 ───

def _get_course_for_channel(course_id: int, channel_id: int, db: Session) -> Course:
    course = db.query(Course).filter(Course.id == course_id).first()
    if not course:
        raise HTTPException(404, "Course does not exist")
    if course.channel_id != channel_id:
        raise HTTPException(400, "Selected course does not belong to the current channel")
    return course


@router.post("/upload")
async def upload_file(file: UploadFile = File(...)):
    if not file.filename.endswith(('.xlsx', '.xls')):
        raise HTTPException(400, "仅支持 xlsx 文件")
    file_id = str(uuid.uuid4())[:8]
    filepath = os.path.join(TEMP_DIR, f"{file_id}_{file.filename}")
    content = await file.read()
    with open(filepath, 'wb') as f:
        f.write(content)
    file_store[file_id] = filepath
    return {"file_id": file_id, "filename": file.filename, "message": "文件上传成功"}


def _is_refunded_before_course(student_info: dict, course) -> bool:
    """判断学员是否在开课前已退款。"""
    refund_time_str = student_info.get("refund_time")
    if not student_is_refunded(student_info) or not refund_time_str:
        return False
    try:
        refund_dt = datetime.strptime(str(refund_time_str).strip()[:19], "%Y-%m-%d %H:%M:%S")
    except ValueError:
        try:
            refund_dt = datetime.strptime(str(refund_time_str).strip()[:10], "%Y-%m-%d")
        except ValueError:
            return False
    if not course.live_date:
        return False
    course_date = str(course.live_date)
    start_time = course.time_slot.split("-")[0] if course.time_slot else "00:00"
    try:
        course_start = datetime.strptime(f"{course_date} {start_time}", "%Y-%m-%d %H:%M")
    except ValueError:
        course_start = datetime.strptime(course_date, "%Y-%m-%d")
    return refund_dt <= course_start


@router.post("/parse", response_model=ImportParseResponse)
def parse_import(file_id: str, course_id: int, channel_id: int, db: Session = Depends(get_db)):
    filepath = file_store.get(file_id)
    if not filepath or not os.path.exists(filepath):
        raise HTTPException(404, "文件不存在，请重新上传")

    course = db.query(Course).filter(Course.id == course_id).first()
    if not course:
        raise HTTPException(404, "课程不存在")

    if course.channel_id != channel_id:
        raise HTTPException(400, "Selected course does not belong to the current channel")

    parsed = parse_xlsx(filepath)
    students = db.query(Student).filter(Student.channel_id == channel_id).all()
    student_map = {
        s.id: {
            "id": s.id, "phone": s.phone, "account_no": s.account_no, "parent_name": s.parent_name,
            "refund_requested": s.refund_requested, "refund_time": s.refund_time,
        }
        for s in students
    }
    existing = list(student_map.values())
    matched = match_students(parsed, existing)

    rows = []
    match_count = 0
    refunded_count = 0
    delayed_count = 0
    no_match_count = 0
    raw_total = len(matched)
    for r in matched:
        if r["match_status"] != "matched":
            no_match_count += 1
            continue
        s_info = student_map.get(r["matched_student_id"])
        if s_info and student_is_delayed(s_info):
            delayed_count += 1
            continue
        if s_info and _is_refunded_before_course(s_info, course):
            refunded_count += 1
            continue
        match_count += 1
        rows.append(ParsedRow(
            name=r["name"],
            nickname=r.get("real_name") or r.get("name"),
            phone=r.get("phone"),
            stay_sec=r["stay_sec"],
            stay_text=r.get("stay_text"),
            total_sec=r["total_sec"],
            total_text=r.get("total_text"),
            live_sec=r["live_sec"],
            live_text=r.get("live_text"),
            replay_sec=r["replay_sec"],
            replay_text=r.get("replay_text"),
            first_enter=r.get("first_enter"),
            last_enter=r.get("last_enter"),
            view_source=r.get("view_source"),
            is_reserved=r.get("is_reserved"),
            is_attended=r.get("is_attended"),
            comments=r["comments"],
            user_status=r.get("status"),
            match_status="matched",
            matched_student_id=r.get("matched_student_id"),
        ))

    return ImportParseResponse(
        rows=rows, total=len(rows),
        matched=match_count, new=0,
        refunded=refunded_count, delayed=delayed_count, raw_total=raw_total,
        message=f"直播数据解析完成，有效匹配 {len(rows)} 条",
    )


@router.post("/confirm")
def confirm_import(file_id: str, course_id: int, channel_id: int, rows: list[ParsedRow], operator: str = "admin", db: Session = Depends(get_db)):
    _get_course_for_channel(course_id, channel_id, db)

    log = ImportLog(
        filename=os.path.basename(file_store.get(file_id, "unknown")),
        course_id=course_id,
        record_count=len(rows),
        matched_count=sum(1 for r in rows if r.match_status == "matched"),
        new_count=sum(1 for r in rows if r.match_status == "new"),
        status="completed",
        operator=operator,
    )
    db.add(log)
    db.flush()

    match_count = 0
    for r in rows:
        sid = r.matched_student_id
        match_count += 1

        existing_record = db.query(StudentRecord).filter(
            StudentRecord.student_id == sid,
            StudentRecord.course_id == course_id,
        ).first()
        record_data = dict(
            stay_sec=r.stay_sec, stay_text=r.stay_text,
            total_sec=r.total_sec, total_text=r.total_text,
            live_sec=r.live_sec, live_text=r.live_text,
            replay_sec=r.replay_sec, replay_text=r.replay_text,
            first_enter=r.first_enter, last_enter=r.last_enter,
            view_source=r.view_source, is_reserved=r.is_reserved,
            is_attended=r.is_attended,
            comments=r.comments, user_status=r.user_status,
            import_batch=log.id,
        )
        if existing_record:
            for k, v in record_data.items():
                setattr(existing_record, k, v)
        else:
            record = StudentRecord(
                student_id=sid,
                course_id=course_id,
                **record_data,
            )
            db.add(record)

    log.matched_count = match_count
    log.new_count = 0
    db.commit()

    if file_id in file_store:
        filepath = file_store.pop(file_id)
        if os.path.exists(filepath):
            os.remove(filepath)

    return {"ok": True, "log_id": log.id, "matched": match_count, "new": 0, "message": f"直播数据导入成功，写入 {match_count} 条学习记录"}


# ─── 录播数据导入 ───

@router.post("/recorded/parse")
async def parse_recorded_import(
    channel_id: int = Form(...),
    course_id: int = Form(...),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    course = db.query(Course).filter(Course.id == course_id).first()
    if not course:
        raise HTTPException(404, "课程不存在")

    if course.channel_id != channel_id:
        raise HTTPException(400, "Selected course does not belong to the current channel")

    content = await file.read()
    parsed = parse_csv(content, file.filename or "")
    students = db.query(Student).filter(Student.channel_id == channel_id).all()
    existing = [{"id": s.id, "phone": s.phone, "parent_name": s.parent_name,
                 "refund_requested": s.refund_requested, "refund_time": s.refund_time} for s in students]
    matched = match_csv_students(parsed, existing)

    rows = []
    match_count = 0
    new_count = 0
    refunded_count = 0
    delayed_count = 0
    raw_total = len(matched)
    no_match_count = 0
    for r in matched:
        if r["match_status"] != "matched":
            no_match_count += 1
            continue
        s_info = next((s for s in existing if s["id"] == r["matched_student_id"]), None)
        if s_info and student_is_delayed(s_info):
            delayed_count += 1
            continue
        if s_info and _is_refunded_before_course(s_info, course):
            refunded_count += 1
            continue
        match_count += 1
        rows.append({
            "name": r["name"],
            "phone": r.get("phone", ""),
            "duration_sec": r.get("duration_sec", 0),
            "duration_text": r.get("duration_text", ""),
            "progress": r.get("progress", 0),
            "last_play_time": r.get("last_play_time"),
            "completion_status": r.get("completion_status", ""),
            "match_status": "matched",
            "matched_student_id": r.get("matched_student_id"),
        })

    return {
        "rows": rows,
        "total": len(rows),
        "matched": match_count,
        "new": 0,
        "refunded": refunded_count,
        "delayed": delayed_count,
        "raw_total": raw_total,
        "filename": file.filename,
        "message": f"录播数据解析完成，有效匹配 {len(rows)} 条",
    }


@router.post("/recorded/confirm")
def confirm_recorded_import(
    channel_id: int = Form(...),
    course_id: int = Form(...),
    rows: str = Form(...),
    operator: str = "admin",
    db: Session = Depends(get_db),
):
    import json
    rows_data = json.loads(rows)
    _get_course_for_channel(course_id, channel_id, db)

    log = ImportLog(
        filename=f"recorded_import_course_{course_id}",
        course_id=course_id,
        record_count=len(rows_data),
        matched_count=sum(1 for r in rows_data if r.get("match_status") == "matched"),
        new_count=sum(1 for r in rows_data if r.get("match_status") == "new"),
        status="completed",
        operator=operator,
    )
    db.add(log)
    db.flush()

    match_count = 0
    for r in rows_data:
        sid = r.get("matched_student_id")
        if not sid:
            continue
        match_count += 1

        duration_sec = r.get("duration_sec", 0)
        progress = r.get("progress", 0)
        duration_text = r.get("duration_text", "")
        last_play_time = r.get("last_play_time")
        completion_status = r.get("completion_status", "")

        existing_record = db.query(StudentRecord).filter(
            StudentRecord.student_id == sid,
            StudentRecord.course_id == course_id,
        ).first()

        record_data = dict(
            total_sec=duration_sec,
            total_text=duration_text,
            replay_sec=duration_sec,
            replay_text=duration_text,
            progress=progress,
            last_play_time=last_play_time,
            user_status=completion_status,
            comments=0,
            import_batch=log.id,
        )

        if existing_record:
            for k, v in record_data.items():
                setattr(existing_record, k, v)
        else:
            record = StudentRecord(
                student_id=sid,
                course_id=course_id,
                stay_sec=0,
                live_sec=0,
                **record_data,
            )
            db.add(record)

    log.matched_count = match_count
    log.new_count = 0
    db.commit()

    return {"ok": True, "log_id": log.id, "matched": match_count, "new": 0, "message": f"录播数据导入成功，写入 {match_count} 条学习记录"}


# ─── 导入历史 & 删除导入数据 ───

@router.get("/logs")
def get_import_logs(course_id: int = None, channel_id: int = None, db: Session = Depends(get_db)):
    query = db.query(ImportLog)
    if course_id:
        query = query.filter(ImportLog.course_id == course_id)
    logs = query.order_by(ImportLog.imported_at.desc()).limit(50).all()

    result = []
    for l in logs:
        record_count = db.query(StudentRecord).filter(StudentRecord.import_batch == l.id).count()
        # Check if any student in this batch belongs to the channel
        if channel_id:
            linked = db.query(StudentRecord).join(Student).filter(
                StudentRecord.import_batch == l.id,
                Student.channel_id == channel_id,
            ).first()
            if not linked:
                continue
        result.append({
            "id": l.id, "filename": l.filename, "course_id": l.course_id,
            "record_count": record_count,
            "matched_count": l.matched_count,
            "new_count": l.new_count, "status": l.status,
            "operator": l.operator, "imported_at": str(l.imported_at),
        })
    return result


@router.delete("/logs/{log_id}")
def delete_import_log(log_id: int, db: Session = Depends(get_db)):
    log = db.query(ImportLog).filter(ImportLog.id == log_id).first()
    if not log:
        raise HTTPException(404, "导入记录不存在")
    deleted_records = db.query(StudentRecord).filter(StudentRecord.import_batch == log_id).delete()
    db.delete(log)
    db.commit()
    return {"ok": True, "deleted_records": deleted_records, "message": f"已删除这次导入产生的 {deleted_records} 条学习记录"}


@router.post("/{log_id}/rollback")
def rollback_import(log_id: int, db: Session = Depends(get_db)):
    return delete_import_log(log_id, db)
