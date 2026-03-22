# AI System Architecture（当前实现）

## 总体架构

```text
Router(FastAPI)
  -> Pipeline Service(编排)
  -> Providers(百度/Qwen/DeepSeek)
  -> PostgreSQL(edu_ai)
  -> Local FS + storage_object 索引
```

## 主链路

```text
上传
  -> preprocess(OpenCV)
  -> OCR(百度 + 旋转补偿 + Qwen-VL兜底)
  -> content_gate(规则+VL二判)
  -> generation(qwen-plus)
  -> review(Qwen门控 + DeepSeek按需)
  -> 落库与查询
```

## 模块分工

1. `api/routers`：接口层，仅做入参处理与调用 service
2. `services/ai_pipeline_service.py`：工作流编排核心
3. `providers/*`：外部 API 封装
4. `models/*`：任务、结果、治理、审计数据模型

## 当前门控策略

1. `content_gate` 拒绝则任务终止（`AI_UNSUPPORTED_IMAGE`）
2. 生成阶段 qwen 不可用或失败 -> 任务失败
3. 审核阶段若需 DeepSeek 且不可用 -> 任务失败
4. 审核按 section 全量执行，任务级取最严格决策

## 性能与成本设计

1. OCR 补偿最多一次（每图最多 2 次 OCR）
2. OCR 文本读取改流式 `yield_per` + 截断
3. 事件/耗时日志延迟 flush，减少 DB 往返

## 可观测性

1. `pipeline_event_log`：阶段事件
2. `api_stage_timing`：外部 API 耗时
3. `provider_call_log`：外部调用总账
4. `generation_gate_alert`：门控冲突告警
