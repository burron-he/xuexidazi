# AI 工作流执行说明（详细版）

## 1. 目标与范围

本文档描述当前 AI 模块在生产代码中的真实执行链路，重点覆盖：

1. 每个阶段先后顺序
2. 每个阶段调用的技术模块与外部 API
3. 每个阶段输入/输出与落库位置
4. 每个阶段失败时的处理方式
5. 阶段间门控关系（谁决定下一步）

对应代码主入口：

- `apps/ai_system/services/ai_pipeline_service.py`

## 2. 总流程（主链路）

```text
上传文件
  -> 创建任务与文件记录
  -> 触发 run(task_id)
  -> preprocess(OpenCV自动方向修正)
  -> OCR(百度主 + 低质旋转补偿 + Qwen-VL兜底)
  -> struct(章节组织)
  -> content_gate(规则初判 + 必要时Qwen-VL二判)
  -> generation(qwen-plus)
  -> review(先Qwen门控，不通过才DeepSeek)
  -> 完成/失败
```

## 3. 阶段详解

## 3.1 上传阶段

入口接口：

- `POST /api/v1/ai-system/textbook-tasks/upload-files`

执行动作：

1. 校验上传数量：最多 15 张
2. 校验 MIME 与扩展名：仅图片
3. 流式写入本地文件（分块）
4. 单张 >1MB 时触发 Pillow 压缩
5. 创建任务与文件记录：
   - `edu_ai.document_task`
   - `edu_ai.document_file`
   - `edu_ai.storage_object`

说明：

1. 上传阶段不调用外部 OCR/LLM API
2. 上传阶段失败会直接返回 HTTP 错误，不进入工作流

## 3.2 工作流启动阶段

入口接口：

- `POST /api/v1/internal/ai-system/workflows/tasks/{task_id}/run`

执行动作：

1. 将任务状态推进为 `preprocessing`
2. 写入事件日志 `pipeline_event_log`（start）

## 3.3 预处理阶段（OpenCV）

使用模块：

- OpenCV（本地计算，不是外部 API）

执行动作：

1. 读取原图
2. 自动方向打分并旋转到最优方向
3. 生成预处理图并落 `storage_object`
4. 写 `preprocess_record`

落库：

- `edu_ai.preprocess_record`
- `edu_ai.storage_object`（preprocess 图）
- `edu_ai.pipeline_event_log`

说明：

1. 当前阶段主要做方向归一，不统计到 `api-timings`
2. 预处理不通过（或强制拒绝）会直接任务失败

## 3.4 OCR 阶段

### 3.4.1 百度 OCR 主链路

调用顺序（降级）：

1. `accurate_basic`
2. `accurate`
3. `general_basic`
4. `general`

执行动作：

1. 调百度 OCR
2. 成功后提取 `words_result`
3. 记录外部调用耗时（`api_stage_timing`）

### 3.4.2 OCR 低质量旋转重试（已优化）

触发条件：

1. 主 OCR 文本质量低

执行动作：

1. 只选择 1 个最可能角度进行补偿 OCR（不再固定 3 次）
2. 若评分提升超过阈值，替换主 OCR 结果
3. 记录 `OCR低质量旋转重试阶段` 调用耗时

说明：

1. 当前每张图片最多 2 次 OCR（主调用 + 1 次旋转补偿）

### 3.4.3 Qwen-VL OCR 兜底

触发条件：

1. 百度 OCR 无结果或报错

调用模型：

- `qwen-vl-max-latest`

执行动作：

1. 调用视觉 OCR
2. 拆分文本行并替代 OCR 结果
3. 记录耗时

OCR阶段落库：

- `edu_ai.provider_call_log`
- `edu_ai.layout_analysis_result`
- `edu_ai.layout_block`
- `edu_ai.ocr_result`
- `edu_ai.ocr_content`
- `edu_ai.api_stage_timing`
- `edu_ai.pipeline_event_log`

## 3.5 结构化阶段（section）

执行动作：

1. 根据 OCR 结果建立章节记录
2. 当前默认最小结构是 section 级

落库：

- `edu_ai.document_section`

## 3.6 内容准入阶段（content_gate）

目标：

1. 判断上传内容是否属于平台支持的教育内容

### 3.6.1 规则初判（DB 规则优先）

规则来源：

1. `edu_ai.content_gate_rule`（若表可用）
2. `config/rules/content_gate_rules.json`（兜底）

执行逻辑：

1. 按文件统计 whitelist/blacklist 命中数
2. 先得到每张图的初判（pass/reject/uncertain）

### 3.6.2 必要时 VL 二判

触发条件：

1. 规则初判不确定
2. 多图判定冲突，需要统一口径

调用模型：

- `qwen-vl-max-latest`

执行动作：

1. 带图 + OCR 摘要分类
2. 输出：`decision/is_education/confidence/subject_hint`
3. 更新文件级决策

### 3.6.3 最终决策

执行逻辑：

1. 汇总每张图的加权置信分
2. 得出任务级 `pass/reject`
3. 产出 `subject_hint`（用于后续生成一致性）

决策结果落库：

- `storage_object`：`content-gate/vl-decision.json`
- `api_stage_timing`
- `pipeline_event_log`

失败路径：

1. `reject` 直接终止任务
2. `fail_code = AI_UNSUPPORTED_IMAGE`

## 3.7 生成阶段（generation）

主模型：

- `qwen-plus`

前置条件：

1. content_gate 必须通过
2. qwen client 必须可用（否则直接失败）

执行动作（每个 section）：

1. 读取 OCR 压缩文本
2. 若学科提示文本质量低，按需触发 `Qwen-VL OCR boost`
3. 单次 `qwen-plus` 生成：
   - `subject/grade/edition/unit`
   - `knowledge_point_name`
   - `explanation_text`
   - `exercise`
   - `answer`
   - 质量门控字段
   - `english_words`
4. 若 `subject_hint` 与结果冲突，触发 1 次学科一致性重试
5. 清洗讲解文本（去客套、长度约束）
6. 落业务结果表与公共内容表

落库：

- `edu_ai.knowledge_point_result`
- `edu_ai.explanation_result`
- `edu_ai.exercise_result`
- `edu_ai.public_content`
- `edu_ai.public_content_version`
- `edu_ai.generation_gate_alert`（若触发）
- `edu_ai.api_stage_timing`
- `edu_ai.pipeline_event_log`
- `edu_ai.storage_object`（course-content/knowledge/explanation/exercise/answer 等）

失败路径：

1. qwen 不可用或调用异常 -> 任务失败

## 3.8 审核阶段（review）

审核范围：

1. 对每个 section 独立审核（已改为全量 section）

门控逻辑：

1. 先看 Qwen 质量门控
2. 门控通过 -> 跳过 DeepSeek（记录 `skipped_by_qwen_gate`）
3. 门控不通过 -> 调 DeepSeek

DeepSeek 模型：

- `deepseek-reasoner`

执行动作：

1. 生成审核 prompt（讲解+练习）
2. 获取 `review_decision`
3. 所有 section 审核完成后，取最严格决策作为任务级决策

落库：

- `edu_ai.review_result`（每个 section 一条）
- `edu_ai.api_stage_timing`
- `edu_ai.pipeline_event_log`

失败路径：

1. 需要 DeepSeek 时若 client 不可用 -> 任务失败
2. DeepSeek 调用异常 -> 任务失败

## 3.9 审核失败后的单次重生成

触发条件：

1. 任务级审核决策是 `fail_regenerate` 或 `fail_rollback`

执行动作：

1. 触发一次重生成
2. 限定为一次，不无限循环

## 3.10 完成与结果查询

成功结束：

1. 任务状态置为 `completed`
2. 返回任务摘要

查询接口：

1. `GET /api/v1/ai-system/textbook-tasks/{task_id}/results`
2. `GET /api/v1/ai-system/textbook-tasks/{task_id}/api-timings`

## 4. 外部 API 调用清单

当前工作流可能调用的外部接口：

1. 百度 OCR：`/rest/2.0/ocr/v1/{accurate_basic|accurate|general_basic|general}`
2. 阿里 DashScope：`qwen-vl-max-latest`（OCR兜底 / 准入二判 / 学科OCR兜底）
3. 阿里 DashScope：`qwen-plus`（内容生成）
4. DeepSeek：`deepseek-reasoner`（审核）

## 5. 监控与排障建议

排障时按以下顺序看：

1. `document_task`（任务总状态）
2. `pipeline_event_log`（阶段事件）
3. `api_stage_timing`（外部调用耗时/失败）
4. `generation_gate_alert`（门控冲突）
5. `storage_object` 对应产物文件

## 6. 升级时的基准检查项

升级任一阶段技术方案时，至少验证：

1. 输入输出字段是否保持兼容
2. `api_stage_timing` 是否持续记录且口径一致
3. 失败时是否能正确设置 `fail_stage/fail_code/fail_reason`
4. `results` 接口是否仍能稳定回填
5. 多图、多 section、门控冲突场景是否回归通过
