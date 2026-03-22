# STATE_MACHINE（当前实现）

## 主状态

1. `created`
2. `preprocessing`
3. `preprocess_rejected`
4. `ocr_running`
5. `content_gate_running`
6. `llm_running`
7. `review_running`
8. `completed`
9. `failed`

## 失败归因

1. `fail_stage`: `preprocess|ocr|content_gate|llm|review|workflow`
2. `fail_code`: `AI_PREPROCESS_REJECTED|AI_UNSUPPORTED_IMAGE|AI_UNEXPECTED_EXCEPTION|...`
3. `fail_reason`: 具体错误文本（截断存储）

## 运行状态字段

1. `preprocess_status`
2. `ocr_status`
3. `struct_status`
4. `llm_status`
5. `review_status`
6. `final_status`
