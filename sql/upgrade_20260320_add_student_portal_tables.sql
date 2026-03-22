CREATE SCHEMA IF NOT EXISTS edu_core;
CREATE SCHEMA IF NOT EXISTS edu_points;

CREATE TABLE IF NOT EXISTS edu_core.student_profile (
    student_id BIGINT PRIMARY KEY,
    name VARCHAR(128) NOT NULL,
    avatar_url VARCHAR(512),
    grade VARCHAR(64),
    school_name VARCHAR(128),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS edu_core.class_session (
    id BIGSERIAL PRIMARY KEY,
    student_id BIGINT NOT NULL,
    course_id BIGINT NOT NULL,
    teacher_name VARCHAR(128) NOT NULL,
    start_time TIMESTAMPTZ NOT NULL,
    end_time TIMESTAMPTZ NOT NULL,
    status VARCHAR(32) NOT NULL DEFAULT 'PENDING',
    capacity INTEGER NOT NULL DEFAULT 1,
    reserved_count INTEGER NOT NULL DEFAULT 0,
    subject VARCHAR(64),
    grade VARCHAR(64),
    edition VARCHAR(64),
    unit VARCHAR(128),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_class_session_start_time ON edu_core.class_session (start_time);
CREATE INDEX IF NOT EXISTS idx_class_session_status ON edu_core.class_session (status);
CREATE INDEX IF NOT EXISTS idx_class_session_student_time ON edu_core.class_session (student_id, start_time);

CREATE TABLE IF NOT EXISTS edu_core.student_reservation (
    id BIGSERIAL PRIMARY KEY,
    student_id BIGINT NOT NULL,
    session_id BIGINT NOT NULL REFERENCES edu_core.class_session(id),
    status VARCHAR(32) NOT NULL DEFAULT 'RESERVED',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    cancelled_at TIMESTAMPTZ,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_student_session_reserved UNIQUE (student_id, session_id, status)
);

CREATE INDEX IF NOT EXISTS idx_student_reservation_student_status
    ON edu_core.student_reservation (student_id, status);
CREATE INDEX IF NOT EXISTS idx_student_reservation_session
    ON edu_core.student_reservation (session_id);

CREATE TABLE IF NOT EXISTS edu_core.student_share_record (
    id BIGSERIAL PRIMARY KEY,
    student_id BIGINT NOT NULL,
    target_type VARCHAR(32) NOT NULL,
    target_id VARCHAR(64) NOT NULL,
    target_phone VARCHAR(32),
    source_page VARCHAR(64),
    shared_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_student_share_record_student_time
    ON edu_core.student_share_record (student_id, shared_at);
CREATE UNIQUE INDEX IF NOT EXISTS uq_student_share_record_target_phone
    ON edu_core.student_share_record (target_phone)
    WHERE target_phone IS NOT NULL;

CREATE TABLE IF NOT EXISTS edu_core.student_action_log (
    id BIGSERIAL PRIMARY KEY,
    student_id BIGINT NOT NULL,
    action_type VARCHAR(64) NOT NULL,
    idempotency_key VARCHAR(128),
    request_json TEXT,
    result_json TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_student_action_log_student_time
    ON edu_core.student_action_log (student_id, created_at DESC);
CREATE UNIQUE INDEX IF NOT EXISTS uq_student_action_log_idempotency
    ON edu_core.student_action_log (student_id, action_type, idempotency_key)
    WHERE idempotency_key IS NOT NULL;

CREATE TABLE IF NOT EXISTS edu_points.points_account (
    student_id BIGINT PRIMARY KEY,
    balance INTEGER NOT NULL DEFAULT 0,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS edu_points.points_ledger (
    id BIGSERIAL PRIMARY KEY,
    student_id BIGINT NOT NULL,
    event_type VARCHAR(32) NOT NULL,
    delta INTEGER NOT NULL,
    balance_after INTEGER NOT NULL,
    remark TEXT,
    occurred_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_points_ledger_student_time
    ON edu_points.points_ledger (student_id, occurred_at DESC);

CREATE TABLE IF NOT EXISTS edu_points.sign_in_record (
    id BIGSERIAL PRIMARY KEY,
    student_id BIGINT NOT NULL,
    sign_date DATE NOT NULL,
    points_awarded INTEGER NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_sign_in_student_date UNIQUE (student_id, sign_date)
);

CREATE INDEX IF NOT EXISTS idx_sign_in_record_student_date
    ON edu_points.sign_in_record (student_id, sign_date DESC);
