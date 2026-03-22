from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field


TeacherSessionStatus = Literal["scheduled", "in_progress", "completed"]
TeacherReservationStatus = Literal["待上课", "上课中", "已上课", "已取消", "已建课"]


class TeacherProfileResponse(BaseModel):
    teacher_id: int
    name: str
    phone: str
    nickname: str
    avatar_url: Optional[str] = None
    title: Optional[str] = None
    hobbies: Optional[str] = None
    gender: Optional[str] = None


class TeacherProfileUpdateRequest(BaseModel):
    teacher_id: int
    name: str = Field(min_length=1, max_length=128)
    phone: str = Field(min_length=1, max_length=32)
    nickname: str = Field(min_length=1, max_length=64)
    avatar_url: Optional[str] = None
    title: Optional[str] = Field(default=None, max_length=128)
    hobbies: Optional[str] = Field(default=None, max_length=255)
    gender: Optional[str] = Field(default=None, max_length=16)


class TeacherStudentReservationItem(BaseModel):
    reservation_id: int
    session_id: int
    start_time: datetime
    end_time: datetime
    status: TeacherReservationStatus
    subject: Optional[str] = None
    grade: Optional[str] = None
    edition: Optional[str] = None
    unit: Optional[str] = None


class TeacherStudentByPhoneResponse(BaseModel):
    student_id: int
    nickname: Optional[str] = None
    phone: Optional[str] = None
    reservations: list[TeacherStudentReservationItem]


class TeacherCatalogResponse(BaseModel):
    subjects: list[str]
    grades: list[str]
    editions: list[str]


class TeacherUnitItem(BaseModel):
    unit_id: int
    subject: str
    grade: str
    edition: str
    unit_name: str
    created_at: datetime


class TeacherUnitListResponse(BaseModel):
    items: list[TeacherUnitItem]


class TeacherUnitCreateRequest(BaseModel):
    teacher_id: int
    subject: str = Field(min_length=1, max_length=64)
    grade: str = Field(min_length=1, max_length=64)
    edition: str = Field(min_length=1, max_length=64)
    unit_name: str = Field(min_length=1, max_length=128)
    ocr_text: Optional[str] = None
    knowledge_points: Optional[str] = None
    teaching_content: Optional[str] = None
    exercise_text: Optional[str] = None
    answer_text: Optional[str] = None
    exercise_qa: Optional[str] = None
    english_words: Optional[str] = None


class TeacherSessionItem(BaseModel):
    session_id: int
    reservation_id: int
    student_id: int
    student_nickname: Optional[str] = None
    student_phone: Optional[str] = None
    start_time: datetime
    end_time: datetime
    subject: Optional[str] = None
    grade: Optional[str] = None
    edition: Optional[str] = None
    unit: Optional[str] = None
    status: TeacherSessionStatus
    reward_points: Optional[int] = None
    teacher_message: Optional[str] = None
    settled_at: Optional[datetime] = None


class TeacherSessionListResponse(BaseModel):
    items: list[TeacherSessionItem]


class TeacherSessionCreateRequest(BaseModel):
    teacher_id: int
    reservation_id: int
    subject: str = Field(min_length=1, max_length=64)
    grade: str = Field(min_length=1, max_length=64)
    edition: str = Field(min_length=1, max_length=64)
    unit: str = Field(min_length=1, max_length=128)
    idempotency_key: Optional[str] = Field(default=None, max_length=128)


class TeacherSessionStartRequest(BaseModel):
    teacher_id: int


class TeacherSessionCompleteRequest(BaseModel):
    teacher_id: int
    reward_points: int
    teacher_message: str = Field(min_length=1)
    idempotency_key: Optional[str] = Field(default=None, max_length=128)


class TeacherSessionMessageUpdateRequest(BaseModel):
    teacher_id: int
    teacher_message: str = Field(min_length=1)


class TeacherDashboardResponse(BaseModel):
    pending_count: int
    in_progress_count: int
    completed_count: int
    week_writeoff_count: int
