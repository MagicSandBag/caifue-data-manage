import sys
import unittest
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from api.reports import _attach_channel_name, _format_generation_error, _refresh_report_metadata
from database import Base
from models.channel import Channel
from models.course import Course
from models.report import Report
from services.report_engine import build_report_title


class ReportTitleTest(unittest.TestCase):
    def setUp(self):
        engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
        Base.metadata.create_all(engine)
        self.db = sessionmaker(bind=engine)()

        channel = Channel(name="Channel A", type="class")
        self.db.add(channel)
        self.db.flush()

        self.live_course = Course(channel_id=channel.id, name="Live Course", type="live")
        self.recorded_course = Course(channel_id=channel.id, name="Recorded Course", type="recorded")
        self.db.add_all([self.live_course, self.recorded_course])
        self.db.flush()

        self.channel_id = channel.id

    def tearDown(self):
        self.db.close()

    def test_single_course_title_uses_course_type_and_name(self):
        self.assertEqual(
            build_report_title("single_course", course_id=self.live_course.id, db=self.db),
            "【直播】Live Course",
        )
        self.assertEqual(
            build_report_title("single_course", course_id=self.recorded_course.id, db=self.db),
            "【录播】Recorded Course",
        )

    def test_existing_course_report_titles_are_refreshed(self):
        report = Report(
            title="单课学情报告 - 2026-06-05",
            scope="single_course",
            status="completed",
            course_id=self.live_course.id,
        )
        self.db.add(report)
        self.db.commit()

        _refresh_report_metadata(self.db)

        refreshed = self.db.query(Report).filter(Report.id == report.id).first()
        self.assertEqual(refreshed.title, "【直播】Live Course")
        self.assertEqual(refreshed.channel_id, self.channel_id)
        self.assertEqual(refreshed.course_type, "live")

    def test_overall_title_keeps_channel_context(self):
        self.assertEqual(
            build_report_title("overall", channel_id=self.channel_id, course_type="recorded", db=self.db),
            "【录播】综合数据 - Channel A",
        )

    def test_report_response_gets_channel_name(self):
        report = Report(
            title="【直播】Live Course",
            scope="single_course",
            status="completed",
            channel_id=self.channel_id,
            course_id=self.live_course.id,
        )
        self.db.add(report)
        self.db.commit()

        _attach_channel_name(report, self.db)

        self.assertEqual(report.channel_name, "Channel A")

    def test_empty_generation_exception_gets_readable_message(self):
        self.assertEqual(
            _format_generation_error(Exception()),
            "Exception: 后端异常没有返回具体消息，请查看后端控制台日志",
        )

    def test_failed_report_without_error_gets_actionable_reason(self):
        report = Report(
            title="Failed",
            scope="overall",
            status="failed",
            error_msg="",
        )
        self.db.add(report)
        self.db.commit()

        _refresh_report_metadata(self.db)

        refreshed = self.db.query(Report).filter(Report.id == report.id).first()
        self.assertIn("历史失败报告未记录具体错误", refreshed.error_msg)


if __name__ == "__main__":
    unittest.main()
