from sqlalchemy import BigInteger, Column, DateTime, String, Text, UniqueConstraint
from sqlalchemy.sql import func

from apps.ai_system.models.base import Base


class TeacherUnit(Base):
    __tablename__ = "teacher_unit"
    __table_args__ = (
        UniqueConstraint("subject", "grade", "edition", "unit_name", name="uq_teacher_unit_catalog"),
        {"schema": "edu_core"},
    )

    id = Column(BigInteger, primary_key=True)
    teacher_id = Column(BigInteger)
    subject = Column(String(64), nullable=False)
    grade = Column(String(64), nullable=False)
    edition = Column(String(64), nullable=False)
    unit_name = Column(String(128), nullable=False)
    ocr_text = Column(Text)
    knowledge_points = Column(Text)
    teaching_content = Column(Text)
    exercise_text = Column(Text)
    answer_text = Column(Text)
    exercise_qa = Column(Text)
    english_words = Column(Text)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
