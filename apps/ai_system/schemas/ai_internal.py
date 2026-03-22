from typing import List, Optional

from pydantic import BaseModel


class PreprocessRecordCreate(BaseModel):
    task_id: int
    file_id: int
    preprocess_status: str
    allow_ocr: bool = False
    reject_reason_code: Optional[str] = None
    reject_reason_text: Optional[str] = None
    preprocessed_object_id: Optional[int] = None
    debug_object_id: Optional[int] = None


class PageRouteDecisionCreate(BaseModel):
    task_id: int
    file_id: int
    preprocess_id: int
    page_type: str
    is_critical_page: bool = False
    critical_reason: Optional[str] = None
    layout_provider: Optional[str] = None
    ocr_provider_primary: Optional[str] = None
    ocr_provider_fallback: Optional[str] = None
    need_formula: bool = False
    need_handwriting: bool = False
    need_table: bool = False
    route_status: str = "decided"


class ProviderCallCreate(BaseModel):
    task_id: int
    file_id: Optional[int] = None
    stage_name: str
    provider_name: str
    api_name: str
    request_object_id: Optional[int] = None
    response_object_id: Optional[int] = None
    success_flag: bool = False


class LayoutAnalysisCreate(BaseModel):
    task_id: int
    file_id: int
    provider_call_id: int
    provider_name: str
    analysis_status: str
    raw_result_object_id: Optional[int] = None


class OcrResultCreate(BaseModel):
    task_id: int
    file_id: int
    provider_call_id: int
    result_type: str
    result_status: str
    raw_result_object_id: Optional[int] = None


class OcrContentCreate(BaseModel):
    ocr_result_id: int
    task_id: int
    file_id: int
    line_no: int
    content_type: str = "text"
    text_content: Optional[str] = None
    latex_content: Optional[str] = None


class SectionCreate(BaseModel):
    task_id: int
    level_no: int
    section_type: str
    title: str
    sort_no: int


class KnowledgeCreate(BaseModel):
    task_id: int
    section_id: int
    provider_call_id: int
    model_name: str
    result_status: str
    knowledge_point_name: str


class ExplanationCreate(BaseModel):
    task_id: int
    section_id: int
    provider_call_id: int
    model_name: str
    result_status: str
    content_object_id: Optional[int] = None


class ExerciseCreate(BaseModel):
    task_id: int
    section_id: int
    provider_call_id: int
    model_name: str
    result_status: str
    content_object_id: Optional[int] = None
    answer_object_id: Optional[int] = None


class ReviewCreate(BaseModel):
    task_id: int
    provider_call_id: int
    review_type: str
    model_name: str
    result_status: str
    review_decision: Optional[str] = None
