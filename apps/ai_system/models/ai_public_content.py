from sqlalchemy import BigInteger, Column, DateTime, ForeignKey, Integer, String
from sqlalchemy.sql import func

from apps.ai_system.models.base import Base


class AiPublicContent(Base):
    __tablename__ = "public_content"
    __table_args__ = {"schema": "edu_ai"}

    id = Column(BigInteger, primary_key=True)
    subject = Column(String(64))
    grade = Column(String(64))
    edition = Column(String(64))
    unit = Column(String(128))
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
    created_by = Column(BigInteger)
    updated_by = Column(BigInteger)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
