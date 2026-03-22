# AI System Backend（当前实现）

## 目录结构

```text
apps/ai_system/
  main.py
  api/routers/
  services/
  providers/
  models/
  schemas/
```

## 核心后端职责

1. `ai_textbook_tasks.py`
   - 上传校验
   - 文件流式写入
   - 自动压缩
   - 任务/文件记录创建

2. `ai_pipeline_service.py`
   - 主流程编排
   - 状态推进
   - 外部 API 调用与耗时记录
   - 失败兜底与原因回填

3. `ai_results.py`
   - 多路径回填结果聚合
   - 兼容历史版本关联缺失

4. `ai_timings.py`
   - 任务维度外部 API 耗时明细和聚合

## Provider 层

1. `baidu_ocr.py`
   - token 管理
   - endpoint 降级

2. `qwen_client.py`
   - text generation（qwen-plus）
   - vision OCR / vision classify

3. `deepseek_client.py`
   - 审核 JSON 输出

## 当前实现注意点

1. `run` 为同步 HTTP 触发
2. 生成和审核已做 fail-fast（在必要模型不可用时）
3. 审核为多 section 执行
