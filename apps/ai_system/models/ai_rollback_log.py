from sqlalchemy import BigInteger, Column, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.sql import func

from apps.ai_system.models.base import Base


class AiRollbackLog(Base):
    __tablename__ = "rollback_log"
    __table_args__ = {"schema": "edu_ai"}

    id = Column(BigInteger, primary_key=True)
    target_type = Column(String(32), nullable=False)
    public_content_id = Column(BigInteger, ForeignKey("edu_ai.public_content.id"))
    teacher_content_id = Column(BigInteger, ForeignKey("edu_ai.teacher_content.id"))
    from_version_no = Column(Integer, nullable=False)
    to_version_no = Column(Integer, nullable=False)
    rollback_by = Column(BigInteger, nullable=False)
    rollback_reason = Column(Text)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
