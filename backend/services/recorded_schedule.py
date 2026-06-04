from datetime import timedelta

from sqlalchemy.orm import Session

from models.course import Course

RECORDED_TIME_SLOT = "18:00-20:00"
RECORDED_DURATION_SECONDS = 2 * 60 * 60

RECORDED_LESSON_NAMES = {
    "01": "前言",
    "02": "什么是小林家四账户管理法",
    "03": "自控力和价值观的塑造（支出模型 1）",
    "04": "责任感的养成（支出模型 2）",
    "05": "自驱力的秘密（支出模型 3）",
    "06": "家庭是个团队（收入模型 1）",
    "07": "好成绩的秘密（收入模型 2）",
    "08": "好习惯的养成（收入模型 3）",
    "09": "让孩子学会幸福的能力",
    "10": "如何培养孩子的自信与目标",
    "11": "执行与坚持",
}

LIVE_TO_RECORDED_LESSONS = {
    "01": ["01", "02", "03", "04", "05"],
    "02": ["06", "07", "08"],
    "03": ["09", "10"],
    "04": ["11"],
}


def normalize_lesson_no(value) -> str:
    text = str(value or "").strip().upper()
    if text.startswith("L"):
        text = text[1:]
    digits = "".join(char for char in text if char.isdigit())
    if not digits:
        return text
    return digits.zfill(2)


def sync_recorded_schedule_for_live_course(live_course: Course, db: Session) -> list[Course]:
    if (
        not live_course
        or live_course.type != "live"
        or not live_course.channel_id
        or not live_course.live_date
    ):
        return []

    live_lesson_no = normalize_lesson_no(live_course.lesson_no)
    recorded_lesson_nos = LIVE_TO_RECORDED_LESSONS.get(live_lesson_no, [])
    synced = []

    for index, recorded_lesson_no in enumerate(recorded_lesson_nos, start=1):
        scheduled_date = live_course.live_date + timedelta(days=index)
        course = db.query(Course).filter(
            Course.channel_id == live_course.channel_id,
            Course.type == "recorded",
            Course.lesson_no == recorded_lesson_no,
        ).first()
        if not course:
            course = Course(
                channel_id=live_course.channel_id,
                type="recorded",
                lesson_no=recorded_lesson_no,
                status="planned",
            )
            db.add(course)

        course.name = RECORDED_LESSON_NAMES[recorded_lesson_no]
        course.live_date = scheduled_date
        course.time_slot = RECORDED_TIME_SLOT
        course.duration = RECORDED_DURATION_SECONDS
        if not course.description:
            course.description = f"由第 {int(live_lesson_no)} 节直播课自动排课"
        synced.append(course)

    db.flush()
    return synced


def sync_recorded_schedule_for_channel(channel_id: int, db: Session) -> list[Course]:
    live_courses = db.query(Course).filter(
        Course.channel_id == channel_id,
        Course.type == "live",
    ).order_by(Course.lesson_no.asc()).all()

    synced_by_id = {}
    for live_course in live_courses:
        for course in sync_recorded_schedule_for_live_course(live_course, db):
            key = course.id or f"new-{course.lesson_no}"
            synced_by_id[key] = course

    db.flush()
    return list(synced_by_id.values())
