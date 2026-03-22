# TASKS（当前状态）

## 已完成

- [x] 上传规则与压缩策略（15张、10MB、30MB、>1MB压缩）
- [x] OpenCV 预处理（方向归一）
- [x] 百度 OCR 主链路
- [x] OCR 低质量旋转补偿（优化为最多1次）
- [x] Qwen-VL OCR 兜底
- [x] content_gate（规则 + VL 二判）
- [x] qwen-plus 单次生成核心字段
- [x] DeepSeek 审核门控
- [x] 审核改为按 section 全量执行
- [x] `api-timings` 外部耗时统计
- [x] 规则知识库页面与建议规则流程
- [x] 规则页 XSS 转义修复

## 待办（高优先）

- [ ] 内部接口鉴权与权限隔离
- [ ] 管理接口鉴权（规则/治理/配置）
- [ ] 工作流异步化（队列+worker）
- [ ] 自动化回归（上传/OCR/生成/审核）
- [ ] provider 成本与 token 真实统计
