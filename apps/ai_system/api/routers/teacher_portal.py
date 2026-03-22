from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from apps.ai_system.core.database import SessionLocal
from apps.ai_system.schemas.teacher_portal import (
    TeacherCatalogResponse,
    TeacherDashboardResponse,
    TeacherProfileResponse,
    TeacherProfileUpdateRequest,
    TeacherSessionCompleteRequest,
    TeacherSessionCreateRequest,
    TeacherSessionItem,
    TeacherSessionListResponse,
    TeacherSessionMessageUpdateRequest,
    TeacherSessionStartRequest,
    TeacherStudentByPhoneResponse,
    TeacherUnitCreateRequest,
    TeacherUnitItem,
    TeacherUnitListResponse,
)
from apps.ai_system.services.teacher_portal_service import TeacherPortalService


router = APIRouter(tags=["teacher-portal"])


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@router.get("/profile", response_model=TeacherProfileResponse)
def get_profile(teacher_id: int = Query(..., ge=1), db: Session = Depends(get_db)):
    service = TeacherPortalService(db)
    row = service.get_profile(teacher_id)
    db.commit()
    return TeacherProfileResponse(
        teacher_id=row.teacher_id,
        name=row.name,
        phone=row.phone,
        nickname=row.nickname,
        avatar_url=row.avatar_url,
        title=row.title,
        hobbies=row.hobbies,
        gender=row.gender,
    )


@router.put("/profile", response_model=TeacherProfileResponse)
def update_profile(payload: TeacherProfileUpdateRequest, db: Session = Depends(get_db)):
    service = TeacherPortalService(db)
    row = service.update_profile(
        teacher_id=payload.teacher_id,
        name=payload.name,
        phone=payload.phone,
        nickname=payload.nickname,
        avatar_url=payload.avatar_url,
        title=payload.title,
        hobbies=payload.hobbies,
        gender=payload.gender,
    )
    db.commit()
    return TeacherProfileResponse(
        teacher_id=row.teacher_id,
        name=row.name,
        phone=row.phone,
        nickname=row.nickname,
        avatar_url=row.avatar_url,
        title=row.title,
        hobbies=row.hobbies,
        gender=row.gender,
    )


@router.get("/dashboard", response_model=TeacherDashboardResponse)
def get_dashboard(teacher_id: int = Query(..., ge=1), db: Session = Depends(get_db)):
    service = TeacherPortalService(db)
    payload = service.get_dashboard(teacher_id)
    db.commit()
    return TeacherDashboardResponse(**payload)


@router.get("/catalog/options", response_model=TeacherCatalogResponse)
def get_catalog_options(db: Session = Depends(get_db)):
    service = TeacherPortalService(db)
    payload = service.get_catalog()
    return TeacherCatalogResponse(**payload)


@router.get("/catalog/units", response_model=TeacherUnitListResponse)
def list_units(
    subject: str = Query(...),
    grade: str = Query(...),
    edition: str = Query(...),
    db: Session = Depends(get_db),
):
    service = TeacherPortalService(db)
    rows = service.list_units(subject=subject, grade=grade, edition=edition)
    return TeacherUnitListResponse(
        items=[
            TeacherUnitItem(
                unit_id=row.id,
                subject=row.subject,
                grade=row.grade,
                edition=row.edition,
                unit_name=row.unit_name,
                created_at=row.created_at,
            )
            for row in rows
        ]
    )


@router.post("/catalog/units", response_model=TeacherUnitItem)
def create_or_update_unit(payload: TeacherUnitCreateRequest, db: Session = Depends(get_db)):
    service = TeacherPortalService(db)
    row = service.create_or_update_unit(
        teacher_id=payload.teacher_id,
        subject=payload.subject,
        grade=payload.grade,
        edition=payload.edition,
        unit_name=payload.unit_name,
        ocr_text=payload.ocr_text,
        knowledge_points=payload.knowledge_points,
        teaching_content=payload.teaching_content,
        exercise_text=payload.exercise_text,
        answer_text=payload.answer_text,
        exercise_qa=payload.exercise_qa,
        english_words=payload.english_words,
    )
    db.commit()
    return TeacherUnitItem(
        unit_id=row.id,
        subject=row.subject,
        grade=row.grade,
        edition=row.edition,
        unit_name=row.unit_name,
        created_at=row.created_at,
    )


@router.get("/students/by-phone", response_model=TeacherStudentByPhoneResponse)
def get_student_by_phone(phone: str = Query(...), db: Session = Depends(get_db)):
    service = TeacherPortalService(db)
    payload = service.get_student_by_phone(phone=phone.strip())
    db.commit()
    return TeacherStudentByPhoneResponse(**payload)


@router.get("/sessions", response_model=TeacherSessionListResponse)
def list_sessions(teacher_id: int = Query(..., ge=1), db: Session = Depends(get_db)):
    service = TeacherPortalService(db)
    rows = service.list_sessions(teacher_id=teacher_id)
    db.commit()
    return TeacherSessionListResponse(items=[TeacherSessionItem(**row) for row in rows])


@router.post("/sessions", response_model=TeacherSessionItem)
def create_session(payload: TeacherSessionCreateRequest, db: Session = Depends(get_db)):
    service = TeacherPortalService(db)
    item = service.create_session(
        teacher_id=payload.teacher_id,
        reservation_id=payload.reservation_id,
        subject=payload.subject,
        grade=payload.grade,
        edition=payload.edition,
        unit=payload.unit,
        idempotency_key=payload.idempotency_key,
    )
    db.commit()
    return TeacherSessionItem(**item)


@router.post("/sessions/{session_id}/start", response_model=TeacherSessionItem)
def start_session(session_id: int, payload: TeacherSessionStartRequest, db: Session = Depends(get_db)):
    service = TeacherPortalService(db)
    item = service.start_session(teacher_id=payload.teacher_id, session_id=session_id)
    db.commit()
    return TeacherSessionItem(**item)


@router.post("/sessions/{session_id}/complete", response_model=TeacherSessionItem)
def complete_session(
    session_id: int,
    payload: TeacherSessionCompleteRequest,
    db: Session = Depends(get_db),
):
    service = TeacherPortalService(db)
    item = service.complete_session(
        teacher_id=payload.teacher_id,
        session_id=session_id,
        reward_points=payload.reward_points,
        teacher_message=payload.teacher_message,
        idempotency_key=payload.idempotency_key,
    )
    db.commit()
    return TeacherSessionItem(**item)


@router.put("/sessions/{session_id}/message", response_model=TeacherSessionItem)
def update_session_message(
    session_id: int,
    payload: TeacherSessionMessageUpdateRequest,
    db: Session = Depends(get_db),
):
    service = TeacherPortalService(db)
    item = service.update_teacher_message(
        teacher_id=payload.teacher_id,
        session_id=session_id,
        teacher_message=payload.teacher_message,
    )
    db.commit()
    return TeacherSessionItem(**item)


@router.get("/writeoff", response_model=TeacherSessionListResponse)
def list_writeoff(teacher_id: int = Query(..., ge=1), db: Session = Depends(get_db)):
    service = TeacherPortalService(db)
    rows = service.list_writeoff(teacher_id=teacher_id)
    db.commit()
    return TeacherSessionListResponse(items=[TeacherSessionItem(**row) for row in rows])
