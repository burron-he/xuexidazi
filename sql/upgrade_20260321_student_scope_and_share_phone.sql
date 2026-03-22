ALTER TABLE edu_core.class_session
    ADD COLUMN IF NOT EXISTS student_id BIGINT;

UPDATE edu_core.class_session cs
SET student_id = r.student_id
FROM edu_core.student_reservation r
WHERE cs.student_id IS NULL
  AND r.session_id = cs.id;

UPDATE edu_core.class_session
SET student_id = 10001
WHERE student_id IS NULL;

ALTER TABLE edu_core.class_session
    ALTER COLUMN student_id SET NOT NULL;

CREATE INDEX IF NOT EXISTS idx_class_session_student_time
    ON edu_core.class_session (student_id, start_time);

ALTER TABLE edu_core.student_share_record
    ADD COLUMN IF NOT EXISTS target_phone VARCHAR(32);

UPDATE edu_core.student_share_record
SET target_phone = substring(target_id from '(1[0-9]{10})')
WHERE target_phone IS NULL;

CREATE UNIQUE INDEX IF NOT EXISTS uq_student_share_record_target_phone
    ON edu_core.student_share_record (target_phone)
    WHERE target_phone IS NOT NULL;
