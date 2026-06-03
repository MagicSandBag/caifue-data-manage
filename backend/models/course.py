from sqlalchemy import Column, Integer, String, Date, DateTime, Text, ForeignKey
from sqlalchemy.sql import func
from database import Base


class Course(Base):
    __tablename__ = "courses"

    id = Column(Integer, primary_key=True, autoincrement=True)
    channel_id = Column(Integer, ForeignKey("channels.id"), comment="归属渠道")
    name = Column(String(200), nullable=False, comment="课程名")
    type = Column(String(20), nullable=False, default="live", comment="live/recorded")
    lesson_no = Column(String(10), comment="课序号")
    live_date = Column(Date, comment="开课日期")
    time_slot = Column(String(20), comment="时段，如 08:00-10:00")
    duration = Column(Integer, default=0, comment="课程时长(秒)")
    status = Column(String(20), default="planned", comment="planned/ongoing/completed")
    description = Column(Text, comment="课程描述")
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
