# MIGRATIONS（当前状态）

## 已有 SQL

1. `sql/mvp_schema.sql`
2. `sql/upgrade_20260315_remove_lesson_add_english_words.sql`
3. `sql/content_gate_add_tags.sql`
4. `sql/content_gate_seed_rules.sql`

## 迁移原则

1. 先迁移后发版
2. 新增非空列要有默认值或分步迁移
3. 索引变更要评估锁影响
4. 兼容历史结果回填逻辑

## 近期结构重点

1. `api_stage_timing`（耗时口径）
2. `content_gate_rule` / `content_gate_rule_suggestion`
3. `generation_gate_alert`
4. `public_content` / `public_content_version`
