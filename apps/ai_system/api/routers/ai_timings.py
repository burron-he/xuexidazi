from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from apps.ai_system.core.database import SessionLocal
from apps.ai_system.models.ai_api_stage_timing import AiApiStageTiming


router = APIRouter()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@router.get("/textbook-tasks/{task_id}/api-timings")
def get_task_api_timings(task_id: int, db: Session = Depends(get_db)):
    rows = (
        db.query(AiApiStageTiming)
        .filter(
            AiApiStageTiming.task_id == task_id,
            ~AiApiStageTiming.interface_name.like("skipped\\_%", escape="\\"),
        )
        .order_by(AiApiStageTiming.created_at.asc(), AiApiStageTiming.id.asc())
        .all()
    )
    items = [
        {
            "id": r.id,
            "task_id": r.task_id,
            "file_id": r.file_id,
            "section_id": r.section_id,
            "stage_name": r.stage_name,
            "process_name": r.process_name,
            "provider_name": r.provider_name,
            "interface_name": r.interface_name,
            "model_name": r.model_name,
            "provider_request_id": r.provider_request_id,
            "http_status": r.http_status,
            "latency_ms": r.latency_ms,
            "success_flag": r.success_flag,
            "error_code": r.error_code,
            "error_message": r.error_message,
            "cache_hit": bool(
                (r.provider_name or "") == "local_cache"
                or (r.interface_name or "").startswith("cache.hit.")
                or "缓存命中" in (r.process_name or "")
            ),
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in rows
    ]

    stage_summary: dict[str, dict] = {}
    slowest = None
    for r in rows:
        stage = r.stage_name
        if stage not in stage_summary:
            stage_summary[stage] = {"count": 0, "total_latency_ms": 0, "max_latency_ms": 0, "avg_latency_ms": 0.0}
        stage_summary[stage]["count"] += 1
        stage_summary[stage]["total_latency_ms"] += r.latency_ms
        stage_summary[stage]["max_latency_ms"] = max(stage_summary[stage]["max_latency_ms"], r.latency_ms)
        if slowest is None or r.latency_ms > slowest["latency_ms"]:
            slowest = {
                "stage_name": r.stage_name,
                "process_name": r.process_name,
                "provider_name": r.provider_name,
                "interface_name": r.interface_name,
                "model_name": r.model_name,
                "latency_ms": r.latency_ms,
            }

    for stage, stat in stage_summary.items():
        if stat["count"] > 0:
            stat["avg_latency_ms"] = round(stat["total_latency_ms"] / stat["count"], 2)
        stage_summary[stage] = stat

    return {
        "task_id": task_id,
        "note": "Only external API call latency is recorded. Local compute stages (e.g., OpenCV preprocessing) are not included.",
        "items": items,
        "summary_by_stage": stage_summary,
        "slowest_call": slowest,
    }
