from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from apps.ai_system.core.config import settings
from apps.ai_system.core.provider_config import load_provider_config
from apps.ai_system.models.ai_document_file import AiDocumentFile
from apps.ai_system.models.ai_document_section import AiDocumentSection
from apps.ai_system.models.ai_document_task import AiDocumentTask
from apps.ai_system.models.ai_api_stage_timing import AiApiStageTiming
from apps.ai_system.models.ai_exercise_result import AiExerciseResult
from apps.ai_system.models.ai_explanation_result import AiExplanationResult
from apps.ai_system.models.ai_knowledge_point_result import AiKnowledgePointResult
from apps.ai_system.models.ai_layout_analysis_result import AiLayoutAnalysisResult
from apps.ai_system.models.ai_layout_block import AiLayoutBlock
from apps.ai_system.models.ai_ocr_content import AiOcrContent
from apps.ai_system.models.ai_ocr_result import AiOcrResult
from apps.ai_system.models.ai_generation_gate_alert import AiGenerationGateAlert
from apps.ai_system.models.ai_page_route_decision import AiPageRouteDecision
from apps.ai_system.models.ai_pipeline_event_log import AiPipelineEventLog
from apps.ai_system.models.ai_preprocess_record import AiPreprocessRecord
from apps.ai_system.models.ai_provider_call_log import AiProviderCallLog
from apps.ai_system.models.ai_public_content import AiPublicContent
from apps.ai_system.models.ai_public_content_version import AiPublicContentVersion
from apps.ai_system.models.ai_retry_control import AiRetryControl
from apps.ai_system.models.ai_review_result import AiReviewResult
from apps.ai_system.models.ai_storage_object import AiStorageObject
from apps.ai_system.models.ai_content_gate_rule import AiContentGateRule
from apps.ai_system.providers import BaiduOcrClient, DeepSeekClient, QwenClient


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


@dataclass
class RunOptions:
    force_preprocess_reject_file_ids: list[int] = field(default_factory=list)
    force_review_decision: str | None = None
    force_review_type: str | None = None
    force_rollback_target: str | None = None


class AiPipelineService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.baidu_client: BaiduOcrClient | None = None
        self.qwen_client: QwenClient | None = None
        self.deepseek_client: DeepSeekClient | None = None
        try:
            self.provider_config = load_provider_config()
            baidu = self.provider_config.baidu_ocr
            qwen = self.provider_config.aliyun_llm
            deepseek = self.provider_config.deepseek
            if baidu.get("api_key") and baidu.get("secret_key"):
                self.baidu_client = BaiduOcrClient(
                    api_key=baidu["api_key"],
                    secret_key=baidu["secret_key"],
                )
            if qwen.get("api_key"):
                self.qwen_client = QwenClient(api_key=qwen["api_key"])
            if deepseek.get("api_key"):
                self.deepseek_client = DeepSeekClient(api_key=deepseek["api_key"])
        except FileNotFoundError:
            self.provider_config = None
        self.content_gate_rules = self._load_content_gate_rules()
        self._content_gate_rule_table_available: bool | None = None

    def run_task(self, task_id: int, options: RunOptions | None = None) -> dict[str, Any]:
        opts = options or RunOptions()
        task = self._get_task(task_id)
        files = self._get_task_files(task.id)
        if not files:
            raise ValueError("task has no files")
        try:
            task.current_status = "preprocessing"
            task.preprocess_status = "running"
            task.started_at = task.started_at or _utcnow()
            self._event(task.id, "preprocess", "start", "running", "preprocess started")
            self.db.flush()

            rejected = self._run_preprocess(task, files, opts.force_preprocess_reject_file_ids)
            if rejected:
                task.current_status = "preprocess_rejected"
                task.preprocess_status = "rejected"
                task.final_status = "failed"
                task.fail_stage = "preprocess"
                task.fail_code = "AI_PREPROCESS_REJECTED"
                task.fail_reason = "critical page rejected"
                task.finished_at = _utcnow()
                self._event(task.id, "preprocess", "finish", "failed", "critical page rejected")
                self.db.commit()
                return self._build_summary(task)

            task.preprocess_status = "completed"
            self._event(task.id, "preprocess", "finish", "success", "preprocess completed")

            task.current_status = "ocr_running"
            task.ocr_status = "running"
            self._event(task.id, "ocr", "start", "running", "ocr started")
            sections: list[AiDocumentSection] = self._run_ocr_and_struct(task, files)
            task.ocr_status = "completed"
            task.struct_status = "completed"
            self._event(task.id, "ocr", "finish", "success", "ocr completed")
            self._event(task.id, "struct", "finish", "success", "struct completed")

            task.current_status = "content_gate_running"
            self._event(task.id, "content_gate", "start", "running", "content gate started")
            gate = self._run_content_gate(task, files)
            if not gate.get("pass", False):
                task.current_status = "failed"
                task.llm_status = "failed"
                task.final_status = "failed"
                task.fail_stage = "content_gate"
                task.fail_code = "AI_UNSUPPORTED_IMAGE"
                task.fail_reason = str(gate.get("reason") or "上传的图片不符合本平台，请上传教育相关图片")[:500]
                task.finished_at = _utcnow()
                self._event(task.id, "content_gate", "finish", "failed", task.fail_reason)
                self.db.commit()
                return self._build_summary(task)
            self._event(task.id, "content_gate", "finish", "success", "content gate passed")

            task.current_status = "llm_running"
            task.llm_status = "running"
            self._event(task.id, "llm", "start", "running", "llm started")
            outputs = self._run_generation(task, sections, gate, files)
            task.llm_status = "completed"
            self._event(task.id, "llm", "finish", "success", "llm completed")

            task.current_status = "review_running"
            task.review_status = "running"
            self._event(task.id, "review", "start", "running", "review started")
            review_result = self._run_review(task, outputs, opts)
            self._event(task.id, "review", "finish", "success", f"review decision={review_result.review_decision}")

            if review_result.review_decision in {"fail_regenerate", "fail_rollback"}:
                self._event(task.id, "regenerate", "start", "running", "single regenerate after review fail")
                try:
                    self._run_generation(task, sections, gate, files)
                    review_result.process_status = "single_retry_done"
                    self._event(task.id, "regenerate", "finish", "success", "single regenerate done")
                except Exception as regen_exc:  # noqa: BLE001
                    task.current_status = "failed"
                    task.review_status = "failed"
                    task.final_status = "failed"
                    task.fail_stage = "review"
                    task.fail_code = "AI_REVIEW_REGENERATE_FAILED"
                    task.fail_reason = str(regen_exc)[:500]
                    task.finished_at = _utcnow()
                    self.db.commit()
                    return self._build_summary(task)

            task.current_status = "completed"
            task.review_status = "completed"
            task.final_status = "completed"
            task.fail_stage = None
            task.fail_code = None
            task.fail_reason = None
            task.finished_at = _utcnow()
            self.db.commit()
            return self._build_summary(task)
        except Exception as exc:  # noqa: BLE001
            if isinstance(exc, ValueError):
                raise
            self.db.rollback()
            fail_task = self._get_task(task_id)
            fail_stage = self._derive_fail_stage(fail_task.current_status)
            fail_task.current_status = "failed"
            fail_task.final_status = "failed"
            fail_task.fail_stage = fail_stage
            fail_task.fail_code = "AI_UNEXPECTED_EXCEPTION"
            fail_task.fail_reason = str(exc)[:500]
            fail_task.finished_at = _utcnow()
            self.db.commit()
            raise

    def apply_review_rollback(self, review_result_id: int) -> dict[str, Any]:
        review = (
            self.db.query(AiReviewResult)
            .filter(AiReviewResult.id == review_result_id)
            .one_or_none()
        )
        if review is None:
            raise ValueError("review result not found")
        if review.section_id is None:
            raise ValueError("review result missing section_id")

        module_name = review.rollback_target or self._default_target_for_review_type(review.review_type)
        control = self._ensure_retry_control(review.task_id, review.section_id, module_name)
        if not control.allow_retry or control.current_retry_count >= control.max_retry_count:
            control.allow_retry = False
            review.process_status = "retry_exceeded"
            self._event(
                review.task_id,
                "rollback",
                "retry",
                "failed",
                f"retry exceeded module={module_name}",
                related_table_name="retry_control",
                related_record_id=control.id,
            )
            self.db.commit()
            return {"status": "retry_exceeded", "module_name": module_name}

        control.current_retry_count += 1
        control.last_review_decision = review.review_decision
        control.last_rollback_target = module_name
        control.last_retry_reason = f"review_id={review.id}"
        control.allow_retry = control.current_retry_count < control.max_retry_count
        review.process_status = "rollback_triggered"

        if module_name == "knowledge":
            self._regenerate_knowledge_chain(review.task_id, review.section_id)
        elif module_name == "explanation":
            self._regenerate_explanation(review.task_id, review.section_id)
        elif module_name == "exercise":
            self._regenerate_exercise(review.task_id, review.section_id)
        else:
            raise ValueError(f"unsupported rollback target: {module_name}")

        self._event(
            review.task_id,
            "rollback",
            "finish",
            "success",
            f"rollback applied module={module_name}",
            related_table_name="review_result",
            related_record_id=review.id,
        )
        self.db.commit()
        return {
            "status": "applied",
            "module_name": module_name,
            "current_retry_count": control.current_retry_count,
            "max_retry_count": control.max_retry_count,
            "allow_retry": control.allow_retry,
        }

    def list_events(self, task_id: int, limit: int = 100) -> list[dict[str, Any]]:
        rows = (
            self.db.query(AiPipelineEventLog)
            .filter(AiPipelineEventLog.task_id == task_id)
            .order_by(AiPipelineEventLog.id.desc())
            .limit(limit)
            .all()
        )
        return [
            {
                "id": r.id,
                "stage_name": r.stage_name,
                "event_type": r.event_type,
                "event_status": r.event_status,
                "message": r.message,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in rows
        ]

    def _get_task(self, task_id: int) -> AiDocumentTask:
        task = self.db.query(AiDocumentTask).filter(AiDocumentTask.id == task_id).one_or_none()
        if task is None:
            raise ValueError("task not found")
        return task

    def _get_task_files(self, task_id: int) -> list[AiDocumentFile]:
        return (
            self.db.query(AiDocumentFile)
            .filter(AiDocumentFile.task_id == task_id)
            .order_by(AiDocumentFile.page_no.asc())
            .all()
        )

    def _run_preprocess(self, task: AiDocumentTask, files: list[AiDocumentFile], reject_file_ids: list[int]) -> bool:
        rejected = False
        reject_ids = set(reject_file_ids)
        for f in files:
            force_reject = f.id in reject_ids
            status = "rejected" if force_reject else "passed"
            allow_ocr = not force_reject
            orientation_detail: dict[str, Any] = {}
            preprocessed_object_id: int | None = None
            if allow_ocr:
                raw_image = self._read_image_bytes(f)
                normalized_image, orientation_detail = self._auto_orient_image_bytes(raw_image)
                if normalized_image:
                    preprocessed_obj = self._create_preprocess_image_object(
                        task_no=task.task_no,
                        file_no=f.file_no,
                        image_bytes=normalized_image,
                    )
                    preprocessed_object_id = preprocessed_obj.id
            preprocess = AiPreprocessRecord(
                task_id=task.id,
                file_id=f.id,
                preprocess_status=status,
                allow_ocr=allow_ocr,
                quality_score=Decimal("0.95") if allow_ocr else Decimal("0.30"),
                reject_reason_code=None if allow_ocr else "too_blurry",
                reject_reason_text=None if allow_ocr else "图片模糊，关键页不可识别",
                preprocessed_object_id=preprocessed_object_id,
                detail_json=orientation_detail if orientation_detail else None,
            )
            self.db.add(preprocess)
            self.db.flush()

            self._event(
                task.id,
                "preprocess",
                "finish",
                "success" if allow_ocr else "failed",
                f"file={f.id} status={status}",
                file_id=f.id,
                related_table_name="preprocess_record",
                related_record_id=preprocess.id,
            )
            if f.page_no == 1 and force_reject:
                rejected = True
        return rejected

    def _run_ocr_and_struct(self, task: AiDocumentTask, files: list[AiDocumentFile]) -> list[AiDocumentSection]:
        merged_lines: list[str] = []
        for f in files:
            preprocess = (
                self.db.query(AiPreprocessRecord)
                .filter(AiPreprocessRecord.file_id == f.id)
                .order_by(AiPreprocessRecord.id.desc())
                .first()
            )
            if preprocess is None or not preprocess.allow_ocr:
                continue
            route = AiPageRouteDecision(
                task_id=task.id,
                file_id=f.id,
                preprocess_id=preprocess.id,
                page_type="textbook",
                is_critical_page=f.page_no == 1,
                critical_reason="first_page",
                layout_provider="baidu",
                ocr_provider_primary="baidu",
                ocr_provider_fallback="aliyun",
                route_status="decided",
            )
            self.db.add(route)
            self.db.flush()

            image_bytes = self._read_image_bytes_from_preprocess(preprocess, f)
            ocr_lines: list[str] = []
            ocr_provider = "baidu"
            ocr_error: str | None = None

            start = time.perf_counter()
            if image_bytes and self.baidu_client is not None:
                try:
                    baidu_data = self.baidu_client.recognize_general_text(image_bytes)
                    baidu_endpoint = baidu_data.get("_ocr_endpoint", "unknown")
                    ocr_lines = [item.get("words", "").strip() for item in baidu_data.get("words_result", []) if item.get("words")]
                    self._record_api_timing(
                        task_id=task.id,
                        file_id=f.id,
                        section_id=None,
                        stage_name="ocr",
                        process_name="OCR阶段",
                        provider_name="baidu",
                        interface_name=f"baidu.ocr.{baidu_endpoint}",
                        model_name=None,
                        latency_ms=int((time.perf_counter() - start) * 1000),
                        success_flag=True,
                        http_status=200,
                    )
                    if ocr_lines and self._ocr_text_quality_low(ocr_lines):
                        ocr_lines = self._retry_baidu_ocr_with_rotation(task, f, image_bytes, ocr_lines)
                except Exception as exc:  # noqa: BLE001
                    ocr_error = str(exc)
                    self._record_api_timing(
                        task_id=task.id,
                        file_id=f.id,
                        section_id=None,
                        stage_name="ocr",
                        process_name="OCR阶段",
                        provider_name="baidu",
                        interface_name="baidu.ocr.auto",
                        model_name=None,
                        latency_ms=int((time.perf_counter() - start) * 1000),
                        success_flag=False,
                        http_status=500,
                        error_message=ocr_error,
                    )
            else:
                ocr_error = "baidu client unavailable or image missing"

            if not ocr_lines and image_bytes and self.qwen_client is not None:
                ocr_provider = "aliyun_qwen_vl"
                start_fallback = time.perf_counter()
                try:
                    fallback_text = self.qwen_client.vision_ocr(image_bytes)
                    ocr_lines = [line.strip() for line in fallback_text.splitlines() if line.strip()]
                    self._record_api_timing(
                        task_id=task.id,
                        file_id=f.id,
                        section_id=None,
                        stage_name="ocr",
                        process_name="OCR阶段",
                        provider_name="aliyun",
                        interface_name="dashscope.chat.completions",
                        model_name="qwen-vl-max-latest",
                        latency_ms=int((time.perf_counter() - start_fallback) * 1000),
                        success_flag=True,
                        http_status=200,
                    )
                except Exception as exc:  # noqa: BLE001
                    ocr_error = f"{ocr_error}; fallback={exc}" if ocr_error else str(exc)
                    self._record_api_timing(
                        task_id=task.id,
                        file_id=f.id,
                        section_id=None,
                        stage_name="ocr",
                        process_name="OCR阶段",
                        provider_name="aliyun",
                        interface_name="dashscope.chat.completions",
                        model_name="qwen-vl-max-latest",
                        latency_ms=int((time.perf_counter() - start_fallback) * 1000),
                        success_flag=False,
                        http_status=500,
                        error_message=str(exc),
                    )

            elapsed = int((time.perf_counter() - start) * 1000)

            layout_call = self._provider_call(
                task.id,
                f.id,
                "layout",
                "baidu" if ocr_provider == "baidu" else "aliyun",
                "doc-parser",
                success_flag=bool(ocr_lines),
                latency_ms=elapsed,
                error_message=ocr_error,
            )
            layout_result = AiLayoutAnalysisResult(
                task_id=task.id,
                file_id=f.id,
                provider_call_id=layout_call.id,
                provider_name="baidu" if ocr_provider == "baidu" else "aliyun",
                analysis_status="completed" if ocr_lines else "failed",
                page_width=f.width,
                page_height=f.height,
                confidence_score=Decimal("0.95") if ocr_lines else Decimal("0.20"),
            )
            self.db.add(layout_result)
            self.db.flush()

            block = AiLayoutBlock(
                layout_result_id=layout_result.id,
                task_id=task.id,
                file_id=f.id,
                block_no=1,
                block_type="text",
                bbox_json={"x": 0, "y": 0, "w": 100, "h": 40},
                reading_order_no=1,
                content_preview=(ocr_lines[0][:500] if ocr_lines else "识别失败"),
                confidence_score=Decimal("0.95") if ocr_lines else Decimal("0.20"),
            )
            self.db.add(block)
            self.db.flush()

            ocr_call = self._provider_call(
                task.id,
                f.id,
                "ocr",
                "baidu" if ocr_provider == "baidu" else "aliyun",
                "ocr-general" if ocr_provider == "baidu" else "qwen-vl-max-latest",
                success_flag=bool(ocr_lines),
                latency_ms=elapsed,
                error_message=ocr_error,
            )
            ocr_result = AiOcrResult(
                task_id=task.id,
                file_id=f.id,
                provider_call_id=ocr_call.id,
                result_type="text",
                result_status="completed" if ocr_lines else "failed",
                confidence_score=Decimal("0.94") if ocr_lines else Decimal("0.20"),
            )
            self.db.add(ocr_result)
            self.db.flush()

            if not ocr_lines:
                ocr_lines = [f"第{f.page_no}页识别失败"]
            for i, line in enumerate(ocr_lines[:200], start=1):
                ocr_content = AiOcrContent(
                    ocr_result_id=ocr_result.id,
                    task_id=task.id,
                    file_id=f.id,
                    line_no=i,
                    content_type="text",
                    text_content=line,
                )
                self.db.add(ocr_content)
            self.db.flush()
            merged_lines.extend(ocr_lines)

        existing = (
            self.db.query(AiDocumentSection)
            .filter(AiDocumentSection.task_id == task.id)
            .order_by(AiDocumentSection.sort_no.asc())
            .all()
        )
        if existing:
            return existing

        section = AiDocumentSection(
            task_id=task.id,
            level_no=1,
            section_type="section",
            title=(merged_lines[0][:100] if merged_lines else "默认章节"),
            sort_no=1,
            confidence_score=Decimal("0.90"),
        )
        self.db.add(section)
        self.db.flush()
        return [section]

    def _run_generation(
        self,
        task: AiDocumentTask,
        sections: list[AiDocumentSection],
        gate_result: dict[str, Any] | None = None,
        files: list[AiDocumentFile] | None = None,
    ) -> dict[int, dict[str, Any]]:
        if self.qwen_client is None:
            raise RuntimeError("qwen client unavailable")
        raw_task_text = self._load_compact_ocr_text(task.id, max_chars=12000)
        task_text = self._build_compact_task_text(raw_task_text, max_chars=3200)
        result: dict[int, dict[str, Any]] = {}
        content_tags = list((gate_result or {}).get("tags") or [])
        subject_hint = str((gate_result or {}).get("subject_hint") or "").strip().lower()
        if subject_hint != "unknown" and self._subject_text_quality_low(task_text, subject_hint):
            boosted_text = self._run_subject_ocr_boost(task, files or [], subject_hint)
            if boosted_text:
                raw_task_text = f"{raw_task_text}\n{boosted_text}"[:12000]
                task_text = self._build_compact_task_text(raw_task_text, max_chars=3200)
        is_english_context = "english" in content_tags
        for section in sections:
            knowledge_name = "核心知识点"
            knowledge_importance = 3
            knowledge_confidence = Decimal("0.50")
            knowledge_raw: dict[str, Any] = {}
            explanation_text = "暂无讲解内容"
            explanation_raw: dict[str, Any] = {}
            exercise_text = "暂无练习内容"
            answer_text = "暂无答案内容"
            exercise_raw: dict[str, Any] = {}
            explanation_quality_score = Decimal("0.50")
            exercise_quality_score = Decimal("0.50")
            explanation_acceptable = False
            exercise_acceptable = False
            subject: str | None = None
            grade: str | None = None
            edition: str | None = None
            unit: str | None = None
            english_words: list[str] = []
            selected_generation_model = "qwen-plus"
            generation_call = self._provider_call(
                task.id,
                None,
                "generation",
                "qwen",
                "qwen-plus",
                success_flag=bool(self.qwen_client is not None),
                latency_ms=0,
            )

            generation_prompt = (
                "你是中小学教材教辅内容生成器。"
                "前提：content_gate 已通过，输入内容已判定为平台支持的教育场景。"
                "请严格输出JSON，字段为："
                '{"supported":true,"unsupported_reason":"",'
                '"subject":"","grade":"","edition":"","unit":"",'
                '"knowledge_point_name":"","importance_level":1-5,"confidence_score":0-1,'
                '"explanation_text":"","exercise":"","answer":"","explanation_quality_score":0-1,'
                '"exercise_quality_score":0-1,"explanation_acceptable":true|false,"exercise_acceptable":true|false,'
                '"english_words":[]}.'
                "要求："
                "A) 本次禁止返回supported=false，必须返回supported=true并生成完整教学内容；"
                "unsupported_reason固定为空字符串；"
                "0) knowledge_point_name 只输出1条核心知识点；"
                "1) explanation_text 仅输出讲解正文，不允许出现“当然可以/我可以/下面我来”等客套话；"
                "2) explanation_text 字数控制在100到2000字；"
                "3) exercise 输出2道题，题干简洁、答案明确；"
                "4) answer 仅输出对应答案；"
                "5) 全部内容必须与教材内容一致，不要编造；"
                "6) 严禁输出依赖图片才能作答的题目（如“看图”“看图说话”“根据图片”“图中”），"
                "题目必须在纯文本条件下可独立作答。"
                "7) english_words字段：如果学科是英语，输出单词数组。"
                "若能明确定位到具体单元，尽量提取该单元核心单词；"
                "若无法定位单元，生成50个与OCR知识点高度相关的英语单词。"
                "若非英语学科，english_words返回空数组。"
                f"8) content_gate标签：{','.join(content_tags) if content_tags else 'none'}。"
                f"9) subject_hint={subject_hint or 'none'}。subject必须与subject_hint一致，不得输出其他学科。"
                "10) 若subject_hint=english，则english_words不少于20个；非英语学科english_words返回空数组。"
                f"\n\n教材内容：\n{task_text}"
            )
            start_generation = time.perf_counter()
            try:
                merged_json = self.qwen_client.generate_json(
                    prompt=generation_prompt,
                    model="qwen-plus",
                    max_tokens=1000,
                    temperature=0.2,
                )
                generation_latency = int((time.perf_counter() - start_generation) * 1000)
                knowledge_raw = merged_json
                explanation_raw = merged_json
                exercise_raw = merged_json
                supported = bool(merged_json.get("supported", True))
                if not supported:
                    reason = self._normalize_text_field(merged_json.get("unsupported_reason")) or "generation returned supported=false"
                    alert_raw_obj = self._create_result_object(
                        task.task_no,
                        "generation-gate-alert",
                        f"section-{section.id}.json",
                        content=json.dumps(merged_json, ensure_ascii=False, indent=2),
                        content_type="application/json",
                    )
                    alert_id = self._record_generation_gate_alert(
                        task_id=task.id,
                        section_id=section.id,
                        model_name="qwen-plus",
                        unsupported_reason=reason,
                        raw_result_object_id=alert_raw_obj.id,
                        ocr_excerpt=task_text[:1500],
                        unsupported_confidence=merged_json.get("confidence_score"),
                    )
                    self._event(
                        task.id,
                        "generation_gate",
                        "warning",
                        "warning",
                        f"supported=false, continue with original_result: {reason[:200]}",
                        related_table_name="generation_gate_alert",
                        related_record_id=alert_id,
                    )
                subject = self._normalize_text_field(merged_json.get("subject"))
                grade = self._normalize_text_field(merged_json.get("grade"))
                edition = self._normalize_text_field(merged_json.get("edition"))
                unit = self._normalize_text_field(merged_json.get("unit"))
                english_words = self._normalize_english_words(merged_json.get("english_words"), is_english_context)
                knowledge_name = (merged_json.get("knowledge_point_name") or knowledge_name).strip()
                knowledge_importance = self._safe_importance(
                    merged_json.get("importance_level"),
                    default=knowledge_importance,
                )
                knowledge_confidence = self._safe_confidence(
                    merged_json.get("confidence_score"),
                    default=knowledge_confidence,
                )
                explanation_text = self._sanitize_explanation_text(
                    (merged_json.get("explanation_text") or explanation_text).strip()
                )
                exercise_text = (merged_json.get("exercise") or exercise_text).strip()
                answer_text = (merged_json.get("answer") or answer_text).strip()
                explanation_quality_score = self._safe_confidence(
                    merged_json.get("explanation_quality_score"),
                    default=Decimal("0.50"),
                )
                exercise_quality_score = self._safe_confidence(
                    merged_json.get("exercise_quality_score"),
                    default=Decimal("0.50"),
                )
                explanation_acceptable = bool(merged_json.get("explanation_acceptable", False))
                exercise_acceptable = bool(merged_json.get("exercise_acceptable", False))
                need_subject_retry = self._need_generation_retry(subject_hint, subject, english_words)
                if need_subject_retry:
                    retry_prompt = (
                        generation_prompt
                        + "\n\n【强制纠偏】请严格遵守："
                        + "subject必须与subject_hint一致。若subject_hint=english，subject只能输出“英语”，english_words至少20个；非英语学科english_words必须为空数组。"
                    )
                    start_retry = time.perf_counter()
                    try:
                        retry_json = self.qwen_client.generate_json(
                            prompt=retry_prompt,
                            model="qwen-plus",
                            max_tokens=1000,
                            temperature=0.1,
                        )
                        retry_latency = int((time.perf_counter() - start_retry) * 1000)
                        self._record_api_timing(
                            task_id=task.id,
                            file_id=None,
                            section_id=section.id,
                            stage_name="generation",
                            process_name="内容生成阶段(学科一致性重试)",
                            provider_name="aliyun",
                            interface_name="dashscope.chat.completions",
                            model_name="qwen-plus",
                            latency_ms=retry_latency,
                            success_flag=True,
                            http_status=200,
                        )
                        merged_json = retry_json
                        knowledge_raw = merged_json
                        explanation_raw = merged_json
                        exercise_raw = merged_json
                        subject = self._normalize_text_field(merged_json.get("subject"))
                        grade = self._normalize_text_field(merged_json.get("grade"))
                        edition = self._normalize_text_field(merged_json.get("edition"))
                        unit = self._normalize_text_field(merged_json.get("unit"))
                        english_words = self._normalize_english_words(merged_json.get("english_words"), is_english_context)
                        knowledge_name = (merged_json.get("knowledge_point_name") or knowledge_name).strip()
                        knowledge_importance = self._safe_importance(
                            merged_json.get("importance_level"),
                            default=knowledge_importance,
                        )
                        knowledge_confidence = self._safe_confidence(
                            merged_json.get("confidence_score"),
                            default=knowledge_confidence,
                        )
                        explanation_text = self._sanitize_explanation_text(
                            (merged_json.get("explanation_text") or explanation_text).strip()
                        )
                        exercise_text = (merged_json.get("exercise") or exercise_text).strip()
                        answer_text = (merged_json.get("answer") or answer_text).strip()
                        explanation_quality_score = self._safe_confidence(
                            merged_json.get("explanation_quality_score"),
                            default=Decimal("0.50"),
                        )
                        exercise_quality_score = self._safe_confidence(
                            merged_json.get("exercise_quality_score"),
                            default=Decimal("0.50"),
                        )
                        explanation_acceptable = bool(merged_json.get("explanation_acceptable", False))
                        exercise_acceptable = bool(merged_json.get("exercise_acceptable", False))
                    except Exception as retry_exc:  # noqa: BLE001
                        self._record_api_timing(
                            task_id=task.id,
                            file_id=None,
                            section_id=section.id,
                            stage_name="generation",
                            process_name="内容生成阶段(学科一致性重试)",
                            provider_name="aliyun",
                            interface_name="dashscope.chat.completions",
                            model_name="qwen-plus",
                            latency_ms=int((time.perf_counter() - start_retry) * 1000),
                            success_flag=False,
                            http_status=500,
                            error_message=str(retry_exc),
                        )
                if len(explanation_text) < 100 or len(explanation_text) > 2000:
                    explanation_acceptable = False
                self._record_api_timing(
                    task_id=task.id,
                    file_id=None,
                    section_id=section.id,
                    stage_name="generation",
                    process_name="内容生成阶段(讲解+练习+答案)",
                    provider_name="aliyun",
                    interface_name="dashscope.chat.completions",
                    model_name="qwen-plus",
                    latency_ms=generation_latency,
                    success_flag=True,
                    http_status=200,
                )
                generation_call.latency_ms = generation_latency
                generation_call.success_flag = True
                generation_call.http_status = 200
            except Exception as exc:  # noqa: BLE001
                generation_latency = int((time.perf_counter() - start_generation) * 1000)
                self._record_api_timing(
                    task_id=task.id,
                    file_id=None,
                    section_id=section.id,
                    stage_name="generation",
                    process_name="内容生成阶段(讲解+练习+答案)",
                    provider_name="aliyun",
                    interface_name="dashscope.chat.completions",
                    model_name="qwen-plus",
                    latency_ms=generation_latency,
                    success_flag=False,
                    http_status=500,
                    error_message=str(exc),
                )
                generation_call.latency_ms = generation_latency
                generation_call.success_flag = False
                generation_call.http_status = 500
                generation_call.error_message = str(exc)
                raise RuntimeError(f"generation failed for section={section.id}: {exc}") from exc

            infer_subject, infer_grade, infer_edition, infer_unit = self._infer_course_meta(
                raw_task_text,
                section.title,
            )
            subject = subject or infer_subject
            grade = grade or infer_grade
            edition = edition or infer_edition
            unit = unit or infer_unit
            if is_english_context and not english_words:
                english_words = self._fallback_generate_words(raw_task_text, size=50)

            course_content_obj = self._create_result_object(
                task.task_no,
                "course-content",
                f"section-{section.id}.md",
                content=raw_task_text,
            )
            knowledge_text = knowledge_name
            if knowledge_raw:
                knowledge_text = json.dumps(knowledge_raw, ensure_ascii=False, indent=2)
            knowledge_text_obj = self._create_result_object(
                task.task_no,
                "knowledge",
                f"section-{section.id}.md",
                content=knowledge_text,
            )

            knowledge_raw_obj = self._create_result_object(
                task.task_no,
                "knowledge-raw",
                f"section-{section.id}.json",
                content=json.dumps(
                    knowledge_raw
                    or {
                        "knowledge_point_name": knowledge_name,
                        "importance_level": knowledge_importance,
                        "confidence_score": float(knowledge_confidence),
                    },
                    ensure_ascii=False,
                    indent=2,
                ),
                content_type="application/json",
            )
            knowledge_result = AiKnowledgePointResult(
                task_id=task.id,
                section_id=section.id,
                provider_call_id=generation_call.id,
                model_name=selected_generation_model,
                result_status="completed",
                knowledge_point_name=knowledge_name[:255],
                english_words_json=json.dumps(english_words, ensure_ascii=False),
                importance_level=knowledge_importance,
                confidence_score=knowledge_confidence,
                raw_result_object_id=knowledge_raw_obj.id,
            )
            self.db.add(knowledge_result)
            self.db.flush()

            explanation_obj = self._create_result_object(
                task.task_no,
                "explanation",
                f"section-{section.id}.md",
                content=explanation_text,
            )
            self._create_result_object(
                task.task_no,
                "explanation-raw",
                f"section-{section.id}.json",
                content=json.dumps(explanation_raw or {"explanation_text": explanation_text}, ensure_ascii=False, indent=2),
                content_type="application/json",
            )
            explanation_result = AiExplanationResult(
                task_id=task.id,
                section_id=section.id,
                provider_call_id=generation_call.id,
                model_name=selected_generation_model,
                result_status="completed",
                content_object_id=explanation_obj.id,
                quality_score=explanation_quality_score,
            )
            self.db.add(explanation_result)
            self.db.flush()

            exercise_obj = self._create_result_object(
                task.task_no,
                "exercise",
                f"section-{section.id}.md",
                content=exercise_text,
            )
            answer_obj = self._create_result_object(
                task.task_no,
                "answer",
                f"section-{section.id}.md",
                content=answer_text,
            )
            self._create_result_object(
                task.task_no,
                "exercise-raw",
                f"section-{section.id}.json",
                content=json.dumps(exercise_raw or {"exercise": exercise_text, "answer": answer_text}, ensure_ascii=False, indent=2),
                content_type="application/json",
            )
            exercise_result = AiExerciseResult(
                task_id=task.id,
                section_id=section.id,
                provider_call_id=generation_call.id,
                model_name=selected_generation_model,
                result_status="completed",
                question_count=2,
                content_object_id=exercise_obj.id,
                answer_object_id=answer_obj.id,
            )
            self.db.add(exercise_result)
            self.db.flush()

            public_content_id = self._upsert_public_content(
                subject=subject,
                grade=grade,
                edition=edition,
                unit=unit,
                content_object_id=course_content_obj.id,
                knowledge_object_id=knowledge_text_obj.id,
                explanation_object_id=explanation_obj.id,
                exercise_object_id=exercise_obj.id,
                answer_object_id=answer_obj.id,
                created_by=task.user_id,
            )

            result[section.id] = {
                "knowledge_result_id": knowledge_result.id,
                "explanation_result_id": explanation_result.id,
                "exercise_result_id": exercise_result.id,
                "public_content_id": public_content_id,
                "quality_gate": {
                    "explanation_acceptable": explanation_acceptable,
                    "exercise_acceptable": exercise_acceptable,
                    "explanation_quality_score": float(explanation_quality_score),
                    "exercise_quality_score": float(exercise_quality_score),
                },
            }
        return result

    def _run_review(
        self,
        task: AiDocumentTask,
        outputs: dict[int, dict[str, Any]],
        options: RunOptions,
    ) -> AiReviewResult:
        reviews: list[AiReviewResult] = []
        for section_id, ids in outputs.items():
            review_type = options.force_review_type or "exercise_check"
            decision = options.force_review_decision
            target = options.force_rollback_target or self._default_target_for_review_type(review_type)
            issue_count = 0
            score = Decimal("0.90")
            review_raw_obj = None

            explanation_row = (
                self.db.query(AiExplanationResult)
                .filter(AiExplanationResult.id == ids["explanation_result_id"])
                .one_or_none()
            )
            exercise_row = (
                self.db.query(AiExerciseResult)
                .filter(AiExerciseResult.id == ids["exercise_result_id"])
                .one_or_none()
            )
            explanation_text = self._read_text_from_object(explanation_row.content_object_id) if explanation_row else ""
            exercise_text = self._read_text_from_object(exercise_row.content_object_id) if exercise_row else ""

            quality_gate = ids.get("quality_gate", {})
            exp_ok = bool(quality_gate.get("explanation_acceptable", False))
            ex_ok = bool(quality_gate.get("exercise_acceptable", False))
            exp_score = self._safe_confidence(quality_gate.get("explanation_quality_score"), default=Decimal("0.0"))
            ex_score = self._safe_confidence(quality_gate.get("exercise_quality_score"), default=Decimal("0.0"))
            qwen_gate_pass = exp_ok and ex_ok and exp_score >= Decimal("0.75") and ex_score >= Decimal("0.75")

            if decision is None and qwen_gate_pass:
                self._record_api_timing(
                    task_id=task.id,
                    file_id=None,
                    section_id=section_id,
                    stage_name="review",
                    process_name="难题校验阶段",
                    provider_name="deepseek",
                    interface_name="skipped_by_qwen_gate",
                    model_name="deepseek-reasoner",
                    latency_ms=0,
                    success_flag=True,
                    http_status=200,
                )
                decision = "pass"

            if decision is None:
                if self.deepseek_client is None:
                    raise RuntimeError("deepseek client unavailable when qwen gate did not pass")
                prompt = (
                    "你是教学内容审核器。请输出JSON: "
                    '{"review_decision":"pass|warning|fail_regenerate|fail_rollback","review_type":"exercise_check","rollback_target":"knowledge|explanation|exercise","score":0-1,"issue_count":0,"reason":""}.\n'
                    "审核对象如下：\n"
                    f"讲解:\n{explanation_text[:4000]}\n\n练习:\n{exercise_text[:4000]}"
                )
                start_review = time.perf_counter()
                try:
                    review_json = self.deepseek_client.review_json(prompt=prompt)
                    decision = review_json.get("review_decision", "pass")
                    review_type = review_json.get("review_type", review_type)
                    target = review_json.get("rollback_target", target)
                    raw_score = review_json.get("score", 0.9)
                    score = Decimal(str(raw_score))
                    issue_count = int(review_json.get("issue_count", 0))
                    review_raw_obj = self._create_result_object(
                        task.task_no,
                        "review-raw",
                        f"section-{section_id}.json",
                        content=json.dumps(review_json, ensure_ascii=False, indent=2),
                        content_type="application/json",
                    )
                    self._record_api_timing(
                        task_id=task.id,
                        file_id=None,
                        section_id=section_id,
                        stage_name="review",
                        process_name="难题校验阶段",
                        provider_name="deepseek",
                        interface_name="deepseek.chat.completions",
                        model_name="deepseek-reasoner",
                        latency_ms=int((time.perf_counter() - start_review) * 1000),
                        success_flag=True,
                        http_status=200,
                    )
                except Exception as exc:  # noqa: BLE001
                    self._record_api_timing(
                        task_id=task.id,
                        file_id=None,
                        section_id=section_id,
                        stage_name="review",
                        process_name="难题校验阶段",
                        provider_name="deepseek",
                        interface_name="deepseek.chat.completions",
                        model_name="deepseek-reasoner",
                        latency_ms=int((time.perf_counter() - start_review) * 1000),
                        success_flag=False,
                        http_status=500,
                        error_message="review failed",
                    )
                    raise RuntimeError(f"review failed for section={section_id}: {exc}") from exc
            if decision is None:
                decision = "pass"

            need_regenerate = decision in {"fail_regenerate", "fail_rollback"}
            if qwen_gate_pass and options.force_review_decision is None:
                review_call = self._provider_call(
                    task.id,
                    None,
                    "review",
                    "deepseek",
                    "skipped_by_qwen_gate",
                    success_flag=True,
                    latency_ms=0,
                )
                process_status = "skipped_by_qwen_gate"
            else:
                review_call = self._provider_call(task.id, None, "review", "deepseek", "deepseek-reasoner")
                process_status = "pending"
            review = AiReviewResult(
                task_id=task.id,
                section_id=section_id,
                knowledge_result_id=ids["knowledge_result_id"],
                explanation_result_id=ids["explanation_result_id"],
                exercise_result_id=ids["exercise_result_id"],
                provider_call_id=review_call.id,
                review_type=review_type,
                model_name="deepseek-reasoner",
                result_status="completed",
                review_decision=decision,
                rollback_target=target if decision == "fail_rollback" else None,
                need_regenerate=need_regenerate,
                process_status=process_status,
                score=score,
                issue_count=issue_count if decision not in {"pass"} else 0,
                review_object_id=review_raw_obj.id if review_raw_obj else None,
            )
            self.db.add(review)
            self.db.flush()
            reviews.append(review)

        if not reviews:
            raise RuntimeError("review skipped: no section output")
        reviews.sort(key=lambda r: self._review_decision_priority(r.review_decision), reverse=True)
        return reviews[0]

    def _regenerate_knowledge_chain(self, task_id: int, section_id: int) -> None:
        self._event(task_id, "regenerate", "start", "running", "knowledge chain regenerate")
        self._regenerate_knowledge(task_id, section_id)
        self._regenerate_explanation(task_id, section_id)
        self._regenerate_exercise(task_id, section_id)
        self._event(task_id, "regenerate", "finish", "success", "knowledge chain regenerated")

    def _regenerate_knowledge(self, task_id: int, section_id: int) -> int:
        latest = (
            self.db.query(AiKnowledgePointResult)
            .filter(
                AiKnowledgePointResult.task_id == task_id,
                AiKnowledgePointResult.section_id == section_id,
            )
            .order_by(AiKnowledgePointResult.version_no.desc(), AiKnowledgePointResult.id.desc())
            .first()
        )
        version_no = (latest.version_no if latest else 0) + 1
        retry_count = (latest.retry_count if latest else 0) + 1
        call = self._provider_call(task_id, None, "knowledge", "qwen", "qwen3.5-plus")
        row = AiKnowledgePointResult(
            task_id=task_id,
            section_id=section_id,
            provider_call_id=call.id,
            model_name="qwen3.5-plus",
            version_no=version_no,
            result_status="completed",
            knowledge_point_name=f"核心知识点(v{version_no})",
            importance_level=5,
            confidence_score=Decimal("0.90"),
            retry_count=retry_count,
            last_review_decision="fail_rollback",
            last_rollback_target="knowledge",
        )
        self.db.add(row)
        self.db.flush()
        return row.id

    def _regenerate_explanation(self, task_id: int, section_id: int) -> int:
        latest = (
            self.db.query(AiExplanationResult)
            .filter(
                AiExplanationResult.task_id == task_id,
                AiExplanationResult.section_id == section_id,
            )
            .order_by(AiExplanationResult.version_no.desc(), AiExplanationResult.id.desc())
            .first()
        )
        version_no = (latest.version_no if latest else 0) + 1
        retry_count = (latest.retry_count if latest else 0) + 1
        call = self._provider_call(task_id, None, "explanation", "qwen", "qwen3-max")
        obj = self._create_result_object(f"TASK{task_id}", "explanation", f"section-{section_id}-v{version_no}.md")
        row = AiExplanationResult(
            task_id=task_id,
            section_id=section_id,
            provider_call_id=call.id,
            model_name="qwen3-max",
            version_no=version_no,
            result_status="completed",
            content_object_id=obj.id,
            retry_count=retry_count,
            last_review_decision="fail_regenerate",
            last_rollback_target="explanation",
            quality_score=Decimal("0.91"),
        )
        self.db.add(row)
        self.db.flush()
        return row.id

    def _regenerate_exercise(self, task_id: int, section_id: int) -> int:
        latest = (
            self.db.query(AiExerciseResult)
            .filter(
                AiExerciseResult.task_id == task_id,
                AiExerciseResult.section_id == section_id,
            )
            .order_by(AiExerciseResult.version_no.desc(), AiExerciseResult.id.desc())
            .first()
        )
        version_no = (latest.version_no if latest else 0) + 1
        retry_count = (latest.retry_count if latest else 0) + 1
        call = self._provider_call(task_id, None, "exercise", "qwen", "qwen3-max")
        exercise_obj = self._create_result_object(f"TASK{task_id}", "exercise", f"section-{section_id}-v{version_no}.md")
        answer_obj = self._create_result_object(f"TASK{task_id}", "answer", f"section-{section_id}-v{version_no}.md")
        row = AiExerciseResult(
            task_id=task_id,
            section_id=section_id,
            provider_call_id=call.id,
            model_name="qwen3-max",
            version_no=version_no,
            result_status="completed",
            question_count=5,
            content_object_id=exercise_obj.id,
            answer_object_id=answer_obj.id,
            retry_count=retry_count,
            last_review_decision="fail_regenerate",
            last_rollback_target="exercise",
        )
        self.db.add(row)
        self.db.flush()
        return row.id

    def _ensure_retry_control(self, task_id: int, section_id: int, module_name: str) -> AiRetryControl:
        row = (
            self.db.query(AiRetryControl)
            .filter(
                AiRetryControl.task_id == task_id,
                AiRetryControl.section_id == section_id,
                AiRetryControl.module_name == module_name,
            )
            .one_or_none()
        )
        if row is not None:
            return row
        row = AiRetryControl(
            task_id=task_id,
            section_id=section_id,
            module_name=module_name,
            max_retry_count=1,
            allow_retry=True,
        )
        self.db.add(row)
        self.db.flush()
        return row

    def _provider_call(
        self,
        task_id: int,
        file_id: int | None,
        stage_name: str,
        provider_name: str,
        api_name: str,
        success_flag: bool = True,
        latency_ms: int = 120,
        error_message: str | None = None,
    ) -> AiProviderCallLog:
        row = AiProviderCallLog(
            task_id=task_id,
            file_id=file_id,
            stage_name=stage_name,
            provider_name=provider_name,
            api_name=api_name,
            success_flag=success_flag,
            http_status=200 if success_flag else 500,
            latency_ms=latency_ms,
            input_tokens=200,
            output_tokens=300,
            cost_amount=Decimal("0.010000"),
            currency="CNY",
            error_message=error_message,
        )
        self.db.add(row)
        self.db.flush()
        return row

    def _create_result_object(
        self,
        task_no: str,
        artifact_type: str,
        filename: str,
        content: str = "",
        content_type: str = "text/markdown",
    ) -> AiStorageObject:
        now = _utcnow()
        date_path = now.strftime("%Y/%m/%d")
        bucket_name = settings.oss_bucket
        object_key = f"edu-ai-result/{settings.app_env}/{date_path}/{task_no}/{artifact_type}/{filename}"
        size_bytes = 0
        if self.provider_config is not None:
            bucket_name = self.provider_config.oss.get("bucket") or bucket_name
        if content:
            local_path = Path("/tmp/ai_results") / task_no / artifact_type / filename
            local_path.parent.mkdir(parents=True, exist_ok=True)
            local_path.write_text(content, encoding="utf-8")
            object_key = str(local_path)
            size_bytes = len(content.encode("utf-8"))
        obj = AiStorageObject(
            object_type=f"{artifact_type}_result",
            storage_provider="local_fs" if content else "aliyun_oss",
            bucket_name=bucket_name,
            object_key=object_key,
            file_name=filename,
            content_type=content_type,
            size_bytes=size_bytes,
        )
        self.db.add(obj)
        self.db.flush()
        return obj

    def _create_preprocess_image_object(self, task_no: str, file_no: str, image_bytes: bytes) -> AiStorageObject:
        local_path = Path("/tmp/ai_results") / task_no / "preprocess" / f"{file_no}-normalized.jpg"
        local_path.parent.mkdir(parents=True, exist_ok=True)
        local_path.write_bytes(image_bytes)
        obj = AiStorageObject(
            object_type="preprocessed_image",
            storage_provider="local_fs",
            bucket_name=settings.oss_bucket,
            object_key=str(local_path),
            file_name=local_path.name,
            content_type="image/jpeg",
            size_bytes=len(image_bytes),
        )
        self.db.add(obj)
        self.db.flush()
        return obj

    def _read_image_bytes_from_preprocess(self, preprocess: AiPreprocessRecord, doc_file: AiDocumentFile) -> bytes:
        if preprocess.preprocessed_object_id:
            pre_obj = (
                self.db.query(AiStorageObject)
                .filter(AiStorageObject.id == preprocess.preprocessed_object_id)
                .one_or_none()
            )
            if pre_obj and pre_obj.storage_provider == "local_fs":
                p = Path(pre_obj.object_key)
                if p.exists():
                    return p.read_bytes()
        return self._read_image_bytes(doc_file)

    def _read_image_bytes(self, doc_file: AiDocumentFile) -> bytes:
        storage = (
            self.db.query(AiStorageObject)
            .filter(AiStorageObject.id == doc_file.original_object_id)
            .one_or_none()
        )
        if storage is None:
            return b""
        path = Path(storage.object_key)
        if storage.storage_provider == "local_fs" and path.exists():
            return path.read_bytes()
        return b""

    def _auto_orient_image_bytes(self, image_bytes: bytes) -> tuple[bytes, dict[str, Any]]:
        if not image_bytes:
            return b"", {}
        arr = np.frombuffer(image_bytes, dtype=np.uint8)
        img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        if img is None:
            return image_bytes, {"orientation_method": "opencv_decode_failed"}

        candidates = {
            0: img,
            90: cv2.rotate(img, cv2.ROTATE_90_CLOCKWISE),
            180: cv2.rotate(img, cv2.ROTATE_180),
            270: cv2.rotate(img, cv2.ROTATE_90_COUNTERCLOCKWISE),
        }
        scored: dict[int, float] = {}
        for deg, mat in candidates.items():
            scored[deg] = self._textline_orientation_score(mat)
        best_deg = max(scored, key=scored.get)
        best_img = candidates[best_deg]
        ok, encoded = cv2.imencode(".jpg", best_img, [int(cv2.IMWRITE_JPEG_QUALITY), 92])
        if not ok:
            return image_bytes, {"orientation_method": "encode_failed", "selected_rotation": 0, "scores": scored}
        return bytes(encoded.tobytes()), {
            "orientation_method": "opencv_projection_profile",
            "selected_rotation": int(best_deg),
            "scores": {str(k): round(float(v), 6) for k, v in scored.items()},
        }

    def _textline_orientation_score(self, img: np.ndarray) -> float:
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        blur = cv2.GaussianBlur(gray, (3, 3), 0)
        th = cv2.adaptiveThreshold(
            blur,
            255,
            cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
            cv2.THRESH_BINARY_INV,
            35,
            15,
        )
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (35, 3))
        merged = cv2.morphologyEx(th, cv2.MORPH_CLOSE, kernel, iterations=1)
        row_sum = merged.sum(axis=1).astype(np.float64)
        col_sum = merged.sum(axis=0).astype(np.float64)
        row_var = float(np.var(row_sum))
        col_var = float(np.var(col_sum))
        density = float(np.count_nonzero(merged)) / float(merged.size)
        return (row_var - 0.45 * col_var) + 1200.0 * density

    def _retry_baidu_ocr_with_rotation(
        self,
        task: AiDocumentTask,
        doc_file: AiDocumentFile,
        image_bytes: bytes,
        base_lines: list[str],
    ) -> list[str]:
        best_lines = base_lines
        best_score = self._ocr_text_quality_score(base_lines)
        best_angle = 0
        retry_angles = self._select_rotation_retry_angles(image_bytes)
        for angle in retry_angles:
            rotated = self._rotate_image_bytes(image_bytes, angle)
            if not rotated:
                continue
            start = time.perf_counter()
            try:
                data = self.baidu_client.recognize_general_text(rotated) if self.baidu_client else {}
                endpoint = data.get("_ocr_endpoint", "unknown")
                lines = [item.get("words", "").strip() for item in data.get("words_result", []) if item.get("words")]
                score = self._ocr_text_quality_score(lines)
                self._record_api_timing(
                    task_id=task.id,
                    file_id=doc_file.id,
                    section_id=None,
                    stage_name="ocr",
                    process_name="OCR低质量旋转重试阶段",
                    provider_name="baidu",
                    interface_name=f"baidu.ocr.{endpoint}.rot{angle}",
                    model_name=None,
                    latency_ms=int((time.perf_counter() - start) * 1000),
                    success_flag=True,
                    http_status=200,
                )
                if score > best_score + 0.08:
                    best_lines = lines
                    best_score = score
                    best_angle = angle
            except Exception as exc:  # noqa: BLE001
                self._record_api_timing(
                    task_id=task.id,
                    file_id=doc_file.id,
                    section_id=None,
                    stage_name="ocr",
                    process_name="OCR低质量旋转重试阶段",
                    provider_name="baidu",
                    interface_name=f"baidu.ocr.auto.rot{angle}",
                    model_name=None,
                    latency_ms=int((time.perf_counter() - start) * 1000),
                    success_flag=False,
                    http_status=500,
                    error_message=str(exc),
                )
        if best_angle != 0:
            self._event(
                task.id,
                "ocr",
                "optimize",
                "success",
                f"file={doc_file.id} use rotation={best_angle} best_score={best_score:.3f}",
                file_id=doc_file.id,
            )
        return best_lines

    def _select_rotation_retry_angles(self, image_bytes: bytes) -> list[int]:
        arr = np.frombuffer(image_bytes, dtype=np.uint8)
        img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        if img is None:
            return [90]

        candidates = {
            0: img,
            90: cv2.rotate(img, cv2.ROTATE_90_CLOCKWISE),
            180: cv2.rotate(img, cv2.ROTATE_180),
            270: cv2.rotate(img, cv2.ROTATE_90_COUNTERCLOCKWISE),
        }
        scored = {deg: self._textline_orientation_score(mat) for deg, mat in candidates.items()}
        best_deg = max(scored, key=scored.get)
        base_score = scored.get(0, 0.0)
        best_score = scored.get(best_deg, 0.0)
        # Retry only one likely direction to cap external OCR calls per image.
        if best_deg != 0 and (best_score - base_score) > 120.0:
            return [int(best_deg)]
        # Fallback to the strongest non-zero direction instead of hardcoding 90.
        non_zero = [(deg, score) for deg, score in scored.items() if deg != 0]
        if non_zero:
            non_zero.sort(key=lambda item: item[1], reverse=True)
            return [int(non_zero[0][0])]
        return [90]

    def _rotate_image_bytes(self, image_bytes: bytes, angle: int) -> bytes:
        arr = np.frombuffer(image_bytes, dtype=np.uint8)
        img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        if img is None:
            return b""
        if angle == 90:
            out = cv2.rotate(img, cv2.ROTATE_90_CLOCKWISE)
        elif angle == 180:
            out = cv2.rotate(img, cv2.ROTATE_180)
        elif angle == 270:
            out = cv2.rotate(img, cv2.ROTATE_90_COUNTERCLOCKWISE)
        else:
            out = img
        ok, enc = cv2.imencode(".jpg", out, [int(cv2.IMWRITE_JPEG_QUALITY), 92])
        return bytes(enc.tobytes()) if ok else b""

    def _ocr_text_quality_low(self, lines: list[str]) -> bool:
        if len(lines) < 12:
            return True
        return self._ocr_text_quality_score(lines) < 0.45

    def _ocr_text_quality_score(self, lines: list[str]) -> float:
        if not lines:
            return 0.0
        text = "\n".join(lines)
        total = max(len(text), 1)
        cjk = len(re.findall(r"[\u4e00-\u9fff]", text))
        en = len(re.findall(r"[A-Za-z]", text))
        punct = len(re.findall(r"[^\w\u4e00-\u9fff\s]", text))
        words = [w.strip() for w in lines if w and w.strip()]
        avg_len = (sum(len(w) for w in words) / len(words)) if words else 0.0
        keyword_bonus = 0.0
        lowered = text.lower()
        if any(k in lowered for k in ["lesson", "unit", "word list", "what", "where", "the", "and"]):
            keyword_bonus += 0.08
        if any(k in text for k in ["单元", "课", "词", "语文", "数学", "英语"]):
            keyword_bonus += 0.06
        score = (
            0.75 * ((cjk + en) / total)
            - 0.35 * (punct / total)
            + (0.06 if avg_len >= 3.5 else 0.0)
            + keyword_bonus
        )
        return max(0.0, min(1.0, score))

    def _read_text_from_object(self, object_id: int | None) -> str:
        if object_id is None:
            return ""
        obj = self.db.query(AiStorageObject).filter(AiStorageObject.id == object_id).one_or_none()
        if obj is None:
            return ""
        path = Path(obj.object_key)
        if obj.storage_provider == "local_fs" and path.exists():
            return path.read_text(encoding="utf-8")
        return ""

    def _event(
        self,
        task_id: int,
        stage_name: str,
        event_type: str,
        event_status: str,
        message: str,
        file_id: int | None = None,
        related_table_name: str | None = None,
        related_record_id: int | None = None,
        payload_json: dict[str, Any] | None = None,
    ) -> int:
        row = AiPipelineEventLog(
            task_id=task_id,
            file_id=file_id,
            stage_name=stage_name,
            event_type=event_type,
            event_status=event_status,
            message=message,
            related_table_name=related_table_name,
            related_record_id=related_record_id,
            payload_json=payload_json,
        )
        self.db.add(row)
        # Keep event logging lightweight; row id is not required by caller.
        return row.id

    def _review_decision_priority(self, decision: str | None) -> int:
        mapping = {
            "pass": 0,
            "warning": 1,
            "fail_regenerate": 2,
            "fail_rollback": 3,
        }
        return mapping.get(str(decision or "").strip(), 1)

    def _load_compact_ocr_text(self, task_id: int, max_chars: int = 12000) -> str:
        query = (
            self.db.query(AiOcrContent.text_content)
            .filter(AiOcrContent.task_id == task_id)
            .order_by(AiOcrContent.file_id.asc(), AiOcrContent.line_no.asc())
            .yield_per(1000)
        )
        lines: list[str] = []
        total_chars = 0
        for (text_content,) in query:
            if not text_content:
                continue
            lines.append(text_content)
            total_chars += len(text_content) + 1
            if total_chars >= max_chars:
                break
        return "\n".join(lines)[:max_chars]

    def _default_target_for_review_type(self, review_type: str) -> str:
        mapping = {
            "knowledge_check": "knowledge",
            "explanation_check": "explanation",
            "exercise_check": "exercise",
        }
        return mapping.get(review_type, "exercise")

    def _build_summary(self, task: AiDocumentTask, rollback_result: dict[str, Any] | None = None) -> dict[str, Any]:
        return {
            "task_id": task.id,
            "task_no": task.task_no,
            "current_status": task.current_status,
            "preprocess_status": task.preprocess_status,
            "ocr_status": task.ocr_status,
            "struct_status": task.struct_status,
            "llm_status": task.llm_status,
            "review_status": task.review_status,
            "final_status": task.final_status,
            "fail_stage": task.fail_stage,
            "fail_code": task.fail_code,
            "fail_reason": task.fail_reason,
            "rollback_result": rollback_result,
        }

    def _load_content_gate_rules(self) -> dict[str, Any]:
        defaults = {
            "pass_min_whitelist_hits": 2,
            "reject_min_blacklist_hits": 2,
            "vl_pass_threshold": 0.75,
            "vl_reject_threshold": 0.35,
            "education_whitelist_keywords": [
                "教材",
                "课本",
                "教科书",
                "练习",
                "作业",
                "试卷",
                "题目",
                "填空",
                "选择题",
                "判断题",
                "语文",
                "数学",
                "英语",
                "english",
                "物理",
                "化学",
                "生物",
                "历史",
                "地理",
                "道德与法治",
                "unit",
                "lesson",
                "listen",
                "read",
                "match",
                "look, listen and repeat",
                "show and say",
                "人民教育出版社",
                "人教版",
            ],
            "non_education_blacklist_keywords": [
                "devops",
                "云效",
                "需求文档",
                "数据仓",
                "ads_",
                "odps",
                "项目地址",
                "接口文档",
                "支付趋势",
                "口径调整",
                "开发责任人",
            ],
        }
        rules_path = Path(__file__).resolve().parent.parent / "config" / "rules" / "content_gate_rules.json"
        if not rules_path.exists():
            return defaults
        try:
            loaded = json.loads(rules_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                merged = dict(defaults)
                merged.update(loaded)
                return merged
        except Exception:  # noqa: BLE001
            pass
        return defaults

    def _effective_content_gate_rules(self) -> dict[str, Any]:
        rules = dict(self.content_gate_rules)
        if self._content_gate_rule_table_available is False:
            return rules

        if self._content_gate_rule_table_available is None:
            try:
                self._content_gate_rule_table_available = bool(
                    inspect(self.db.bind).has_table("content_gate_rule", schema="edu_ai")
                )
            except Exception:  # noqa: BLE001
                self._content_gate_rule_table_available = False
            if not self._content_gate_rule_table_available:
                return rules

        try:
            # Use SAVEPOINT for optional rule lookup. If this query fails
            # (e.g. table not migrated), keep outer task transaction usable.
            with self.db.begin_nested():
                rows = (
                    self.db.query(AiContentGateRule)
                    .filter(AiContentGateRule.enabled.is_(True))
                    .order_by(AiContentGateRule.priority.asc(), AiContentGateRule.id.asc())
                    .all()
                )
            if rows:
                white = [r.keyword for r in rows if r.rule_type == "whitelist" and r.keyword]
                black = [r.keyword for r in rows if r.rule_type == "blacklist" and r.keyword]
                if white:
                    rules["education_whitelist_keywords"] = white
                if black:
                    rules["non_education_blacklist_keywords"] = black
        except Exception:  # noqa: BLE001
            self._content_gate_rule_table_available = False
            return rules
        return rules

    def _run_content_gate(self, task: AiDocumentTask, files: list[AiDocumentFile]) -> dict[str, Any]:
        rows = (
            self.db.query(AiOcrContent.file_id, AiOcrContent.text_content)
            .filter(AiOcrContent.task_id == task.id)
            .order_by(AiOcrContent.file_id.asc(), AiOcrContent.line_no.asc())
            .yield_per(1000)
        )
        merged_lines: list[str] = []
        lines_by_file: dict[int, list[str]] = {}
        merged_chars = 0
        for file_id, text_content in rows:
            if file_id is None or not text_content:
                continue
            lines_by_file.setdefault(file_id, []).append(text_content)
            if merged_chars < 12000:
                merged_lines.append(text_content)
                merged_chars += len(text_content) + 1
        raw_text = "\n".join(merged_lines)[:12000]
        compact_text = self._build_compact_task_text(raw_text, max_chars=3600)
        if not compact_text:
            return {"pass": False, "decision": "reject", "reason": "上传的图片文字识别为空，请上传清晰的教材或练习图片", "tags": [], "subject_hint": "unknown"}

        active_rules = self._effective_content_gate_rules()
        tags = self._derive_content_tags(compact_text)
        pass_min = int(active_rules.get("pass_min_whitelist_hits", 2))
        reject_min = int(active_rules.get("reject_min_blacklist_hits", 2))
        decisions: dict[int, dict[str, Any]] = {}
        for f in files:
            f_text = self._build_compact_task_text("\n".join(lines_by_file.get(f.id, [])), max_chars=1200)
            white_hits, black_hits = self._score_content_gate_text(f_text, active_rules)
            decision = "uncertain"
            confidence = 0.45
            if black_hits >= reject_min and white_hits < pass_min:
                decision = "reject"
                confidence = min(0.98, 0.55 + 0.08 * max(black_hits - white_hits, 1))
            elif white_hits >= pass_min:
                decision = "pass"
                confidence = min(0.98, 0.55 + 0.08 * max(white_hits - black_hits, 1))
            decisions[f.id] = {
                "file_id": f.id,
                "file_no": f.file_no,
                "source": "rule",
                "decision": decision,
                "confidence": round(float(confidence), 3),
                "subject_hint": self._infer_subject_hint_from_text(f_text),
                "white_hits": white_hits,
                "black_hits": black_hits,
            }

        self._refine_content_gate_with_vl(task, files, lines_by_file, decisions, active_rules)
        final_decision, final_reason, subject_hint = self._finalize_content_gate(decisions)
        if subject_hint == "english" and "english" not in tags:
            tags.append("english")

        self._create_result_object(
            task.task_no,
            "content-gate",
            "vl-decision.json",
            content=json.dumps(
                {
                    "final_decision": final_decision,
                    "reason": final_reason,
                    "subject_hint": subject_hint,
                    "per_file_decisions": list(decisions.values()),
                },
                ensure_ascii=False,
                indent=2,
            ),
            content_type="application/json",
        )
        return {
            "pass": final_decision == "pass",
            "decision": final_decision,
            "reason": final_reason,
            "tags": list(dict.fromkeys(tags)),
            "subject_hint": subject_hint,
            "per_file_decisions": list(decisions.values()),
        }

    def _score_content_gate_text(self, text: str, rules: dict[str, Any]) -> tuple[int, int]:
        lowered = text.lower()
        white_keywords = rules.get("education_whitelist_keywords", [])
        black_keywords = rules.get("non_education_blacklist_keywords", [])
        white_hits = 0
        black_hits = 0
        for kw in white_keywords:
            token = str(kw).strip().lower()
            if token and token in lowered:
                white_hits += 1
        for kw in black_keywords:
            token = str(kw).strip().lower()
            if token and token in lowered:
                black_hits += 1
        return white_hits, black_hits

    def _derive_content_tags(self, text: str) -> list[str]:
        lowered = (text or "").lower()
        tags: list[str] = []
        if any(token in lowered for token in ["english", "英语", "unit", "lesson", "read", "listen"]):
            tags.append("english")
        if "lesson" in lowered:
            tags.append("lesson")
        if "unit" in lowered or "单元" in lowered:
            tags.append("unit")
        if "read" in lowered or "阅读" in lowered:
            tags.append("read")
        if "listen" in lowered or "听力" in lowered:
            tags.append("listen")
        # keep stable order and unique values
        return list(dict.fromkeys(tags))

    def _refine_content_gate_with_vl(
        self,
        task: AiDocumentTask,
        files: list[AiDocumentFile],
        lines_by_file: dict[int, list[str]],
        decisions: dict[int, dict[str, Any]],
        active_rules: dict[str, Any],
    ) -> None:
        if self.qwen_client is None:
            return
        pass_ids = [fid for fid, info in decisions.items() if info.get("decision") == "pass"]
        reject_ids = [fid for fid, info in decisions.items() if info.get("decision") == "reject"]
        uncertain_ids = [fid for fid, info in decisions.items() if info.get("decision") == "uncertain"]
        need_vl_ids: list[int] = []

        if pass_ids and reject_ids:
            pass_conf = sum(float(decisions[fid].get("confidence", 0.0)) for fid in pass_ids) / max(len(pass_ids), 1)
            reject_conf = sum(float(decisions[fid].get("confidence", 0.0)) for fid in reject_ids) / max(len(reject_ids), 1)
            lower_side = pass_ids if pass_conf <= reject_conf else reject_ids
            need_vl_ids.extend(lower_side + uncertain_ids)
        elif uncertain_ids and (pass_ids or reject_ids):
            need_vl_ids.extend(uncertain_ids)
        elif uncertain_ids and not (pass_ids or reject_ids):
            need_vl_ids.extend([f.id for f in files])

        for fid in list(dict.fromkeys(need_vl_ids)):
            self._apply_vl_decision_for_file(task, fid, files, lines_by_file, decisions, active_rules)

        pass_ids = [fid for fid, info in decisions.items() if info.get("decision") == "pass"]
        reject_ids = [fid for fid, info in decisions.items() if info.get("decision") == "reject"]
        if pass_ids and reject_ids:
            for f in files:
                if decisions.get(f.id, {}).get("source") != "vl":
                    self._apply_vl_decision_for_file(task, f.id, files, lines_by_file, decisions, active_rules)

    def _apply_vl_decision_for_file(
        self,
        task: AiDocumentTask,
        file_id: int,
        files: list[AiDocumentFile],
        lines_by_file: dict[int, list[str]],
        decisions: dict[int, dict[str, Any]],
        active_rules: dict[str, Any],
    ) -> None:
        file_row = next((f for f in files if f.id == file_id), None)
        if file_row is None:
            return
        image_bytes = self._read_image_bytes(file_row)
        if not image_bytes:
            return
        excerpt = self._build_compact_task_text("\n".join(lines_by_file.get(file_id, [])), max_chars=1000)
        start_vl = time.perf_counter()
        try:
            vl_json = self.qwen_client.vision_classify_education(image_bytes=image_bytes, ocr_excerpt=excerpt)
            latency = int((time.perf_counter() - start_vl) * 1000)
            self._record_api_timing(
                task_id=task.id,
                file_id=file_id,
                section_id=None,
                stage_name="content_gate",
                process_name="内容准入复核阶段(VL二判)",
                provider_name="aliyun",
                interface_name="dashscope.chat.completions",
                model_name="qwen-vl-max-latest",
                latency_ms=latency,
                success_flag=True,
                http_status=200,
            )
            decision = str(vl_json.get("decision") or "").strip().lower()
            is_education = bool(vl_json.get("is_education", decision == "pass"))
            confidence = float(vl_json.get("confidence", 0.0) or 0.0)
            pass_threshold = float(active_rules.get("vl_pass_threshold", 0.75))
            reject_threshold = float(active_rules.get("vl_reject_threshold", 0.35))
            resolved = "uncertain"
            if is_education and confidence >= pass_threshold:
                resolved = "pass"
            elif (not is_education) and confidence <= reject_threshold:
                resolved = "reject"
            decisions[file_id] = {
                "file_id": file_id,
                "file_no": file_row.file_no,
                "source": "vl",
                "decision": resolved,
                "confidence": round(float(confidence), 3),
                "subject_hint": self._normalize_subject_hint(vl_json.get("subject_hint")),
                "white_hits": decisions.get(file_id, {}).get("white_hits", 0),
                "black_hits": decisions.get(file_id, {}).get("black_hits", 0),
            }
        except Exception as exc:  # noqa: BLE001
            self._record_api_timing(
                task_id=task.id,
                file_id=file_id,
                section_id=None,
                stage_name="content_gate",
                process_name="内容准入复核阶段(VL二判)",
                provider_name="aliyun",
                interface_name="dashscope.chat.completions",
                model_name="qwen-vl-max-latest",
                latency_ms=int((time.perf_counter() - start_vl) * 1000),
                success_flag=False,
                http_status=500,
                error_message=str(exc),
            )

    def _finalize_content_gate(self, decisions: dict[int, dict[str, Any]]) -> tuple[str, str, str]:
        pass_score = sum(float(v.get("confidence", 0.0)) for v in decisions.values() if v.get("decision") == "pass")
        reject_score = sum(float(v.get("confidence", 0.0)) for v in decisions.values() if v.get("decision") == "reject")
        hints = [self._normalize_subject_hint(v.get("subject_hint")) for v in decisions.values()]
        hints = [h for h in hints if h != "unknown"]
        subject_hint = "unknown"
        if hints:
            subject_hint = max(set(hints), key=hints.count)
        if pass_score >= reject_score and pass_score > 0:
            return "pass", "多图一致性判定通过", subject_hint
        return "reject", "上传的图片不符合本平台，请上传教育相关图片", subject_hint

    def _normalize_subject_hint(self, value: Any) -> str:
        raw = str(value or "").strip().lower()
        mapping = {
            "english": "english",
            "英语": "english",
            "chinese": "chinese",
            "语文": "chinese",
            "math": "math",
            "数学": "math",
            "physics": "physics",
            "化学": "chemistry",
            "chemistry": "chemistry",
            "biology": "biology",
            "history": "history",
            "geography": "geography",
            "politics": "politics",
            "道德与法治": "politics",
        }
        return mapping.get(raw, "unknown")

    def _infer_subject_hint_from_text(self, text: str) -> str:
        lowered = (text or "").lower()
        if any(k in lowered for k in ["english", "lesson", "unit", "listen", "read", "word", "vocabulary", "英语"]):
            return "english"
        if "语文" in lowered:
            return "chinese"
        if "数学" in lowered:
            return "math"
        return "unknown"

    def _need_generation_retry(self, subject_hint: str, subject: str | None, english_words: list[str]) -> bool:
        if subject_hint == "unknown":
            return False
        predicted_hint = self._normalize_subject_hint(subject)
        if predicted_hint != subject_hint:
            return True
        if subject_hint == "english":
            return len(english_words) < 20
        return False

    def _subject_text_quality_low(self, text: str, subject_hint: str) -> bool:
        content = text or ""
        if subject_hint == "english":
            tokens = re.findall(r"[A-Za-z]{2,20}", content)
            if len(tokens) < 20:
                return True
            total_chars = max(len(content), 1)
            alpha_chars = sum(len(tok) for tok in tokens)
            return (alpha_chars / total_chars) < 0.12
        cjk_tokens = re.findall(r"[\u4e00-\u9fff]{2,12}", content)
        if len(cjk_tokens) < 20:
            return True
        useful_chars = sum(len(tok) for tok in cjk_tokens)
        return (useful_chars / max(len(content), 1)) < 0.15

    def _run_subject_ocr_boost(self, task: AiDocumentTask, files: list[AiDocumentFile], subject_hint: str) -> str:
        if self.qwen_client is None:
            return ""
        cached = self._load_cached_subject_ocr_boost(task.task_no, subject_hint)
        if cached:
            self._record_api_timing(
                task_id=task.id,
                file_id=None,
                section_id=None,
                stage_name="ocr",
                process_name="学科OCR质量兜底阶段(缓存命中)",
                provider_name="local_cache",
                interface_name="cache.hit.ocr_vl_boost",
                model_name="qwen-vl-max-latest",
                latency_ms=0,
                success_flag=True,
                http_status=200,
            )
            self._event(task.id, "ocr", "reuse", "success", f"reuse cached subject vl ocr ({subject_hint})")
            return cached
        boosted_lines: list[str] = []
        for f in files:
            image_bytes = self._read_image_bytes(f)
            if not image_bytes:
                continue
            start = time.perf_counter()
            try:
                text = self.qwen_client.vision_ocr(image_bytes)
                self._record_api_timing(
                    task_id=task.id,
                    file_id=f.id,
                    section_id=None,
                    stage_name="ocr",
                    process_name="学科OCR质量兜底阶段",
                    provider_name="aliyun",
                    interface_name="dashscope.chat.completions",
                    model_name="qwen-vl-max-latest",
                    latency_ms=int((time.perf_counter() - start) * 1000),
                    success_flag=True,
                    http_status=200,
                )
                boosted_lines.extend([ln.strip() for ln in text.splitlines() if ln.strip()])
            except Exception as exc:  # noqa: BLE001
                self._record_api_timing(
                    task_id=task.id,
                    file_id=f.id,
                    section_id=None,
                    stage_name="ocr",
                    process_name="学科OCR质量兜底阶段",
                    provider_name="aliyun",
                    interface_name="dashscope.chat.completions",
                    model_name="qwen-vl-max-latest",
                    latency_ms=int((time.perf_counter() - start) * 1000),
                    success_flag=False,
                    http_status=500,
                    error_message=str(exc),
                )
        compact = self._build_compact_task_text("\n".join(boosted_lines), max_chars=2000)
        if compact:
            self._create_result_object(
                task.task_no,
                "ocr-vl-boost",
                f"{subject_hint}-boost.txt",
                content=compact,
                content_type="text/plain",
            )
        return compact

    def _load_cached_subject_ocr_boost(self, task_no: str, subject_hint: str) -> str:
        path = Path("/tmp/ai_results") / task_no / "ocr-vl-boost" / f"{subject_hint}-boost.txt"
        if path.exists():
            return self._build_compact_task_text(path.read_text(encoding="utf-8"), max_chars=2000)
        return ""

    def _derive_fail_stage(self, current_status: str | None) -> str:
        mapping = {
            "preprocessing": "preprocess",
            "ocr_running": "ocr",
            "content_gate_running": "content_gate",
            "llm_running": "llm",
            "review_running": "review",
        }
        return mapping.get(current_status or "", "workflow")

    def _normalize_text_field(self, value: Any) -> str | None:
        if value is None:
            return None
        text = str(value).strip()
        return text if text else None

    def _normalize_key_part(self, value: str | None) -> str | None:
        if value is None:
            return None
        text = value.replace("　", " ").strip().lower()
        text = re.sub(r"\s+", " ", text)
        text = text.replace("\\", "/")
        text = re.sub(r"/+", "/", text)
        return text if text else None

    def _build_course_unique_key(
        self,
        subject: str | None,
        grade: str | None,
        edition: str | None,
        unit: str | None,
    ) -> str | None:
        parts = [
            self._normalize_key_part(subject),
            self._normalize_key_part(grade),
            self._normalize_key_part(edition),
            self._normalize_key_part(unit),
        ]
        if any(p is None for p in parts):
            return None
        return "/".join(parts)

    def _infer_course_meta(
        self,
        text: str,
        section_title: str | None = None,
    ) -> tuple[str | None, str | None, str | None, str | None]:
        source = f"{section_title or ''}\n{text}"
        subject = None
        subject_map = {
            "数学": "数学",
            "语文": "语文",
            "英语": "英语",
            "物理": "物理",
            "化学": "化学",
            "生物": "生物",
            "历史": "历史",
            "地理": "地理",
            "政治": "道德与法治",
            "道德与法治": "道德与法治",
        }
        for key, label in subject_map.items():
            if key in source:
                subject = label
                break

        grade_match = re.search(r"([一二三四五六七八九]年级|[1-9]年级|高[一二三]|初[一二三])", source)
        grade = grade_match.group(1) if grade_match else None

        edition = None
        for candidate in ["人教版", "北师大版", "苏教版", "沪教版", "外研版", "译林版", "教科版", "粤教版", "湘教版"]:
            if candidate in source:
                edition = candidate
                break

        unit_match = re.search(r"(第[一二三四五六七八九十百0-9]+单元[^\n，。；]*)", source)
        unit = unit_match.group(1).strip() if unit_match else None

        return subject, grade, edition, unit

    def _upsert_public_content(
        self,
        subject: str | None,
        grade: str | None,
        edition: str | None,
        unit: str | None,
        content_object_id: int,
        knowledge_object_id: int,
        explanation_object_id: int,
        exercise_object_id: int,
        answer_object_id: int,
        created_by: int | None,
    ) -> int:
        course_unique_key = self._build_course_unique_key(subject, grade, edition, unit)
        row = None
        if course_unique_key:
            row = (
                self.db.query(AiPublicContent)
                .filter(AiPublicContent.course_unique_key == course_unique_key)
                .one_or_none()
            )
        if row is None:
            row = AiPublicContent(
                subject=subject,
                grade=grade,
                edition=edition,
                unit=unit,
                course_unique_key=course_unique_key,
                content_object_id=content_object_id,
                knowledge_object_id=knowledge_object_id,
                explanation_object_id=explanation_object_id,
                exercise_object_id=exercise_object_id,
                answer_object_id=answer_object_id,
                current_version_no=1,
                status="active",
                created_by=created_by,
                updated_by=created_by,
            )
            try:
                with self.db.begin_nested():
                    self.db.add(row)
                    self.db.flush()
                    self._append_public_content_version(
                        public_content_id=row.id,
                        version_no=1,
                        content_object_id=content_object_id,
                        knowledge_object_id=knowledge_object_id,
                        explanation_object_id=explanation_object_id,
                        exercise_object_id=exercise_object_id,
                        answer_object_id=answer_object_id,
                        created_by=created_by,
                    )
                return row.id
            except IntegrityError:
                if not course_unique_key:
                    raise
                row = (
                    self.db.query(AiPublicContent)
                    .filter(AiPublicContent.course_unique_key == course_unique_key)
                    .one_or_none()
                )
                if row is None:
                    raise

        row.subject = subject or row.subject
        row.grade = grade or row.grade
        row.edition = edition or row.edition
        row.unit = unit or row.unit
        row.content_object_id = content_object_id
        row.knowledge_object_id = knowledge_object_id
        row.explanation_object_id = explanation_object_id
        row.exercise_object_id = exercise_object_id
        row.answer_object_id = answer_object_id
        row.updated_by = created_by
        row.last_version_no = row.current_version_no
        new_version_no = (row.current_version_no or 1) + 1
        row.current_version_no = new_version_no
        self._append_public_content_version(
            public_content_id=row.id,
            version_no=new_version_no,
            content_object_id=content_object_id,
            knowledge_object_id=knowledge_object_id,
            explanation_object_id=explanation_object_id,
            exercise_object_id=exercise_object_id,
            answer_object_id=answer_object_id,
            created_by=created_by,
        )
        self.db.flush()
        return row.id

    def _append_public_content_version(
        self,
        public_content_id: int,
        version_no: int,
        content_object_id: int,
        knowledge_object_id: int,
        explanation_object_id: int,
        exercise_object_id: int,
        answer_object_id: int,
        created_by: int | None,
    ) -> None:
        version = AiPublicContentVersion(
            public_content_id=public_content_id,
            version_no=version_no,
            content_object_id=content_object_id,
            knowledge_object_id=knowledge_object_id,
            explanation_object_id=explanation_object_id,
            exercise_object_id=exercise_object_id,
            answer_object_id=answer_object_id,
            status="approved",
            approved_by=created_by,
            approved_at=_utcnow(),
            created_by=created_by,
        )
        self.db.add(version)
        self.db.flush()

    def _record_api_timing(
        self,
        task_id: int,
        file_id: int | None,
        section_id: int | None,
        stage_name: str,
        process_name: str,
        provider_name: str,
        interface_name: str,
        model_name: str | None,
        latency_ms: int,
        success_flag: bool,
        http_status: int | None,
        provider_request_id: str | None = None,
        error_code: str | None = None,
        error_message: str | None = None,
    ) -> None:
        row = AiApiStageTiming(
            task_id=task_id,
            file_id=file_id,
            section_id=section_id,
            stage_name=stage_name,
            process_name=process_name,
            provider_name=provider_name,
            interface_name=interface_name,
            model_name=model_name,
            provider_request_id=provider_request_id,
            http_status=http_status,
            latency_ms=max(int(latency_ms), 0),
            success_flag=success_flag,
            error_code=error_code,
            error_message=error_message,
        )
        self.db.add(row)
        # Timing rows are append-only; flush is deferred to reduce DB round-trips.

    def _safe_importance(self, value: Any, default: int = 3) -> int:
        try:
            v = int(value)
            if v < 1:
                return 1
            if v > 5:
                return 5
            return v
        except Exception:  # noqa: BLE001
            return default

    def _safe_confidence(self, value: Any, default: Decimal = Decimal("0.50")) -> Decimal:
        try:
            v = Decimal(str(value))
            if v < 0:
                v = Decimal("0")
            if v > 1:
                v = Decimal("1")
            return v.quantize(Decimal("0.01"))
        except Exception:  # noqa: BLE001
            return default

    def _sanitize_explanation_text(self, text: str) -> str:
        cleaned = text.strip()
        prefixes = [
            "当然可以",
            "当然可以！",
            "当然可以，",
            "您好！",
            "你好！",
            "我可以",
            "下面我来",
        ]
        for p in prefixes:
            if cleaned.startswith(p):
                cleaned = cleaned[len(p):].lstrip("：:，,。 \n")
        if len(cleaned) > 2000:
            cleaned = cleaned[:2000].rstrip()
        return cleaned

    def _normalize_english_words(self, value: Any, is_english_context: bool) -> list[str]:
        if not is_english_context:
            return []
        words: list[str] = []
        if isinstance(value, list):
            words = [str(item).strip() for item in value if str(item).strip()]
        elif isinstance(value, str):
            parts = re.split(r"[,，、\n\r\t ]+", value.strip())
            words = [p.strip() for p in parts if p.strip()]
        normalized: list[str] = []
        seen: set[str] = set()
        for w in words:
            key = w.lower()
            if key in seen:
                continue
            seen.add(key)
            normalized.append(w)
            if len(normalized) >= 80:
                break
        return normalized

    def _fallback_generate_words(self, text: str, size: int = 50) -> list[str]:
        if not text:
            return []
        tokens = re.findall(r"[A-Za-z][A-Za-z\\-']{1,20}", text)
        out: list[str] = []
        seen: set[str] = set()
        for tok in tokens:
            key = tok.lower()
            if key in seen:
                continue
            seen.add(key)
            out.append(tok)
            if len(out) >= size:
                break
        return out

    def _build_compact_task_text(self, text: str, max_chars: int = 3200) -> str:
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        compact_lines: list[str] = []
        seen: set[str] = set()
        for line in lines:
            # Drop very short noise lines and repeated OCR fragments.
            if len(line) <= 1:
                continue
            if line in seen:
                continue
            seen.add(line)
            compact_lines.append(line)
            if len("\n".join(compact_lines)) >= max_chars:
                break
        compact = "\n".join(compact_lines).strip()
        if len(compact) > max_chars:
            compact = compact[:max_chars]
        return compact

    def _is_image_dependent_exercise(self, text: str) -> bool:
        if not text:
            return False
        lowered = text.lower()
        patterns = [
            "看图",
            "下图",
            "图中",
            "根据图",
            "根据图片",
            "观察图片",
            "看下面的图",
            "picture",
            "look at the picture",
            "according to the picture",
            "in the picture",
            "photo",
        ]
        return any(p in lowered for p in patterns)

    def _record_generation_gate_alert(
        self,
        task_id: int,
        section_id: int,
        model_name: str,
        unsupported_reason: str,
        raw_result_object_id: int | None,
        ocr_excerpt: str | None = None,
        unsupported_confidence: Any = None,
    ) -> None:
        confidence = None
        if unsupported_confidence is not None:
            try:
                confidence = self._safe_confidence(unsupported_confidence)
            except Exception:  # noqa: BLE001
                confidence = None
        row = AiGenerationGateAlert(
            task_id=task_id,
            section_id=section_id,
            model_name=model_name,
            content_gate_passed=True,
            generation_supported=False,
            unsupported_reason=unsupported_reason[:2000] if unsupported_reason else None,
            unsupported_confidence=confidence,
            raw_result_object_id=raw_result_object_id,
            ocr_excerpt=(ocr_excerpt[:4000] if ocr_excerpt else None),
        )
        self.db.add(row)
        self.db.flush()
