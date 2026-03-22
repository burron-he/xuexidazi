# AI 系统模块（当前实现）

## 模块目标

输入 1~15 张教材图片，输出可落库、可查询、可审核的教学内容：

1. `course_content`（OCR 文本）
2. `knowledge`（核心知识）
3. `explanation`（讲解内容）
4. `exercise`（练习题）
5. `answer`（答案）
6. `subject/grade/edition/unit`
7. `english_words`（英语场景）

## 关键流程

1. 上传：图片校验 + 流式写盘 + >1MB 自动压缩
2. 预处理：OpenCV 自动方向修正
3. OCR：百度主链路，低质量单次旋转补偿，失败时 Qwen-VL 兜底
4. 准入：content_gate（规则初判 + 必要时 Qwen-VL 二判）
5. 生成：`qwen-plus` 单次生成核心字段（必要时学科一致性重试一次）
6. 审核：先看 Qwen 门控，不通过才调用 DeepSeek
7. 落库：结果表 + `public_content/public_content_version` + 对象存储索引

## 当前重要约束

1. 上传最多 15 张，单张 <=10MB，总量 <=30MB
2. 单张 >1MB 自动压缩
3. 讲解长度约束：100~2000 字
4. 练习题禁止图依赖表达（看图/图中/根据图片）
5. 仅统计外部 API 耗时，不统计本地计算耗时

## 最近关键更新

1. 生成模型不可用时改为 fail-fast，不再“静默成功”
2. 审核已改为按 section 全量执行，不再只审第一节
3. OCR 旋转补偿从最多 3 次降到最多 1 次（每图最多 2 次 OCR）
4. content-gate 规则管理页完成 XSS 转义修复

## 文档索引

- [WORKFLOW.md](/Users/hejianglong/xuexidazi/docs/modules/ai-system/WORKFLOW.md)
- [ARCHITECTURE.md](/Users/hejianglong/xuexidazi/docs/modules/ai-system/ARCHITECTURE.md)
- [API.md](/Users/hejianglong/xuexidazi/docs/modules/ai-system/API.md)
- [BACKEND.md](/Users/hejianglong/xuexidazi/docs/modules/ai-system/BACKEND.md)
- [SEQUENCE.md](/Users/hejianglong/xuexidazi/docs/modules/ai-system/SEQUENCE.md)
- [STATE_MACHINE.md](/Users/hejianglong/xuexidazi/docs/modules/ai-system/STATE_MACHINE.md)
- [REVIEW_POLICY.md](/Users/hejianglong/xuexidazi/docs/modules/ai-system/REVIEW_POLICY.md)
- [DATA_DESIGN.md](/Users/hejianglong/xuexidazi/docs/modules/ai-system/DATA_DESIGN.md)
