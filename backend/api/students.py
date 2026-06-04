from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from sqlalchemy.orm import Session
from database import get_db
from models.student import Student
from models.student_record import StudentRecord
from models.student_note import StudentNote
from models.channel import Channel
from models.course import Course
from schemas.student import (
    StudentCreate, StudentUpdate, StudentOut, StudentNoteCreate, StudentRecordOut,
    StudentBatchCreate, StudentBatchItem, StudentImportResult,
    StudentPreviewRow, StudentImportPreview,
)
from services.stats import (
    ATTEND_THRESHOLD,
    COMPLETE_60MIN,
    RECORDED_ATTEND_PROGRESS,
    RECORDED_COMPLETE_PROGRESS,
)
import openpyxl
import os, tempfile

router = APIRouter(prefix="/api/students", tags=["学员管理"])

HIGH_RISK_DAYS = 7

# xlsx 表头 → 模型字段 的映射
XLSX_HEADER_MAP = {
    "下单时间": "order_time",
    "下单平台": "order_platform",
    "达人昵称": "influencer_nickname",
    "订单编号": "order_no",
    "订单编号（匹配抖店的唯一识别号）": "order_no",
    "获得抽奖赠品": "prize",
    "下单手机号": "phone",
    "开户账号": "account_no",
    "家长称呼": "parent_name",
    "添加老师": "teacher",
    "订单备注": "order_remark",
    "是否申请退款": "refund_requested",
    "是否挽留": "retained",
    "退款原因": "refund_reason",
    "退款完成时间": "refund_time",
    "是否使课程失效": "course_revoked",
    "其他备注": "other_remark",
    "是否填表": "form_filled",
    "是否确认继续": "confirmed_continue",
    "寄送内容": "shipping_content",
    "邮寄地址": "shipping_address",
}


def _record_attended(record: StudentRecord, course: Course | None) -> bool:
    if course and course.type == "recorded":
        return (record.progress or 0) >= RECORDED_ATTEND_PROGRESS
    return (record.stay_sec or 0) >= ATTEND_THRESHOLD or (record.replay_sec or 0) > 0


def _record_completed(record: StudentRecord, course: Course | None) -> bool:
    if course and course.type == "recorded":
        return (record.progress or 0) >= RECORDED_COMPLETE_PROGRESS
    return (record.total_sec or 0) >= COMPLETE_60MIN or (record.replay_sec or 0) >= COMPLETE_60MIN


def _build_student_out(student: Student, db: Session) -> StudentOut:
    record_rows = (
        db.query(StudentRecord, Course)
        .join(Course, StudentRecord.course_id == Course.id)
        .filter(StudentRecord.student_id == student.id)
        .all()
    )
    channel = db.query(Channel).filter(Channel.id == student.channel_id).first() if student.channel_id else None
    course_count = len(record_rows)

    attend_count = sum(1 for record, course in record_rows if _record_attended(record, course))
    attend_rate = round(attend_count / course_count * 100, 1) if course_count else None

    complete_count = sum(1 for record, course in record_rows if _record_completed(record, course))
    complete_rate = round(complete_count / course_count * 100, 1) if course_count else None

    risk_tag = None
    for record, course in record_rows:
        if not _record_attended(record, course):
            risk_tag = "未学习"
            break

    out = StudentOut.model_validate(student)
    out.channel_name = channel.name if channel else None
    out.course_count = course_count
    out.attend_rate = attend_rate
    out.complete_rate = complete_rate
    out.risk_tag = risk_tag
    return out


def _parse_xlsx_row(header_row: list[str], vals: list[str]) -> dict:
    row_data = dict(zip(header_row, vals))
    fields = {}
    for xlsx_col, model_field in XLSX_HEADER_MAP.items():
        if xlsx_col in row_data:
            val = row_data[xlsx_col]
            fields[model_field] = val if val else None
    return fields


@router.get("", response_model=list[StudentOut])
def list_students(
    skip: int = 0, limit: int = 500,
    search: str = None, channel_id: int = None,
    db: Session = Depends(get_db)
):
    query = db.query(Student)
    if search:
        query = query.filter(
            (Student.parent_name.contains(search)) | (Student.phone.contains(search))
        )
    if channel_id:
        query = query.filter(Student.channel_id == channel_id)
    students = query.order_by(Student.created_at.desc()).offset(skip).limit(limit).all()
    return [_build_student_out(s, db) for s in students]


@router.post("", response_model=StudentOut)
def create_student(data: StudentCreate, db: Session = Depends(get_db)):
    student = Student(**data.model_dump())
    db.add(student)
    db.commit()
    db.refresh(student)
    return _build_student_out(student, db)


@router.put("/{student_id}", response_model=StudentOut)
def update_student(student_id: int, data: StudentUpdate, db: Session = Depends(get_db)):
    student = db.query(Student).filter(Student.id == student_id).first()
    if not student:
        raise HTTPException(404, "学员不存在")
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(student, key, value)
    db.commit()
    db.refresh(student)
    return _build_student_out(student, db)


@router.delete("/{student_id}")
def delete_student(student_id: int, db: Session = Depends(get_db)):
    student = db.query(Student).filter(Student.id == student_id).first()
    if not student:
        raise HTTPException(404, "学员不存在")
    db.query(StudentRecord).filter(StudentRecord.student_id == student_id).delete()
    db.delete(student)
    db.commit()
    return {"ok": True, "message": "学员已删除，相关学习记录已同步清理"}


@router.get("/{student_id}/records", response_model=list[StudentRecordOut])
def get_student_records(student_id: int, db: Session = Depends(get_db)):
    records = db.query(StudentRecord).filter(StudentRecord.student_id == student_id).all()
    result = []
    for r in records:
        course = db.query(Course).filter(Course.id == r.course_id).first()
        out = StudentRecordOut(
            course_name=course.name if course else "未知",
            course_type=course.type if course else "",
            live_date=str(course.live_date) if course and course.live_date else None,
            stay_sec=r.stay_sec, total_sec=r.total_sec,
            live_sec=r.live_sec, replay_sec=r.replay_sec,
            progress=r.progress or 0,
            last_play_time=r.last_play_time,
            comments=r.comments, user_status=r.user_status,
        )
        result.append(out)
    return result


@router.post("/batch", response_model=StudentImportResult)
def batch_create_students(data: StudentBatchCreate, db: Session = Depends(get_db)):
    channel = db.query(Channel).filter(Channel.id == data.channel_id).first()
    if not channel:
        raise HTTPException(404, "渠道不存在")

    created = []
    updated = []
    for item in data.students:
        order_no = item.order_no
        phone = item.phone
        parent_name = item.parent_name
        existing = None
        if order_no:
            existing = db.query(Student).filter(
                Student.order_no == order_no, Student.channel_id == data.channel_id
            ).first()
        if not existing and phone:
            existing = db.query(Student).filter(
                Student.phone == phone, Student.channel_id == data.channel_id
            ).first()
        if not existing and parent_name:
            existing = db.query(Student).filter(
                Student.parent_name == parent_name, Student.channel_id == data.channel_id
            ).first()
        if existing:
            for key, value in item.model_dump(exclude_unset=True).items():
                setattr(existing, key, value)
            updated.append(existing)
        else:
            student = Student(channel_id=data.channel_id, **item.model_dump(exclude_unset=True))
            db.add(student)
            created.append(student)

    db.commit()
    for s in created:
        db.refresh(s)
    for s in updated:
        db.refresh(s)

    all_students = [_build_student_out(s, db) for s in created + updated]
    return StudentImportResult(
        created_count=len(created), updated_count=len(updated),
        total=len(data.students), students=all_students,
    )


def _parse_xlsx_file(file: UploadFile):
    suffix = os.path.splitext(file.filename or "x.xlsx")[1]
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp.write(file.file.read())
        tmp_path = tmp.name
    try:
        wb = openpyxl.load_workbook(tmp_path)
    except Exception as e:
        os.unlink(tmp_path)
        raise HTTPException(400, f"文件解析失败: {e}")
    os.unlink(tmp_path)
    return wb


def _extract_rows(wb):
    parsed_rows = []
    seen_keys = set()
    sheet_name = "下单数据"
    if sheet_name not in wb.sheetnames:
        return parsed_rows
    ws = wb[sheet_name]
    header_row = None
    for i, row in enumerate(ws.iter_rows(values_only=True)):
        if i == 0:
            continue
        if header_row is None:
            header_row = [str(c).strip() if c else "" for c in row]
            continue
        vals = [str(c).strip() if c else "" for c in row]
        if not vals or all(v == "" for v in vals):
            continue
        fields = _parse_xlsx_row(header_row, vals)
        if not fields.get("order_no") and not fields.get("phone") and not fields.get("parent_name"):
            continue
        order_no = fields.get("order_no", "")
        phone = fields.get("phone", "")
        parent_name = fields.get("parent_name", "")
        dedup_key = order_no or phone or parent_name
        if dedup_key in seen_keys:
            continue
        seen_keys.add(dedup_key)
        parsed_rows.append(fields)
    return parsed_rows


@router.post("/import/preview", response_model=StudentImportPreview)
def preview_students_import(
    channel_id: int = Form(...),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    channel = db.query(Channel).filter(Channel.id == channel_id).first()
    if not channel:
        raise HTTPException(404, "渠道不存在")

    wb = _parse_xlsx_file(file)
    parsed_rows = _extract_rows(wb)

    new_count = 0
    update_count = 0
    skip_count = 0
    preview_rows = []
    for idx, fields in enumerate(parsed_rows):
        order_no = fields.get("order_no", "")
        phone = fields.get("phone", "")
        parent_name = fields.get("parent_name", "")

        existing = None
        if order_no:
            existing = db.query(Student).filter(
                Student.order_no == order_no, Student.channel_id == channel_id
            ).first()
        if not existing and phone:
            existing = db.query(Student).filter(
                Student.phone == phone, Student.channel_id == channel_id
            ).first()
        if not existing and parent_name:
            existing = db.query(Student).filter(
                Student.parent_name == parent_name, Student.channel_id == channel_id
            ).first()

        if existing:
            status = "update"
            update_count += 1
        elif not order_no and not phone and not parent_name:
            status = "skip"
            skip_count += 1
        else:
            status = "new"
            new_count += 1

        preview_rows.append(StudentPreviewRow(
            row_index=idx + 1,
            phone=phone or None,
            parent_name=parent_name or None,
            influencer_nickname=fields.get("influencer_nickname") or None,
            order_platform=fields.get("order_platform") or None,
            teacher=fields.get("teacher") or None,
            form_filled=fields.get("form_filled") or None,
            refund_requested=fields.get("refund_requested") or None,
            match_status=status,
        ))

    return StudentImportPreview(
        filename=file.filename or "",
        total_rows=len(parsed_rows),
        new_count=new_count,
        update_count=update_count,
        skip_count=skip_count,
        preview_rows=preview_rows,
    )


@router.post("/import", response_model=StudentImportResult)
def import_students_from_xlsx(
    channel_id: int = Form(...),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    channel = db.query(Channel).filter(Channel.id == channel_id).first()
    if not channel:
        raise HTTPException(404, "渠道不存在")

    wb = _parse_xlsx_file(file)
    parsed_rows = _extract_rows(wb)

    created = []
    updated = []
    for fields in parsed_rows:
        order_no = fields.get("order_no", "")
        phone = fields.get("phone", "")
        parent_name = fields.get("parent_name", "")
        existing = None
        if order_no:
            existing = db.query(Student).filter(
                Student.order_no == order_no, Student.channel_id == channel_id
            ).first()
        if not existing and phone:
            existing = db.query(Student).filter(
                Student.phone == phone, Student.channel_id == channel_id
            ).first()
        if not existing and parent_name:
            existing = db.query(Student).filter(
                Student.parent_name == parent_name, Student.channel_id == channel_id
            ).first()
        if existing:
            for key, value in fields.items():
                setattr(existing, key, value)
            updated.append(existing)
        else:
            student = Student(channel_id=channel_id, **fields)
            db.add(student)
            created.append(student)

    db.commit()
    for s in created:
        db.refresh(s)
    for s in updated:
        db.refresh(s)

    all_students = [_build_student_out(s, db) for s in created + updated]
    return StudentImportResult(
        created_count=len(created), updated_count=len(updated),
        total=len(parsed_rows), students=all_students,
    )


@router.post("/{student_id}/notes")
def add_student_note(student_id: int, data: StudentNoteCreate, db: Session = Depends(get_db)):
    student = db.query(Student).filter(Student.id == student_id).first()
    if not student:
        raise HTTPException(404, "学员不存在")
    note = StudentNote(student_id=student_id, **data.model_dump())
    db.add(note)
    db.commit()
    return {"ok": True, "message": "跟进记录已添加"}
