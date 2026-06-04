from sqlalchemy import Column, Integer, String, Text, DateTime
from sqlalchemy.sql import func
from database import Base


class Report(Base):
    __tablename__ = "reports"

    id = Column(Integer, primary_key=True, autoincrement=True)
    title = Column(String(200), nullable=False, comment="报告标题")
    scope = Column(String(30), nullable=False, comment="single_course/overall/student")
    status = Column(String(20), nullable=False, default="generating", comment="generating/completed/failed")
    content = Column(Text, default="", comment="报告 Markdown 内容")
    data_text = Column(Text, default="", comment="注入的统计数据文本")
    error_msg = Column(Text, default="", comment="失败原因")
    channel_id = Column(Integer, nullable=True, comment="生成时选择的渠道 ID")
    report_type = Column(String(50), nullable=True, comment="生成时选择的报告类型")
    course_type = Column(String(20), nullable=True, comment="live/recorded")
    course_id = Column(Integer, nullable=True, comment="关联课程 ID")
    student_id = Column(Integer, nullable=True, comment="关联学员 ID")
    prompt_template_id = Column(Integer, nullable=True, comment="使用的提示词模板 ID")
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
