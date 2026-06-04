from sqlalchemy import Boolean, Column, DateTime, Integer, String
from sqlalchemy.sql import func

from database import Base


class FeishuSettings(Base):
    __tablename__ = "feishu_settings"

    id = Column(Integer, primary_key=True, autoincrement=True)
    app_id = Column(String(120), nullable=False, default="", comment="Feishu App ID")
    app_secret = Column(String(255), nullable=False, default="", comment="Feishu App Secret")
    folder_token = Column(String(255), nullable=False, default="", comment="Feishu target folder token")
    auth_mode = Column(String(20), nullable=False, default="user", comment="tenant or user")
    redirect_uri = Column(String(500), nullable=False, default="", comment="OAuth redirect URI")
    oauth_scope = Column(String(500), nullable=False, default="offline_access docx:document:create docx:document:write_only", comment="OAuth scopes")
    user_access_token = Column(String(2000), nullable=False, default="", comment="Feishu user access token")
    refresh_token = Column(String(2000), nullable=False, default="", comment="Feishu user refresh token")
    token_expires_at = Column(DateTime, nullable=True)
    refresh_expires_at = Column(DateTime, nullable=True)
    token_owner = Column(String(255), nullable=False, default="", comment="Authorized user display name or open id")
    is_active = Column(Boolean, default=True)
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
