import unittest
from datetime import date
from pathlib import Path
import sys

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from database import Base
from models.channel import Channel
from models.course import Course
from models.student import Student
from models.student_record import StudentRecord
from services.stats import compute_course_stats, compute_overall_stats, count_expected_students


class StudentStatusCountsTest(unittest.TestCase):
    def setUp(self):
        engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
        Base.metadata.create_all(engine)
        self.db = sessionmaker(bind=engine)()

        channel = Channel(name="测试渠道", type="class")
        self.db.add(channel)
        self.db.flush()
        self.channel_id = channel.id

        course = Course(
            channel_id=channel.id,
            name="第一课",
            type="live",
            live_date=date(2026, 6, 1),
            time_slot="18:00-20:00",
        )
        self.db.add(course)
        self.db.flush()
        self.course = course

        self.db.add_all([
            Student(channel_id=channel.id, parent_name="在读", phone="13800000001"),
            Student(
                channel_id=channel.id,
                parent_name="课前退款",
                phone="13800000002",
                refund_requested="退款",
                refund_time="2026-05-31 10:00:00",
            ),
            Student(
                channel_id=channel.id,
                parent_name="课后退款",
                phone="13800000003",
                refund_requested="退款",
                refund_time="2026-06-02 10:00:00",
            ),
            Student(
                channel_id=channel.id,
                parent_name="延期",
                phone="13800000004",
                refund_requested="延期",
            ),
        ])
        self.db.commit()

    def tearDown(self):
        self.db.close()

    def test_expected_students_excludes_delayed_students(self):
        self.assertEqual(count_expected_students(self.channel_id, self.course, self.db), 2)

    def test_overall_counts_refund_and_delayed_as_separate_non_active_states(self):
        stats = compute_overall_stats(self.db)

        self.assertEqual(stats["ordered_student_count"], 4)
        self.assertEqual(stats["refunded_student_count"], 2)
        self.assertEqual(stats["active_student_count"], 1)
        self.assertEqual(stats["total_students"], 1)

    def test_course_stats_ignore_existing_records_for_delayed_students(self):
        delayed_student = self.db.query(Student).filter(Student.parent_name == "延期").first()
        self.db.add(StudentRecord(
            student_id=delayed_student.id,
            course_id=self.course.id,
            stay_sec=3600,
            total_sec=3600,
            live_sec=3600,
            replay_sec=0,
        ))
        self.db.commit()

        stats = compute_course_stats(self.course.id, self.db)

        self.assertEqual(stats["expected"], 2)
        self.assertEqual(stats["live_attended"], 0)
        self.assertEqual(stats["no_study"], 2)


if __name__ == "__main__":
    unittest.main()
