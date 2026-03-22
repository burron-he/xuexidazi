from sqlalchemy import BigInteger, Column, DateTime, ForeignKey, String, Text
from sqlalchemy.sql import func

from apps.ai_system.models.base import Base


class AiConflictResolution(Base):
    __tablename__ = "conflict_resolution"
    __table_args__ = {"schema": "edu_ai"}

    id = Column(BigInteger, primary_key=True)
    application_id = Column(BigInteger, ForeignKey("edu_ai.change_application.id"), nullable=False)
    course_unique_key = Column(String(512))
    action = Column(String(32), nullable=False)
    target_public_content_id = Column(BigInteger, ForeignKey("edu_ai.public_content.id"))
    new_public_content_id = Column(BigInteger, ForeignKey("edu_ai.public_content.id"))
    resolved_by = Column(BigInteger, nullable=False)
    resolved_at = Column(DateTime(timezone=True), server_default=func.now())
    resolve_reason = Column(Text)
