from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from apps.ai_system.core.database import SessionLocal
from apps.ai_system.models.ai_document_section import AiDocumentSection
from apps.ai_system.models.ai_exercise_result import AiExerciseResult
from apps.ai_system.models.ai_explanation_result import AiExplanationResult
from apps.ai_system.models.ai_knowledge_point_result import AiKnowledgePointResult
from apps.ai_system.models.ai_layout_analysis_result import AiLayoutAnalysisResult
from apps.ai_system.models.ai_ocr_content import AiOcrContent
from apps.ai_system.models.ai_ocr_result import AiOcrResult
from apps.ai_system.models.ai_page_route_decision import AiPageRouteDecision
from apps.ai_system.models.ai_preprocess_record import AiPreprocessRecord
from apps.ai_system.models.ai_provider_call_log import AiProviderCallLog
from apps.ai_system.models.ai_review_result import AiReviewResult
from apps.ai_system.schemas.ai_internal import (
    ExerciseCreate,
    ExplanationCreate,
    KnowledgeCreate,
    LayoutAnalysisCreate,
    OcrContentCreate,
    OcrResultCreate,
    PageRouteDecisionCreate,
    PreprocessRecordCreate,
    ProviderCallCreate,
    ReviewCreate,
    SectionCreate,
)
from apps.ai_system.schemas.ai_workflow import AiWorkflowRunRequest
from apps.ai_system.services.ai_pipeline_service import AiPipelineService, RunOptions


router = APIRouter()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@router.post("/preprocess-records")
def create_preprocess(payload: PreprocessRecordCreate, db: Session = Depends(get_db)):
    row = AiPreprocessRecord(**payload.dict())
    db.add(row)
    db.commit()
    return {"id": row.id}


@router.post("/page-route-decisions")
def create_route(payload: PageRouteDecisionCreate, db: Session = Depends(get_db)):
    row = AiPageRouteDecision(**payload.dict())
    db.add(row)
    db.commit()
    return {"id": row.id}


@router.post("/provider-calls")
def create_provider_call(payload: ProviderCallCreate, db: Session = Depends(get_db)):
    row = AiProviderCallLog(**payload.dict())
    db.add(row)
    db.commit()
    return {"id": row.id}


@router.post("/layout-results")
def create_layout(payload: LayoutAnalysisCreate, db: Session = Depends(get_db)):
    row = AiLayoutAnalysisResult(**payload.dict())
    db.add(row)
    db.commit()
    return {"id": row.id}


@router.post("/ocr-results")
def create_ocr_result(payload: OcrResultCreate, db: Session = Depends(get_db)):
    row = AiOcrResult(**payload.dict())
    db.add(row)
    db.commit()
    return {"id": row.id}


@router.post("/ocr-contents")
def create_ocr_content(payload: OcrContentCreate, db: Session = Depends(get_db)):
    row = AiOcrContent(**payload.dict())
    db.add(row)
    db.commit()
    return {"id": row.id}


@router.post("/sections")
def create_section(payload: SectionCreate, db: Session = Depends(get_db)):
    row = AiDocumentSection(**payload.dict())
    db.add(row)
    db.commit()
    return {"id": row.id}


@router.post("/knowledge-results")
def create_knowledge(payload: KnowledgeCreate, db: Session = Depends(get_db)):
    row = AiKnowledgePointResult(**payload.dict())
    db.add(row)
    db.commit()
    return {"id": row.id}


@router.post("/explanation-results")
def create_explanation(payload: ExplanationCreate, db: Session = Depends(get_db)):
    row = AiExplanationResult(**payload.dict())
    db.add(row)
    db.commit()
    return {"id": row.id}


@router.post("/exercise-results")
def create_exercise(payload: ExerciseCreate, db: Session = Depends(get_db)):
    row = AiExerciseResult(**payload.dict())
    db.add(row)
    db.commit()
    return {"id": row.id}


@router.post("/review-results")
def create_review(payload: ReviewCreate, db: Session = Depends(get_db)):
    row = AiReviewResult(**payload.dict())
    db.add(row)
    db.commit()
    return {"id": row.id}


@router.post("/workflows/tasks/{task_id}/run")
def run_task_workflow(task_id: int, payload: AiWorkflowRunRequest, db: Session = Depends(get_db)):
    service = AiPipelineService(db)
    try:
        result = service.run_task(
            task_id=task_id,
            options=RunOptions(
                force_preprocess_reject_file_ids=payload.force_preprocess_reject_file_ids,
                force_review_decision=payload.force_review_decision,
                force_review_type=payload.force_review_type,
                force_rollback_target=payload.force_rollback_target,
            ),
        )
        return result
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/workflows/reviews/{review_result_id}/rollback")
def apply_review_rollback(review_result_id: int, db: Session = Depends(get_db)):
    service = AiPipelineService(db)
    try:
        return service.apply_review_rollback(review_result_id)
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/workflows/tasks/{task_id}/events")
def list_pipeline_events(task_id: int, limit: int = 100, db: Session = Depends(get_db)):
    service = AiPipelineService(db)
    return {"events": service.list_events(task_id=task_id, limit=limit)}
