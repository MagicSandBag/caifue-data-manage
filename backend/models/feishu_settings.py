from sqlalchemy import Boolean, Column, DateTime, Integer, String
from sqlalchemy.sql import func

from database import Base


class FeishuSettings(Base):
    __tablename__ = "feishu_settings"

    id = Column(Integer, primary_key=True, autoincrement=True)
    app_id = Column(String(120), nullable=False, default="", comment="Feishu App ID")
    app_secret = Column(String(255), nullable=False, default="", comment="Feishu App Secret")
    folder_token = Column(String(255), nullable=False, default="", comment="Feishu target folder token")
    is_active = Column(Boolean, default=True)
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
