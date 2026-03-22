from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from apps.ai_system.core.database import SessionLocal
from apps.ai_system.schemas.student_portal import (
    ReservationStatus,
    SessionStatus,
    StudentHomeResponse,
    StudentPointsAccountResponse,
    StudentPointsLedgerListResponse,
    StudentReservationCancelRequest,
    StudentReservationCreateRequest,
    StudentReservationListResponse,
    StudentReservationResponse,
    StudentSessionItem,
    StudentSessionListResponse,
    StudentShareCreateRequest,
    StudentShareItem,
    StudentShareListResponse,
    StudentSignInRequest,
    StudentSignInResponse,
    StudentProfileResponse,
    StudentProfileUpdateRequest,
)
from apps.ai_system.services.student_portal_service import StudentPortalService


router = APIRouter(tags=["student-portal"])


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@router.get("/profile", response_model=StudentProfileResponse)
def get_profile(student_id: int = Query(..., ge=1), db: Session = Depends(get_db)):
    service = StudentPortalService(db)
    row = service.get_profile(student_id)
    db.commit()
    return StudentProfileResponse(
        student_id=row.student_id,
        name=row.name,
        phone=row.phone,
        nickname=row.nickname,
        avatar_url=row.avatar_url,
        grade=row.grade,
        gender=row.gender,
        hobbies=row.hobbies,
        school_name=row.school_name,
    )


@router.put("/profile", response_model=StudentProfileResponse)
def update_profile(payload: StudentProfileUpdateRequest, db: Session = Depends(get_db)):
    service = StudentPortalService(db)
    row = service.update_profile(
        student_id=payload.student_id,
        phone=payload.phone,
        nickname=payload.nickname,
        gender=payload.gender,
        name=payload.name,
        avatar_url=payload.avatar_url,
        grade=payload.grade,
        hobbies=payload.hobbies,
        school_name=payload.school_name,
    )
    db.commit()
    return StudentProfileResponse(
        student_id=row.student_id,
        name=row.name,
        phone=row.phone,
        nickname=row.nickname,
        avatar_url=row.avatar_url,
        grade=row.grade,
        gender=row.gender,
        hobbies=row.hobbies,
        school_name=row.school_name,
    )


@router.get("/home", response_model=StudentHomeResponse)
def get_home(student_id: int = Query(..., ge=1), db: Session = Depends(get_db)):
    service = StudentPortalService(db)
    payload = service.get_home(student_id)
    db.commit()
    return StudentHomeResponse(**payload)


@router.get("/sessions", response_model=StudentSessionListResponse)
def list_sessions(
    student_id: int = Query(..., ge=1),
    status: SessionStatus | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    service = StudentPortalService(db)
    total, items = service.list_sessions(student_id=student_id, status=status, page=page, page_size=page_size)
    return StudentSessionListResponse(total=total, page=page, page_size=page_size, items=items)


@router.get("/sessions/{session_id}", response_model=StudentSessionItem)
def get_session(
    session_id: int,
    student_id: int = Query(..., ge=1),
    db: Session = Depends(get_db),
):
    service = StudentPortalService(db)
    item = service.get_session(student_id=student_id, session_id=session_id)
    return StudentSessionItem(**item)


@router.post("/reservations", response_model=StudentReservationResponse)
def create_reservation(payload: StudentReservationCreateRequest, db: Session = Depends(get_db)):
    service = StudentPortalService(db)
    row = service.create_reservation(
        student_id=payload.student_id,
        session_id=payload.session_id,
        reservation_date=payload.reservation_date,
        reservation_time=payload.reservation_time,
        subject=payload.subject,
        idempotency_key=payload.idempotency_key,
    )
    db.commit()
    return StudentReservationResponse(
        reservation_id=row.id,
        student_id=row.student_id,
        session_id=row.session_id,
        status=row.status,
        created_at=row.created_at,
        cancelled_at=row.cancelled_at,
    )


@router.post("/reservations/{reservation_id}/cancel", response_model=StudentReservationResponse)
def cancel_reservation(
    reservation_id: int,
    payload: StudentReservationCancelRequest,
    db: Session = Depends(get_db),
):
    service = StudentPortalService(db)
    row = service.cancel_reservation(
        student_id=payload.student_id,
        reservation_id=reservation_id,
        idempotency_key=payload.idempotency_key,
    )
    db.commit()
    return StudentReservationResponse(
        reservation_id=row.id,
        student_id=row.student_id,
        session_id=row.session_id,
        status=row.status,
        created_at=row.created_at,
        cancelled_at=row.cancelled_at,
    )


@router.get("/reservations", response_model=StudentReservationListResponse)
def list_reservations(
    student_id: int = Query(..., ge=1),
    status: ReservationStatus | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    service = StudentPortalService(db)
    total, items = service.list_reservations(student_id=student_id, status=status, page=page, page_size=page_size)
    return StudentReservationListResponse(total=total, page=page, page_size=page_size, items=items)


@router.get("/points/account", response_model=StudentPointsAccountResponse)
def get_points_account(student_id: int = Query(..., ge=1), db: Session = Depends(get_db)):
    service = StudentPortalService(db)
    row = service.get_points_account(student_id)
    db.commit()
    return StudentPointsAccountResponse(student_id=row.student_id, balance=row.balance, updated_at=row.updated_at)


@router.get("/points/ledger", response_model=StudentPointsLedgerListResponse)
def list_points_ledger(
    student_id: int = Query(..., ge=1),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    service = StudentPortalService(db)
    total, items = service.list_points_ledger(student_id=student_id, page=page, page_size=page_size)
    return StudentPointsLedgerListResponse(total=total, page=page, page_size=page_size, items=items)


@router.post("/sign-in", response_model=StudentSignInResponse)
def sign_in(payload: StudentSignInRequest, db: Session = Depends(get_db)):
    service = StudentPortalService(db)
    item = service.sign_in(student_id=payload.student_id, idempotency_key=payload.idempotency_key)
    db.commit()
    return StudentSignInResponse(**item)


@router.post("/shares", response_model=StudentShareItem)
def create_share(payload: StudentShareCreateRequest, db: Session = Depends(get_db)):
    service = StudentPortalService(db)
    row = service.create_share(
        student_id=payload.student_id,
        target_type=payload.target_type,
        target_id=payload.target_id,
        source_page=payload.source_page,
        idempotency_key=payload.idempotency_key,
    )
    db.commit()
    return StudentShareItem(
        record_id=row.id,
        student_id=row.student_id,
        target_type=row.target_type,
        target_id=row.target_id,
        source_page=row.source_page,
        shared_at=row.shared_at,
    )


@router.get("/shares", response_model=StudentShareListResponse)
def list_shares(
    student_id: int = Query(..., ge=1),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    service = StudentPortalService(db)
    total, items = service.list_shares(student_id=student_id, page=page, page_size=page_size)
    return StudentShareListResponse(total=total, page=page, page_size=page_size, items=items)
