from __future__ import annotations

from datetime import datetime, timedelta
import json
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from sqlalchemy import and_
from sqlalchemy.orm import Session

from apps.ai_system.models.student_action_log import StudentActionLog
from apps.ai_system.models.student_class_session import StudentClassSession
from apps.ai_system.models.student_points_account import StudentPointsAccount
from apps.ai_system.models.student_points_ledger import StudentPointsLedger
from apps.ai_system.models.student_profile import StudentProfile
from apps.ai_system.models.student_reservation import StudentReservation
from apps.ai_system.models.teacher_profile import TeacherProfile
from apps.ai_system.models.teacher_session_meta import TeacherSessionMeta
from apps.ai_system.models.teacher_unit import TeacherUnit


CN_TZ = ZoneInfo("Asia/Shanghai")
REWARD_OPTIONS = {1, 2, 3, 5, 10, 15, 30}
ACTION_TEACHER_SESSION_CREATE = "TEACHER_SESSION_CREATE"
ACTION_TEACHER_SESSION_COMPLETE = "TEACHER_SESSION_COMPLETE"


class TeacherPortalService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_or_create_profile(self, teacher_id: int) -> TeacherProfile:
        row = self.db.query(TeacherProfile).filter(TeacherProfile.teacher_id == teacher_id).first()
        if row:
            return row
        row = TeacherProfile(
            teacher_id=teacher_id,
            name=f"老师{teacher_id}",
            phone=f"138{str(teacher_id).zfill(8)[-8:]}",
            nickname=f"老师{teacher_id}",
            avatar_url=None,
            title="讲师",
            hobbies=None,
            gender=None,
        )
        self.db.add(row)
        self.db.flush()
        return row

    def get_profile(self, teacher_id: int) -> TeacherProfile:
        return self.get_or_create_profile(teacher_id)

    def update_profile(
        self,
        teacher_id: int,
        name: str,
        phone: str,
        nickname: str,
        avatar_url: str | None,
        title: str | None,
        hobbies: str | None,
        gender: str | None,
    ) -> TeacherProfile:
        row = self.get_or_create_profile(teacher_id)
        row.name = name.strip()
        row.phone = phone.strip()
        row.nickname = nickname.strip()
        row.avatar_url = avatar_url
        row.title = title.strip() if title else None
        row.hobbies = hobbies.strip() if hobbies else None
        row.gender = gender.strip() if gender else None
        self.db.flush()
        return row

    def get_catalog(self) -> dict:
        subject_rows = (
            self.db.query(StudentClassSession.subject)
            .filter(StudentClassSession.subject.isnot(None))
            .distinct()
            .order_by(StudentClassSession.subject.asc())
            .all()
        )
        grade_rows = (
            self.db.query(StudentClassSession.grade)
            .filter(StudentClassSession.grade.isnot(None))
            .distinct()
            .order_by(StudentClassSession.grade.asc())
            .all()
        )
        edition_rows = (
            self.db.query(StudentClassSession.edition)
            .filter(StudentClassSession.edition.isnot(None))
            .distinct()
            .order_by(StudentClassSession.edition.asc())
            .all()
        )
        subjects = [r[0] for r in subject_rows if r[0]]
        grades = [r[0] for r in grade_rows if r[0]]
        editions = [r[0] for r in edition_rows if r[0]]
        if not subjects:
            subjects = ["数学", "英语", "语文"]
        if not grades:
            grades = ["三年级", "四年级", "五年级"]
        if not editions:
            editions = ["人教版", "北师大版"]
        return {"subjects": subjects, "grades": grades, "editions": editions}

    def list_units(self, subject: str, grade: str, edition: str) -> list[TeacherUnit]:
        rows = (
            self.db.query(TeacherUnit)
            .filter(
                and_(
                    TeacherUnit.subject == subject,
                    TeacherUnit.grade == grade,
                    TeacherUnit.edition == edition,
                )
            )
            .order_by(TeacherUnit.created_at.desc())
            .all()
        )
        return rows

    def create_or_update_unit(
        self,
        teacher_id: int,
        subject: str,
        grade: str,
        edition: str,
        unit_name: str,
        ocr_text: str | None,
        knowledge_points: str | None,
        teaching_content: str | None,
        exercise_text: str | None,
        answer_text: str | None,
        exercise_qa: str | None,
        english_words: str | None,
    ) -> TeacherUnit:
        row = (
            self.db.query(TeacherUnit)
            .filter(
                and_(
                    TeacherUnit.subject == subject,
                    TeacherUnit.grade == grade,
                    TeacherUnit.edition == edition,
                    TeacherUnit.unit_name == unit_name,
                )
            )
            .first()
        )
        if not row:
            row = TeacherUnit(
                teacher_id=teacher_id,
                subject=subject,
                grade=grade,
                edition=edition,
                unit_name=unit_name,
            )
            self.db.add(row)

        row.teacher_id = teacher_id
        row.ocr_text = ocr_text
        row.knowledge_points = knowledge_points
        row.teaching_content = teaching_content
        row.exercise_text = exercise_text
        row.answer_text = answer_text
        row.exercise_qa = exercise_qa or "\n\n".join([x for x in [exercise_text, answer_text] if x])
        row.english_words = english_words
        self.db.flush()
        return row

    def get_student_by_phone(self, phone: str) -> dict:
        profile = self.db.query(StudentProfile).filter(StudentProfile.phone == phone).first()
        if not profile:
            raise HTTPException(status_code=404, detail="未找到该手机号对应的学生")

        rows = (
            self.db.query(StudentReservation, StudentClassSession)
            .join(StudentClassSession, StudentReservation.session_id == StudentClassSession.id)
            .filter(StudentReservation.student_id == profile.student_id)
            .order_by(StudentClassSession.start_time.desc())
            .all()
        )
        reservation_ids = [r.id for r, _ in rows]
        meta_map: dict[int, TeacherSessionMeta] = {}
        if reservation_ids:
            meta_rows = (
                self.db.query(TeacherSessionMeta)
                .filter(TeacherSessionMeta.reservation_id.in_(reservation_ids))
                .all()
            )
            meta_map = {r.reservation_id: r for r in meta_rows}

        items = []
        for reservation, session in rows:
            meta = meta_map.get(reservation.id)
            items.append(
                {
                    "reservation_id": reservation.id,
                    "session_id": session.id,
                    "start_time": session.start_time,
                    "end_time": session.end_time,
                    "status": self._reservation_status_text(reservation.status, session.status, meta is not None),
                    "subject": session.subject,
                    "grade": session.grade,
                    "edition": session.edition,
                    "unit": session.unit,
                }
            )

        return {
            "student_id": profile.student_id,
            "nickname": profile.nickname,
            "phone": profile.phone,
            "reservations": items,
        }

    def list_sessions(self, teacher_id: int) -> list[dict]:
        rows = (
            self.db.query(TeacherSessionMeta, StudentClassSession, StudentProfile)
            .join(StudentClassSession, TeacherSessionMeta.session_id == StudentClassSession.id)
            .outerjoin(StudentProfile, StudentClassSession.student_id == StudentProfile.student_id)
            .filter(TeacherSessionMeta.teacher_id == teacher_id)
            .order_by(StudentClassSession.start_time.desc())
            .all()
        )
        return [self._build_session_item(meta, session, profile) for meta, session, profile in rows]

    def get_dashboard(self, teacher_id: int) -> dict:
        items = self.list_sessions(teacher_id)
        now = datetime.now(tz=CN_TZ)
        week_ago = now - timedelta(days=7)
        week_writeoff_count = sum(
            1
            for x in items
            if x["status"] == "completed"
            and x.get("settled_at")
            and x["settled_at"] >= week_ago
        )
        return {
            "pending_count": sum(1 for x in items if x["status"] == "scheduled"),
            "in_progress_count": sum(1 for x in items if x["status"] == "in_progress"),
            "completed_count": sum(1 for x in items if x["status"] == "completed"),
            "week_writeoff_count": week_writeoff_count,
        }

    def create_session(
        self,
        teacher_id: int,
        reservation_id: int,
        subject: str,
        grade: str,
        edition: str,
        unit: str,
        idempotency_key: str | None,
    ) -> dict:
        reused = self._find_idempotent_session_create(teacher_id=teacher_id, idempotency_key=idempotency_key)
        if reused:
            return reused

        reservation = (
            self.db.query(StudentReservation)
            .filter(StudentReservation.id == reservation_id)
            .with_for_update()
            .first()
        )
        if not reservation:
            raise HTTPException(status_code=404, detail="预约不存在")
        if reservation.status != "RESERVED":
            raise HTTPException(status_code=400, detail="当前预约状态不可建课")

        exists = (
            self.db.query(TeacherSessionMeta)
            .filter(TeacherSessionMeta.reservation_id == reservation_id)
            .first()
        )
        if exists:
            raise HTTPException(status_code=409, detail="该预约已生成授课信息")

        session_row = (
            self.db.query(StudentClassSession)
            .filter(StudentClassSession.id == reservation.session_id)
            .with_for_update()
            .first()
        )
        if not session_row:
            raise HTTPException(status_code=404, detail="课时不存在")

        teacher = self.get_or_create_profile(teacher_id)
        student_profile = (
            self.db.query(StudentProfile)
            .filter(StudentProfile.student_id == reservation.student_id)
            .first()
        )

        session_row.teacher_name = teacher.nickname or teacher.name
        session_row.subject = subject
        session_row.grade = grade
        session_row.edition = edition
        session_row.unit = unit
        if session_row.status not in {"PENDING", "IN_CLASS", "FINISHED"}:
            session_row.status = "PENDING"

        meta = TeacherSessionMeta(
            teacher_id=teacher_id,
            session_id=session_row.id,
            reservation_id=reservation_id,
            student_phone=student_profile.phone if student_profile else None,
            settlement_status="NOT_SETTLED",
        )
        self.db.add(meta)
        self.db.flush()
        item = self._build_session_item(meta, session_row, student_profile)
        self._log_action(
            student_id=teacher_id,
            action_type=ACTION_TEACHER_SESSION_CREATE,
            idempotency_key=idempotency_key,
            request_payload={"reservation_id": reservation_id},
            result_payload={"session_id": item["session_id"]},
        )
        return item

    def start_session(self, teacher_id: int, session_id: int) -> dict:
        meta, session_row, profile = self._get_teacher_session_or_404(teacher_id=teacher_id, session_id=session_id)
        if self._to_teacher_status(session_row.status) == "completed":
            raise HTTPException(status_code=400, detail="课程已完成，不能再次上课")
        session_row.status = "IN_CLASS"
        self.db.flush()
        return self._build_session_item(meta, session_row, profile)

    def complete_session(
        self,
        teacher_id: int,
        session_id: int,
        reward_points: int,
        teacher_message: str,
        idempotency_key: str | None,
    ) -> dict:
        if reward_points not in REWARD_OPTIONS:
            raise HTTPException(status_code=400, detail="积分值不在允许范围")

        meta, session_row, profile = self._get_teacher_session_or_404(teacher_id=teacher_id, session_id=session_id)
        if meta.settlement_status == "SETTLED":
            return self._build_session_item(meta, session_row, profile)
        if self._to_teacher_status(session_row.status) != "in_progress":
            raise HTTPException(status_code=400, detail="当前课程不在授课中状态")

        now = datetime.now(tz=CN_TZ)
        clean_message = teacher_message.strip()
        if not clean_message:
            raise HTTPException(status_code=400, detail="教师寄语不能为空")

        session_row.status = "FINISHED"
        meta.reward_points = reward_points
        meta.teacher_message = clean_message
        meta.settlement_status = "SETTLED"
        meta.settlement_idempotency_key = idempotency_key
        meta.settled_at = now

        reservation = (
            self.db.query(StudentReservation)
            .filter(StudentReservation.id == meta.reservation_id)
            .with_for_update()
            .first()
        )
        if reservation:
            reservation.status = "ATTENDED"

        account = self._get_or_create_points_account(session_row.student_id)
        balance_after = account.balance + reward_points
        account.balance = balance_after
        ledger = StudentPointsLedger(
            student_id=session_row.student_id,
            event_type="CLASS_REWARD",
            delta=reward_points,
            balance_after=balance_after,
            remark=f"老师奖励积分，session_id={session_id}",
            occurred_at=now,
        )
        self.db.add(ledger)
        self.db.flush()

        self._log_action(
            student_id=teacher_id,
            action_type=ACTION_TEACHER_SESSION_COMPLETE,
            idempotency_key=idempotency_key,
            request_payload={"session_id": session_id, "reward_points": reward_points},
            result_payload={"session_id": session_id, "settled_at": now.isoformat()},
        )
        return self._build_session_item(meta, session_row, profile)

    def update_teacher_message(self, teacher_id: int, session_id: int, teacher_message: str) -> dict:
        meta, session_row, profile = self._get_teacher_session_or_404(teacher_id=teacher_id, session_id=session_id)
        if self._to_teacher_status(session_row.status) != "completed":
            raise HTTPException(status_code=400, detail="仅已完成课程可编辑寄语")
        clean_message = teacher_message.strip()
        if not clean_message:
            raise HTTPException(status_code=400, detail="教师寄语不能为空")
        meta.teacher_message = clean_message
        self.db.flush()
        return self._build_session_item(meta, session_row, profile)

    def list_writeoff(self, teacher_id: int) -> list[dict]:
        rows = (
            self.db.query(TeacherSessionMeta, StudentClassSession, StudentProfile)
            .join(StudentClassSession, TeacherSessionMeta.session_id == StudentClassSession.id)
            .outerjoin(StudentProfile, StudentClassSession.student_id == StudentProfile.student_id)
            .filter(
                and_(
                    TeacherSessionMeta.teacher_id == teacher_id,
                    TeacherSessionMeta.settlement_status == "SETTLED",
                )
            )
            .order_by(TeacherSessionMeta.settled_at.desc())
            .all()
        )
        return [self._build_session_item(meta, session, profile) for meta, session, profile in rows]

    def _build_session_item(
        self,
        meta: TeacherSessionMeta,
        session_row: StudentClassSession,
        profile: StudentProfile | None,
    ) -> dict:
        return {
            "session_id": session_row.id,
            "reservation_id": meta.reservation_id,
            "student_id": session_row.student_id,
            "student_nickname": profile.nickname if profile else None,
            "student_phone": meta.student_phone or (profile.phone if profile else None),
            "start_time": session_row.start_time,
            "end_time": session_row.end_time,
            "subject": session_row.subject,
            "grade": session_row.grade,
            "edition": session_row.edition,
            "unit": session_row.unit,
            "status": self._to_teacher_status(session_row.status),
            "reward_points": meta.reward_points,
            "teacher_message": meta.teacher_message,
            "settled_at": meta.settled_at,
        }

    def _to_teacher_status(self, status: str) -> str:
        if status == "IN_CLASS":
            return "in_progress"
        if status in {"FINISHED", "CLOSED"}:
            return "completed"
        return "scheduled"

    def _reservation_status_text(self, reservation_status: str, session_status: str, has_meta: bool) -> str:
        if reservation_status == "CANCELLED":
            return "已取消"
        if reservation_status in {"ATTENDED", "MISSED"}:
            return "已上课"
        if self._to_teacher_status(session_status) == "in_progress":
            return "上课中"
        if has_meta:
            return "已建课"
        return "待上课"

    def _get_teacher_session_or_404(
        self,
        teacher_id: int,
        session_id: int,
    ) -> tuple[TeacherSessionMeta, StudentClassSession, StudentProfile | None]:
        row = (
            self.db.query(TeacherSessionMeta, StudentClassSession, StudentProfile)
            .join(StudentClassSession, TeacherSessionMeta.session_id == StudentClassSession.id)
            .outerjoin(StudentProfile, StudentClassSession.student_id == StudentProfile.student_id)
            .filter(
                and_(
                    TeacherSessionMeta.teacher_id == teacher_id,
                    TeacherSessionMeta.session_id == session_id,
                )
            )
            .first()
        )
        if not row:
            raise HTTPException(status_code=404, detail="授课信息不存在")
        return row[0], row[1], row[2]

    def _get_or_create_points_account(self, student_id: int) -> StudentPointsAccount:
        row = self.db.query(StudentPointsAccount).filter(StudentPointsAccount.student_id == student_id).first()
        if row:
            return row
        row = StudentPointsAccount(student_id=student_id, balance=0)
        self.db.add(row)
        self.db.flush()
        return row

    def _log_action(
        self,
        student_id: int,
        action_type: str,
        idempotency_key: str | None,
        request_payload: dict,
        result_payload: dict,
    ) -> None:
        log = StudentActionLog(
            student_id=student_id,
            action_type=action_type,
            idempotency_key=idempotency_key,
            request_json=json.dumps(request_payload, ensure_ascii=False),
            result_json=json.dumps(result_payload, ensure_ascii=False),
        )
        self.db.add(log)

    def _find_idempotent_session_create(self, teacher_id: int, idempotency_key: str | None) -> dict | None:
        if not idempotency_key:
            return None
        row = (
            self.db.query(StudentActionLog)
            .filter(
                and_(
                    StudentActionLog.student_id == teacher_id,
                    StudentActionLog.action_type == ACTION_TEACHER_SESSION_CREATE,
                    StudentActionLog.idempotency_key == idempotency_key,
                )
            )
            .order_by(StudentActionLog.id.desc())
            .first()
        )
        if not row or not row.result_json:
            return None
        try:
            payload = json.loads(row.result_json)
            session_id = int(payload["session_id"])
        except Exception:  # noqa: BLE001
            return None
        meta_row = (
            self.db.query(TeacherSessionMeta, StudentClassSession, StudentProfile)
            .join(StudentClassSession, TeacherSessionMeta.session_id == StudentClassSession.id)
            .outerjoin(StudentProfile, StudentClassSession.student_id == StudentProfile.student_id)
            .filter(
                and_(
                    TeacherSessionMeta.teacher_id == teacher_id,
                    TeacherSessionMeta.session_id == session_id,
                )
            )
            .first()
        )
        if not meta_row:
            return None
        return self._build_session_item(meta_row[0], meta_row[1], meta_row[2])
