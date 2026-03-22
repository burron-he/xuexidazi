CREATE SCHEMA IF NOT EXISTS edu_core;

CREATE TABLE IF NOT EXISTS edu_core.teacher_profile (
    teacher_id BIGINT PRIMARY KEY,
    name VARCHAR(128) NOT NULL,
    phone VARCHAR(32) NOT NULL UNIQUE,
    nickname VARCHAR(64) NOT NULL,
    avatar_url TEXT,
    title VARCHAR(128),
    hobbies VARCHAR(255),
    gender VARCHAR(16),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS edu_core.teacher_unit (
    id BIGSERIAL PRIMARY KEY,
    teacher_id BIGINT,
    subject VARCHAR(64) NOT NULL,
    grade VARCHAR(64) NOT NULL,
    edition VARCHAR(64) NOT NULL,
    unit_name VARCHAR(128) NOT NULL,
    ocr_text TEXT,
    knowledge_points TEXT,
    teaching_content TEXT,
    exercise_qa TEXT,
    english_words TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_teacher_unit_catalog UNIQUE (subject, grade, edition, unit_name)
);

CREATE TABLE IF NOT EXISTS edu_core.teacher_session_meta (
    id BIGSERIAL PRIMARY KEY,
    teacher_id BIGINT NOT NULL,
    session_id BIGINT NOT NULL,
    reservation_id BIGINT NOT NULL,
    student_phone VARCHAR(32),
    reward_points INTEGER,
    teacher_message TEXT,
    settlement_status VARCHAR(32) NOT NULL DEFAULT 'NOT_SETTLED',
    settlement_idempotency_key VARCHAR(128),
    settled_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_teacher_session_meta_teacher_time
    ON edu_core.teacher_session_meta (teacher_id, created_at DESC);
CREATE UNIQUE INDEX IF NOT EXISTS idx_teacher_session_meta_session
    ON edu_core.teacher_session_meta (session_id);
CREATE UNIQUE INDEX IF NOT EXISTS idx_teacher_session_meta_reservation
    ON edu_core.teacher_session_meta (reservation_id);

INSERT INTO edu_core.teacher_profile (teacher_id, name, phone, nickname, title, hobbies, gender)
VALUES (90001, '李老师', '13800001111', '李老师', '数学讲师', '羽毛球', '女')
ON CONFLICT (teacher_id) DO UPDATE
SET name = EXCLUDED.name,
    phone = EXCLUDED.phone,
    nickname = EXCLUDED.nickname,
    title = EXCLUDED.title,
    hobbies = EXCLUDED.hobbies,
    gender = EXCLUDED.gender,
    updated_at = NOW();
