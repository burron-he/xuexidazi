from sqlalchemy import BigInteger, Column, DateTime, String, Text
from sqlalchemy.sql import func

from apps.ai_system.models.base import Base


class TeacherProfile(Base):
    __tablename__ = "teacher_profile"
    __table_args__ = {"schema": "edu_core"}

    teacher_id = Column(BigInteger, primary_key=True)
    name = Column(String(128), nullable=False)
    phone = Column(String(32), nullable=False, unique=True)
    nickname = Column(String(64), nullable=False)
    avatar_url = Column(Text)
    title = Column(String(128))
    hobbies = Column(String(255))
    gender = Column(String(16))
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
