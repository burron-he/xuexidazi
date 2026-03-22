from __future__ import annotations

from datetime import date, datetime, time, timedelta
import json
import re
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from sqlalchemy import and_, func
from sqlalchemy.orm import Session

from apps.ai_system.models.student_class_session import StudentClassSession
from apps.ai_system.models.student_points_account import StudentPointsAccount
from apps.ai_system.models.student_points_ledger import StudentPointsLedger
from apps.ai_system.models.student_profile import StudentProfile
from apps.ai_system.models.student_reservation import StudentReservation
from apps.ai_system.models.student_action_log import StudentActionLog
from apps.ai_system.models.student_share_record import StudentShareRecord
from apps.ai_system.models.student_sign_in_record import StudentSignInRecord


STATUS_RESERVED = "RESERVED"
STATUS_CANCELLED = "CANCELLED"
SESSION_PENDING = "PENDING"
DEFAULT_SIGN_IN_POINTS = 2
CN_TZ = ZoneInfo("Asia/Shanghai")
ACTION_RESERVATION_CREATE = "RESERVATION_CREATE"
ACTION_RESERVATION_CANCEL = "RESERVATION_CANCEL"
ACTION_SIGN_IN = "SIGN_IN"
ACTION_SHARE_CREATE = "SHARE_CREATE"
DEFAULT_SHARE_POINTS = 1000


class StudentPortalService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_or_create_profile(self, student_id: int) -> StudentProfile:
        row = self.db.query(StudentProfile).filter(StudentProfile.student_id == student_id).first()
        if row:
            return row

        row = StudentProfile(
            student_id=student_id,
            name=f"学生{student_id}",
            phone=None,
            nickname=None,
            grade=None,
            gender=None,
            hobbies=None,
            school_name=None,
        )
        self.db.add(row)
        self.db.flush()
        return row

    def get_profile(self, student_id: int) -> StudentProfile:
        return self.get_or_create_profile(student_id)

    def update_profile(
        self,
        student_id: int,
        phone: str | None,
        nickname: str,
        gender: str,
        name: str | None = None,
        avatar_url: str | None = None,
        grade: str | None = None,
        hobbies: str | None = None,
        school_name: str | None = None,
    ) -> StudentProfile:
        row = self.get_or_create_profile(student_id)
        if phone is not None:
            row.phone = phone.strip()
        row.nickname = nickname.strip()
        row.gender = gender.strip()
        row.name = name.strip() if name else row.name
        row.avatar_url = avatar_url
        row.grade = grade.strip() if grade else None
        row.hobbies = hobbies.strip() if hobbies else None
        row.school_name = school_name.strip() if school_name else None
        self.db.flush()
        return row

    def list_sessions(
        self,
        student_id: int,
        status: str | None,
        page: int,
        page_size: int,
    ) -> tuple[int, list[dict]]:
        query = self.db.query(StudentClassSession).filter(StudentClassSession.student_id == student_id)
        if status:
            query = query.filter(StudentClassSession.status == status)

        total = query.count()
        rows = (
            query.order_by(StudentClassSession.start_time.asc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )
        reservation_map = self._reservation_map(student_id, [row.id for row in rows])

        items = [
            {
                "session_id": row.id,
                "course_id": row.course_id,
                "teacher_name": row.teacher_name,
                "start_time": row.start_time,
                "end_time": row.end_time,
                "status": row.status,
                "capacity": row.capacity,
                "reserved_count": row.reserved_count,
                "subject": row.subject,
                "grade": row.grade,
                "edition": row.edition,
                "unit": row.unit,
                "reservation_status": reservation_map.get(row.id),
            }
            for row in rows
        ]
        return total, items

    def get_session(self, student_id: int, session_id: int) -> dict:
        row = (
            self.db.query(StudentClassSession)
            .filter(
                and_(
                    StudentClassSession.id == session_id,
                    StudentClassSession.student_id == student_id,
                )
            )
            .first()
        )
        if not row:
            raise HTTPException(status_code=404, detail="课时不存在")

        reservation_map = self._reservation_map(student_id, [row.id])
        return {
            "session_id": row.id,
            "course_id": row.course_id,
            "teacher_name": row.teacher_name,
            "start_time": row.start_time,
            "end_time": row.end_time,
            "status": row.status,
            "capacity": row.capacity,
            "reserved_count": row.reserved_count,
            "subject": row.subject,
            "grade": row.grade,
            "edition": row.edition,
            "unit": row.unit,
            "reservation_status": reservation_map.get(row.id),
        }

    def create_reservation(
        self,
        student_id: int,
        session_id: int | None = None,
        reservation_date: date | None = None,
        reservation_time: time | None = None,
        subject: str | None = None,
        idempotency_key: str | None = None,
    ) -> StudentReservation:
        reused = self._find_idempotent_result(
            student_id=student_id,
            action_type=ACTION_RESERVATION_CREATE,
            idempotency_key=idempotency_key,
        )
        if reused:
            reservation = (
                self.db.query(StudentReservation)
                .filter(StudentReservation.id == reused["reservation_id"])
                .first()
            )
            if reservation:
                return reservation

        session_row: StudentClassSession | None = None
        matched_by_datetime = (
            reservation_date is not None and reservation_time is not None and subject is not None and subject.strip() != ""
        )
        if session_id is not None:
            session_row = (
                self.db.query(StudentClassSession)
                .filter(
                    and_(
                        StudentClassSession.id == session_id,
                        StudentClassSession.student_id == student_id,
                    )
                )
                .with_for_update()
                .first()
            )
        elif matched_by_datetime:
            start_dt = self._compose_local_datetime(reservation_date, reservation_time)
            end_dt = start_dt + timedelta(hours=1)
            normalized_subject = subject.strip()
            session_row = (
                self.db.query(StudentClassSession)
                .filter(
                    and_(
                        StudentClassSession.student_id == student_id,
                        StudentClassSession.status == SESSION_PENDING,
                        StudentClassSession.subject == normalized_subject,
                        StudentClassSession.start_time == start_dt,
                    )
                )
                .with_for_update()
                .first()
            )
            if not session_row:
                profile = self.get_or_create_profile(student_id)
                next_session_id = (self.db.query(func.max(StudentClassSession.id)).scalar() or 0) + 1
                session_row = StudentClassSession(
                    id=next_session_id,
                    student_id=student_id,
                    course_id=0,
                    teacher_name="待分配老师",
                    start_time=start_dt,
                    end_time=end_dt,
                    status=SESSION_PENDING,
                    capacity=1,
                    reserved_count=0,
                    subject=normalized_subject,
                    grade=profile.grade,
                    edition=None,
                    unit="待排课",
                )
                self.db.add(session_row)
                self.db.flush()
        else:
            raise HTTPException(status_code=400, detail="请提供课时ID或预约日期/预约时间/学科")

        if not session_row:
            raise HTTPException(status_code=404, detail="课时不存在")
        if session_row.status != SESSION_PENDING:
            raise HTTPException(status_code=400, detail="当前课时不可预约")
        if session_row.reserved_count >= session_row.capacity:
            raise HTTPException(status_code=400, detail="课时名额已满")
        effective_session_id = session_row.id

        exists = (
            self.db.query(StudentReservation)
            .filter(
                and_(
                    StudentReservation.student_id == student_id,
                    StudentReservation.session_id == effective_session_id,
                    StudentReservation.status == STATUS_RESERVED,
                )
            )
            .first()
        )
        if exists:
            raise HTTPException(status_code=409, detail="该课时已预约")

        reserved_rows = (
            self.db.query(StudentReservation, StudentClassSession)
            .join(StudentClassSession, StudentReservation.session_id == StudentClassSession.id)
            .filter(
                and_(
                    StudentReservation.student_id == student_id,
                    StudentReservation.status == STATUS_RESERVED,
                )
            )
            .all()
        )
        for _, reserved_session in reserved_rows:
            if self._is_subject_time_conflict(
                reserved_subject=reserved_session.subject,
                reserved_start=reserved_session.start_time,
                reserved_end=reserved_session.end_time,
                current_subject=session_row.subject,
                current_start=session_row.start_time,
                current_end=session_row.end_time,
            ):
                raise HTTPException(status_code=409, detail="预约时间和学科冲突，请选择其他课时")

        row = StudentReservation(
            student_id=student_id,
            session_id=effective_session_id,
            status=STATUS_RESERVED,
        )
        self.db.add(row)
        session_row.reserved_count = session_row.reserved_count + 1
        self.db.flush()
        self._log_action(
            student_id=student_id,
            action_type=ACTION_RESERVATION_CREATE,
            idempotency_key=idempotency_key,
            request_payload={
                "session_id": session_row.id,
                "reservation_date": str(reservation_date) if reservation_date else None,
                "reservation_time": reservation_time.isoformat() if reservation_time else None,
                "subject": subject,
            },
            result_payload={"reservation_id": row.id},
        )
        return row

    def cancel_reservation(
        self,
        student_id: int,
        reservation_id: int,
        idempotency_key: str | None = None,
    ) -> StudentReservation:
        reused = self._find_idempotent_result(
            student_id=student_id,
            action_type=ACTION_RESERVATION_CANCEL,
            idempotency_key=idempotency_key,
        )
        if reused:
            reservation = (
                self.db.query(StudentReservation)
                .filter(StudentReservation.id == reused["reservation_id"])
                .first()
            )
            if reservation:
                return reservation

        row = (
            self.db.query(StudentReservation)
            .filter(StudentReservation.id == reservation_id)
            .with_for_update()
            .first()
        )
        if not row or row.student_id != student_id:
            raise HTTPException(status_code=404, detail="预约记录不存在")
        if row.status != STATUS_RESERVED:
            raise HTTPException(status_code=400, detail="当前预约不可取消")

        session_row = (
            self.db.query(StudentClassSession)
            .filter(StudentClassSession.id == row.session_id)
            .with_for_update()
            .first()
        )
        if not session_row:
            raise HTTPException(status_code=404, detail="课时不存在")

        now = datetime.now(tz=CN_TZ)
        session_start = session_row.start_time
        if session_start.tzinfo is None:
            session_start = session_start.replace(tzinfo=CN_TZ)
        if now >= session_start:
            raise HTTPException(status_code=400, detail="已开课，无法取消预约")

        row.status = STATUS_CANCELLED
        row.cancelled_at = now
        session_row.reserved_count = max(session_row.reserved_count - 1, 0)
        self.db.flush()
        self._log_action(
            student_id=student_id,
            action_type=ACTION_RESERVATION_CANCEL,
            idempotency_key=idempotency_key,
            request_payload={"reservation_id": reservation_id},
            result_payload={"reservation_id": row.id},
        )
        return row

    def list_reservations(
        self,
        student_id: int,
        status: str | None,
        page: int,
        page_size: int,
    ) -> tuple[int, list[dict]]:
        query = self.db.query(StudentReservation).filter(StudentReservation.student_id == student_id)
        if status:
            query = query.filter(StudentReservation.status == status)

        total = query.count()
        rows = (
            query.order_by(StudentReservation.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )

        session_ids = [row.session_id for row in rows]
        sessions = []
        if session_ids:
            sessions = (
                self.db.query(StudentClassSession)
                .filter(StudentClassSession.id.in_(session_ids))
                .all()
            )
        session_map = {row.id: row for row in sessions}

        items: list[dict] = []
        for row in rows:
            session_row = session_map.get(row.session_id)
            if not session_row:
                continue
            items.append(
                {
                    "reservation_id": row.id,
                    "student_id": row.student_id,
                    "session_id": row.session_id,
                    "status": row.status,
                    "created_at": row.created_at,
                    "cancelled_at": row.cancelled_at,
                    "session": {
                        "session_id": session_row.id,
                        "course_id": session_row.course_id,
                        "teacher_name": session_row.teacher_name,
                        "start_time": session_row.start_time,
                        "end_time": session_row.end_time,
                        "status": session_row.status,
                        "capacity": session_row.capacity,
                        "reserved_count": session_row.reserved_count,
                        "subject": session_row.subject,
                        "grade": session_row.grade,
                        "edition": session_row.edition,
                        "unit": session_row.unit,
                        "reservation_status": row.status,
                    },
                }
            )

        return total, items

    def get_points_account(self, student_id: int) -> StudentPointsAccount:
        row = self.db.query(StudentPointsAccount).filter(StudentPointsAccount.student_id == student_id).first()
        if row:
            return row

        row = StudentPointsAccount(student_id=student_id, balance=0)
        self.db.add(row)
        self.db.flush()
        return row

    def list_points_ledger(
        self,
        student_id: int,
        page: int,
        page_size: int,
    ) -> tuple[int, list[dict]]:
        query = self.db.query(StudentPointsLedger).filter(StudentPointsLedger.student_id == student_id)
        total = query.count()
        rows = (
            query.order_by(StudentPointsLedger.occurred_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )
        items = [
            {
                "ledger_id": row.id,
                "student_id": row.student_id,
                "event_type": row.event_type,
                "delta": row.delta,
                "balance_after": row.balance_after,
                "remark": row.remark,
                "occurred_at": row.occurred_at,
            }
            for row in rows
        ]
        return total, items

    def sign_in(self, student_id: int, idempotency_key: str | None = None) -> dict:
        reused = self._find_idempotent_result(
            student_id=student_id,
            action_type=ACTION_SIGN_IN,
            idempotency_key=idempotency_key,
        )
        if reused:
            return reused

        now = datetime.now(tz=CN_TZ)
        sign_date = now.date()
        exists = (
            self.db.query(StudentSignInRecord)
            .filter(
                and_(
                    StudentSignInRecord.student_id == student_id,
                    StudentSignInRecord.sign_date == sign_date,
                )
            )
            .first()
        )
        if exists:
            raise HTTPException(status_code=409, detail="今日已签到")

        account = self.get_points_account(student_id)
        balance_after = account.balance + DEFAULT_SIGN_IN_POINTS
        account.balance = balance_after

        ledger = StudentPointsLedger(
            student_id=student_id,
            event_type="SIGN_IN",
            delta=DEFAULT_SIGN_IN_POINTS,
            balance_after=balance_after,
            remark="每日签到积分",
        )
        self.db.add(ledger)

        record = StudentSignInRecord(
            student_id=student_id,
            sign_date=sign_date,
            points_awarded=DEFAULT_SIGN_IN_POINTS,
        )
        self.db.add(record)
        self.db.flush()

        payload = {
            "record_id": record.id,
            "student_id": student_id,
            "sign_date": sign_date,
            "points_awarded": DEFAULT_SIGN_IN_POINTS,
            "balance_after": balance_after,
            "created_at": record.created_at,
        }
        self._log_action(
            student_id=student_id,
            action_type=ACTION_SIGN_IN,
            idempotency_key=idempotency_key,
            request_payload={"sign_date": str(sign_date)},
            result_payload={
                "record_id": record.id,
                "student_id": student_id,
                "sign_date": str(sign_date),
                "points_awarded": DEFAULT_SIGN_IN_POINTS,
                "balance_after": balance_after,
                "created_at": record.created_at.isoformat() if record.created_at else None,
            },
        )
        return payload

    def create_share(
        self,
        student_id: int,
        target_type: str,
        target_id: str,
        source_page: str | None,
        idempotency_key: str | None = None,
    ) -> StudentShareRecord:
        target_type = (target_type or "").strip()
        target_id = (target_id or "").strip()
        source_page = source_page.strip() if source_page else None
        if not target_type:
            raise HTTPException(status_code=400, detail="分享类型不能为空")
        if not target_id:
            raise HTTPException(status_code=400, detail="分享目标不能为空")
        if len(target_type) > 32 or len(target_id) > 64 or (source_page and len(source_page) > 64):
            raise HTTPException(status_code=400, detail="分享字段长度超限")

        reused = self._find_idempotent_result(
            student_id=student_id,
            action_type=ACTION_SHARE_CREATE,
            idempotency_key=idempotency_key,
        )
        if reused:
            record = (
                self.db.query(StudentShareRecord)
                .filter(StudentShareRecord.id == reused["record_id"])
                .first()
            )
            if record:
                return record

        phone = self._extract_phone(target_id)
        if phone:
            exists_by_phone = (
                self.db.query(StudentShareRecord.id)
                .filter(StudentShareRecord.target_phone == phone)
                .first()
            )
            if exists_by_phone:
                raise HTTPException(status_code=409, detail="该手机号已分享，请勿重复提交")

        row = StudentShareRecord(
            student_id=student_id,
            target_type=target_type,
            target_id=target_id,
            target_phone=phone,
            source_page=source_page,
        )
        self.db.add(row)

        account = self.get_points_account(student_id)
        balance_after = account.balance + DEFAULT_SHARE_POINTS
        account.balance = balance_after

        ledger = StudentPointsLedger(
            student_id=student_id,
            event_type="SHARE",
            delta=DEFAULT_SHARE_POINTS,
            balance_after=balance_after,
            remark="分享有礼奖励积分",
        )
        self.db.add(ledger)

        self.db.flush()
        self._log_action(
            student_id=student_id,
            action_type=ACTION_SHARE_CREATE,
            idempotency_key=idempotency_key,
            request_payload={
                "target_type": target_type,
                "target_id": target_id,
                "source_page": source_page,
            },
            result_payload={"record_id": row.id, "balance_after": balance_after},
        )
        return row

    def list_shares(
        self,
        student_id: int,
        page: int,
        page_size: int,
    ) -> tuple[int, list[dict]]:
        query = self.db.query(StudentShareRecord).filter(StudentShareRecord.student_id == student_id)
        total = query.count()
        rows = (
            query.order_by(StudentShareRecord.shared_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )
        items = [
            {
                "record_id": row.id,
                "student_id": row.student_id,
                "target_type": row.target_type,
                "target_id": row.target_id,
                "source_page": row.source_page,
                "shared_at": row.shared_at,
            }
            for row in rows
        ]
        return total, items

    def get_home(self, student_id: int) -> dict:
        profile = self.get_or_create_profile(student_id)
        account = self.get_points_account(student_id)

        now = datetime.now(tz=CN_TZ)
        start_of_day = datetime(now.year, now.month, now.day, tzinfo=CN_TZ)
        end_of_day = datetime(now.year, now.month, now.day, 23, 59, 59, tzinfo=CN_TZ)

        today_session_count = (
            self.db.query(func.count(StudentClassSession.id))
            .filter(
                and_(
                    StudentClassSession.student_id == student_id,
                    StudentClassSession.start_time >= start_of_day,
                    StudentClassSession.start_time <= end_of_day,
                )
            )
            .scalar()
            or 0
        )

        next_row = (
            self.db.query(StudentClassSession)
            .filter(
                and_(
                    StudentClassSession.student_id == student_id,
                    StudentClassSession.start_time >= now,
                )
            )
            .order_by(StudentClassSession.start_time.asc())
            .first()
        )
        next_session = None
        if next_row:
            reservation_map = self._reservation_map(student_id, [next_row.id])
            next_session = {
                "session_id": next_row.id,
                "course_id": next_row.course_id,
                "teacher_name": next_row.teacher_name,
                "start_time": next_row.start_time,
                "end_time": next_row.end_time,
                "status": next_row.status,
                "capacity": next_row.capacity,
                "reserved_count": next_row.reserved_count,
                "subject": next_row.subject,
                "grade": next_row.grade,
                "edition": next_row.edition,
                "unit": next_row.unit,
                "reservation_status": reservation_map.get(next_row.id),
            }

        signed_in_today = (
            self.db.query(StudentSignInRecord)
            .filter(
                and_(
                    StudentSignInRecord.student_id == student_id,
                    StudentSignInRecord.sign_date == now.date(),
                )
            )
            .first()
            is not None
        )

        return {
            "student_id": student_id,
            "profile": {
                "student_id": profile.student_id,
                "name": profile.name,
                "phone": profile.phone,
                "nickname": profile.nickname,
                "avatar_url": profile.avatar_url,
                "grade": profile.grade,
                "gender": profile.gender,
                "hobbies": profile.hobbies,
                "school_name": profile.school_name,
            },
            "points_balance": account.balance,
            "signed_in_today": signed_in_today,
            "today_session_count": today_session_count,
            "next_session": next_session,
        }

    def _reservation_map(self, student_id: int, session_ids: list[int]) -> dict[int, str]:
        if not session_ids:
            return {}

        rows = (
            self.db.query(StudentReservation)
            .filter(
                and_(
                    StudentReservation.student_id == student_id,
                    StudentReservation.session_id.in_(session_ids),
                )
            )
            .all()
        )
        return {row.session_id: row.status for row in rows}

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

    def _find_idempotent_result(
        self,
        student_id: int,
        action_type: str,
        idempotency_key: str | None,
    ) -> dict | None:
        if not idempotency_key:
            return None

        row = (
            self.db.query(StudentActionLog)
            .filter(
                and_(
                    StudentActionLog.student_id == student_id,
                    StudentActionLog.action_type == action_type,
                    StudentActionLog.idempotency_key == idempotency_key,
                )
            )
            .order_by(StudentActionLog.id.desc())
            .first()
        )
        if not row or not row.result_json:
            return None
        try:
            return json.loads(row.result_json)
        except json.JSONDecodeError:
            return None

    def _extract_phone(self, text: str | None) -> str | None:
        if not text:
            return None
        matches = re.findall(r"1\d{10}", text)
        if not matches:
            return None
        return matches[-1]

    def _is_subject_time_conflict(
        self,
        reserved_subject: str | None,
        reserved_start: datetime,
        reserved_end: datetime,
        current_subject: str | None,
        current_start: datetime,
        current_end: datetime,
    ) -> bool:
        if reserved_subject and current_subject and reserved_subject != current_subject:
            return False
        return self._is_time_overlap(reserved_start, reserved_end, current_start, current_end)

    def _is_time_overlap(
        self,
        start_a: datetime,
        end_a: datetime,
        start_b: datetime,
        end_b: datetime,
    ) -> bool:
        a_start, a_end = self._normalize_range(start_a, end_a)
        b_start, b_end = self._normalize_range(start_b, end_b)
        return a_start < b_end and b_start < a_end

    def _normalize_range(self, start: datetime, end: datetime) -> tuple[datetime, datetime]:
        start_dt = start if start.tzinfo else start.replace(tzinfo=CN_TZ)
        end_dt = end if end.tzinfo else end.replace(tzinfo=CN_TZ)
        return start_dt, end_dt

    def _compose_local_datetime(self, reservation_date: date, reservation_time: time) -> datetime:
        naive = datetime.combine(reservation_date, reservation_time)
        return naive.replace(tzinfo=CN_TZ)
