from pydantic import BaseModel
from datetime import datetime
from typing import Optional


class ReportGenerateRequest(BaseModel):
    scope: str = "single_course"
    channel_id: Optional[int] = None
    report_type: Optional[str] = None
    course_type: Optional[str] = None
    course_id: Optional[int] = None
    student_id: Optional[int] = None
    prompt_template_id: Optional[int] = None


class ReportOut(BaseModel):
    id: int
    title: str
    scope: str
    status: str
    content: Optional[str] = ""
    data_text: Optional[str] = ""
    error_msg: Optional[str] = ""
    channel_id: Optional[int] = None
    channel_name: Optional[str] = None
    report_type: Optional[str] = None
    course_type: Optional[str] = None
    course_id: Optional[int] = None
    student_id: Optional[int] = None
    prompt_template_id: Optional[int] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class ReportPushFeishuResponse(BaseModel):
    success: bool
    message: str
    document_id: Optional[str] = None
    url: Optional[str] = None
    folder_token: Optional[str] = None
