INSERT INTO edu_ai.content_gate_rule
    (rule_type, keyword, weight, priority, enabled, source, note, created_by, updated_by)
VALUES
    ('whitelist', 'english', 1, 120, TRUE, 'manual', 'tag', 0, 0),
    ('whitelist', 'lesson', 1, 120, TRUE, 'manual', 'tag', 0, 0),
    ('whitelist', 'unit', 1, 120, TRUE, 'manual', 'tag', 0, 0),
    ('whitelist', 'read', 1, 120, TRUE, 'manual', 'tag', 0, 0),
    ('whitelist', 'listen', 1, 120, TRUE, 'manual', 'tag', 0, 0)
ON CONFLICT (rule_type, keyword) DO UPDATE
SET
    enabled = EXCLUDED.enabled,
    weight = EXCLUDED.weight,
    priority = EXCLUDED.priority,
    note = EXCLUDED.note,
    updated_by = EXCLUDED.updated_by,
    updated_at = NOW();
