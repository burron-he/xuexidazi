# AI 系统数据设计（当前实现）

## 1. 目标

数据设计要支持三件事：

1. 任务全链路可追溯（每一步做了什么、用了哪个接口、耗时多少）
2. 生成结果可治理（可审核、可回滚、可比对）
3. 规则可运营（content_gate 规则库可页面化增删改查）

## 2. 存储分层

## 2.1 结构化数据（PostgreSQL）

- 数据库：`xuexidazi`
- schema：`edu_ai`

## 2.2 大对象（OSS / 本地对象索引）

统一通过 `edu_ai.storage_object` 管理引用，典型对象：

1. 原图、压缩图、OpenCV 处理图
2. OCR 原始响应
3. LLM 原始输入输出
4. 结果文本归档（course_content / knowledge / explanation / exercise / answer）

## 3. 业务主链路（数据视角）

```text
上传
  -> document_task / document_file
  -> preprocess_record
  -> ocr_result / ocr_content
  -> content_gate决策
  -> document_section
  -> knowledge_point_result / explanation_result / exercise_result
  -> review_result
  -> public_content / public_content_version
  -> pipeline_event_log / api_stage_timing / provider_call_log
```

## 4. 核心表（当前重点）

1. `edu_ai.document_task`：任务主表（状态、失败码、失败阶段、时间）
2. `edu_ai.document_file`：任务下文件表（页序、文件元信息）
3. `edu_ai.preprocess_record`：OpenCV 处理结果与可用性判定
4. `edu_ai.ocr_result`：每图 OCR 汇总结果
5. `edu_ai.ocr_content`：OCR 行文本
6. `edu_ai.document_section`：结构化 section
7. `edu_ai.knowledge_point_result`：知识点结果（含 `english_words_json`）
8. `edu_ai.explanation_result`：讲解结果
9. `edu_ai.exercise_result`：练习与答案
10. `edu_ai.review_result`：审核结果（Qwen门控/DeepSeek）
11. `edu_ai.public_content`：课程生效内容
12. `edu_ai.public_content_version`：公共内容版本
13. `edu_ai.content_gate_rule`：规则库
14. `edu_ai.content_gate_rule_suggestion`：建议规则
15. `edu_ai.generation_gate_alert`：content_gate 通过但 generation 返回 `supported=false` 的告警详情
16. `edu_ai.provider_call_log`：外部调用总账
17. `edu_ai.api_stage_timing`：外部接口耗时明细
18. `edu_ai.pipeline_event_log`：阶段事件流水

## 5. 关键字段口径

## 5.1 课程元信息

生成字段：

1. `subject`
2. `grade`
3. `edition`
4. `unit`

说明：已去掉 `lesson`（课程唯一键也按四字段）。

## 5.2 英语词表

- 字段：`knowledge_point_result.english_words_json`
- 类型：JSON 字符串（数组）
- 规则：
1. 英语场景优先提取单元词汇
2. 无法定位单元时生成相关词汇（默认目标 50）

## 5.3 文本内容

1. `course_content`：OCR 事实层文本
2. `knowledge`：知识点与结构化分析
3. `explanation`：讲解（100~2000 字）
4. `exercise`：练习
5. `answer`：答案

## 6. 规则与准入

content_gate 决策链：

1. DB 规则初判（白/黑名单 + 标签）
2. 不确定或多图冲突时，调用 Qwen-VL 二判
3. 任务级汇总后输出 `pass/reject`

拒绝时：

- `fail_stage=content_gate`
- `fail_code=AI_UNSUPPORTED_IMAGE`

## 7. 耗时统计口径

`api_stage_timing` 只统计外部接口调用，不含本地计算：

计入：

1. 百度 OCR
2. 阿里 Qwen（plus / vl）
3. DeepSeek

不计入：

1. OpenCV
2. 文本拼装、JSON解析
3. SQL 执行与落库

## 8. 重要索引建议

1. `pipeline_event_log(task_id, created_at desc)`
2. `api_stage_timing(task_id, stage_name, created_at desc)`
3. `content_gate_rule(rule_type, enabled, priority)`
4. `content_gate_rule_suggestion(suggestion_date, status)`
5. `generation_gate_alert(task_id, created_at desc)`

## 9. 迁移清单

1. `sql/mvp_schema.sql`
2. `sql/content_gate_add_tags.sql`
3. `sql/content_gate_seed_rules.sql`
4. `sql/upgrade_20260315_remove_lesson_add_english_words.sql`

执行顺序按上面从 1 到 4。
