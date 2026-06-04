from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from database import get_db
from models.course import Course
from models.student import Student
from models.student_record import StudentRecord
from models.channel import Channel
from services.stats import (
    compute_course_stats,
    compute_recorded_course_stats,
    compute_overall_stats,
    ATTEND_THRESHOLD,
    HIGH_RISK_DAYS,
    active_student_ids_for_channel,
    fmt_rate,
    student_is_active,
    student_is_refunded,
)
from schemas.dashboard import OverviewStats, CourseStatsItem, ChannelDistribution, RiskStudentItem
from datetime import date

router = APIRouter(prefix="/api/dashboard", tags=["数据看板"])


@router.get("/overview", response_model=OverviewStats)
def get_overview(db: Session = Depends(get_db)):
    overall = compute_overall_stats(db)
    return OverviewStats(
        total_students=overall["total_students"],
        ordered_student_count=overall["ordered_student_count"],
        refunded_student_count=overall["refunded_student_count"],
        active_student_count=overall["active_student_count"],
        avg_attend_rate=overall["avg_attend_rate"],
        overall_complete_rate=overall["overall_complete_rate"],
        high_risk_count=overall["high_risk_count"],
    )


@router.get("/charts")
def get_charts(db: Session = Depends(get_db)):
    courses = db.query(Course).all()
    course_stats = []
    for c in courses:
        stats = _get_course_stats(c, db)
        if stats:
            no_study_count = _get_no_study_count(stats)
            course_stats.append(CourseStatsItem(
                course_id=c.id, course_name=c.name, course_type=c.type,
                live_date=stats.get("live_date"), expected=stats["expected"],
                attend_rate=_get_attend_rate(stats), complete_rate=_get_complete_rate(stats),
                replay_rate=stats.get("replay_complete_rate", 0),
                no_study_count=no_study_count,
                high_risk_count=_get_course_high_risk_count(c, no_study_count),
            ))

    channels = db.query(Channel).all()
    channel_dist = []
    for ch in channels:
        students = db.query(Student).filter(Student.channel_id == ch.id).all()
        count = sum(1 for student in students if student_is_active(student))
        if count > 0:
            channel_dist.append(ChannelDistribution(channel_name=ch.name, student_count=count))

    risk_students = []
    for c in courses:
        records = db.query(StudentRecord).filter(StudentRecord.course_id == c.id).all()
        days_since = 0
        if c.live_date:
            days_since = (date.today() - c.live_date).days
        for r in records:
            is_no_study = r.stay_sec < ATTEND_THRESHOLD and r.replay_sec == 0
            if is_no_study:
                student = db.query(Student).filter(Student.id == r.student_id).first()
                if student and not student_is_active(student):
                    continue
                channel = db.query(Channel).filter(Channel.id == student.channel_id).first() if student and student.channel_id else None
                risk_type = "高风险" if days_since >= HIGH_RISK_DAYS else "未学习"
                risk_students.append(RiskStudentItem(
                    student_id=r.student_id,
                    student_name=(student.parent_name or student.phone or "未知") if student else "未知",
                    course_name=c.name,
                    channel_name=channel.name if channel else None,
                    days_since_live=days_since,
                    risk_type=risk_type,
                ))

    return {
        "course_stats": course_stats,
        "channel_distribution": channel_dist,
        "risk_students": sorted(risk_students, key=lambda x: x.days_since_live, reverse=True),
    }


@router.get("/workbench")
def get_workbench(db: Session = Depends(get_db)):
    overview = compute_overall_stats(db)
    channels = db.query(Channel).order_by(Channel.created_at.desc()).all()
    courses = db.query(Course).all()

    course_items = []
    course_stats_by_id = {}
    for course in courses:
        stats = _get_course_stats(course, db)
        if not stats:
            continue

        no_study_count = _get_no_study_count(stats)
        high_risk_count = _get_course_high_risk_count(course, no_study_count)
        item = {
            "course_id": course.id,
            "course_name": course.name,
            "course_type": course.type,
            "channel_id": course.channel_id,
            "live_date": str(course.live_date) if course.live_date else None,
            "expected": stats.get("expected", 0),
            "attended": _get_attended_count(stats),
            "completed": _get_completed_count(stats),
            "attend_rate": _get_attend_rate(stats),
            "complete_rate": _get_complete_rate(stats),
            "no_study_count": no_study_count,
            "high_risk_count": high_risk_count,
        }
        course_items.append(item)
        course_stats_by_id[course.id] = item

    channel_items = []
    for channel in channels:
        channel_courses = [course for course in courses if course.channel_id == channel.id]
        tracked_courses = [course_stats_by_id[course.id] for course in channel_courses if course.id in course_stats_by_id]
        channel_students = db.query(Student).filter(Student.channel_id == channel.id).all()
        ordered_student_count = len(channel_students)
        refunded_student_count = sum(1 for student in channel_students if student_is_refunded(student))
        active_student_count = sum(1 for student in channel_students if student_is_active(student))
        student_count = active_student_count
        expected = sum(item["expected"] for item in tracked_courses)
        attended = sum(item["attended"] for item in tracked_courses)
        completed = sum(item["completed"] for item in tracked_courses)
        no_study_student_ids, high_risk_student_ids = _get_channel_risk_sets(channel_courses, db)
        no_study_count = len(no_study_student_ids)
        high_risk_count = len(high_risk_student_ids)
        attend_rate = fmt_rate(attended, expected)
        complete_rate = fmt_rate(completed, expected)
        risk_rate = fmt_rate(high_risk_count, student_count or expected)
        health_score = round(attend_rate * 0.35 + complete_rate * 0.45 + max(0, 100 - risk_rate) * 0.20, 1) if expected else 0
        latest_course = _get_latest_course(channel_courses)

        if high_risk_count > 0:
            status = "danger"
            action_text = f"优先跟进 {high_risk_count} 位高风险学员"
        elif no_study_count > 0:
            status = "warning"
            action_text = f"补齐 {no_study_count} 位未学习学员"
        elif tracked_courses:
            status = "healthy"
            action_text = "表现稳定，保持节奏"
        else:
            status = "muted"
            action_text = "暂无可分析课程数据"

        channel_items.append({
            "channel_id": channel.id,
            "channel_name": channel.name,
            "channel_type": channel.type,
            "student_count": student_count,
            "ordered_student_count": ordered_student_count,
            "refunded_student_count": refunded_student_count,
            "active_student_count": active_student_count,
            "course_count": len(channel_courses),
            "live_course_count": len([course for course in channel_courses if course.type == "live"]),
            "recorded_course_count": len([course for course in channel_courses if course.type == "recorded"]),
            "tracked_course_count": len(tracked_courses),
            "attend_rate": attend_rate,
            "complete_rate": complete_rate,
            "no_study_count": no_study_count,
            "high_risk_count": high_risk_count,
            "health_score": health_score,
            "status": status,
            "action_text": action_text,
            "latest_course": latest_course.name if latest_course else None,
            "latest_live_date": str(latest_course.live_date) if latest_course and latest_course.live_date else None,
        })

    risk_students = _get_risk_students(courses, db)
    risk_channel_ids = {item["channel_id"] for item in channel_items if item["status"] in ("danger", "warning")}
    active_channels = len([item for item in channel_items if item["student_count"] > 0 or item["course_count"] > 0])
    avg_health = round(
        sum(item["health_score"] for item in channel_items if item["tracked_course_count"] > 0)
        / max(1, len([item for item in channel_items if item["tracked_course_count"] > 0])),
        1,
    )

    work_queue = []
    for item in sorted(channel_items, key=lambda x: (x["high_risk_count"], x["no_study_count"]), reverse=True):
        if item["status"] in ("danger", "warning"):
            work_queue.append({
                "type": "channel",
                "priority": "高" if item["status"] == "danger" else "中",
                "title": item["channel_name"],
                "description": item["action_text"],
                "channel_id": item["channel_id"],
                "metric": item["high_risk_count"] or item["no_study_count"],
            })
    for student in risk_students[:6]:
        work_queue.append({
            "type": "student",
            "priority": "高" if student.risk_type == "高风险" else "中",
            "title": student.student_name,
            "description": f"{student.channel_name or '未分渠道'} · {student.course_name} · {student.days_since_live} 天未学习",
            "channel_id": None,
            "metric": student.days_since_live,
        })

    return {
        "overview": {
            "total_students": overview["total_students"],
            "ordered_student_count": overview["ordered_student_count"],
            "refunded_student_count": overview["refunded_student_count"],
            "active_student_count": overview["active_student_count"],
            "avg_attend_rate": overview["avg_attend_rate"],
            "overall_complete_rate": overview["overall_complete_rate"],
            "high_risk_count": overview["high_risk_count"],
        },
        "management": {
            "active_channels": active_channels,
            "courses_tracked": len(course_items),
            "risk_channels": len(risk_channel_ids),
            "avg_health_score": avg_health,
        },
        "channel_insights": sorted(channel_items, key=lambda x: (x["status"] != "danger", x["status"] != "warning", -x["health_score"])),
        "course_stats": sorted(course_items, key=lambda x: (x["high_risk_count"], x["no_study_count"], -x["complete_rate"]), reverse=True),
        "risk_students": risk_students,
        "work_queue": work_queue[:10],
    }


def _get_course_stats(course: Course, db: Session) -> dict:
    if course.type == "recorded":
        stats = compute_recorded_course_stats(course.id, db)
    else:
        stats = compute_course_stats(course.id, db)
    if stats and "live_date" not in stats:
        stats["live_date"] = str(course.live_date) if course.live_date else None
    return stats


def _get_attended_count(stats: dict) -> int:
    return stats.get("total_attended", stats.get("attend_count", stats.get("live_attended", 0)))


def _get_completed_count(stats: dict) -> int:
    return stats.get("total_complete", stats.get("complete_count", stats.get("live_60", 0)))


def _get_attend_rate(stats: dict) -> float:
    return stats.get("total_attend_rate", stats.get("attend_rate", 0))


def _get_complete_rate(stats: dict) -> float:
    return stats.get("total_complete_rate", stats.get("complete_rate", 0))


def _get_no_study_count(stats: dict) -> int:
    return stats.get("no_study", stats.get("no_study_count", 0))


def _get_course_high_risk_count(course: Course, no_study_count: int) -> int:
    if course.live_date and (date.today() - course.live_date).days >= HIGH_RISK_DAYS:
        return no_study_count
    return 0


def _get_latest_course(courses: list[Course]):
    dated_courses = [course for course in courses if course.live_date]
    if dated_courses:
        return sorted(dated_courses, key=lambda course: course.live_date, reverse=True)[0]
    return courses[0] if courses else None


def _is_refunded_student(student: Student) -> bool:
    return student_is_refunded(student)


def _get_channel_risk_sets(courses: list[Course], db: Session):
    no_study_student_ids = set()
    high_risk_student_ids = set()
    active_ids_by_channel = {}
    for course in courses:
        records = db.query(StudentRecord).filter(StudentRecord.course_id == course.id).all()
        days_since = (date.today() - course.live_date).days if course.live_date else 0
        if course.channel_id not in active_ids_by_channel:
            active_ids_by_channel[course.channel_id] = active_student_ids_for_channel(course.channel_id, db) if course.channel_id else set()
        active_ids = active_ids_by_channel[course.channel_id]
        for record in records:
            if course.channel_id and record.student_id not in active_ids:
                continue
            is_no_study = (
                (record.stay_sec or 0) < ATTEND_THRESHOLD
                and (record.replay_sec or 0) == 0
                and (record.progress or 0) == 0
            )
            if not is_no_study:
                continue
            no_study_student_ids.add(record.student_id)
            if days_since >= HIGH_RISK_DAYS:
                high_risk_student_ids.add(record.student_id)
    return no_study_student_ids, high_risk_student_ids


def _get_risk_students(courses: list[Course], db: Session):
    risk_students = []
    for course in courses:
        records = db.query(StudentRecord).filter(StudentRecord.course_id == course.id).all()
        days_since = (date.today() - course.live_date).days if course.live_date else 0
        for record in records:
            student = db.query(Student).filter(Student.id == record.student_id).first()
            if student and not student_is_active(student):
                continue
            is_no_study = (
                (record.stay_sec or 0) < ATTEND_THRESHOLD
                and (record.replay_sec or 0) == 0
                and (record.progress or 0) == 0
            )
            if not is_no_study:
                continue
            channel = db.query(Channel).filter(Channel.id == student.channel_id).first() if student and student.channel_id else None
            risk_type = "高风险" if days_since >= HIGH_RISK_DAYS else "未学习"
            risk_students.append(RiskStudentItem(
                student_id=record.student_id,
                student_name=student.parent_name or student.phone or "未知" if student else "未知",
                course_name=course.name,
                channel_name=channel.name if channel else None,
                days_since_live=days_since,
                risk_type=risk_type,
            ))
    return sorted(risk_students, key=lambda item: item.days_since_live, reverse=True)
