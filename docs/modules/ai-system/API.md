# AI System API（当前实现）

## 外部接口

### 任务与结果

1. `POST /api/v1/ai-system/textbook-tasks/upload-files`
2. `POST /api/v1/ai-system/textbook-tasks`
3. `GET /api/v1/ai-system/textbook-tasks/{task_id}`
4. `GET /api/v1/ai-system/textbook-tasks/{task_id}/results`
5. `GET /api/v1/ai-system/textbook-tasks/{task_id}/api-timings`
6. `GET /api/v1/ai-system/test-page`

### content_gate 规则

1. `GET /api/v1/ai-system/content-gate/rules`
2. `POST /api/v1/ai-system/content-gate/rules`
3. `PUT /api/v1/ai-system/content-gate/rules/{rule_id}`
4. `DELETE /api/v1/ai-system/content-gate/rules/{rule_id}`
5. `GET /api/v1/ai-system/content-gate/suggestions`
6. `POST /api/v1/ai-system/content-gate/suggestions/generate`
7. `POST /api/v1/ai-system/content-gate/suggestions/{suggestion_id}/review`
8. `GET /api/v1/ai-system/content-gate/rules-page`

## 内部接口

1. `POST /api/v1/internal/ai-system/workflows/tasks/{task_id}/run`
2. `POST /api/v1/internal/ai-system/workflows/reviews/{review_result_id}/rollback`
3. `GET /api/v1/internal/ai-system/workflows/tasks/{task_id}/events`

## 上传约束

1. 仅支持图片
2. 一次最多 15 张
3. 单张 <=10MB
4. 总量 <=30MB
5. 单张 >1MB 自动压缩

## API Timings 口径

`/api-timings` 只统计外部 API 调用耗时：

1. 含 OCR/VL/LLM/审核接口
2. 不含 OpenCV、本地文本处理、数据库落库耗时
3. `skipped_*` 记录不参与耗时明细
