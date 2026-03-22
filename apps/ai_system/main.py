from fastapi import FastAPI

from apps.ai_system.api.routers.health import router as health_router
from apps.ai_system.api.routers.ai_config import router as ai_config_router
from apps.ai_system.api.routers.ai_content_governance import (
    router as ai_content_governance_router,
    admin_router as ai_content_admin_router,
)
from apps.ai_system.api.routers.ai_feedback import router as ai_feedback_router
from apps.ai_system.api.routers.ai_test_page import router as ai_test_page_router
from apps.ai_system.api.routers.ai_timings import router as ai_timings_router
from apps.ai_system.api.routers.ai_textbook_tasks import router as ai_textbook_tasks_router
from apps.ai_system.api.routers.ai_results import router as ai_results_router
from apps.ai_system.api.routers.ai_internal_pipeline import router as ai_internal_pipeline_router
from apps.ai_system.api.routers.ai_content_gate_rules import router as ai_content_gate_rules_router
from apps.ai_system.api.routers.student_portal import router as student_portal_router
from apps.ai_system.api.routers.teacher_portal import router as teacher_portal_router


def create_app() -> FastAPI:
    app = FastAPI(title="AI System", version="0.1.0")

    app.include_router(health_router, prefix="/api/v1/ai-system")
    app.include_router(ai_textbook_tasks_router, prefix="/api/v1/ai-system")
    app.include_router(ai_results_router, prefix="/api/v1/ai-system")
    app.include_router(ai_feedback_router, prefix="/api/v1/ai-system")
    app.include_router(ai_test_page_router, prefix="/api/v1/ai-system")
    app.include_router(ai_timings_router, prefix="/api/v1/ai-system")
    app.include_router(ai_content_governance_router, prefix="/api/v1/ai-system")
    app.include_router(ai_content_admin_router, prefix="/api/v1")
    app.include_router(ai_config_router, prefix="/api/v1/admin-console")
    app.include_router(student_portal_router, prefix="/api/v1/student")
    app.include_router(teacher_portal_router, prefix="/api/v1/teacher")
    app.include_router(ai_internal_pipeline_router, prefix="/api/v1/internal/ai-system")
    app.include_router(ai_content_gate_rules_router, prefix="/api/v1/ai-system")

    return app


app = create_app()
