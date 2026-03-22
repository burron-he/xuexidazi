import json
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from apps.ai_system.core.database import SessionLocal
from apps.ai_system.models.ai_document_section import AiDocumentSection
from apps.ai_system.models.ai_exercise_result import AiExerciseResult
from apps.ai_system.models.ai_explanation_result import AiExplanationResult
from apps.ai_system.models.ai_knowledge_point_result import AiKnowledgePointResult
from apps.ai_system.models.ai_public_content import AiPublicContent
from apps.ai_system.models.ai_review_result import AiReviewResult
from apps.ai_system.models.ai_storage_object import AiStorageObject
from apps.ai_system.schemas.ai_results import AiTextbookTaskResultsResponse, KnowledgePointItem, SectionResult


router = APIRouter()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@router.get("/textbook-tasks/{task_id}/results", response_model=AiTextbookTaskResultsResponse)
def get_task_results(task_id: int, db: Session = Depends(get_db)):
    sections = (
        db.query(AiDocumentSection)
        .filter(AiDocumentSection.task_id == task_id)
        .order_by(AiDocumentSection.sort_no.asc())
        .all()
    )
    if not sections:
        raise HTTPException(status_code=404, detail="results not found")

    section_ids = [s.id for s in sections]
    knowledge_rows = (
        db.query(AiKnowledgePointResult)
        .filter(AiKnowledgePointResult.section_id.in_(section_ids))
        .order_by(AiKnowledgePointResult.section_id.asc(), AiKnowledgePointResult.id.desc())
        .all()
    )
    knowledge_map: dict[int, list[KnowledgePointItem]] = {}
    latest_knowledge_result_map: dict[int, AiKnowledgePointResult] = {}
    for k in knowledge_rows:
        if k.section_id not in latest_knowledge_result_map:
            latest_knowledge_result_map[k.section_id] = k
        if k.section_id in knowledge_map:
            continue
        knowledge_map.setdefault(k.section_id, []).append(
            KnowledgePointItem(
                knowledge_point_name=k.knowledge_point_name,
                importance_level=k.importance_level,
                confidence_score=float(k.confidence_score) if k.confidence_score is not None else None,
            )
        )

    explanation_map: dict[int, AiExplanationResult] = {}
    for e in (
        db.query(AiExplanationResult)
        .filter(AiExplanationResult.section_id.in_(section_ids))
        .order_by(AiExplanationResult.section_id.asc(), AiExplanationResult.id.desc())
        .all()
    ):
        if e.section_id in explanation_map:
            continue
        explanation_map[e.section_id] = e

    exercise_map: dict[int, AiExerciseResult] = {}
    for ex in (
        db.query(AiExerciseResult)
        .filter(AiExerciseResult.section_id.in_(section_ids))
        .order_by(AiExerciseResult.section_id.asc(), AiExerciseResult.id.desc())
        .all()
    ):
        if ex.section_id in exercise_map:
            continue
        exercise_map[ex.section_id] = ex

    review_map: dict[int, AiReviewResult] = {}
    for r in (
        db.query(AiReviewResult)
        .filter(AiReviewResult.section_id.in_(section_ids))
        .order_by(AiReviewResult.section_id.asc(), AiReviewResult.id.desc())
        .all()
    ):
        if r.section_id in review_map:
            continue
        review_map[r.section_id] = r

    object_cache: dict[int, Optional[AiStorageObject]] = {}
    text_cache: dict[int, Optional[str]] = {}
    json_cache: dict[int, dict] = {}
    public_content_by_triplet: dict[tuple[int, int, int], Optional[AiPublicContent]] = {}
    public_content_by_course_key: dict[str, Optional[AiPublicContent]] = {}
    public_content_by_meta: dict[tuple[Optional[str], Optional[str], Optional[str], Optional[str]], Optional[AiPublicContent]] = {}

    section_results: list[SectionResult] = []
    for s in sections:
        exp = explanation_map.get(s.id)
        ex = exercise_map.get(s.id)
        rv = review_map.get(s.id)
        explanation_text = read_object_text(db, exp.content_object_id, object_cache, text_cache) if exp else None
        exercise_text = read_object_text(db, ex.content_object_id, object_cache, text_cache) if ex else None
        answer_text = read_object_text(db, ex.answer_object_id, object_cache, text_cache) if ex else None
        public_content = None
        knowledge_latest = latest_knowledge_result_map.get(s.id)
        knowledge_raw_json = read_object_json(
            db,
            knowledge_latest.raw_result_object_id if knowledge_latest else None,
            object_cache,
            text_cache,
            json_cache,
        )
        if exp and ex:
            triplet = (exp.content_object_id, ex.content_object_id, ex.answer_object_id)
            if triplet not in public_content_by_triplet:
                public_content_by_triplet[triplet] = (
                    db.query(AiPublicContent)
                    .filter(
                        AiPublicContent.explanation_object_id == exp.content_object_id,
                        AiPublicContent.exercise_object_id == ex.content_object_id,
                        AiPublicContent.answer_object_id == ex.answer_object_id,
                    )
                    .order_by(AiPublicContent.id.desc())
                    .first()
                )
            public_content = public_content_by_triplet[triplet]
        if public_content is None:
            fallback_key = _build_course_unique_key_from_raw(knowledge_raw_json)
            if fallback_key:
                if fallback_key not in public_content_by_course_key:
                    public_content_by_course_key[fallback_key] = (
                        db.query(AiPublicContent)
                        .filter(AiPublicContent.course_unique_key == fallback_key)
                        .order_by(AiPublicContent.updated_at.desc(), AiPublicContent.id.desc())
                        .first()
                    )
                public_content = public_content_by_course_key[fallback_key]
            if public_content is None:
                meta_key = (
                    _read_raw_str(knowledge_raw_json, "subject"),
                    _read_raw_str(knowledge_raw_json, "grade"),
                    _read_raw_str(knowledge_raw_json, "edition"),
                    _read_raw_str(knowledge_raw_json, "unit"),
                )
                if meta_key not in public_content_by_meta:
                    public_content_by_meta[meta_key] = _match_public_content_by_meta(db, knowledge_raw_json)
                public_content = public_content_by_meta[meta_key]

        raw_subject = _read_raw_str(knowledge_raw_json, "subject")
        raw_grade = _read_raw_str(knowledge_raw_json, "grade")
        raw_edition = _read_raw_str(knowledge_raw_json, "edition")
        raw_unit = _read_raw_str(knowledge_raw_json, "unit")
        english_words = _read_english_words(knowledge_latest, knowledge_raw_json)
        raw_course_key = _build_course_unique_key_from_raw(knowledge_raw_json)
        course_content_text = read_object_text(db, public_content.content_object_id, object_cache, text_cache) if public_content else None
        knowledge_text = read_object_text(db, public_content.knowledge_object_id, object_cache, text_cache) if public_content else None
        section_results.append(
            SectionResult(
                section_id=s.id,
                title=s.title,
                public_content_id=public_content.id if public_content else None,
                subject=public_content.subject if public_content and public_content.subject else raw_subject,
                grade=public_content.grade if public_content and public_content.grade else raw_grade,
                edition=public_content.edition if public_content and public_content.edition else raw_edition,
                unit=public_content.unit if public_content and public_content.unit else raw_unit,
                course_unique_key=public_content.course_unique_key if public_content and public_content.course_unique_key else raw_course_key,
                course_content_object_id=public_content.content_object_id if public_content else None,
                course_content_text=course_content_text,
                knowledge_object_id=public_content.knowledge_object_id if public_content else None,
                knowledge_text=knowledge_text,
                english_words=english_words,
                knowledge_points=knowledge_map.get(s.id, []),
                explanation_object_id=exp.content_object_id if exp else None,
                explanation_text=explanation_text,
                exercise_object_id=ex.content_object_id if ex else None,
                exercise_text=exercise_text,
                answer_object_id=ex.answer_object_id if ex else None,
                answer_text=answer_text,
                review_decision=rv.review_decision if rv else None,
            )
        )

    return AiTextbookTaskResultsResponse(task_id=task_id, sections=section_results)


def read_object_text(
    db: Session,
    object_id: Optional[int],
    object_cache: Optional[dict[int, Optional[AiStorageObject]]] = None,
    text_cache: Optional[dict[int, Optional[str]]] = None,
) -> Optional[str]:
    if object_id is None:
        return None
    if text_cache is not None and object_id in text_cache:
        return text_cache[object_id]
    obj = object_cache.get(object_id) if object_cache is not None else None
    if object_cache is None or object_id not in object_cache:
        obj = db.query(AiStorageObject).filter(AiStorageObject.id == object_id).one_or_none()
        if object_cache is not None:
            object_cache[object_id] = obj
    if obj is None:
        if text_cache is not None:
            text_cache[object_id] = None
        return None
    path = Path(obj.object_key)
    if obj.storage_provider == "local_fs" and path.exists():
        text = path.read_text(encoding="utf-8")
        if text_cache is not None:
            text_cache[object_id] = text
        return text
    if text_cache is not None:
        text_cache[object_id] = None
    return None


def read_object_json(
    db: Session,
    object_id: Optional[int],
    object_cache: Optional[dict[int, Optional[AiStorageObject]]] = None,
    text_cache: Optional[dict[int, Optional[str]]] = None,
    json_cache: Optional[dict[int, dict]] = None,
) -> dict:
    if object_id is None:
        return {}
    if json_cache is not None and object_id in json_cache:
        return json_cache[object_id]
    text = read_object_text(db, object_id, object_cache, text_cache)
    if not text:
        if json_cache is not None:
            json_cache[object_id] = {}
        return {}
    try:
        data = json.loads(text)
        result = data if isinstance(data, dict) else {}
        if json_cache is not None:
            json_cache[object_id] = result
        return result
    except json.JSONDecodeError:
        if json_cache is not None:
            json_cache[object_id] = {}
        return {}


def _read_raw_str(payload: dict, key: str) -> Optional[str]:
    value = payload.get(key) if isinstance(payload, dict) else None
    if value is None:
        return None
    s = str(value).strip()
    return s or None


def _build_course_unique_key_from_raw(payload: dict) -> Optional[str]:
    if not isinstance(payload, dict):
        return None
    existing = _read_raw_str(payload, "course_unique_key")
    if existing:
        return existing
    parts = [
        _read_raw_str(payload, "subject"),
        _read_raw_str(payload, "grade"),
        _read_raw_str(payload, "edition"),
        _read_raw_str(payload, "unit"),
    ]
    if not any(parts):
        return None
    return "/".join([p or "-" for p in parts])


def _match_public_content_by_meta(db: Session, payload: dict) -> Optional[AiPublicContent]:
    if not isinstance(payload, dict):
        return None
    subject = _read_raw_str(payload, "subject")
    grade = _read_raw_str(payload, "grade")
    edition = _read_raw_str(payload, "edition")
    unit = _read_raw_str(payload, "unit")
    if not any([subject, grade, edition, unit]):
        return None

    query = db.query(AiPublicContent)
    if subject:
        query = query.filter(AiPublicContent.subject == subject)
    if grade:
        query = query.filter(AiPublicContent.grade == grade)
    if edition:
        query = query.filter(AiPublicContent.edition == edition)
    if unit:
        query = query.filter(AiPublicContent.unit == unit)
    return query.order_by(AiPublicContent.updated_at.desc(), AiPublicContent.id.desc()).first()


def _read_english_words(row: Optional[AiKnowledgePointResult], payload: dict) -> list[str]:
    if row and row.english_words_json:
        try:
            parsed = json.loads(row.english_words_json)
            if isinstance(parsed, list):
                return [str(x).strip() for x in parsed if str(x).strip()]
        except json.JSONDecodeError:
            pass
    raw_words = payload.get("english_words") if isinstance(payload, dict) else None
    if isinstance(raw_words, list):
        return [str(x).strip() for x in raw_words if str(x).strip()]
    return []
