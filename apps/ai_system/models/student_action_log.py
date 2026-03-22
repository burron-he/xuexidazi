from sqlalchemy import BigInteger, Column, DateTime, Index, String, Text
from sqlalchemy.sql import func

from apps.ai_system.models.base import Base


class StudentActionLog(Base):
    __tablename__ = "student_action_log"
    __table_args__ = (
        Index("idx_student_action_log_student_time", "student_id", "created_at"),
        Index("idx_student_action_log_idempotency", "student_id", "action_type", "idempotency_key"),
        {"schema": "edu_core"},
    )

    id = Column(BigInteger, primary_key=True)
    student_id = Column(BigInteger, nullable=False)
    action_type = Column(String(64), nullable=False)
    idempotency_key = Column(String(128))
    request_json = Column(Text)
    result_json = Column(Text)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
