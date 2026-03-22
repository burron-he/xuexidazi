from typing import Any, Dict, Optional

from pydantic import BaseModel, Field


class AiConfigResponse(BaseModel):
    config_key: str
    config_value: Dict[str, Any]
    status: str
    updated_by: Optional[int] = None
    updated_at: Optional[str] = None


class AiConfigUpdateRequest(BaseModel):
    config_value: Dict[str, Any] = Field(..., description="配置JSON")
    reason: str = Field(..., description="变更原因")
    updated_by: Optional[int] = Field(None, description="管理员ID")
