from pydantic import BaseModel
from typing import Optional


class OverviewStats(BaseModel):
    total_students: int
    ordered_student_count: int
    refunded_student_count: int
    active_student_count: int
    avg_attend_rate: float
    overall_complete_rate: float
    high_risk_count: int


class CourseStatsItem(BaseModel):
    course_id: int
    course_name: str
    course_type: str
    live_date: Optional[str]
    expected: int
    attend_rate: float
    complete_rate: float
    replay_rate: float
    no_study_count: int
    high_risk_count: int


class ChannelDistribution(BaseModel):
    channel_name: str
    student_count: int


class RiskStudentItem(BaseModel):
    student_id: int
    student_name: str
    course_name: str
    channel_name: Optional[str]
    days_since_live: int
    risk_type: str
