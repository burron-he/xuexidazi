from typing import Optional
from pydantic import BaseModel, Field


class ContentGateRuleCreate(BaseModel):
    rule_type: str
    keyword: str = Field(..., min_length=1, max_length=255)
    weight: int = Field(default=1, ge=1, le=20)
    priority: int = Field(default=100, ge=1, le=9999)
    enabled: bool = True
    source: str = "manual"
    note: Optional[str] = None
    created_by: Optional[int] = None


class ContentGateRuleUpdate(BaseModel):
    rule_type: Optional[str] = None
    keyword: Optional[str] = Field(default=None, min_length=1, max_length=255)
    weight: Optional[int] = Field(default=None, ge=1, le=20)
    priority: Optional[int] = Field(default=None, ge=1, le=9999)
    enabled: Optional[bool] = None
    note: Optional[str] = None
    updated_by: Optional[int] = None


class ContentGateSuggestionGenerateRequest(BaseModel):
    days: int = Field(default=1, ge=1, le=30)
    top_n: int = Field(default=80, ge=10, le=500)


class ContentGateSuggestionReviewRequest(BaseModel):
    action: str
    note: Optional[str] = None
    created_by: Optional[int] = None
