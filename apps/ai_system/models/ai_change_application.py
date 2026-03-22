from sqlalchemy import BigInteger, Column, DateTime, ForeignKey, Numeric, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.sql import func

from apps.ai_system.models.base import Base


class AiChangeApplication(Base):
    __tablename__ = "change_application"
    __table_args__ = {"schema": "edu_ai"}

    id = Column(BigInteger, primary_key=True)
    application_type = Column(String(32), nullable=False)
    target_type = Column(String(32), nullable=False)
    target_id = Column(BigInteger, nullable=False)
    course_unique_key = Column(String(512))
    applicant_id = Column(BigInteger, nullable=False)
    applicant_role = Column(String(32), nullable=False)
    reason = Column(Text, nullable=False)
    change_mode = Column(String(32), nullable=False, default="modify")
    auto_review_decision = Column(String(32))
    auto_review_score = Column(Numeric(6, 2))
    auto_review_detail_json = Column(JSONB)
    auto_review_policy_version = Column(String(32))
    auto_reviewed_at = Column(DateTime(timezone=True))
    status = Column(String(32), nullable=False, default="pending")
    submitted_at = Column(DateTime(timezone=True), server_default=func.now())
    reviewed_by = Column(BigInteger)
    reviewed_at = Column(DateTime(timezone=True))
    review_comment = Column(Text)


class AiChangeApplicationDetail(Base):
    __tablename__ = "change_application_detail"
    __table_args__ = {"schema": "edu_ai"}

    id = Column(BigInteger, primary_key=True)
    application_id = Column(BigInteger, ForeignKey("edu_ai.change_application.id"), nullable=False)
    field_name = Column(String(128), nullable=False)
    before_value = Column(Text)
    after_value = Column(Text)
