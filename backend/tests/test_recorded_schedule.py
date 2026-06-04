import sys
import unittest
from datetime import date
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from database import Base
from models.channel import Channel
from models.course import Course
from services.recorded_schedule import (
    sync_recorded_schedule_for_channel,
    sync_recorded_schedule_for_live_course,
)


class RecordedScheduleTest(unittest.TestCase):
    def setUp(self):
        engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
        Base.metadata.create_all(engine)
        self.db = sessionmaker(bind=engine)()
        channel = Channel(name="测试渠道", type="class")
        self.db.add(channel)
        self.db.flush()
        self.channel_id = channel.id

    def tearDown(self):
        self.db.close()

    def _live_course(self, lesson_no: str, live_date: date):
        course = Course(
            channel_id=self.channel_id,
            name=f"{lesson_no}+直播课",
            type="live",
            lesson_no=lesson_no,
            live_date=live_date,
            time_slot="18:00-20:00",
            status="planned",
        )
        self.db.add(course)
        self.db.flush()
        return course

    def test_first_live_course_creates_recorded_lessons_1_to_5(self):
        live = self._live_course("01", date(2026, 6, 1))

        synced = sync_recorded_schedule_for_live_course(live, self.db)

        recorded = self.db.query(Course).filter(
            Course.channel_id == self.channel_id,
            Course.type == "recorded",
        ).order_by(Course.lesson_no.asc()).all()
        self.assertEqual(len(synced), 5)
        self.assertEqual([course.lesson_no for course in recorded], ["01", "02", "03", "04", "05"])
        self.assertEqual([str(course.live_date) for course in recorded], [
            "2026-06-02",
            "2026-06-03",
            "2026-06-04",
            "2026-06-05",
            "2026-06-06",
        ])
        self.assertEqual([course.time_slot for course in recorded], ["18:00-20:00"] * 5)
        self.assertEqual(recorded[0].name, "前言")
        self.assertEqual(recorded[4].name, "自驱力的秘密（支出模型 3）")

    def test_sync_updates_existing_recorded_lessons_without_duplicates(self):
        live = self._live_course("02", date(2026, 6, 10))
        sync_recorded_schedule_for_live_course(live, self.db)
        live.live_date = date(2026, 6, 20)
        self.db.flush()

        sync_recorded_schedule_for_live_course(live, self.db)

        recorded = self.db.query(Course).filter(
            Course.channel_id == self.channel_id,
            Course.type == "recorded",
        ).order_by(Course.lesson_no.asc()).all()
        self.assertEqual(len(recorded), 3)
        self.assertEqual([course.lesson_no for course in recorded], ["06", "07", "08"])
        self.assertEqual([str(course.live_date) for course in recorded], [
            "2026-06-21",
            "2026-06-22",
            "2026-06-23",
        ])

    def test_live_course_after_fourth_has_no_recorded_schedule(self):
        live = self._live_course("05", date(2026, 6, 30))

        synced = sync_recorded_schedule_for_live_course(live, self.db)

        self.assertEqual(synced, [])
        self.assertEqual(self.db.query(Course).filter(Course.type == "recorded").count(), 0)

    def test_channel_sync_uses_all_mapped_live_courses(self):
        self._live_course("01", date(2026, 6, 1))
        self._live_course("02", date(2026, 6, 10))
        self._live_course("05", date(2026, 6, 30))

        synced = sync_recorded_schedule_for_channel(self.channel_id, self.db)

        recorded = self.db.query(Course).filter(
            Course.channel_id == self.channel_id,
            Course.type == "recorded",
        ).order_by(Course.lesson_no.asc()).all()
        self.assertEqual(len(synced), 8)
        self.assertEqual(len(recorded), 8)
        self.assertEqual(recorded[0].lesson_no, "01")
        self.assertEqual(str(recorded[0].live_date), "2026-06-02")
        self.assertEqual(recorded[-1].lesson_no, "08")
        self.assertEqual(str(recorded[-1].live_date), "2026-06-13")


if __name__ == "__main__":
    unittest.main()
