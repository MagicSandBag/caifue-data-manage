from pydantic import BaseModel
from datetime import datetime
from typing import Optional


class StudentCreate(BaseModel):
    channel_id: Optional[int] = None
    order_time: Optional[str] = None
    order_platform: Optional[str] = None
    influencer_nickname: Optional[str] = None
    order_no: Optional[str] = None
    prize: Optional[str] = None
    phone: Optional[str] = None
    account_no: Optional[str] = None
    parent_name: Optional[str] = None
    teacher: Optional[str] = None
    order_remark: Optional[str] = None
    phone_call_status: Optional[str] = None
    refund_requested: Optional[str] = None
    retained: Optional[str] = None
    refund_reason: Optional[str] = None
    refund_time: Optional[str] = None
    course_revoked: Optional[str] = None
    other_remark: Optional[str] = None
    form_filled: Optional[str] = None
    confirmed_continue: Optional[str] = None
    shipping_content: Optional[str] = None
    shipping_address: Optional[str] = None


class StudentUpdate(StudentCreate):
    pass


class StudentBatchItem(StudentCreate):
    pass


class StudentBatchCreate(BaseModel):
    channel_id: int
    students: list[StudentBatchItem]


class StudentNoteCreate(BaseModel):
    content: str
    operator: Optional[str] = None


class StudentRecordOut(BaseModel):
    course_name: str
    course_type: str
    live_date: Optional[str]
    stay_sec: int
    total_sec: int
    live_sec: int
    replay_sec: int
    progress: int = 0
    last_play_time: Optional[str] = None
    comments: int
    user_status: Optional[str]

    model_config = {"from_attributes": True}


class StudentOut(BaseModel):
    id: int
    channel_id: Optional[int]
    channel_name: Optional[str] = None
    # 下单数据字段
    order_time: Optional[str]
    order_platform: Optional[str]
    influencer_nickname: Optional[str]
    order_no: Optional[str]
    prize: Optional[str]
    phone: Optional[str]
    account_no: Optional[str]
    parent_name: Optional[str]
    teacher: Optional[str]
    order_remark: Optional[str]
    phone_call_status: Optional[str]
    refund_requested: Optional[str]
    retained: Optional[str]
    refund_reason: Optional[str]
    refund_time: Optional[str]
    course_revoked: Optional[str]
    other_remark: Optional[str]
    form_filled: Optional[str]
    confirmed_continue: Optional[str]
    shipping_content: Optional[str]
    shipping_address: Optional[str]
    # 计算字段
    course_count: int = 0
    attend_rate: Optional[float] = None
    complete_rate: Optional[float] = None
    risk_tag: Optional[str] = None
    created_at: Optional[datetime]
    updated_at: Optional[datetime]

    model_config = {"from_attributes": True}


class StudentImportResult(BaseModel):
    created_count: int
    updated_count: int
    total: int
    students: list[StudentOut]


class StudentPreviewRow(BaseModel):
    row_index: int
    phone: Optional[str] = None
    parent_name: Optional[str] = None
    influencer_nickname: Optional[str] = None
    order_platform: Optional[str] = None
    teacher: Optional[str] = None
    form_filled: Optional[str] = None
    refund_requested: Optional[str] = None
    match_status: str  # "new" / "update" / "skip"


class StudentImportPreview(BaseModel):
    filename: str
    total_rows: int
    new_count: int
    update_count: int
    skip_count: int
    preview_rows: list[StudentPreviewRow]
