# REVIEW_POLICY（当前实现）

## 审核范围

1. 每个 section 的 `explanation + exercise`

## 审核流程

1. 先看 Qwen 生成返回的质量门控字段
2. 若通过（`explanation_acceptable && exercise_acceptable && score>=0.75`）
   - 该 section 跳过 DeepSeek
3. 若不通过
   - 调用 `deepseek-reasoner`

## 决策类型

1. `pass`
2. `warning`
3. `fail_regenerate`
4. `fail_rollback`

## 多 section 汇总

1. 所有 section 独立审核
2. 任务级决策取“最严格”结果：
   - `fail_rollback` > `fail_regenerate` > `warning` > `pass`

## 失败策略

1. 如果需要 DeepSeek 但 client 不可用 -> 任务失败
2. DeepSeek 调用异常 -> 任务失败
3. 审核失败可触发一次重生成（单次）
