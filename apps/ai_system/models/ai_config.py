from sqlalchemy import BigInteger, Column, DateTime, JSON, String, Text
from sqlalchemy.sql import func

from apps.ai_system.models.base import Base


class AiConfig(Base):
    __tablename__ = "ai_config"
    __table_args__ = {"schema": "edu_ai"}

    id = Column(BigInteger, primary_key=True)
    config_key = Column(String(128), nullable=False, unique=True)
    config_value = Column(JSON, nullable=False)
    status = Column(String(32), nullable=False, default="active")
    updated_by = Column(BigInteger)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    created_at = Column(DateTime(timezone=True), server_default=func.now())
