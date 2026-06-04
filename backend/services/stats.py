from sqlalchemy.orm import Session
from models.student_record import StudentRecord
from models.student import Student
from models.course import Course
from datetime import date, datetime

ATTEND_THRESHOLD = 180
COMPLETE_30MIN = 1800
COMPLETE_60MIN = 3600
HIGH_RISK_DAYS = 7

# ─── 录播课阈值 ───
RECORDED_ATTEND_PROGRESS = 10   # 到课: progress >= 10%
RECORDED_COMPLETE_PROGRESS = 90  # 完课: progress >= 90%

NO_STATUS_VALUES = {
    "",
    "\u5426",
    "\u65e0",
    "\u672a\u7533\u8bf7",
    "\u672a\u9000\u6b3e",
    "N",
    "n",
    "No",
    "no",
}
DELAYED_KEYWORD = "\u5ef6\u671f"


def _get_field(obj, field: str):
    if isinstance(obj, dict):
        return obj.get(field)
    return getattr(obj, field, None)


def _clean_status(value) -> str:
    return str(value or "").strip()


def student_is_delayed(student) -> bool:
    return DELAYED_KEYWORD in _clean_status(_get_field(student, "refund_requested"))


def student_is_refunded(student) -> bool:
    value = _clean_status(_get_field(student, "refund_requested"))
    if not value or value in NO_STATUS_VALUES or student_is_delayed(student):
        return False
    return True


def student_is_active(student) -> bool:
    return not student_is_refunded(student) and not student_is_delayed(student)


def active_student_ids_for_channel(channel_id: int, db: Session) -> set[int]:
    students = db.query(Student).filter(Student.channel_id == channel_id).all()
    return {student.id for student in students if student_is_active(student)}


def expected_student_ids_for_course(channel_id: int, course, db: Session) -> set[int]:
    students = db.query(Student).filter(Student.channel_id == channel_id).all()
    if not course:
        return {student.id for student in students if student_is_active(student)}
    return {
        student.id
        for student in students
        if not student_is_delayed(student) and not _student_refunded_before(student, course)
    }


def fmt_duration(seconds) -> str:
    if not seconds or seconds <= 0:
        return "0分0秒"
    seconds = int(seconds)
    h = seconds // 3600
    m = (seconds % 3600) // 60
    s = seconds % 60
    if h > 0:
        return f"{h}小时{m}分{s}秒"
    return f"{m}分{s}秒"


def fmt_rate(count: int, total: int) -> float:
    return round(count / total * 100, 1) if total > 0 else 0.0


def record_attended(record: StudentRecord, course: Course | None) -> bool:
    if course and course.type == "recorded":
        return (record.progress or 0) >= RECORDED_ATTEND_PROGRESS
    return (record.stay_sec or 0) >= ATTEND_THRESHOLD or (record.replay_sec or 0) > 0


def record_completed(record: StudentRecord, course: Course | None) -> bool:
    if course and course.type == "recorded":
        return (record.progress or 0) >= RECORDED_COMPLETE_PROGRESS
    return (record.total_sec or 0) >= COMPLETE_60MIN or (record.replay_sec or 0) >= COMPLETE_60MIN


def compute_stats_for_course(course: Course, db: Session) -> dict:
    if course.type == "recorded":
        return compute_recorded_course_stats(course.id, db)
    return compute_course_stats(course.id, db)


def _parse_dt(s: str):
    """尝试解析日期时间字符串。"""
    if not s:
        return None
    s = str(s).strip()[:19]
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            continue
    return None


def _student_refunded_before(student, course) -> bool:
    """判断学员是否在开课前已退款。比较精确到时分秒。"""
    if student_is_delayed(student) or not student_is_refunded(student):
        return False
    refund_time = _get_field(student, "refund_time")
    if not refund_time:
        return False
    refund_dt = _parse_dt(refund_time)
    if not refund_dt:
        return False
    # 开课时间 = live_date + time_slot 起始时间
    if not course.live_date:
        return False
    course_start = None
    if course.time_slot:
        start_time = course.time_slot.split("-")[0].strip()
        try:
            course_start = datetime.strptime(f"{course.live_date} {start_time}", "%Y-%m-%d %H:%M")
        except ValueError:
            pass
    if not course_start:
        course_start = datetime.combine(course.live_date, datetime.min.time())
    return refund_dt <= course_start


def count_expected_students(channel_id: int, course, db: Session) -> int:
    """计算应到人数：渠道学员中，排除延期和开课前已退款的。"""
    return len(expected_student_ids_for_course(channel_id, course, db))


def compute_recorded_course_stats(course_id: int, db: Session) -> dict:
    """计算录播课统计数据，基于播放进度百分比。"""
    records = db.query(StudentRecord).filter(StudentRecord.course_id == course_id).all()
    course = db.query(Course).filter(Course.id == course_id).first()
    if not course:
        return {}

    # 应到人数：渠道学员中排除课前退款的
    if course.channel_id:
        expected_student_ids = expected_student_ids_for_course(course.channel_id, course, db)
        total = len(expected_student_ids)
        records = [record for record in records if record.student_id in expected_student_ids]
    else:
        total = len(records)

    if not records:
        return {
            "course_id": course_id,
            "course_name": course.name,
            "course_type": "recorded",
            "expected": total,
            "attend_count": 0, "attend_rate": 0.0,
            "complete_count": 0, "complete_rate": 0.0,
            "avg_progress": 0.0,
            "staying_count": 0,
            "no_study_count": total,
            "avg_watch_sec": 0, "avg_watch_fmt": "0分0秒",
        }

    # 到课人数：progress >= 10%
    attend_count = sum(1 for r in records if (r.progress or 0) >= RECORDED_ATTEND_PROGRESS)

    # 完课人数：progress >= 90%
    complete_count = sum(1 for r in records if (r.progress or 0) >= RECORDED_COMPLETE_PROGRESS)

    # 平均观看进度：所有 progress > 0 的用户的平均值
    watchers = [r for r in records if (r.progress or 0) > 0]
    avg_progress = round(sum(r.progress for r in watchers) / len(watchers), 1) if watchers else 0.0

    # 平均观看时长
    avg_watch_sec = round(sum(r.total_sec or 0 for r in watchers) / len(watchers), 1) if watchers else 0

    # 停留人数：参与状态为"进行中"的人数
    staying_count = sum(1 for r in records if r.user_status and r.user_status.strip() == "进行中")

    # 未学习人数 = 应到 - 到课
    no_study_count = total - attend_count

    return {
        "course_id": course_id,
        "course_name": course.name,
        "course_type": "recorded",
        "expected": total,
        "attend_count": attend_count,
        "attend_rate": fmt_rate(attend_count, total),
        "complete_count": complete_count,
        "complete_rate": fmt_rate(complete_count, total),
        "avg_progress": avg_progress,
        "staying_count": staying_count,
        "no_study_count": no_study_count,
        "avg_watch_sec": avg_watch_sec,
        "avg_watch_fmt": fmt_duration(avg_watch_sec),
    }


def compute_course_stats(course_id: int, db: Session) -> dict:
    records = db.query(StudentRecord).filter(StudentRecord.course_id == course_id).all()
    course = db.query(Course).filter(Course.id == course_id).first()
    if not course or not records:
        return {}

    # 应到人数 = 渠道学员中未在开课前退款的
    if course.channel_id:
        expected_student_ids = expected_student_ids_for_course(course.channel_id, course, db)
        total = len(expected_student_ids)
        records = [record for record in records if record.student_id in expected_student_ids]
    else:
        total = len(records)

    if not records:
        return {
            "course_id": course_id,
            "course_name": course.name,
            "course_type": course.type,
            "live_date": str(course.live_date) if course.live_date else None,
            "expected": total,
            "live_total_duration": 0,
            "live_total_duration_fmt": fmt_duration(0),
            "live_attended": 0,
            "attend_rate": 0.0,
            "avg_stay_sec": 0,
            "avg_stay_fmt": fmt_duration(0),
            "live_30": 0,
            "live_60": 0,
            "complete_rate": 0.0,
            "interactive": 0,
            "replay_watchers": 0,
            "replay_complete": 0,
            "replay_complete_rate": 0.0,
            "total_attended": 0,
            "total_attend_rate": 0.0,
            "total_complete": 0,
            "total_complete_rate": 0.0,
            "no_study": total,
        }

    live_total_duration = max(r.live_sec for r in records)
    live_attended = sum(1 for r in records if r.stay_sec >= ATTEND_THRESHOLD)
    watchers = [r for r in records if r.stay_sec > 0]
    avg_stay = sum(r.stay_sec for r in watchers) / len(watchers) if watchers else 0
    live_30 = sum(1 for r in records if r.total_sec >= COMPLETE_30MIN)
    live_60 = sum(1 for r in records if r.total_sec >= COMPLETE_60MIN)
    interactive = sum(1 for r in records if r.comments > 0)
    replay_watchers = [r for r in records if r.replay_sec > 0]
    replay_complete = sum(1 for r in records if r.replay_sec >= COMPLETE_60MIN)

    total_attended = sum(1 for r in records if r.stay_sec >= ATTEND_THRESHOLD or r.replay_sec > 0)
    total_complete = sum(1 for r in records if r.total_sec >= COMPLETE_60MIN or r.replay_sec >= COMPLETE_60MIN)

    no_study_count = total - total_attended

    return {
        "course_id": course_id,
        "course_name": course.name,
        "course_type": course.type,
        "live_date": str(course.live_date) if course.live_date else None,
        "expected": total,
        "live_total_duration": live_total_duration,
        "live_total_duration_fmt": fmt_duration(live_total_duration),
        "live_attended": live_attended,
        "attend_rate": fmt_rate(live_attended, total),
        "avg_stay_sec": round(avg_stay, 1),
        "avg_stay_fmt": fmt_duration(avg_stay),
        "live_30": live_30,
        "live_60": live_60,
        "complete_rate": fmt_rate(live_60, total),
        "interactive": interactive,
        "replay_watchers": len(replay_watchers),
        "replay_complete": replay_complete,
        "replay_complete_rate": fmt_rate(replay_complete, len(replay_watchers)) if replay_watchers else 0.0,
        "total_attended": total_attended,
        "total_attend_rate": fmt_rate(total_attended, total),
        "total_complete": total_complete,
        "total_complete_rate": fmt_rate(total_complete, total),
        "no_study": no_study_count,
    }


def compute_overall_stats(db: Session) -> dict:
    courses = db.query(Course).all()
    course_by_id = {course.id: course for course in courses}
    all_stats = [compute_stats_for_course(course, db) for course in courses]
    all_stats = [s for s in all_stats if s]

    students = db.query(Student).all()
    unique_students = len(students)
    refunded_students = sum(1 for student in students if student_is_refunded(student))
    delayed_students = sum(1 for student in students if student_is_delayed(student))
    active_students = unique_students - refunded_students - delayed_students
    active_student_ids = {student.id for student in students if student_is_active(student)}
    num_courses = len(all_stats)

    avg_attend = sum(s["attend_rate"] for s in all_stats) / num_courses if num_courses else 0
    avg_stay = sum(s.get("avg_stay_sec", s.get("avg_watch_sec", 0)) for s in all_stats) / num_courses if num_courses else 0

    user_map = {}
    for s in all_stats:
        records = db.query(StudentRecord).filter(StudentRecord.course_id == s["course_id"]).all()
        for r in records:
            uid = r.student_id
            if uid not in user_map:
                user_map[uid] = {"courses": []}
            course = course_by_id.get(r.course_id)
            user_map[uid]["courses"].append((r, course))

    attended_set = set()
    complete_set = set()
    no_study_set = set()

    for uid, data in user_map.items():
        if uid not in active_student_ids:
            continue
        attended_any = False
        completed_any = False
        all_no_study = True
        for r, course in data["courses"]:
            if record_attended(r, course):
                attended_any = True
                all_no_study = False
            if record_completed(r, course):
                completed_any = True

        if attended_any:
            attended_set.add(uid)
        if completed_any:
            complete_set.add(uid)
        if all_no_study:
            no_study_set.add(uid)

    return {
        "total_courses": num_courses,
        "total_students": active_students,
        "ordered_student_count": unique_students,
        "refunded_student_count": refunded_students,
        "active_student_count": active_students,
        "avg_attend_rate": round(avg_attend, 1),
        "avg_stay_fmt": fmt_duration(avg_stay),
        "overall_attend_rate": fmt_rate(len(attended_set), active_students),
        "overall_complete_rate": fmt_rate(len(complete_set), active_students),
        "no_study_count": len(no_study_set),
        "high_risk_count": len(no_study_set),
    }


def _student_refunded(student) -> bool:
    return student_is_refunded(student)
