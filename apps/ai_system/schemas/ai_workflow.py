from typing import Optional

from pydantic import BaseModel, Field


class AiWorkflowRunRequest(BaseModel):
    force_preprocess_reject_file_ids: list[int] = Field(default_factory=list)
    force_review_decision: Optional[str] = None
    force_review_type: Optional[str] = None
    force_rollback_target: Optional[str] = None


class AiReviewRollbackRequest(BaseModel):
    review_result_id: int


class AiEventListResponse(BaseModel):
    events: list[dict]
