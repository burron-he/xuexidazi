ALTER TABLE IF EXISTS edu_core.teacher_unit
    ADD COLUMN IF NOT EXISTS exercise_text TEXT;

ALTER TABLE IF EXISTS edu_core.teacher_unit
    ADD COLUMN IF NOT EXISTS answer_text TEXT;
