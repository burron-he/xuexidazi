from __future__ import annotations

import re
import unicodedata
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from apps.ai_system.core.database import SessionLocal
from apps.ai_system.models.ai_change_application import AiChangeApplication, AiChangeApplicationDetail
from apps.ai_system.models.ai_conflict_resolution import AiConflictResolution
from apps.ai_system.models.ai_content_lock import AiContentLock
from apps.ai_system.models.ai_public_content import AiPublicContent
from apps.ai_system.models.ai_public_content_version import AiPublicContentVersion
from apps.ai_system.models.ai_teacher_content import AiTeacherContent
from apps.ai_system.models.ai_teacher_content_version import AiTeacherContentVersion
from apps.ai_system.models.ai_rollback_log import AiRollbackLog
from apps.ai_system.schemas.ai_content import (
    AdminApproveRequest,
    AdminConflictResolveRequest,
    AdminForceUnlockRequest,
    AdminRejectRequest,
    AdminRollbackRequest,
    CopyToTeacherRequest,
    PublicContentRepairApplicationRequest,
    TeacherContentChangeApplicationRequest,
)


router = APIRouter()
admin_router = APIRouter()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def normalize_field(value: str | None) -> str | None:
    if value is None:
        return None
    v = value.replace("　", " ")
    v = unicodedata.normalize("NFKC", v)
    v = v.strip()
    v = re.sub(r"\s+", " ", v)
    v = v.replace("\\", "/")
    v = re.sub(r"/+", "/", v)
    v = v.lower()
    return v if v else None


def build_course_key(subject, grade, edition, unit) -> str | None:
    parts = [normalize_field(subject), normalize_field(grade), normalize_field(edition), normalize_field(unit)]
    if any(p is None for p in parts):
        return None
    return "/".join(parts)


def require_full_content_fields(content: AiPublicContent) -> bool:
    required = [
        content.subject,
        content.grade,
        content.edition,
        content.unit,
        content.content_object_id,
        content.knowledge_object_id,
        content.explanation_object_id,
        content.exercise_object_id,
        content.answer_object_id,
    ]
    return all(v is not None and v != "" for v in required)


def apply_payload_to_public(content: AiPublicContent, payload) -> dict:
    return {
        "subject": payload.subject if payload.subject is not None else content.subject,
        "grade": payload.grade if payload.grade is not None else content.grade,
        "edition": payload.edition if payload.edition is not None else content.edition,
        "unit": payload.unit if payload.unit is not None else content.unit,
        "content_object_id": payload.content_object_id if payload.content_object_id is not None else content.content_object_id,
        "knowledge_object_id": payload.knowledge_object_id if payload.knowledge_object_id is not None else content.knowledge_object_id,
        "explanation_object_id": payload.explanation_object_id if payload.explanation_object_id is not None else content.explanation_object_id,
        "exercise_object_id": payload.exercise_object_id if payload.exercise_object_id is not None else content.exercise_object_id,
        "answer_object_id": payload.answer_object_id if payload.answer_object_id is not None else content.answer_object_id,
    }


def apply_payload_to_teacher_content(content: AiTeacherContent, payload) -> dict:
    return {
        "content_object_id": payload.content_object_id if payload.content_object_id is not None else content.content_object_id,
        "knowledge_object_id": payload.knowledge_object_id if payload.knowledge_object_id is not None else content.knowledge_object_id,
        "explanation_object_id": payload.explanation_object_id if payload.explanation_object_id is not None else content.explanation_object_id,
        "exercise_object_id": payload.exercise_object_id if payload.exercise_object_id is not None else content.exercise_object_id,
        "answer_object_id": payload.answer_object_id if payload.answer_object_id is not None else content.answer_object_id,
    }


def is_supplement_only(content: AiPublicContent, payload) -> bool:
    fields = [
        ("subject", content.subject, payload.subject),
        ("grade", content.grade, payload.grade),
        ("edition", content.edition, payload.edition),
        ("unit", content.unit, payload.unit),
        ("content_object_id", content.content_object_id, payload.content_object_id),
        ("knowledge_object_id", content.knowledge_object_id, payload.knowledge_object_id),
        ("explanation_object_id", content.explanation_object_id, payload.explanation_object_id),
        ("exercise_object_id", content.exercise_object_id, payload.exercise_object_id),
        ("answer_object_id", content.answer_object_id, payload.answer_object_id),
    ]
    for _, before, after in fields:
        if after is None:
            continue
        if before is None or before == "":
            continue
        if before != after:
            return False
    return True


@router.post("/public-contents/{content_id}/repair-applications")
def create_public_repair_application(
    content_id: int,
    payload: PublicContentRepairApplicationRequest,
    db: Session = Depends(get_db),
):
    content = db.query(AiPublicContent).filter(AiPublicContent.id == content_id).one_or_none()
    if content is None:
        raise HTTPException(status_code=404, detail="public content not found")

    existing_lock = (
        db.query(AiContentLock)
        .filter(AiContentLock.target_type == "public_content", AiContentLock.target_id == content_id, AiContentLock.lock_status == "locked")
        .one_or_none()
    )
    if existing_lock:
        return {"success": False, "error_code": "AI_PUBLIC_CONTENT_LOCKED", "message": "该内容正在被他人修改，请稍后再试"}

    lock = AiContentLock(
        target_type="public_content",
        target_id=content_id,
        locked_by=payload.applicant_id,
        lock_reason="public_content_repair",
        lock_status="locked",
    )
    db.add(lock)

    change_mode = payload.change_mode
    if change_mode == "supplement_only" and not is_supplement_only(content, payload.payload):
        change_mode = "modify"

    merged = apply_payload_to_public(content, payload.payload)
    course_key = build_course_key(
        merged["subject"],
        merged["grade"],
        merged["edition"],
        merged["unit"],
    )

    app = AiChangeApplication(
        application_type="repair_public",
        target_type="public_content",
        target_id=content_id,
        course_unique_key=course_key,
        applicant_id=payload.applicant_id,
        applicant_role=payload.applicant_role,
        reason=payload.reason,
        change_mode=change_mode,
        status="pending",
    )
    db.add(app)
    db.flush()

    for d in payload.details:
        db.add(
            AiChangeApplicationDetail(
                application_id=app.id,
                field_name=d.field_name,
                before_value=d.before_value,
                after_value=d.after_value,
            )
        )

    version_no = content.current_version_no + 1
    version = AiPublicContentVersion(
        public_content_id=content.id,
        version_no=version_no,
        content_object_id=merged["content_object_id"],
        knowledge_object_id=merged["knowledge_object_id"],
        explanation_object_id=merged["explanation_object_id"],
        exercise_object_id=merged["exercise_object_id"],
        answer_object_id=merged["answer_object_id"],
        change_application_id=app.id,
        status="pending",
        created_by=payload.applicant_id,
    )
    db.add(version)
    content.pending_version_no = version_no

    if course_key:
        conflict = (
            db.query(AiPublicContent)
            .filter(AiPublicContent.course_unique_key == course_key, AiPublicContent.id != content.id)
            .one_or_none()
        )
        if conflict:
            db.commit()
            return {
                "success": False,
                "error_code": "AI_COURSE_KEY_CONFLICT_ON_FILL",
                "message": "课程信息补齐后与已有课程冲突，请联系管理员处理",
                "application_id": app.id,
            }

    if change_mode == "supplement_only":
        content.subject = merged["subject"]
        content.grade = merged["grade"]
        content.edition = merged["edition"]
        content.unit = merged["unit"]
        content.course_unique_key = course_key
        content.content_object_id = merged["content_object_id"]
        content.knowledge_object_id = merged["knowledge_object_id"]
        content.explanation_object_id = merged["explanation_object_id"]
        content.exercise_object_id = merged["exercise_object_id"]
        content.answer_object_id = merged["answer_object_id"]
        content.last_version_no = content.current_version_no
        content.current_version_no = version_no
        content.pending_version_no = None

        version.status = "approved"
        version.approved_by = payload.applicant_id
        version.approved_at = datetime.utcnow()
        app.status = "approved"
        app.auto_review_decision = "pass"

        lock.lock_status = "unlocked"
        lock.unlocked_by = payload.applicant_id
        lock.unlocked_at = datetime.utcnow()
        lock.unlock_reason = "auto_pass_supplement"

    db.commit()

    return {"success": True, "application_id": app.id, "status": app.status}


@router.post("/public-contents/{content_id}/copy-to-teacher")
def copy_public_to_teacher(content_id: int, payload: CopyToTeacherRequest, db: Session = Depends(get_db)):
    content = db.query(AiPublicContent).filter(AiPublicContent.id == content_id).one_or_none()
    if content is None:
        raise HTTPException(status_code=404, detail="public content not found")

    if not require_full_content_fields(content):
        return {"success": False, "error_code": "AI_PUBLIC_CONTENT_INCOMPLETE", "message": "公共内容存在空字段，请先提交内容修复"}

    course_key = build_course_key(content.subject, content.grade, content.edition, content.unit)
    if course_key is None:
        return {"success": False, "error_code": "AI_COURSE_KEY_MISSING", "message": "课程信息不完整，请补充后再继续"}

    exists = (
        db.query(AiTeacherContent)
        .filter(AiTeacherContent.teacher_id == payload.teacher_id, AiTeacherContent.course_unique_key == course_key)
        .one_or_none()
    )
    if exists:
        return {"success": False, "error_code": "AI_TEACHER_CONTENT_ALREADY_EXISTS", "message": "每个老师每门课程只能保留一份内容"}

    teacher_content = AiTeacherContent(
        teacher_id=payload.teacher_id,
        public_content_id=content.id,
        course_unique_key=course_key,
        content_object_id=content.content_object_id,
        knowledge_object_id=content.knowledge_object_id,
        explanation_object_id=content.explanation_object_id,
        exercise_object_id=content.exercise_object_id,
        answer_object_id=content.answer_object_id,
        current_version_no=1,
    )
    db.add(teacher_content)
    db.flush()

    version = AiTeacherContentVersion(
        teacher_content_id=teacher_content.id,
        version_no=1,
        content_object_id=content.content_object_id,
        knowledge_object_id=content.knowledge_object_id,
        explanation_object_id=content.explanation_object_id,
        exercise_object_id=content.exercise_object_id,
        answer_object_id=content.answer_object_id,
        status="approved",
        created_by=payload.teacher_id,
    )
    db.add(version)
    db.commit()

    return {"success": True, "teacher_content_id": teacher_content.id}


@router.post("/teacher-contents/{teacher_content_id}/change-applications")
def create_teacher_change_application(
    teacher_content_id: int,
    payload: TeacherContentChangeApplicationRequest,
    db: Session = Depends(get_db),
):
    content = db.query(AiTeacherContent).filter(AiTeacherContent.id == teacher_content_id).one_or_none()
    if content is None:
        raise HTTPException(status_code=404, detail="teacher content not found")

    app = AiChangeApplication(
        application_type="update_teacher",
        target_type="teacher_content",
        target_id=teacher_content_id,
        course_unique_key=content.course_unique_key,
        applicant_id=payload.applicant_id,
        applicant_role=payload.applicant_role,
        reason=payload.reason,
        change_mode=payload.change_mode,
        auto_review_decision=payload.auto_review_decision,
        auto_review_score=payload.auto_review_score,
        status="pending",
    )
    db.add(app)
    db.flush()

    for d in payload.details:
        db.add(
            AiChangeApplicationDetail(
                application_id=app.id,
                field_name=d.field_name,
                before_value=d.before_value,
                after_value=d.after_value,
            )
        )

    merged = apply_payload_to_teacher_content(content, payload.payload)
    version_no = content.current_version_no + 1
    version = AiTeacherContentVersion(
        teacher_content_id=content.id,
        version_no=version_no,
        content_object_id=merged["content_object_id"],
        knowledge_object_id=merged["knowledge_object_id"],
        explanation_object_id=merged["explanation_object_id"],
        exercise_object_id=merged["exercise_object_id"],
        answer_object_id=merged["answer_object_id"],
        change_application_id=app.id,
        status="pending",
        created_by=payload.applicant_id,
    )
    db.add(version)
    content.pending_version_no = version_no

    if payload.auto_review_decision == "pass":
        content.content_object_id = merged["content_object_id"]
        content.knowledge_object_id = merged["knowledge_object_id"]
        content.explanation_object_id = merged["explanation_object_id"]
        content.exercise_object_id = merged["exercise_object_id"]
        content.answer_object_id = merged["answer_object_id"]
        content.last_version_no = content.current_version_no
        content.current_version_no = version_no
        content.pending_version_no = None
        version.status = "approved"
        app.status = "approved"

    db.commit()
    return {"success": True, "application_id": app.id, "status": app.status}


@admin_router.post("/admin-console/ai-content-change-applications/{application_id}/approve")
def admin_approve(application_id: int, payload: AdminApproveRequest, db: Session = Depends(get_db)):
    app = db.query(AiChangeApplication).filter(AiChangeApplication.id == application_id).one_or_none()
    if app is None:
        raise HTTPException(status_code=404, detail="application not found")

    if app.target_type == "public_content":
        version = (
            db.query(AiPublicContentVersion)
            .filter(AiPublicContentVersion.change_application_id == app.id)
            .one_or_none()
        )
        content = db.query(AiPublicContent).filter(AiPublicContent.id == app.target_id).one_or_none()
        if content and version:
            content.last_version_no = content.current_version_no
            content.current_version_no = version.version_no
            content.pending_version_no = None
            content.content_object_id = version.content_object_id
            content.knowledge_object_id = version.knowledge_object_id
            content.explanation_object_id = version.explanation_object_id
            content.exercise_object_id = version.exercise_object_id
            content.answer_object_id = version.answer_object_id
            version.status = "approved"
            version.approved_by = payload.reviewed_by
            version.approved_at = datetime.utcnow()
    elif app.target_type == "teacher_content":
        version = (
            db.query(AiTeacherContentVersion)
            .filter(AiTeacherContentVersion.change_application_id == app.id)
            .one_or_none()
        )
        content = db.query(AiTeacherContent).filter(AiTeacherContent.id == app.target_id).one_or_none()
        if content and version:
            content.last_version_no = content.current_version_no
            content.current_version_no = version.version_no
            content.pending_version_no = None
            content.content_object_id = version.content_object_id
            content.knowledge_object_id = version.knowledge_object_id
            content.explanation_object_id = version.explanation_object_id
            content.exercise_object_id = version.exercise_object_id
            content.answer_object_id = version.answer_object_id
            version.status = "approved"
            version.approved_by = payload.reviewed_by
            version.approved_at = datetime.utcnow()

    app.status = "approved"
    app.reviewed_by = payload.reviewed_by
    app.reviewed_at = datetime.utcnow()
    app.review_comment = payload.review_comment

    lock = (
        db.query(AiContentLock)
        .filter(AiContentLock.target_type == "public_content", AiContentLock.target_id == app.target_id, AiContentLock.lock_status == "locked")
        .one_or_none()
    )
    if lock:
        lock.lock_status = "unlocked"
        lock.unlocked_by = payload.reviewed_by
        lock.unlocked_at = datetime.utcnow()
        lock.unlock_reason = "admin_approved"

    db.commit()
    return {"success": True, "application_id": app.id, "status": app.status}


@admin_router.post("/admin-console/ai-content-change-applications/{application_id}/reject")
def admin_reject(application_id: int, payload: AdminRejectRequest, db: Session = Depends(get_db)):
    app = db.query(AiChangeApplication).filter(AiChangeApplication.id == application_id).one_or_none()
    if app is None:
        raise HTTPException(status_code=404, detail="application not found")

    app.status = "rejected"
    app.reviewed_by = payload.reviewed_by
    app.reviewed_at = datetime.utcnow()
    app.review_comment = payload.review_comment

    lock = (
        db.query(AiContentLock)
        .filter(AiContentLock.target_type == "public_content", AiContentLock.target_id == app.target_id, AiContentLock.lock_status == "locked")
        .one_or_none()
    )
    if lock:
        lock.lock_status = "unlocked"
        lock.unlocked_by = payload.reviewed_by
        lock.unlocked_at = datetime.utcnow()
        lock.unlock_reason = "admin_rejected"

    db.commit()
    return {"success": True, "application_id": app.id, "status": app.status}


@admin_router.post("/admin-console/public-contents/{content_id}/rollback")
def rollback_public_content(content_id: int, payload: AdminRollbackRequest, db: Session = Depends(get_db)):
    content = db.query(AiPublicContent).filter(AiPublicContent.id == content_id).one_or_none()
    if content is None or content.last_version_no is None:
        raise HTTPException(status_code=404, detail="rollback not available")

    version = (
        db.query(AiPublicContentVersion)
        .filter(AiPublicContentVersion.public_content_id == content_id, AiPublicContentVersion.version_no == content.last_version_no)
        .one_or_none()
    )
    if version is None:
        raise HTTPException(status_code=404, detail="version not found")

    rollback_log = AiRollbackLog(
        target_type="public_content",
        public_content_id=content.id,
        from_version_no=content.current_version_no,
        to_version_no=version.version_no,
        rollback_by=payload.rollback_by,
        rollback_reason=payload.rollback_reason,
    )
    db.add(rollback_log)

    content.current_version_no, content.last_version_no = content.last_version_no, content.current_version_no
    content.content_object_id = version.content_object_id
    content.knowledge_object_id = version.knowledge_object_id
    content.explanation_object_id = version.explanation_object_id
    content.exercise_object_id = version.exercise_object_id
    content.answer_object_id = version.answer_object_id

    db.commit()
    return {"success": True, "content_id": content.id, "current_version_no": content.current_version_no}


@admin_router.post("/admin-console/teacher-contents/{teacher_content_id}/rollback")
def rollback_teacher_content(teacher_content_id: int, payload: AdminRollbackRequest, db: Session = Depends(get_db)):
    content = db.query(AiTeacherContent).filter(AiTeacherContent.id == teacher_content_id).one_or_none()
    if content is None or content.last_version_no is None:
        raise HTTPException(status_code=404, detail="rollback not available")

    version = (
        db.query(AiTeacherContentVersion)
        .filter(AiTeacherContentVersion.teacher_content_id == teacher_content_id, AiTeacherContentVersion.version_no == content.last_version_no)
        .one_or_none()
    )
    if version is None:
        raise HTTPException(status_code=404, detail="version not found")

    rollback_log = AiRollbackLog(
        target_type="teacher_content",
        teacher_content_id=content.id,
        from_version_no=content.current_version_no,
        to_version_no=version.version_no,
        rollback_by=payload.rollback_by,
        rollback_reason=payload.rollback_reason,
    )
    db.add(rollback_log)

    content.current_version_no, content.last_version_no = content.last_version_no, content.current_version_no
    content.content_object_id = version.content_object_id
    content.knowledge_object_id = version.knowledge_object_id
    content.explanation_object_id = version.explanation_object_id
    content.exercise_object_id = version.exercise_object_id
    content.answer_object_id = version.answer_object_id

    db.commit()
    return {"success": True, "teacher_content_id": content.id, "current_version_no": content.current_version_no}


@admin_router.post("/admin-console/public-contents/{content_id}/force-unlock")
def force_unlock_public_content(content_id: int, payload: AdminForceUnlockRequest, db: Session = Depends(get_db)):
    lock = (
        db.query(AiContentLock)
        .filter(AiContentLock.target_type == "public_content", AiContentLock.target_id == content_id, AiContentLock.lock_status == "locked")
        .one_or_none()
    )
    if lock is None:
        raise HTTPException(status_code=404, detail="lock not found")

    lock.lock_status = "unlocked"
    lock.unlocked_by = payload.unlocked_by
    lock.unlocked_at = datetime.utcnow()
    lock.unlock_reason = payload.unlock_reason
    db.commit()
    return {"content_id": content_id, "lock_status": lock.lock_status, "unlocked_by": lock.unlocked_by, "unlocked_at": lock.unlocked_at, "unlock_reason": lock.unlock_reason}


@admin_router.post("/admin-console/ai-content-conflicts/{application_id}/resolve")
def resolve_conflict(application_id: int, payload: AdminConflictResolveRequest, db: Session = Depends(get_db)):
    app = db.query(AiChangeApplication).filter(AiChangeApplication.id == application_id).one_or_none()
    if app is None:
        raise HTTPException(status_code=404, detail="application not found")

    resolution = AiConflictResolution(
        application_id=app.id,
        course_unique_key=app.course_unique_key,
        action=payload.action,
        target_public_content_id=payload.target_public_content_id,
        resolved_by=payload.resolved_by,
        resolve_reason=payload.reason,
    )
    db.add(resolution)

    if payload.action == "reject":
        app.status = "rejected"
    else:
        app.status = "approved"
    app.reviewed_by = payload.resolved_by
    app.reviewed_at = datetime.utcnow()
    app.review_comment = payload.reason

    db.commit()
    return {"success": True, "application_id": app.id, "status": app.status, "action": payload.action}
