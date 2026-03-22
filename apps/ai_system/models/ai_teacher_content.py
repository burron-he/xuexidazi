from sqlalchemy import BigInteger, Column, DateTime, ForeignKey, Integer, String
from sqlalchemy.sql import func

from apps.ai_system.models.base import Base


class AiTeacherContent(Base):
    __tablename__ = "teacher_content"
    __table_args__ = {"schema": "edu_ai"}

    id = Column(BigInteger, primary_key=True)
    teacher_id = Column(BigInteger, nullable=False)
    public_content_id = Column(BigInteger, ForeignKey("edu_ai.public_content.id"), nullable=False)
    course_unique_key = Column(String(512))
    content_object_id = Column(BigInteger, ForeignKey("edu_ai.storage_object.id"))
    knowledge_object_id = Column(BigInteger, ForeignKey("edu_ai.storage_object.id"))
    explanation_object_id = Column(BigInteger, ForeignKey("edu_ai.storage_object.id"))
    exercise_object_id = Column(BigInteger, ForeignKey("edu_ai.storage_object.id"))
    answer_object_id = Column(BigInteger, ForeignKey("edu_ai.storage_object.id"))
    current_version_no = Column(Integer, nullable=False, default=1)
    last_version_no = Column(Integer)
    pending_version_no = Column(Integer)
    status = Column(String(32), nullable=False, default="active")
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
