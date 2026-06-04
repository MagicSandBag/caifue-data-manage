from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from database import get_db
from models.channel import Channel
from models.student import Student
from models.student_record import StudentRecord
from models.student_note import StudentNote
from models.course import Course
from schemas.channel import ChannelCreate, ChannelUpdate, ChannelOut
from services.stats import student_is_active

router = APIRouter(prefix="/api/channels", tags=["渠道管理"])


@router.get("", response_model=list[ChannelOut])
def list_channels(skip: int = 0, limit: int = 100, search: str = None, db: Session = Depends(get_db)):
    query = db.query(Channel)
    if search:
        query = query.filter(Channel.name.contains(search))
    channels = query.order_by(Channel.created_at.desc()).offset(skip).limit(limit).all()
    result = []
    for ch in channels:
        students = db.query(Student).filter(Student.channel_id == ch.id).all()
        count = sum(1 for student in students if student_is_active(student))
        out = ChannelOut.model_validate(ch)
        out.student_count = count
        result.append(out)
    return result


@router.post("", response_model=ChannelOut)
def create_channel(data: ChannelCreate, db: Session = Depends(get_db)):
    channel = Channel(**data.model_dump())
    db.add(channel)
    db.commit()
    db.refresh(channel)
    return ChannelOut.model_validate(channel)


@router.put("/{channel_id}", response_model=ChannelOut)
def update_channel(channel_id: int, data: ChannelUpdate, db: Session = Depends(get_db)):
    channel = db.query(Channel).filter(Channel.id == channel_id).first()
    if not channel:
        raise HTTPException(404, "渠道不存在")
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(channel, key, value)
    db.commit()
    db.refresh(channel)
    return ChannelOut.model_validate(channel)


@router.delete("/{channel_id}")
def delete_channel(channel_id: int, db: Session = Depends(get_db)):
    channel = db.query(Channel).filter(Channel.id == channel_id).first()
    if not channel:
        raise HTTPException(404, "渠道不存在")
    student_ids = [s.id for s in db.query(Student).filter(Student.channel_id == channel_id).all()]
    for sid in student_ids:
        db.query(StudentRecord).filter(StudentRecord.student_id == sid).delete()
        db.query(StudentNote).filter(StudentNote.student_id == sid).delete()
    db.query(Student).filter(Student.channel_id == channel_id).delete()
    db.delete(channel)
    db.commit()
    return {"ok": True, "message": "渠道已删除，渠道下学员和学习记录已同步清理"}


@router.get("/{channel_id}/students")
def get_channel_students(channel_id: int, db: Session = Depends(get_db)):
    students = db.query(Student).filter(Student.channel_id == channel_id).all()
    return [{"id": s.id, "parent_name": s.parent_name, "phone": s.phone} for s in students]


@router.get("/{channel_id}/records")
def get_channel_records(
    channel_id: int,
    course_id: int = None,
    type: str = None,
    db: Session = Depends(get_db),
):
    """查询渠道下所有学生的学习记录。

    参数:
      course_id: 按课程筛选
      type: "live" 或 "recorded"，按课程类型筛选
    """
    students = db.query(Student).filter(Student.channel_id == channel_id).all()
    student_ids = [s.id for s in students]
    if not student_ids:
        return []

    query = db.query(StudentRecord).filter(StudentRecord.student_id.in_(student_ids))
    if course_id:
        query = query.filter(StudentRecord.course_id == course_id)

    records = query.all()
    result = []
    for rec in records:
        student = next((s for s in students if s.id == rec.student_id), None)
        course = db.query(Course).filter(Course.id == rec.course_id).first()
        if type and course and course.type != type:
            continue
        result.append({
            "id": rec.id,
            "student_id": rec.student_id,
            "student_name": student.parent_name if student else "",
            "student_phone": student.phone if student else "",
            "course_id": rec.course_id,
            "course_name": course.name if course else "未知",
            "course_type": course.type if course else "",
            "live_date": str(course.live_date) if course and course.live_date else None,
            "stay_sec": rec.stay_sec,
            "total_sec": rec.total_sec,
            "live_sec": rec.live_sec,
            "replay_sec": rec.replay_sec,
            "progress": rec.progress or 0,
            "last_play_time": rec.last_play_time,
            "comments": rec.comments,
            "user_status": rec.user_status,
            "import_batch": rec.import_batch,
        })
    return result
