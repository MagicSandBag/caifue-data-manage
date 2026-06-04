from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from datetime import date
from database import get_db
from models.course import Course
from models.student_record import StudentRecord
from models.import_log import ImportLog
from schemas.course import CourseCreate, CourseUpdate, CourseOut
from services.recorded_schedule import sync_recorded_schedule_for_channel, sync_recorded_schedule_for_live_course
from services.stats import active_student_ids_for_channel, compute_course_stats, compute_recorded_course_stats

router = APIRouter(prefix="/api/courses", tags=["课程管理"])


@router.get("", response_model=list[CourseOut])
def list_courses(
    type: str = None,
    channel_id: int = None,
    db: Session = Depends(get_db),
):
    query = db.query(Course)
    if type:
        query = query.filter(Course.type == type)
    if channel_id:
        query = query.filter(Course.channel_id == channel_id)
    courses = query.order_by(Course.live_date.asc(), Course.time_slot.asc()).all()
    result = []
    for c in courses:
        if c.type == "recorded":
            stats = compute_recorded_course_stats(c.id, db)
        else:
            stats = compute_course_stats(c.id, db)
        import_count = db.query(ImportLog).filter(
            ImportLog.course_id == c.id, ImportLog.status == "completed"
        ).count()
        out = CourseOut.model_validate(c)
        out.student_count = stats.get("expected", 0)
        out.attend_rate = stats.get("attend_rate")
        out.complete_rate = stats.get("complete_rate")
        out.data_status = "已导入" if import_count > 0 else "未导入"
        result.append(out)
    return result


@router.post("", response_model=CourseOut)
def create_course(data: CourseCreate, db: Session = Depends(get_db)):
    course = Course(**data.model_dump())
    db.add(course)
    db.flush()
    sync_recorded_schedule_for_live_course(course, db)
    db.commit()
    db.refresh(course)
    out = CourseOut.model_validate(course)
    out.student_count = 0
    out.data_status = "未导入"
    return out


@router.put("/{course_id}", response_model=CourseOut)
def update_course(course_id: int, data: CourseUpdate, db: Session = Depends(get_db)):
    course = db.query(Course).filter(Course.id == course_id).first()
    if not course:
        raise HTTPException(404, "课程不存在")
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(course, key, value)
    db.flush()
    sync_recorded_schedule_for_live_course(course, db)
    db.commit()
    db.refresh(course)
    return CourseOut.model_validate(course)


@router.delete("/{course_id}")
def delete_course(course_id: int, db: Session = Depends(get_db)):
    course = db.query(Course).filter(Course.id == course_id).first()
    if not course:
        raise HTTPException(404, "课程不存在")
    db.query(StudentRecord).filter(StudentRecord.course_id == course_id).delete()
    db.query(ImportLog).filter(ImportLog.course_id == course_id).delete()
    db.delete(course)
    db.commit()
    return {"ok": True, "message": "课程已删除，相关学习记录和导入历史已同步清理"}


@router.get("/next-lesson-no")
def get_next_lesson_no(channel_id: int, type: str, db: Session = Depends(get_db)):
    """获取某渠道某类型的下一个 lesson_no。"""
    courses = db.query(Course).filter(
        Course.channel_id == channel_id,
        Course.type == type,
    ).all()
    max_no = 0
    for c in courses:
        if c.lesson_no:
            try:
                max_no = max(max_no, int(c.lesson_no))
            except ValueError:
                pass
    next_no = str(max_no + 1).zfill(2)
    return {"lesson_no": next_no}


@router.get("/channel/{channel_id}/calendar")
def get_channel_calendar(channel_id: int, year: int, month: int, db: Session = Depends(get_db)):
    """获取某渠道某月的排课日历数据。"""
    from sqlalchemy import extract
    courses = db.query(Course).filter(
        Course.channel_id == channel_id,
        extract("year", Course.live_date) == year,
        extract("month", Course.live_date) == month,
    ).order_by(Course.live_date.asc(), Course.time_slot.asc()).all()

    calendar = {}
    for c in courses:
        day = str(c.live_date)
        if day not in calendar:
            calendar[day] = []
        calendar[day].append({
            "id": c.id,
            "name": c.name,
            "type": c.type,
            "lesson_no": c.lesson_no,
            "live_date": str(c.live_date) if c.live_date else None,
            "time_slot": c.time_slot,
            "status": c.status,
        })
    return calendar


@router.post("/channel/{channel_id}/sync-recorded-schedule")
def sync_channel_recorded_schedule(channel_id: int, db: Session = Depends(get_db)):
    synced = sync_recorded_schedule_for_channel(channel_id, db)
    db.commit()
    return {
        "ok": True,
        "synced_count": len(synced),
        "message": f"已自动排好 {len(synced)} 节录播课",
        "recorded_lessons": [
            {
                "id": course.id,
                "lesson_no": course.lesson_no,
                "name": course.name,
                "live_date": str(course.live_date) if course.live_date else None,
                "time_slot": course.time_slot,
            }
            for course in synced
        ],
    }


@router.get("/channel/{channel_id}/report")
def get_channel_report(channel_id: int, course_id: int = None, db: Session = Depends(get_db)):
    """获取渠道报表数据。course_id 不传则汇总所有课程。"""
    from services.stats import ATTEND_THRESHOLD, COMPLETE_60MIN, RECORDED_ATTEND_PROGRESS, fmt_rate, fmt_duration

    if course_id:
        course = db.query(Course).filter(Course.id == course_id).first()
        if not course:
            raise HTTPException(404, "课程不存在")
        if course.type == "recorded":
            stats = compute_recorded_course_stats(course_id, db)
        else:
            stats = compute_course_stats(course_id, db)
        if not stats:
            raise HTTPException(404, "课程无数据")
        stats["scope"] = "course"
        return stats

    # 汇总：按课程类型分组统计
    channel_courses = db.query(Course).filter(Course.channel_id == channel_id).all()
    live_stats = []
    recorded_stats = []
    for c in channel_courses:
        if c.type == "recorded":
            s = compute_recorded_course_stats(c.id, db)
            if s:
                recorded_stats.append(s)
        else:
            s = compute_course_stats(c.id, db)
            if s:
                live_stats.append(s)

    # ─── 直播汇总 ───
    if live_stats:
        live_expected = sum(s["expected"] for s in live_stats)
        live_attended = sum(s["live_attended"] for s in live_stats)
        live_30 = sum(s["live_30"] for s in live_stats)
        live_60 = sum(s["live_60"] for s in live_stats)
        live_interactive = sum(s["interactive"] for s in live_stats)

        live_student_map: dict[int, dict] = {}
        for s in live_stats:
            for r in db.query(StudentRecord).filter(StudentRecord.course_id == s["course_id"]).all():
                if r.student_id not in live_student_map:
                    live_student_map[r.student_id] = {"stay_sec": 0, "total_sec": 0, "replay_sec": 0, "comments": 0}
                m = live_student_map[r.student_id]
                m["stay_sec"] = max(m["stay_sec"], r.stay_sec)
                m["total_sec"] = max(m["total_sec"], r.total_sec)
                m["replay_sec"] = max(m["replay_sec"], r.replay_sec)
                m["comments"] = max(m["comments"], r.comments)

        cumulative_stay = sum(m["stay_sec"] for m in live_student_map.values())
        avg_stay = cumulative_stay / live_attended if live_attended > 0 else 0
        live_replay_w = [m for m in live_student_map.values() if m["replay_sec"] > 0]
        live_replay_complete = sum(1 for m in live_student_map.values() if m["replay_sec"] >= COMPLETE_60MIN)
        live_total_attended = sum(1 for m in live_student_map.values() if m["stay_sec"] >= ATTEND_THRESHOLD or m["replay_sec"] > 0)
        live_total_complete = sum(1 for m in live_student_map.values() if m["total_sec"] >= COMPLETE_60MIN or m["replay_sec"] >= COMPLETE_60MIN)
        live_duration = sum(s["live_total_duration"] for s in live_stats)

        # 未学习 = 渠道活跃学员中，一节直播课都没上过的去重人数
        active_student_ids = active_student_ids_for_channel(channel_id, db)
        live_no_study = len(active_student_ids) - sum(1 for sid in live_student_map if sid in active_student_ids and (live_student_map[sid]["stay_sec"] >= ATTEND_THRESHOLD or live_student_map[sid]["replay_sec"] > 0))

        live_summary = {
            "course_count": len(live_stats),
            "expected": live_expected,
            "live_attended": live_attended,
            "attend_rate": fmt_rate(live_attended, live_expected),
            "live_total_duration_fmt": fmt_duration(live_duration),
            "avg_stay_fmt": fmt_duration(avg_stay),
            "live_30": live_30,
            "live_60": live_60,
            "complete_rate": fmt_rate(live_60, live_expected),
            "interactive": live_interactive,
            "replay_watchers": len(live_replay_w),
            "replay_complete": live_replay_complete,
            "replay_complete_rate": fmt_rate(live_replay_complete, len(live_replay_w)) if live_replay_w else 0.0,
            "total_attended": live_total_attended,
            "total_attend_rate": fmt_rate(live_total_attended, len(active_student_ids)),
            "total_complete": live_total_complete,
            "total_complete_rate": fmt_rate(live_total_complete, len(active_student_ids)),
            "no_study": live_no_study,
        }
    else:
        live_summary = None

    # ─── 录播汇总 ───
    if recorded_stats:
        rec_expected = sum(s["expected"] for s in recorded_stats)
        rec_attend = sum(s["attend_count"] for s in recorded_stats)
        rec_complete = sum(s["complete_count"] for s in recorded_stats)
        rec_staying = sum(s["staying_count"] for s in recorded_stats)
        watchers = [s for s in recorded_stats if s.get("avg_progress", 0) > 0]
        avg_progress = round(sum(s["avg_progress"] for s in watchers) / len(watchers), 1) if watchers else 0.0
        avg_watch = round(sum(s["avg_watch_sec"] for s in watchers) / len(watchers), 1) if watchers else 0

        # 未学习 = 渠道活跃学员中，一节录播课都没看过的去重人数
        if not live_stats:
            active_student_ids = active_student_ids_for_channel(channel_id, db)
        rec_student_map: dict[int, int] = {}
        for s in recorded_stats:
            for r in db.query(StudentRecord).filter(StudentRecord.course_id == s["course_id"]).all():
                rec_student_map[r.student_id] = max(rec_student_map.get(r.student_id, 0), r.progress or 0)
        rec_no_study = len(active_student_ids) - sum(1 for sid in active_student_ids if rec_student_map.get(sid, 0) >= RECORDED_ATTEND_PROGRESS)

        recorded_summary = {
            "course_count": len(recorded_stats),
            "expected": rec_expected,
            "attend_count": rec_attend,
            "attend_rate": fmt_rate(rec_attend, rec_expected),
            "complete_count": rec_complete,
            "complete_rate": fmt_rate(rec_complete, rec_expected),
            "avg_progress": avg_progress,
            "avg_watch_fmt": fmt_duration(avg_watch),
            "staying_count": rec_staying,
            "no_study_count": rec_no_study,
        }
    else:
        recorded_summary = None

    return {
        "scope": "channel",
        "live_summary": live_summary,
        "recorded_summary": recorded_summary,
    }


@router.get("/{course_id}/stats")
def get_course_stats(course_id: int, db: Session = Depends(get_db)):
    stats = compute_course_stats(course_id, db)
    if not stats:
        raise HTTPException(404, "课程不存在或无数据")
    return stats
