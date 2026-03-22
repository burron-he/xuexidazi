from datetime import date, datetime, time
from typing import Literal, Optional

from pydantic import BaseModel, Field


SessionStatus = Literal["PENDING", "IN_CLASS", "FINISHED", "CLOSED"]
ReservationStatus = Literal["RESERVED", "CANCELLED", "ATTENDED", "MISSED"]
PointsEventType = Literal["SIGN_IN", "SHARE", "CLASS_REWARD", "REDEEM"]


class StudentProfileResponse(BaseModel):
    student_id: int
    name: str
    phone: Optional[str] = None
    nickname: Optional[str] = None
    avatar_url: Optional[str] = None
    grade: Optional[str] = None
    gender: Optional[str] = None
    hobbies: Optional[str] = None
    school_name: Optional[str] = None


class StudentProfileUpdateRequest(BaseModel):
    student_id: int
    phone: Optional[str] = Field(default=None, min_length=1, max_length=32)
    nickname: str = Field(min_length=1, max_length=64)
    gender: str = Field(min_length=1, max_length=16)
    name: Optional[str] = Field(default=None, max_length=128)
    avatar_url: Optional[str] = Field(default=None)
    grade: Optional[str] = Field(default=None, max_length=64)
    hobbies: Optional[str] = Field(default=None, max_length=255)
    school_name: Optional[str] = Field(default=None, max_length=128)


class StudentSessionItem(BaseModel):
    session_id: int
    course_id: int
    teacher_name: str
    start_time: datetime
    end_time: datetime
    status: SessionStatus
    capacity: int
    reserved_count: int
    subject: Optional[str] = None
    grade: Optional[str] = None
    edition: Optional[str] = None
    unit: Optional[str] = None
    reservation_status: Optional[ReservationStatus] = None


class StudentSessionListResponse(BaseModel):
    total: int
    page: int
    page_size: int
    items: list[StudentSessionItem]


class StudentReservationCreateRequest(BaseModel):
    student_id: int
    session_id: Optional[int] = None
    reservation_date: Optional[date] = None
    reservation_time: Optional[time] = None
    subject: Optional[str] = Field(default=None, min_length=1, max_length=64)
    idempotency_key: Optional[str] = Field(default=None, max_length=128)


class StudentReservationCancelRequest(BaseModel):
    student_id: int
    idempotency_key: Optional[str] = Field(default=None, max_length=128)


class StudentReservationResponse(BaseModel):
    reservation_id: int
    student_id: int
    session_id: int
    status: ReservationStatus
    created_at: datetime
    cancelled_at: Optional[datetime] = None


class StudentReservationItem(BaseModel):
    reservation_id: int
    student_id: int
    session_id: int
    status: ReservationStatus
    created_at: datetime
    cancelled_at: Optional[datetime] = None
    session: StudentSessionItem


class StudentReservationListResponse(BaseModel):
    total: int
    page: int
    page_size: int
    items: list[StudentReservationItem]


class StudentPointsAccountResponse(BaseModel):
    student_id: int
    balance: int
    updated_at: datetime


class StudentPointsLedgerItem(BaseModel):
    ledger_id: int
    student_id: int
    event_type: PointsEventType
    delta: int
    balance_after: int
    remark: Optional[str] = None
    occurred_at: datetime


class StudentPointsLedgerListResponse(BaseModel):
    total: int
    page: int
    page_size: int
    items: list[StudentPointsLedgerItem]


class StudentSignInRequest(BaseModel):
    student_id: int
    idempotency_key: Optional[str] = Field(default=None, max_length=128)


class StudentSignInResponse(BaseModel):
    record_id: int
    student_id: int
    sign_date: date
    points_awarded: int
    balance_after: int
    created_at: datetime


class StudentShareCreateRequest(BaseModel):
    student_id: int
    target_type: str = Field(min_length=1, max_length=32)
    target_id: str = Field(min_length=1, max_length=64)
    source_page: Optional[str] = Field(default=None, max_length=64)
    idempotency_key: Optional[str] = Field(default=None, max_length=128)


class StudentShareItem(BaseModel):
    record_id: int
    student_id: int
    target_type: str
    target_id: str
    source_page: Optional[str] = None
    shared_at: datetime


class StudentShareListResponse(BaseModel):
    total: int
    page: int
    page_size: int
    items: list[StudentShareItem]


class StudentHomeResponse(BaseModel):
    student_id: int
    profile: StudentProfileResponse
    points_balance: int
    signed_in_today: bool
    today_session_count: int
    next_session: Optional[StudentSessionItem] = None
