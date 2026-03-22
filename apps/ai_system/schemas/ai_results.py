from typing import List, Optional

from pydantic import BaseModel, Field


class KnowledgePointItem(BaseModel):
    knowledge_point_name: str
    importance_level: Optional[int] = None
    confidence_score: Optional[float] = None


class SectionResult(BaseModel):
    section_id: int
    title: str
    public_content_id: Optional[int] = None
    subject: Optional[str] = None
    grade: Optional[str] = None
    edition: Optional[str] = None
    unit: Optional[str] = None
    course_unique_key: Optional[str] = None
    course_content_object_id: Optional[int] = None
    course_content_text: Optional[str] = None
    knowledge_object_id: Optional[int] = None
    knowledge_text: Optional[str] = None
    english_words: List[str] = Field(default_factory=list)
    knowledge_points: List[KnowledgePointItem]
    explanation_object_id: Optional[int] = None
    explanation_text: Optional[str] = None
    exercise_object_id: Optional[int] = None
    exercise_text: Optional[str] = None
    answer_object_id: Optional[int] = None
    answer_text: Optional[str] = None
    review_decision: Optional[str] = None


class AiTextbookTaskResultsResponse(BaseModel):
    task_id: int
    sections: List[SectionResult]
