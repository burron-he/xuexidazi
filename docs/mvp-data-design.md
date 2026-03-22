# AI 模块 MVP 数据设计（对齐当前实现）

本文是简版，详细版见：
- [AI 数据设计](/Users/hejianglong/xuexidazi/docs/modules/ai-system/DATA_DESIGN.md)
- [AI 工作流](/Users/hejianglong/xuexidazi/docs/modules/ai-system/WORKFLOW.md)

## 1. MVP 范围

1. 上传：最多 15 张，仅图片，单张 <=10MB，总量 <=30MB
2. 压缩：单张 >1MB 自动压缩（Pillow）
3. 预处理：OpenCV 自动方向归一
4. OCR：百度主链路 + 单次旋转补偿 + Qwen-VL 兜底
5. 准入：content_gate（DB 规则初判，必要时 Qwen-VL 二判）
6. 生成：`qwen-plus` 一次生成核心字段
7. 审核：Qwen 门控不通过才 DeepSeek
8. 落库：结果表 + 版本表 + 事件与耗时表

## 2. 核心输出字段

1. `subject`
2. `grade`
3. `edition`
4. `unit`
5. `course_content`
6. `knowledge`
7. `explanation`
8. `exercise`
9. `answer`
10. `english_words`（英语场景）

## 3. 关键表

1. `document_task`
2. `document_file`
3. `preprocess_record`
4. `ocr_result`
5. `ocr_content`
6. `document_section`
7. `knowledge_point_result`
8. `explanation_result`
9. `exercise_result`
10. `review_result`
11. `public_content`
12. `public_content_version`
13. `content_gate_rule`
14. `content_gate_rule_suggestion`
15. `generation_gate_alert`
16. `provider_call_log`
17. `api_stage_timing`
18. `pipeline_event_log`

## 4. 关键口径

1. `lesson` 已移除，仅保留 `subject/grade/edition/unit`
2. `explanation` 长度约束为 `100~2000` 字
3. 外部耗时统计只看第三方接口，不含本地计算
4. content_gate 通过后，generation 的 `supported=false` 只告警不终止

## 5. 建表与升级

1. 初始化：`sql/mvp_schema.sql`
2. 规则标签：`sql/content_gate_add_tags.sql`
3. 规则种子：`sql/content_gate_seed_rules.sql`
4. 字段升级：`sql/upgrade_20260315_remove_lesson_add_english_words.sql`
