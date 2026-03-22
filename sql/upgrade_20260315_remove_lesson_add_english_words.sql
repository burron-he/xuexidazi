BEGIN;

ALTER TABLE IF EXISTS edu_ai.knowledge_point_result
    ADD COLUMN IF NOT EXISTS english_words_json TEXT;

COMMENT ON COLUMN edu_ai.knowledge_point_result.english_words_json IS '英语词表JSON数组，仅英语内容时写入。';

DROP INDEX IF EXISTS edu_ai.uq_public_content_course_key;

ALTER TABLE IF EXISTS edu_ai.public_content
    DROP COLUMN IF EXISTS lesson;

CREATE UNIQUE INDEX IF NOT EXISTS uq_public_content_course_key
ON edu_ai.public_content(course_unique_key)
WHERE subject IS NOT NULL
  AND grade IS NOT NULL
  AND edition IS NOT NULL
  AND unit IS NOT NULL
  AND course_unique_key IS NOT NULL;

COMMIT;
