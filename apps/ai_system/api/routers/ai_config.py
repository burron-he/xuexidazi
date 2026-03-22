from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from apps.ai_system.core.database import SessionLocal
from apps.ai_system.core.provider_config import load_provider_config
from apps.ai_system.schemas.ai_config import AiConfigResponse, AiConfigUpdateRequest
from apps.ai_system.services.ai_config_service import AiConfigService


router = APIRouter()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@router.get("/ai-configs/{config_key}", response_model=AiConfigResponse)
def get_ai_config(config_key: str, db: Session = Depends(get_db)):
    service = AiConfigService(db)
    row = service.get_config(config_key)
    if row is None:
        raise HTTPException(status_code=404, detail="config not found")
    return AiConfigResponse(
        config_key=row.config_key,
        config_value=row.config_value,
        status=row.status,
        updated_by=row.updated_by,
        updated_at=row.updated_at.isoformat() if row.updated_at else None,
    )


@router.put("/ai-configs/{config_key}", response_model=AiConfigResponse)
def update_ai_config(config_key: str, payload: AiConfigUpdateRequest, db: Session = Depends(get_db)):
    service = AiConfigService(db)
    row = service.update_config(config_key, payload.config_value, payload.updated_by)
    return AiConfigResponse(
        config_key=row.config_key,
        config_value=row.config_value,
        status=row.status,
        updated_by=row.updated_by,
        updated_at=row.updated_at.isoformat() if row.updated_at else None,
    )


@router.get("/ai-provider-config/masked")
def get_masked_provider_config():
    try:
        cfg = load_provider_config()
        return cfg.masked()
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
