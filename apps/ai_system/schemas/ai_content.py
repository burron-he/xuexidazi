from typing import List, Optional

from pydantic import BaseModel, Field


class ChangeFieldDetail(BaseModel):
    field_name: str
    before_value: Optional[str] = None
    after_value: Optional[str] = None


class PublicContentPayload(BaseModel):
    subject: Optional[str] = None
    grade: Optional[str] = None
    edition: Optional[str] = None
    unit: Optional[str] = None
    content_object_id: Optional[int] = None
    knowledge_object_id: Optional[int] = None
    explanation_object_id: Optional[int] = None
    exercise_object_id: Optional[int] = None
    answer_object_id: Optional[int] = None


class PublicContentRepairApplicationRequest(BaseModel):
    applicant_id: int
    applicant_role: str = "teacher"
    reason: str
    change_mode: str = "modify"
    payload: PublicContentPayload
    details: List[ChangeFieldDetail] = Field(default_factory=list)


class CopyToTeacherRequest(BaseModel):
    teacher_id: int


class TeacherContentChangeApplicationRequest(BaseModel):
    applicant_id: int
    applicant_role: str = "teacher"
    reason: str
    change_mode: str = "modify"
    payload: PublicContentPayload
    details: List[ChangeFieldDetail] = Field(default_factory=list)
    auto_review_decision: Optional[str] = None
    auto_review_score: Optional[float] = None


class AdminApproveRequest(BaseModel):
    reviewed_by: int
    review_comment: Optional[str] = None


class AdminRejectRequest(BaseModel):
    reviewed_by: int
    review_comment: Optional[str] = None


class AdminRollbackRequest(BaseModel):
    rollback_by: int
    rollback_reason: Optional[str] = None


class AdminForceUnlockRequest(BaseModel):
    unlocked_by: int
    unlock_reason: str


class AdminConflictResolveRequest(BaseModel):
    action: str
    target_public_content_id: Optional[int] = None
    reason: str
    resolved_by: int
