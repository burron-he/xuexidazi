from sqlalchemy import BigInteger, Column, DateTime, String, Text
from sqlalchemy.sql import func

from apps.ai_system.models.base import Base


class StudentProfile(Base):
    __tablename__ = "student_profile"
    __table_args__ = {"schema": "edu_core"}

    student_id = Column(BigInteger, primary_key=True)
    name = Column(String(128), nullable=False)
    phone = Column(String(32))
    nickname = Column(String(64))
    avatar_url = Column(Text)
    grade = Column(String(64))
    gender = Column(String(16))
    hobbies = Column(String(255))
    school_name = Column(String(128))
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
