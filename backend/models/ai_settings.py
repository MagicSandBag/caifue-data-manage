from sqlalchemy import Column, Integer, String, Boolean, DateTime
from sqlalchemy.sql import func
from database import Base


class AISettings(Base):
    __tablename__ = "ai_settings"

    id = Column(Integer, primary_key=True, autoincrement=True)
    provider = Column(String(30), nullable=False, default="openai", comment="openai/dpseek/qwen/custom")
    base_url = Column(String(255), nullable=False, comment="API Base URL")
    api_key = Column(String(255), nullable=False, comment="API Key")
    model = Column(String(100), nullable=False, comment="模型名称")
    is_active = Column(Boolean, default=True)
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
