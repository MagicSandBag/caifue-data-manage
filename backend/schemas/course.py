from pydantic import BaseModel
from datetime import date, datetime
from typing import Optional


class CourseCreate(BaseModel):
    channel_id: Optional[int] = None
    name: str
    type: str = "live"
    lesson_no: Optional[str] = None
    live_date: Optional[date] = None
    time_slot: Optional[str] = None
    duration: int = 0
    status: str = "planned"
    description: Optional[str] = None


class CourseUpdate(BaseModel):
    name: Optional[str] = None
    type: Optional[str] = None
    lesson_no: Optional[str] = None
    live_date: Optional[date] = None
    time_slot: Optional[str] = None
    duration: Optional[int] = None
    status: Optional[str] = None
    description: Optional[str] = None


class CourseOut(BaseModel):
    id: int
    channel_id: Optional[int] = None
    name: str
    type: str
    lesson_no: Optional[str]
    live_date: Optional[date]
    time_slot: Optional[str] = None
    duration: int
    status: str
    description: Optional[str]
    student_count: int = 0
    attend_rate: Optional[float] = None
    complete_rate: Optional[float] = None
    data_status: str = "未导入"
    created_at: Optional[datetime]
    updated_at: Optional[datetime]

    model_config = {"from_attributes": True}
