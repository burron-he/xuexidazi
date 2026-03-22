# 在线教育平台一期（PC版）文档入口

本仓库当前重点沉淀 `AI系统` 模块，并同步维护平台一期的产品总览与可行性分析。

## 平台级文档

1. [平台总览](/Users/hejianglong/xuexidazi/docs/product/online-education-platform/OVERVIEW.md)
2. [可行性分析](/Users/hejianglong/xuexidazi/docs/product/online-education-platform/FEASIBILITY.md)

## AI 模块关键文档

1. [AI 模块总览](/Users/hejianglong/xuexidazi/docs/modules/ai-system/README.md)
2. [AI 工作流说明（详细）](/Users/hejianglong/xuexidazi/docs/modules/ai-system/WORKFLOW.md)
3. [AI 架构设计](/Users/hejianglong/xuexidazi/docs/modules/ai-system/ARCHITECTURE.md)
4. [AI API 说明](/Users/hejianglong/xuexidazi/docs/modules/ai-system/API.md)
5. [AI 数据设计](/Users/hejianglong/xuexidazi/docs/modules/ai-system/DATA_DESIGN.md)

## 其他模块文档

1. [老师端](/Users/hejianglong/xuexidazi/docs/modules/teacher-portal/README.md)
2. [学生端](/Users/hejianglong/xuexidazi/docs/modules/student-portal/README.md)
3. [后台管理](/Users/hejianglong/xuexidazi/docs/modules/admin-console/README.md)
4. [积分系统](/Users/hejianglong/xuexidazi/docs/modules/points-system/README.md)
5. [评价系统](/Users/hejianglong/xuexidazi/docs/modules/review-system/README.md)

## 当前技术路线（AI）

1. 上传校验：仅图片、最多15张、单张<=10MB、总量<=30MB
2. 图片压缩：单张>1MB 自动压缩（Pillow）
3. 预处理：OpenCV 自动方向修正
4. OCR：百度主链路（accurate_basic -> accurate -> general_basic -> general）
5. OCR 兜底：Qwen-VL（必要时）
6. content_gate：DB规则初判，必要时 Qwen-VL 二判
7. 生成：`qwen-plus` 单次生成核心字段
8. 审核：Qwen 门控不通过时调用 DeepSeek
9. 存储：PostgreSQL（`edu_ai`）+ Redis + 对象存储索引

## 迁移与 SQL

- 目录：`sql/`
- 入口：`sql/mvp_schema.sql`
- 升级：`sql/upgrade_20260315_remove_lesson_add_english_words.sql`
- 学生端一期建表：`sql/upgrade_20260320_add_student_portal_tables.sql`
- 学生端联调示例数据：`sql/seed_student_portal_demo.sql`
- 规则：`sql/content_gate_add_tags.sql`、`sql/content_gate_seed_rules.sql`
