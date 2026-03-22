# AGENTS（协作说明）

## 模块定位

AI 模块是在线教育平台一期中的内容理解与生成引擎，主要为：

1. 后台教材管理
2. 老师端备课
3. 学生端课后练习

提供标准化内容产物。

## 当前执行原则

1. OCR 事实优先，LLM 生成为增强层
2. 所有外部 API 调用必须可追溯
3. content_gate 是准入前置门控
4. 结果必须落库并可查询回放

## 关键入口

1. 上传：`/api/v1/ai-system/textbook-tasks/upload-files`
2. 运行：`/api/v1/internal/ai-system/workflows/tasks/{task_id}/run`
3. 结果：`/api/v1/ai-system/textbook-tasks/{task_id}/results`
4. 耗时：`/api/v1/ai-system/textbook-tasks/{task_id}/api-timings`

## 文档基线

- [WORKFLOW.md](/Users/hejianglong/xuexidazi/docs/modules/ai-system/WORKFLOW.md)（升级参照）
