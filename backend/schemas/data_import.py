from pydantic import BaseModel
from datetime import datetime
from typing import Optional


class ImportUploadResponse(BaseModel):
    file_id: str
    filename: str


class ImportParseRequest(BaseModel):
    file_id: str
    course_id: int


class ParsedRow(BaseModel):
    name: str
    nickname: Optional[str] = None
    phone: Optional[str] = None
    stay_sec: int = 0
    stay_text: Optional[str] = None
    total_sec: int = 0
    total_text: Optional[str] = None
    live_sec: int = 0
    live_text: Optional[str] = None
    replay_sec: int = 0
    replay_text: Optional[str] = None
    first_enter: Optional[str] = None
    last_enter: Optional[str] = None
    view_source: Optional[str] = None
    is_reserved: Optional[str] = None
    is_attended: Optional[str] = None
    comments: int = 0
    user_status: Optional[str] = None
    match_status: str = "new"
    matched_student_id: Optional[int] = None


class ImportParseResponse(BaseModel):
    rows: list[ParsedRow]
    total: int
    matched: int
    new: int
    pending: int = 0
    refunded: int = 0
    delayed: int = 0
    raw_total: int = 0
    message: Optional[str] = None


class ImportConfirmRequest(BaseModel):
    file_id: str
    course_id: int
    rows: list[ParsedRow]


class RecordedParsedRow(BaseModel):
    name: str
    phone: Optional[str] = None
    progress: int = 0
    duration_sec: int = 0
    duration_text: Optional[str] = None
    last_play_time: Optional[str] = None
    completion_status: Optional[str] = None
    match_status: str = "new"
    matched_student_id: Optional[int] = None


class ImportLogOut(BaseModel):
    id: int
    filename: str
    course_id: int
    record_count: int
    matched_count: int
    new_count: int
    status: str
    operator: Optional[str]
    imported_at: Optional[datetime]

    model_config = {"from_attributes": True}
