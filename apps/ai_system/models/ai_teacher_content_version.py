from sqlalchemy import BigInteger, Column, DateTime, ForeignKey, Integer, String
from sqlalchemy.sql import func

from apps.ai_system.models.base import Base


class AiTeacherContentVersion(Base):
    __tablename__ = "teacher_content_version"
    __table_args__ = {"schema": "edu_ai"}

    id = Column(BigInteger, primary_key=True)
    teacher_content_id = Column(BigInteger, ForeignKey("edu_ai.teacher_content.id"), nullable=False)
    version_no = Column(Integer, nullable=False)
    content_object_id = Column(BigInteger, ForeignKey("edu_ai.storage_object.id"))
    knowledge_object_id = Column(BigInteger, ForeignKey("edu_ai.storage_object.id"))
    explanation_object_id = Column(BigInteger, ForeignKey("edu_ai.storage_object.id"))
    exercise_object_id = Column(BigInteger, ForeignKey("edu_ai.storage_object.id"))
    answer_object_id = Column(BigInteger, ForeignKey("edu_ai.storage_object.id"))
    change_application_id = Column(BigInteger)
    status = Column(String(32), nullable=False, default="pending")
    approved_by = Column(BigInteger)
    approved_at = Column(DateTime(timezone=True))
    created_by = Column(BigInteger)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
