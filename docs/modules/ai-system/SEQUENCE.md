# SEQUENCE（当前实现）

## 主链路时序

```mermaid
sequenceDiagram
    participant U as User
    participant API as upload-files
    participant WF as pipeline_service
    participant CV as OpenCV
    participant BOCR as Baidu OCR
    participant QVL as Qwen-VL
    participant GATE as content_gate
    participant QP as qwen-plus
    participant DS as deepseek-reasoner
    participant DB as PostgreSQL

    U->>API: 上传图片
    API->>API: 校验/流式写盘/自动压缩
    API->>DB: task+file+object
    API-->>U: task_id

    U->>WF: run(task)
    WF->>CV: preprocess
    CV-->>WF: normalized image

    WF->>BOCR: OCR主调用
    alt OCR低质量
      WF->>BOCR: 旋转补偿OCR(最多1次)
    end
    alt 百度失败
      WF->>QVL: OCR兜底
    end

    WF->>GATE: 规则初判
    alt 不确定/冲突
      GATE->>QVL: VL二判
    end
    alt gate reject
      WF->>DB: fail(AI_UNSUPPORTED_IMAGE)
    else gate pass
      WF->>QP: 生成(每section)
      alt 门控未通过
        WF->>DS: 审核(按section)
      end
      WF->>DB: 结果落库
      WF-->>U: completed
    end
```
