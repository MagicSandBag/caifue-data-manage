import sys
import unittest
from datetime import date
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from api.dashboard import get_charts
from database import Base
from models.channel import Channel
from models.course import Course
from models.student import Student
from models.student_record import StudentRecord
from services.stats import compute_overall_stats


class DashboardRecordedRatesTest(unittest.TestCase):
    def setUp(self):
        engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
        Base.metadata.create_all(engine)
        self.db = sessionmaker(bind=engine)()

        channel = Channel(name="梅姐01", type="partner")
        self.db.add(channel)
        self.db.flush()

        student = Student(channel_id=channel.id, parent_name="元宝妈", phone="18311350973")
        recorded_course = Course(
            channel_id=channel.id,
            name="录播课",
            type="recorded",
            live_date=date(2026, 1, 1),
        )
        self.db.add_all([student, recorded_course])
        self.db.flush()

        self.db.add(StudentRecord(
            student_id=student.id,
            course_id=recorded_course.id,
            stay_sec=0,
            total_sec=0,
            replay_sec=0,
            progress=100,
        ))
        self.db.commit()

    def tearDown(self):
        self.db.close()

    def test_overview_counts_recorded_progress_as_attended_and_completed(self):
        stats = compute_overall_stats(self.db)

        self.assertEqual(stats["avg_attend_rate"], 100.0)
        self.assertEqual(stats["overall_attend_rate"], 100.0)
        self.assertEqual(stats["overall_complete_rate"], 100.0)
        self.assertEqual(stats["high_risk_count"], 0)

    def test_charts_do_not_mark_completed_recorded_progress_as_risk(self):
        charts = get_charts(self.db)

        self.assertEqual(charts["risk_students"], [])


if __name__ == "__main__":
    unittest.main()
