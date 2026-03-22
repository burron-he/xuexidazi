from sqlalchemy import BigInteger, Boolean, Column, DateTime, ForeignKey, Integer, Numeric, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.sql import func

from apps.ai_system.models.base import Base


class AiReviewResult(Base):
    __tablename__ = "review_result"
    __table_args__ = {"schema": "edu_ai"}

    id = Column(BigInteger, primary_key=True)
    task_id = Column(BigInteger, ForeignKey("edu_ai.document_task.id"), nullable=False)
    section_id = Column(BigInteger, ForeignKey("edu_ai.document_section.id"))
    knowledge_result_id = Column(BigInteger, ForeignKey("edu_ai.knowledge_point_result.id"))
    explanation_result_id = Column(BigInteger, ForeignKey("edu_ai.explanation_result.id"))
    exercise_result_id = Column(BigInteger, ForeignKey("edu_ai.exercise_result.id"))
    provider_call_id = Column(BigInteger, ForeignKey("edu_ai.provider_call_log.id"), nullable=False)
    review_type = Column(String(32), nullable=False)
    model_name = Column(String(64), nullable=False)
    result_status = Column(String(32), nullable=False)
    review_decision = Column(String(32))
    rollback_target = Column(String(32))
    need_regenerate = Column(Boolean, nullable=False, default=False)
    reviewed_version_no = Column(Integer)
    process_status = Column(String(32), nullable=False, default="pending")
    score = Column(Numeric(6, 2))
    auto_review_score = Column(Numeric(6, 2))
    similarity_score = Column(Numeric(6, 2))
    knowledge_coverage_score = Column(Numeric(6, 2))
    safety_risk_level = Column(String(32))
    auto_review_decision = Column(String(32))
    auto_review_policy_version = Column(String(32))
    auto_review_detail_json = Column(JSONB)
    issue_count = Column(Integer, nullable=False, default=0)
    review_object_id = Column(BigInteger, ForeignKey("edu_ai.storage_object.id"))
    suggested_fix_object_id = Column(BigInteger, ForeignKey("edu_ai.storage_object.id"))
    created_at = Column(DateTime(timezone=True), server_default=func.now())
