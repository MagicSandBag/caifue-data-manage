import sys
import unittest
from datetime import date
from pathlib import Path

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from api.data_import import _get_course_for_channel
from database import Base
from models.channel import Channel
from models.course import Course


class DataImportCourseChannelTest(unittest.TestCase):
    def setUp(self):
        engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
        Base.metadata.create_all(engine)
        self.db = sessionmaker(bind=engine)()

        channel_a = Channel(name="Channel A", type="class")
        channel_b = Channel(name="Channel B", type="class")
        self.db.add_all([channel_a, channel_b])
        self.db.flush()

        course_a = Course(
            channel_id=channel_a.id,
            name="Channel A Live 01",
            type="live",
            live_date=date(2026, 6, 1),
            time_slot="18:00-20:00",
        )
        course_b = Course(
            channel_id=channel_b.id,
            name="Channel B Live 01",
            type="live",
            live_date=date(2026, 6, 2),
            time_slot="18:00-20:00",
        )
        self.db.add_all([course_a, course_b])
        self.db.flush()

        self.channel_a_id = channel_a.id
        self.channel_b_id = channel_b.id
        self.course_a_id = course_a.id
        self.course_b_id = course_b.id

    def tearDown(self):
        self.db.close()

    def test_get_course_for_channel_accepts_own_course(self):
        course = _get_course_for_channel(self.course_a_id, self.channel_a_id, self.db)

        self.assertEqual(course.id, self.course_a_id)

    def test_get_course_for_channel_rejects_other_channel_course(self):
        with self.assertRaises(HTTPException) as ctx:
            _get_course_for_channel(self.course_b_id, self.channel_a_id, self.db)

        self.assertEqual(ctx.exception.status_code, 400)


if __name__ == "__main__":
    unittest.main()
