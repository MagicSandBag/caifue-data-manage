import sys
import unittest
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from api.data_import import delete_import_log
from database import Base
from models.course import Course
from models.import_log import ImportLog
from models.student import Student
from models.student_record import StudentRecord


class ImportLogDeleteTest(unittest.TestCase):
    def setUp(self):
        engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
        Base.metadata.create_all(engine)
        self.db = sessionmaker(bind=engine)()

        student = Student(channel_id=1, parent_name="测试学员", phone="13800000000")
        course = Course(channel_id=1, name="测试课", type="live", lesson_no="01")
        self.db.add_all([student, course])
        self.db.flush()

        log = ImportLog(
            filename="live.xlsx",
            course_id=course.id,
            record_count=1,
            matched_count=1,
            new_count=0,
            status="completed",
        )
        self.db.add(log)
        self.db.flush()
        self.log_id = log.id

        self.db.add(StudentRecord(
            student_id=student.id,
            course_id=course.id,
            stay_sec=300,
            total_sec=300,
            live_sec=300,
            replay_sec=0,
            comments=0,
            import_batch=log.id,
        ))
        self.db.commit()

    def tearDown(self):
        self.db.close()

    def test_delete_import_log_removes_log_and_imported_records(self):
        result = delete_import_log(self.log_id, self.db)

        self.assertEqual(result["deleted_records"], 1)
        self.assertIsNone(self.db.query(ImportLog).filter(ImportLog.id == self.log_id).first())
        self.assertEqual(
            self.db.query(StudentRecord).filter(StudentRecord.import_batch == self.log_id).count(),
            0,
        )


if __name__ == "__main__":
    unittest.main()
