import sys
import unittest
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from api.students import _build_student_out
from database import Base
from models.channel import Channel
from models.course import Course
from models.student import Student
from models.student_record import StudentRecord


class StudentRatesTest(unittest.TestCase):
    def setUp(self):
        engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
        Base.metadata.create_all(engine)
        self.db = sessionmaker(bind=engine)()

        channel = Channel(name="Channel A", type="class")
        self.db.add(channel)
        self.db.flush()

        self.student = Student(channel_id=channel.id, parent_name="元宝妈", phone="18311350973")
        live_course = Course(channel_id=channel.id, name="Live", type="live")
        recorded_complete = Course(channel_id=channel.id, name="Recorded Complete", type="recorded")
        recorded_empty = Course(channel_id=channel.id, name="Recorded Empty", type="recorded")
        self.db.add_all([self.student, live_course, recorded_complete, recorded_empty])
        self.db.flush()

        self.db.add_all([
            StudentRecord(
                student_id=self.student.id,
                course_id=live_course.id,
                stay_sec=300,
                total_sec=3600,
                replay_sec=0,
            ),
            StudentRecord(
                student_id=self.student.id,
                course_id=recorded_complete.id,
                stay_sec=0,
                total_sec=600,
                replay_sec=600,
                progress=100,
            ),
            StudentRecord(
                student_id=self.student.id,
                course_id=recorded_empty.id,
                stay_sec=0,
                total_sec=0,
                replay_sec=0,
                progress=0,
            ),
        ])
        self.db.commit()

    def tearDown(self):
        self.db.close()

    def test_student_rates_count_recorded_progress_by_course_type(self):
        out = _build_student_out(self.student, self.db)

        self.assertEqual(out.course_count, 3)
        self.assertEqual(out.attend_rate, 66.7)
        self.assertEqual(out.complete_rate, 66.7)
        self.assertEqual(out.risk_tag, "未学习")


if __name__ == "__main__":
    unittest.main()
