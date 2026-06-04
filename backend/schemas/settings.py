from pydantic import BaseModel
from datetime import datetime
from typing import Optional


class AISettingsUpdate(BaseModel):
    provider: str = "openai"
    base_url: str = ""
    api_key: str = ""
    model: str = ""


class AISettingsOut(BaseModel):
    id: int
    provider: str
    base_url: str
    api_key_preview: str
    model: str
    is_active: bool
    updated_at: Optional[datetime]

    model_config = {"from_attributes": True}


class AITestResponse(BaseModel):
    success: bool
    message: str


class FeishuSettingsUpdate(BaseModel):
    app_id: str = ""
    app_secret: str = ""
    folder_token: str = ""
    auth_mode: str = "user"
    redirect_uri: str = ""
    oauth_scope: str = "offline_access docx:document:create docx:document:write_only"


class FeishuUserAuthorizeRequest(BaseModel):
    code: str
    redirect_uri: str = ""
    code_verifier: str = ""


class FeishuSettingsOut(BaseModel):
    id: int
    app_id: str
    app_secret_preview: str
    folder_token: str
    auth_mode: str = "user"
    redirect_uri: str = ""
    oauth_scope: str = "offline_access docx:document:create docx:document:write_only"
    user_authorized: bool = False
    token_owner: str = ""
    token_expires_at: Optional[datetime] = None
    refresh_expires_at: Optional[datetime] = None
    is_active: bool
    updated_at: Optional[datetime]

    model_config = {"from_attributes": True}


class FeishuTestResponse(BaseModel):
    success: bool
    message: str


class PromptTemplateCreate(BaseModel):
    name: str
    type: str = "single_course"
    content: str
    is_default: bool = False


class PromptTemplateUpdate(BaseModel):
    name: Optional[str] = None
    type: Optional[str] = None
    content: Optional[str] = None
    is_default: Optional[bool] = None


class PromptTemplateOut(BaseModel):
    id: int
    name: str
    type: str
    content: str
    is_default: bool
    created_at: Optional[datetime]
    updated_at: Optional[datetime]

    model_config = {"from_attributes": True}
