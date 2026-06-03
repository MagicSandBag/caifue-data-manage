from sqlalchemy import Column, Integer, String, DateTime, ForeignKey
from sqlalchemy.sql import func
from database import Base


class ImportLog(Base):
    __tablename__ = "import_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    filename = Column(String(255), nullable=False, comment="原始文件名")
    course_id = Column(Integer, ForeignKey("courses.id"))
    record_count = Column(Integer, default=0)
    matched_count = Column(Integer, default=0)
    new_count = Column(Integer, default=0)
    status = Column(String(20), default="pending", comment="pending/completed/rolled_back")
    operator = Column(String(50), comment="操作人")
    imported_at = Column(DateTime, server_default=func.now())
