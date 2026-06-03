from pydantic import BaseModel
from datetime import datetime
from typing import Optional


class ChannelCreate(BaseModel):
    name: str
    type: str = "other"
    contact: Optional[str] = None
    phone: Optional[str] = None
    remark: Optional[str] = None


class ChannelUpdate(BaseModel):
    name: Optional[str] = None
    type: Optional[str] = None
    contact: Optional[str] = None
    phone: Optional[str] = None
    remark: Optional[str] = None


class ChannelOut(BaseModel):
    id: int
    name: str
    type: str
    contact: Optional[str]
    phone: Optional[str]
    remark: Optional[str]
    student_count: int = 0
    created_at: Optional[datetime]
    updated_at: Optional[datetime]

    model_config = {"from_attributes": True}
