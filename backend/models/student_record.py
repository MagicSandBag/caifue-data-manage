from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, UniqueConstraint
from sqlalchemy.sql import func
from database import Base


class StudentRecord(Base):
    __tablename__ = "student_records"
    __table_args__ = (
        UniqueConstraint("student_id", "course_id", name="uq_student_course"),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    student_id = Column(Integer, ForeignKey("students.id"), nullable=False)
    course_id = Column(Integer, ForeignKey("courses.id"), nullable=False)
    stay_sec = Column(Integer, default=0, comment="直播间停留时长(秒)")
    stay_text = Column(String(20), comment="直播间停留时长")
    total_sec = Column(Integer, default=0, comment="累计观看时长(秒)")
    total_text = Column(String(20), comment="累计观看时长")
    live_sec = Column(Integer, default=0, comment="直播观看时长(秒)")
    live_text = Column(String(20), comment="直播观看时长")
    replay_sec = Column(Integer, default=0, comment="回放观看时长(秒)")
    replay_text = Column(String(20), comment="回放观看时长")
    first_enter = Column(String(50), comment="首次进入时间")
    last_enter = Column(String(50), comment="最近进入时间")
    view_source = Column(String(50), comment="观看来源")
    is_reserved = Column(String(10), comment="是否预约")
    is_attended = Column(String(10), comment="是否到课")
    comments = Column(Integer, default=0, comment="评论次数")
    progress = Column(Integer, default=0, comment="播放进度百分比(0-100)")
    last_play_time = Column(String(50), comment="上次播放时间")
    user_status = Column(String(20), comment="本次导入时平台权益状态")
    import_batch = Column(Integer, ForeignKey("import_logs.id"))
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
