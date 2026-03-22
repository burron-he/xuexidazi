from __future__ import annotations

from datetime import datetime, timedelta
import unittest

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from apps.ai_system.models.student_action_log import StudentActionLog
from apps.ai_system.models.student_class_session import StudentClassSession
from apps.ai_system.models.student_points_account import StudentPointsAccount
from apps.ai_system.models.student_points_ledger import StudentPointsLedger
from apps.ai_system.models.student_profile import StudentProfile
from apps.ai_system.models.student_reservation import StudentReservation
from apps.ai_system.models.student_share_record import StudentShareRecord
from apps.ai_system.models.student_sign_in_record import StudentSignInRecord
from apps.ai_system.services.student_portal_service import StudentPortalService


class StudentPortalServiceTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.engine = create_engine("sqlite:///:memory:")
        with self.engine.begin() as conn:
            conn.exec_driver_sql("ATTACH DATABASE ':memory:' AS edu_core")
            conn.exec_driver_sql("ATTACH DATABASE ':memory:' AS edu_points")
            conn.exec_driver_sql(
                """
                CREATE TABLE edu_core.student_profile (
                    student_id INTEGER PRIMARY KEY,
                    name TEXT NOT NULL,
                    phone TEXT,
                    nickname TEXT,
                    avatar_url TEXT,
                    grade TEXT,
                    gender TEXT,
                    hobbies TEXT,
                    school_name TEXT,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            conn.exec_driver_sql(
                """
                CREATE TABLE edu_core.class_session (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    student_id INTEGER NOT NULL,
                    course_id INTEGER NOT NULL,
                    teacher_name TEXT NOT NULL,
                    start_time TEXT NOT NULL,
                    end_time TEXT NOT NULL,
                    status TEXT NOT NULL,
                    capacity INTEGER NOT NULL,
                    reserved_count INTEGER NOT NULL DEFAULT 0,
                    subject TEXT,
                    grade TEXT,
                    edition TEXT,
                    unit TEXT,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            conn.exec_driver_sql(
                """
                CREATE TABLE edu_core.student_reservation (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    student_id INTEGER NOT NULL,
                    session_id INTEGER NOT NULL,
                    status TEXT NOT NULL,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    cancelled_at TEXT,
                    updated_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            conn.exec_driver_sql(
                """
                CREATE TABLE edu_core.student_share_record (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    student_id INTEGER NOT NULL,
                    target_type TEXT NOT NULL,
                    target_id TEXT NOT NULL,
                    target_phone TEXT,
                    source_page TEXT,
                    shared_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            conn.exec_driver_sql(
                """
                CREATE TABLE edu_core.student_action_log (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    student_id INTEGER NOT NULL,
                    action_type TEXT NOT NULL,
                    idempotency_key TEXT,
                    request_json TEXT,
                    result_json TEXT,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            conn.exec_driver_sql(
                """
                CREATE TABLE edu_points.points_account (
                    student_id INTEGER PRIMARY KEY,
                    balance INTEGER NOT NULL,
                    updated_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            conn.exec_driver_sql(
                """
                CREATE TABLE edu_points.points_ledger (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    student_id INTEGER NOT NULL,
                    event_type TEXT NOT NULL,
                    delta INTEGER NOT NULL,
                    balance_after INTEGER NOT NULL,
                    remark TEXT,
                    occurred_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            conn.exec_driver_sql(
                """
                CREATE TABLE edu_points.sign_in_record (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    student_id INTEGER NOT NULL,
                    sign_date TEXT NOT NULL,
                    points_awarded INTEGER NOT NULL,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
                """
            )

        self.Session = sessionmaker(bind=self.engine, autocommit=False, autoflush=False)
        self.db = self.Session()
        self.service = StudentPortalService(self.db)

    def tearDown(self) -> None:
        self.db.close()
        self.engine.dispose()

    def test_create_reservation_and_cancel(self) -> None:
        session_row = StudentClassSession(
            id=1,
            student_id=10001,
            course_id=100,
            teacher_name="李老师",
            start_time=datetime.now() + timedelta(hours=2),
            end_time=datetime.now() + timedelta(hours=3),
            status="PENDING",
            capacity=2,
            reserved_count=0,
        )
        self.db.add(session_row)
        self.db.commit()

        reservation = self.service.create_reservation(student_id=10001, session_id=1)
        self.db.commit()

        self.assertEqual(reservation.status, "RESERVED")
        self.assertEqual(session_row.reserved_count, 1)

        cancelled = self.service.cancel_reservation(student_id=10001, reservation_id=reservation.id)
        self.db.commit()

        self.assertEqual(cancelled.status, "CANCELLED")
        self.assertEqual(session_row.reserved_count, 0)

    def test_create_reservation_allow_different_subject_same_time(self) -> None:
        base_start = datetime.now() + timedelta(hours=4)
        base_end = base_start + timedelta(hours=1)
        s1 = StudentClassSession(
            id=11,
            student_id=20001,
            course_id=201,
            teacher_name="李老师",
            start_time=base_start,
            end_time=base_end,
            status="PENDING",
            capacity=10,
            reserved_count=0,
            subject="数学",
        )
        s2 = StudentClassSession(
            id=12,
            student_id=20001,
            course_id=202,
            teacher_name="王老师",
            start_time=base_start,
            end_time=base_end,
            status="PENDING",
            capacity=10,
            reserved_count=0,
            subject="英语",
        )
        self.db.add_all([s1, s2])
        self.db.commit()

        self.service.create_reservation(student_id=20001, session_id=11)
        self.db.commit()
        second = self.service.create_reservation(student_id=20001, session_id=12)
        self.db.commit()
        self.assertEqual(second.status, "RESERVED")

    def test_create_reservation_block_same_subject_overlap(self) -> None:
        base_start = datetime.now() + timedelta(hours=6)
        s1 = StudentClassSession(
            id=21,
            student_id=20002,
            course_id=301,
            teacher_name="李老师",
            start_time=base_start,
            end_time=base_start + timedelta(hours=1),
            status="PENDING",
            capacity=10,
            reserved_count=0,
            subject="数学",
        )
        s2 = StudentClassSession(
            id=22,
            student_id=20002,
            course_id=302,
            teacher_name="赵老师",
            start_time=base_start + timedelta(minutes=30),
            end_time=base_start + timedelta(hours=1, minutes=30),
            status="PENDING",
            capacity=10,
            reserved_count=0,
            subject="数学",
        )
        self.db.add_all([s1, s2])
        self.db.commit()

        self.service.create_reservation(student_id=20002, session_id=21)
        self.db.commit()
        with self.assertRaises(HTTPException):
            self.service.create_reservation(student_id=20002, session_id=22)

    def test_sign_in_daily_once(self) -> None:
        first = self.service.sign_in(student_id=10001)
        self.db.commit()

        self.assertEqual(first["points_awarded"], 2)
        self.assertEqual(first["balance_after"], 2)

        with self.assertRaises(HTTPException):
            self.service.sign_in(student_id=10001)

    def test_sign_in_idempotency(self) -> None:
        first = self.service.sign_in(student_id=10002, idempotency_key="k-001")
        self.db.commit()

        again = self.service.sign_in(student_id=10002, idempotency_key="k-001")

        self.assertEqual(first["record_id"], again["record_id"])
        self.assertEqual(first["balance_after"], again["balance_after"])

    def test_share_reward_points_and_idempotency(self) -> None:
        first = self.service.create_share(
            student_id=10003,
            target_type="REFERRAL",
            target_id="demo",
            source_page="share",
            idempotency_key="share-k-001",
        )
        self.db.commit()

        account = self.service.get_points_account(student_id=10003)
        self.assertEqual(account.balance, 1000)

        ledger_total, ledger_items = self.service.list_points_ledger(student_id=10003, page=1, page_size=10)
        self.assertEqual(ledger_total, 1)
        self.assertEqual(ledger_items[0]["event_type"], "SHARE")
        self.assertEqual(ledger_items[0]["delta"], 1000)

        second = self.service.create_share(
            student_id=10003,
            target_type="REFERRAL",
            target_id="demo",
            source_page="share",
            idempotency_key="share-k-001",
        )
        self.db.commit()
        self.assertEqual(first.id, second.id)

        account2 = self.service.get_points_account(student_id=10003)
        self.assertEqual(account2.balance, 1000)

    def test_share_phone_only_once(self) -> None:
        self.service.create_share(
            student_id=10004,
            target_type="REFERRAL",
            target_id="张三|小团子|13800001234",
            source_page="share",
            idempotency_key="share-phone-001",
        )
        self.db.commit()

        with self.assertRaises(HTTPException):
            self.service.create_share(
                student_id=10005,
                target_type="REFERRAL",
                target_id="李四|小李|13800001234",
                source_page="share",
                idempotency_key="share-phone-002",
            )

    def test_share_length_validation(self) -> None:
        with self.assertRaises(HTTPException):
            self.service.create_share(
                student_id=10006,
                target_type="REFERRAL",
                target_id="x" * 65,
                source_page="share",
                idempotency_key="share-long-001",
            )

    def test_create_reservation_by_datetime_create_session(self) -> None:
        today = datetime.now().date()
        reservation = self.service.create_reservation(
            student_id=30001,
            reservation_date=today,
            reservation_time=datetime.now().replace(hour=20, minute=0, second=0, microsecond=0).time(),
            subject="物理",
            idempotency_key="reserve-by-time-001",
        )
        self.db.commit()
        self.assertEqual(reservation.status, "RESERVED")
        session_row = self.db.query(StudentClassSession).filter(StudentClassSession.id == reservation.session_id).first()
        self.assertIsNotNone(session_row)
        self.assertEqual(session_row.student_id, 30001)
        self.assertEqual(session_row.subject, "物理")

    def test_list_sessions_and_home_student_scope(self) -> None:
        base_start = datetime.now() + timedelta(hours=1)
        self.db.add_all(
            [
                StudentClassSession(
                    id=31,
                    student_id=40001,
                    course_id=401,
                    teacher_name="A老师",
                    start_time=base_start,
                    end_time=base_start + timedelta(hours=1),
                    status="PENDING",
                    capacity=3,
                    reserved_count=0,
                    subject="数学",
                ),
                StudentClassSession(
                    id=32,
                    student_id=40002,
                    course_id=402,
                    teacher_name="B老师",
                    start_time=base_start,
                    end_time=base_start + timedelta(hours=1),
                    status="PENDING",
                    capacity=3,
                    reserved_count=0,
                    subject="数学",
                ),
            ]
        )
        self.db.commit()

        total, items = self.service.list_sessions(student_id=40001, status=None, page=1, page_size=20)
        self.assertEqual(total, 1)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["session_id"], 31)

        home = self.service.get_home(student_id=40001)
        self.assertEqual(home["today_session_count"], 1)


if __name__ == "__main__":
    unittest.main()
