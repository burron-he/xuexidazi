CREATE SCHEMA IF NOT EXISTS edu_ai;

CREATE TABLE IF NOT EXISTS edu_ai.document_task (
    id BIGSERIAL PRIMARY KEY,
    task_no VARCHAR(64) NOT NULL UNIQUE,
    user_id BIGINT,
    source_type VARCHAR(32) NOT NULL DEFAULT 'photo',
    scene_type VARCHAR(32) NOT NULL DEFAULT 'textbook',
    file_count INTEGER NOT NULL DEFAULT 0,
    current_status VARCHAR(32) NOT NULL DEFAULT 'created',
    preprocess_status VARCHAR(32) NOT NULL DEFAULT 'pending',
    ocr_status VARCHAR(32) NOT NULL DEFAULT 'pending',
    struct_status VARCHAR(32) NOT NULL DEFAULT 'pending',
    llm_status VARCHAR(32) NOT NULL DEFAULT 'pending',
    review_status VARCHAR(32) NOT NULL DEFAULT 'pending',
    final_status VARCHAR(32) NOT NULL DEFAULT 'pending',
    fail_stage VARCHAR(64),
    fail_code VARCHAR(64),
    fail_reason TEXT,
    started_at TIMESTAMPTZ,
    finished_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

COMMENT ON TABLE edu_ai.document_task IS '上传任务总表。一条记录表示一次用户提交的完整课本图片处理任务，负责汇总所有页、所有处理阶段和最终状态。';
COMMENT ON COLUMN edu_ai.document_task.id IS '主键ID。';
COMMENT ON COLUMN edu_ai.document_task.task_no IS '业务任务编号，对外展示和日志追踪都使用该编号。';
COMMENT ON COLUMN edu_ai.document_task.user_id IS '发起任务的用户ID。如果系统暂未接入用户体系，可为空。';
COMMENT ON COLUMN edu_ai.document_task.source_type IS '来源类型，例如 photo、album、pdf。';
COMMENT ON COLUMN edu_ai.document_task.scene_type IS '业务场景类型，例如 textbook、exercise、mixed。';
COMMENT ON COLUMN edu_ai.document_task.file_count IS '本次任务包含的图片总数。';
COMMENT ON COLUMN edu_ai.document_task.current_status IS '当前总状态，例如 created、running、failed、completed。';
COMMENT ON COLUMN edu_ai.document_task.preprocess_status IS '预处理阶段状态。';
COMMENT ON COLUMN edu_ai.document_task.ocr_status IS 'OCR阶段状态。';
COMMENT ON COLUMN edu_ai.document_task.struct_status IS '结构化阶段状态。';
COMMENT ON COLUMN edu_ai.document_task.llm_status IS '理解与生成阶段状态。';
COMMENT ON COLUMN edu_ai.document_task.review_status IS '审核阶段状态。';
COMMENT ON COLUMN edu_ai.document_task.final_status IS '最终业务状态，用于前端展示。';
COMMENT ON COLUMN edu_ai.document_task.fail_stage IS '失败发生的阶段名称，例如 preprocess、ocr、generate。';
COMMENT ON COLUMN edu_ai.document_task.fail_code IS '失败编码，便于程序识别。';
COMMENT ON COLUMN edu_ai.document_task.fail_reason IS '给内部排查和前端提示使用的失败原因描述。';
COMMENT ON COLUMN edu_ai.document_task.started_at IS '任务开始处理时间。';
COMMENT ON COLUMN edu_ai.document_task.finished_at IS '任务完成或终止时间。';
COMMENT ON COLUMN edu_ai.document_task.created_at IS '创建时间。';
COMMENT ON COLUMN edu_ai.document_task.updated_at IS '更新时间。';

CREATE TABLE IF NOT EXISTS edu_ai.storage_object (
    id BIGSERIAL PRIMARY KEY,
    object_type VARCHAR(64) NOT NULL,
    storage_provider VARCHAR(32) NOT NULL,
    bucket_name VARCHAR(128) NOT NULL,
    object_key VARCHAR(512) NOT NULL,
    file_name VARCHAR(256),
    content_type VARCHAR(128),
    size_bytes BIGINT,
    etag VARCHAR(128),
    checksum_sha256 VARCHAR(128),
    is_deleted BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

COMMENT ON TABLE edu_ai.storage_object IS '对象存储索引表。统一记录原图、预处理图、API请求响应文件、结构化结果、讲解结果、练习题结果和审核报告等大对象文件的存储位置。';
COMMENT ON COLUMN edu_ai.storage_object.id IS '主键ID。';
COMMENT ON COLUMN edu_ai.storage_object.object_type IS '对象类型，例如 raw_image、preprocessed_image、layout_json、ocr_json、llm_output、review_report。';
COMMENT ON COLUMN edu_ai.storage_object.storage_provider IS '对象存储提供方，例如 minio、oss、cos。';
COMMENT ON COLUMN edu_ai.storage_object.bucket_name IS '对象存储桶名称。';
COMMENT ON COLUMN edu_ai.storage_object.object_key IS '对象在桶内的完整路径。';
COMMENT ON COLUMN edu_ai.storage_object.file_name IS '原始文件名或落盘文件名。';
COMMENT ON COLUMN edu_ai.storage_object.content_type IS '文件内容类型，例如 image/jpeg、application/json。';
COMMENT ON COLUMN edu_ai.storage_object.size_bytes IS '文件大小，单位字节。';
COMMENT ON COLUMN edu_ai.storage_object.etag IS '对象存储返回的etag。';
COMMENT ON COLUMN edu_ai.storage_object.checksum_sha256 IS '文件SHA256摘要，用于去重和校验。';
COMMENT ON COLUMN edu_ai.storage_object.is_deleted IS '逻辑删除标记。';
COMMENT ON COLUMN edu_ai.storage_object.created_at IS '对象索引创建时间。';

CREATE TABLE IF NOT EXISTS edu_ai.document_file (
    id BIGSERIAL PRIMARY KEY,
    task_id BIGINT NOT NULL REFERENCES edu_ai.document_task(id),
    file_no VARCHAR(32) NOT NULL,
    page_no INTEGER NOT NULL,
    original_object_id BIGINT NOT NULL REFERENCES edu_ai.storage_object(id),
    mime_type VARCHAR(128),
    width INTEGER,
    height INTEGER,
    size_bytes BIGINT,
    checksum_sha256 VARCHAR(128),
    upload_status VARCHAR(32) NOT NULL DEFAULT 'uploaded',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

COMMENT ON TABLE edu_ai.document_file IS '任务下的单张图片表。每张用户上传的图片都会在此建档，并且必须指向一份原始图片对象。';
COMMENT ON COLUMN edu_ai.document_file.id IS '主键ID。';
COMMENT ON COLUMN edu_ai.document_file.task_id IS '所属任务ID，关联 document_task.id。';
COMMENT ON COLUMN edu_ai.document_file.file_no IS '任务内文件编号，例如 F001、F002。';
COMMENT ON COLUMN edu_ai.document_file.page_no IS '页码顺序，从1开始。';
COMMENT ON COLUMN edu_ai.document_file.original_object_id IS '原始图片对象ID，关联 storage_object.id。';
COMMENT ON COLUMN edu_ai.document_file.mime_type IS '图片MIME类型。';
COMMENT ON COLUMN edu_ai.document_file.width IS '图片宽度，单位像素。';
COMMENT ON COLUMN edu_ai.document_file.height IS '图片高度，单位像素。';
COMMENT ON COLUMN edu_ai.document_file.size_bytes IS '图片大小，单位字节。';
COMMENT ON COLUMN edu_ai.document_file.checksum_sha256 IS '原始图片SHA256摘要。';
COMMENT ON COLUMN edu_ai.document_file.upload_status IS '上传状态，例如 uploaded、invalid、deleted。';
COMMENT ON COLUMN edu_ai.document_file.created_at IS '创建时间。';

CREATE TABLE IF NOT EXISTS edu_ai.preprocess_record (
    id BIGSERIAL PRIMARY KEY,
    task_id BIGINT NOT NULL REFERENCES edu_ai.document_task(id),
    file_id BIGINT NOT NULL REFERENCES edu_ai.document_file(id),
    attempt_no INTEGER NOT NULL DEFAULT 1,
    processor_version VARCHAR(64),
    preprocess_status VARCHAR(32) NOT NULL,
    allow_ocr BOOLEAN NOT NULL DEFAULT FALSE,
    quality_score NUMERIC(6,2),
    blur_score NUMERIC(6,2),
    shadow_score NUMERIC(6,2),
    skew_angle NUMERIC(8,3),
    crop_box_json JSONB,
    reject_reason_code VARCHAR(64),
    reject_reason_text TEXT,
    preprocessed_object_id BIGINT REFERENCES edu_ai.storage_object(id),
    debug_object_id BIGINT REFERENCES edu_ai.storage_object(id),
    detail_json JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

COMMENT ON TABLE edu_ai.preprocess_record IS '预处理结果表。记录每张图片是否通过预处理检查、是否允许进入OCR、拒绝原因以及预处理后图片和调试图片的位置。';
COMMENT ON COLUMN edu_ai.preprocess_record.id IS '主键ID。';
COMMENT ON COLUMN edu_ai.preprocess_record.task_id IS '所属任务ID。';
COMMENT ON COLUMN edu_ai.preprocess_record.file_id IS '所属图片ID。';
COMMENT ON COLUMN edu_ai.preprocess_record.attempt_no IS '预处理尝试次数。';
COMMENT ON COLUMN edu_ai.preprocess_record.processor_version IS '预处理算法版本。';
COMMENT ON COLUMN edu_ai.preprocess_record.preprocess_status IS '预处理状态，例如 passed、rejected、error。';
COMMENT ON COLUMN edu_ai.preprocess_record.allow_ocr IS '是否允许进入OCR流程。';
COMMENT ON COLUMN edu_ai.preprocess_record.quality_score IS '整体质量分，用于综合评估图片是否可识别。';
COMMENT ON COLUMN edu_ai.preprocess_record.blur_score IS '模糊度评分。';
COMMENT ON COLUMN edu_ai.preprocess_record.shadow_score IS '阴影干扰评分。';
COMMENT ON COLUMN edu_ai.preprocess_record.skew_angle IS '页面倾斜角度。';
COMMENT ON COLUMN edu_ai.preprocess_record.crop_box_json IS '裁边区域信息，JSON格式。';
COMMENT ON COLUMN edu_ai.preprocess_record.reject_reason_code IS '预处理拒绝原因编码，例如 too_blurry、edge_missing。';
COMMENT ON COLUMN edu_ai.preprocess_record.reject_reason_text IS '预处理拒绝中文说明，用于反馈给用户重新上传。';
COMMENT ON COLUMN edu_ai.preprocess_record.preprocessed_object_id IS '预处理后图片对象ID。';
COMMENT ON COLUMN edu_ai.preprocess_record.debug_object_id IS '调试可视化图片对象ID，例如裁边框、增强结果图。';
COMMENT ON COLUMN edu_ai.preprocess_record.detail_json IS '预处理详细指标原始JSON。';
COMMENT ON COLUMN edu_ai.preprocess_record.created_at IS '创建时间。';

CREATE TABLE IF NOT EXISTS edu_ai.page_route_decision (
    id BIGSERIAL PRIMARY KEY,
    task_id BIGINT NOT NULL REFERENCES edu_ai.document_task(id),
    file_id BIGINT NOT NULL REFERENCES edu_ai.document_file(id),
    preprocess_id BIGINT NOT NULL REFERENCES edu_ai.preprocess_record(id),
    page_type VARCHAR(32) NOT NULL,
    is_critical_page BOOLEAN NOT NULL DEFAULT FALSE,
    critical_reason TEXT,
    layout_provider VARCHAR(32),
    ocr_provider_primary VARCHAR(32),
    ocr_provider_fallback VARCHAR(32),
    need_formula BOOLEAN NOT NULL DEFAULT FALSE,
    need_handwriting BOOLEAN NOT NULL DEFAULT FALSE,
    need_table BOOLEAN NOT NULL DEFAULT FALSE,
    route_status VARCHAR(32) NOT NULL DEFAULT 'decided',
    route_reason_json JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

COMMENT ON TABLE edu_ai.page_route_decision IS '页级路由决策表。记录每一页图片在预处理通过后，应该走哪个版面分析接口、哪个OCR接口、是否启用公式/手写/表格识别以及是否准备阿里兜底。';
COMMENT ON COLUMN edu_ai.page_route_decision.id IS '主键ID。';
COMMENT ON COLUMN edu_ai.page_route_decision.task_id IS '所属任务ID。';
COMMENT ON COLUMN edu_ai.page_route_decision.file_id IS '所属图片ID。';
COMMENT ON COLUMN edu_ai.page_route_decision.preprocess_id IS '关联的预处理记录ID。';
COMMENT ON COLUMN edu_ai.page_route_decision.page_type IS '页面类型，例如 textbook、exercise、formula_dense、table_page、handwritten_note。';
COMMENT ON COLUMN edu_ai.page_route_decision.is_critical_page IS '是否关键页（决定预处理失败是否终止任务）。';
COMMENT ON COLUMN edu_ai.page_route_decision.critical_reason IS '关键页判定原因，例如目录页关键词命中或标题密度阈值命中。';
COMMENT ON COLUMN edu_ai.page_route_decision.layout_provider IS '版面分析供应商，例如 baidu_doc_parser、baidu_exam_layout。';
COMMENT ON COLUMN edu_ai.page_route_decision.ocr_provider_primary IS '主OCR供应商。';
COMMENT ON COLUMN edu_ai.page_route_decision.ocr_provider_fallback IS '异常情况下的兜底OCR供应商。';
COMMENT ON COLUMN edu_ai.page_route_decision.need_formula IS '是否需要额外调用公式识别。';
COMMENT ON COLUMN edu_ai.page_route_decision.need_handwriting IS '是否需要额外调用手写识别。';
COMMENT ON COLUMN edu_ai.page_route_decision.need_table IS '是否需要额外调用表格识别。';
COMMENT ON COLUMN edu_ai.page_route_decision.route_status IS '路由状态，例如 decided、skipped、fallback_used。';
COMMENT ON COLUMN edu_ai.page_route_decision.route_reason_json IS '路由依据JSON，例如文本密度、公式比例、清晰度判断结果。';
COMMENT ON COLUMN edu_ai.page_route_decision.created_at IS '创建时间。';

CREATE TABLE IF NOT EXISTS edu_ai.provider_call_log (
    id BIGSERIAL PRIMARY KEY,
    task_id BIGINT NOT NULL REFERENCES edu_ai.document_task(id),
    file_id BIGINT REFERENCES edu_ai.document_file(id),
    stage_name VARCHAR(64) NOT NULL,
    provider_name VARCHAR(32) NOT NULL,
    api_name VARCHAR(128) NOT NULL,
    request_object_id BIGINT REFERENCES edu_ai.storage_object(id),
    response_object_id BIGINT REFERENCES edu_ai.storage_object(id),
    provider_request_id VARCHAR(128),
    http_status INTEGER,
    success_flag BOOLEAN NOT NULL DEFAULT FALSE,
    latency_ms INTEGER,
    input_tokens INTEGER,
    output_tokens INTEGER,
    cost_amount NUMERIC(18,6),
    currency VARCHAR(16) DEFAULT 'CNY',
    error_code VARCHAR(128),
    error_message TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

COMMENT ON TABLE edu_ai.provider_call_log IS '第三方调用流水总表。所有百度、阿里、Qwen、DeepSeek等接口调用都必须在此留痕，便于做成本分析、失败排查和审计。';
COMMENT ON COLUMN edu_ai.provider_call_log.id IS '主键ID。';
COMMENT ON COLUMN edu_ai.provider_call_log.task_id IS '所属任务ID。';
COMMENT ON COLUMN edu_ai.provider_call_log.file_id IS '所属图片ID。对非页级调用可为空。';
COMMENT ON COLUMN edu_ai.provider_call_log.stage_name IS '业务阶段名称，例如 layout、ocr_text、ocr_formula、knowledge_extract、explain_generate、review。';
COMMENT ON COLUMN edu_ai.provider_call_log.provider_name IS '供应商名称，例如 baidu、aliyun、qwen、deepseek。';
COMMENT ON COLUMN edu_ai.provider_call_log.api_name IS '调用的具体API名称。';
COMMENT ON COLUMN edu_ai.provider_call_log.request_object_id IS '请求报文对象ID。';
COMMENT ON COLUMN edu_ai.provider_call_log.response_object_id IS '响应报文对象ID。';
COMMENT ON COLUMN edu_ai.provider_call_log.provider_request_id IS '供应商侧请求流水号。';
COMMENT ON COLUMN edu_ai.provider_call_log.http_status IS 'HTTP状态码。';
COMMENT ON COLUMN edu_ai.provider_call_log.success_flag IS '调用是否成功。';
COMMENT ON COLUMN edu_ai.provider_call_log.latency_ms IS '调用耗时，单位毫秒。';
COMMENT ON COLUMN edu_ai.provider_call_log.input_tokens IS '输入token数，OCR类接口通常为空，LLM接口填充。';
COMMENT ON COLUMN edu_ai.provider_call_log.output_tokens IS '输出token数。';
COMMENT ON COLUMN edu_ai.provider_call_log.cost_amount IS '本次调用费用。';
COMMENT ON COLUMN edu_ai.provider_call_log.currency IS '费用币种。';
COMMENT ON COLUMN edu_ai.provider_call_log.error_code IS '错误编码。';
COMMENT ON COLUMN edu_ai.provider_call_log.error_message IS '错误信息。';
COMMENT ON COLUMN edu_ai.provider_call_log.created_at IS '创建时间。';

CREATE TABLE IF NOT EXISTS edu_ai.layout_analysis_result (
    id BIGSERIAL PRIMARY KEY,
    task_id BIGINT NOT NULL REFERENCES edu_ai.document_task(id),
    file_id BIGINT NOT NULL REFERENCES edu_ai.document_file(id),
    provider_call_id BIGINT NOT NULL REFERENCES edu_ai.provider_call_log(id),
    provider_name VARCHAR(32) NOT NULL,
    analysis_status VARCHAR(32) NOT NULL,
    page_width INTEGER,
    page_height INTEGER,
    reading_order_json JSONB,
    summary_json JSONB,
    confidence_score NUMERIC(6,2),
    raw_result_object_id BIGINT REFERENCES edu_ai.storage_object(id),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

COMMENT ON TABLE edu_ai.layout_analysis_result IS '版面分析结果头表。记录整页版面分析的总体结果，包括页面尺寸、阅读顺序、总体置信度和原始响应文件引用。';
COMMENT ON COLUMN edu_ai.layout_analysis_result.id IS '主键ID。';
COMMENT ON COLUMN edu_ai.layout_analysis_result.task_id IS '所属任务ID。';
COMMENT ON COLUMN edu_ai.layout_analysis_result.file_id IS '所属图片ID。';
COMMENT ON COLUMN edu_ai.layout_analysis_result.provider_call_id IS '关联的供应商调用流水ID。';
COMMENT ON COLUMN edu_ai.layout_analysis_result.provider_name IS '版面分析供应商名称。';
COMMENT ON COLUMN edu_ai.layout_analysis_result.analysis_status IS '版面分析状态，例如 success、partial_success、failed。';
COMMENT ON COLUMN edu_ai.layout_analysis_result.page_width IS '页面宽度。';
COMMENT ON COLUMN edu_ai.layout_analysis_result.page_height IS '页面高度。';
COMMENT ON COLUMN edu_ai.layout_analysis_result.reading_order_json IS '阅读顺序JSON。';
COMMENT ON COLUMN edu_ai.layout_analysis_result.summary_json IS '版面摘要JSON，例如块数量、各类型占比。';
COMMENT ON COLUMN edu_ai.layout_analysis_result.confidence_score IS '总体置信度。';
COMMENT ON COLUMN edu_ai.layout_analysis_result.raw_result_object_id IS '原始版面分析响应对象ID。';
COMMENT ON COLUMN edu_ai.layout_analysis_result.created_at IS '创建时间。';

CREATE TABLE IF NOT EXISTS edu_ai.layout_block (
    id BIGSERIAL PRIMARY KEY,
    layout_result_id BIGINT NOT NULL REFERENCES edu_ai.layout_analysis_result(id),
    task_id BIGINT NOT NULL REFERENCES edu_ai.document_task(id),
    file_id BIGINT NOT NULL REFERENCES edu_ai.document_file(id),
    provider_block_id VARCHAR(128),
    parent_block_id BIGINT REFERENCES edu_ai.layout_block(id),
    block_no INTEGER NOT NULL,
    block_type VARCHAR(32) NOT NULL,
    bbox_json JSONB NOT NULL,
    reading_order_no INTEGER,
    content_preview TEXT,
    confidence_score NUMERIC(6,2),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

COMMENT ON TABLE edu_ai.layout_block IS '版面块明细表。保存每个标题块、正文块、图片块、表格块、公式块等位置信息，是后续OCR和章节归并的重要基础。';
COMMENT ON COLUMN edu_ai.layout_block.id IS '主键ID。';
COMMENT ON COLUMN edu_ai.layout_block.layout_result_id IS '所属版面分析结果ID。';
COMMENT ON COLUMN edu_ai.layout_block.task_id IS '所属任务ID。';
COMMENT ON COLUMN edu_ai.layout_block.file_id IS '所属图片ID。';
COMMENT ON COLUMN edu_ai.layout_block.provider_block_id IS '供应商返回的原始块ID。';
COMMENT ON COLUMN edu_ai.layout_block.parent_block_id IS '父块ID，用于表达多层嵌套结构。';
COMMENT ON COLUMN edu_ai.layout_block.block_no IS '块序号。';
COMMENT ON COLUMN edu_ai.layout_block.block_type IS '块类型，例如 title、text、image、table、formula。';
COMMENT ON COLUMN edu_ai.layout_block.bbox_json IS '块坐标JSON。';
COMMENT ON COLUMN edu_ai.layout_block.reading_order_no IS '阅读顺序序号。';
COMMENT ON COLUMN edu_ai.layout_block.content_preview IS '块内容预览，方便调试。';
COMMENT ON COLUMN edu_ai.layout_block.confidence_score IS '块级置信度。';
COMMENT ON COLUMN edu_ai.layout_block.created_at IS '创建时间。';

CREATE TABLE IF NOT EXISTS edu_ai.ocr_result (
    id BIGSERIAL PRIMARY KEY,
    task_id BIGINT NOT NULL REFERENCES edu_ai.document_task(id),
    file_id BIGINT NOT NULL REFERENCES edu_ai.document_file(id),
    provider_call_id BIGINT NOT NULL REFERENCES edu_ai.provider_call_log(id),
    result_type VARCHAR(32) NOT NULL,
    result_status VARCHAR(32) NOT NULL,
    confidence_score NUMERIC(6,2),
    raw_result_object_id BIGINT REFERENCES edu_ai.storage_object(id),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

COMMENT ON TABLE edu_ai.ocr_result IS 'OCR结果头表。表示一次页级或块级识别任务的总体信息，可用于文本OCR、公式OCR、手写OCR和表格OCR。';
COMMENT ON COLUMN edu_ai.ocr_result.id IS '主键ID。';
COMMENT ON COLUMN edu_ai.ocr_result.task_id IS '所属任务ID。';
COMMENT ON COLUMN edu_ai.ocr_result.file_id IS '所属图片ID。';
COMMENT ON COLUMN edu_ai.ocr_result.provider_call_id IS '关联的供应商调用流水ID。';
COMMENT ON COLUMN edu_ai.ocr_result.result_type IS '识别类型，例如 text、formula、handwriting、table。';
COMMENT ON COLUMN edu_ai.ocr_result.result_status IS '识别状态，例如 success、partial_success、failed。';
COMMENT ON COLUMN edu_ai.ocr_result.confidence_score IS '本次识别总体置信度。';
COMMENT ON COLUMN edu_ai.ocr_result.raw_result_object_id IS '原始识别响应对象ID。';
COMMENT ON COLUMN edu_ai.ocr_result.created_at IS '创建时间。';

CREATE TABLE IF NOT EXISTS edu_ai.ocr_content (
    id BIGSERIAL PRIMARY KEY,
    ocr_result_id BIGINT NOT NULL REFERENCES edu_ai.ocr_result(id),
    task_id BIGINT NOT NULL REFERENCES edu_ai.document_task(id),
    file_id BIGINT NOT NULL REFERENCES edu_ai.document_file(id),
    layout_block_id BIGINT REFERENCES edu_ai.layout_block(id),
    line_no INTEGER NOT NULL,
    content_type VARCHAR(32) NOT NULL DEFAULT 'text',
    text_content TEXT,
    latex_content TEXT,
    bbox_json JSONB,
    confidence_score NUMERIC(6,2),
    extra_json JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

COMMENT ON TABLE edu_ai.ocr_content IS 'OCR内容明细表。保存逐行文本、公式LaTeX或其他细粒度识别结果，并可绑定回具体版面块。';
COMMENT ON COLUMN edu_ai.ocr_content.id IS '主键ID。';
COMMENT ON COLUMN edu_ai.ocr_content.ocr_result_id IS '所属OCR结果ID。';
COMMENT ON COLUMN edu_ai.ocr_content.task_id IS '所属任务ID。';
COMMENT ON COLUMN edu_ai.ocr_content.file_id IS '所属图片ID。';
COMMENT ON COLUMN edu_ai.ocr_content.layout_block_id IS '关联的版面块ID。';
COMMENT ON COLUMN edu_ai.ocr_content.line_no IS '内容行号或内容顺序号。';
COMMENT ON COLUMN edu_ai.ocr_content.content_type IS '内容类型，例如 text、latex、table_cell。';
COMMENT ON COLUMN edu_ai.ocr_content.text_content IS '识别出的文本内容。';
COMMENT ON COLUMN edu_ai.ocr_content.latex_content IS '识别出的LaTeX公式内容。';
COMMENT ON COLUMN edu_ai.ocr_content.bbox_json IS '内容坐标JSON。';
COMMENT ON COLUMN edu_ai.ocr_content.confidence_score IS '内容级置信度。';
COMMENT ON COLUMN edu_ai.ocr_content.extra_json IS '扩展字段，例如单元格信息、字符级置信度。';
COMMENT ON COLUMN edu_ai.ocr_content.created_at IS '创建时间。';

CREATE TABLE IF NOT EXISTS edu_ai.document_section (
    id BIGSERIAL PRIMARY KEY,
    task_id BIGINT NOT NULL REFERENCES edu_ai.document_task(id),
    parent_section_id BIGINT REFERENCES edu_ai.document_section(id),
    level_no INTEGER NOT NULL,
    section_type VARCHAR(32) NOT NULL,
    title TEXT NOT NULL,
    start_page_no INTEGER,
    end_page_no INTEGER,
    sort_no INTEGER NOT NULL,
    source_block_ids_json JSONB,
    confidence_score NUMERIC(6,2),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

COMMENT ON TABLE edu_ai.document_section IS '章节结构表。保存经过多页归并后的章、节、小节树形结构，是知识点抽取和讲解生成的核心输入。';
COMMENT ON COLUMN edu_ai.document_section.id IS '主键ID。';
COMMENT ON COLUMN edu_ai.document_section.task_id IS '所属任务ID。';
COMMENT ON COLUMN edu_ai.document_section.parent_section_id IS '父章节ID，用于形成树形结构。';
COMMENT ON COLUMN edu_ai.document_section.level_no IS '章节层级，例如1表示章，2表示节，3表示小节。';
COMMENT ON COLUMN edu_ai.document_section.section_type IS '章节类型，例如 chapter、section、subsection。';
COMMENT ON COLUMN edu_ai.document_section.title IS '章节标题。';
COMMENT ON COLUMN edu_ai.document_section.start_page_no IS '章节起始页码。';
COMMENT ON COLUMN edu_ai.document_section.end_page_no IS '章节结束页码。';
COMMENT ON COLUMN edu_ai.document_section.sort_no IS '同级排序号。';
COMMENT ON COLUMN edu_ai.document_section.source_block_ids_json IS '本章节由哪些版面块归并而来的JSON集合。';
COMMENT ON COLUMN edu_ai.document_section.confidence_score IS '章节结构识别置信度。';
COMMENT ON COLUMN edu_ai.document_section.created_at IS '创建时间。';

CREATE TABLE IF NOT EXISTS edu_ai.knowledge_point_result (
    id BIGSERIAL PRIMARY KEY,
    task_id BIGINT NOT NULL REFERENCES edu_ai.document_task(id),
    section_id BIGINT NOT NULL REFERENCES edu_ai.document_section(id),
    provider_call_id BIGINT NOT NULL REFERENCES edu_ai.provider_call_log(id),
    model_name VARCHAR(64) NOT NULL,
    version_no INTEGER NOT NULL DEFAULT 1,
    result_status VARCHAR(32) NOT NULL,
    knowledge_point_code VARCHAR(128),
    knowledge_point_name VARCHAR(256) NOT NULL,
    english_words_json TEXT,
    importance_level INTEGER,
    evidence_text TEXT,
    confidence_score NUMERIC(6,2),
    retry_count INTEGER NOT NULL DEFAULT 0,
    last_review_decision VARCHAR(32),
    last_rollback_target VARCHAR(32),
    raw_result_object_id BIGINT REFERENCES edu_ai.storage_object(id),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

COMMENT ON TABLE edu_ai.knowledge_point_result IS '知识点抽取结果表。保存某个章节经过大模型理解后抽出的知识点、重要程度、证据文本和置信度。';
COMMENT ON COLUMN edu_ai.knowledge_point_result.id IS '主键ID。';
COMMENT ON COLUMN edu_ai.knowledge_point_result.task_id IS '所属任务ID。';
COMMENT ON COLUMN edu_ai.knowledge_point_result.section_id IS '所属章节ID。';
COMMENT ON COLUMN edu_ai.knowledge_point_result.provider_call_id IS '关联的大模型调用流水ID。';
COMMENT ON COLUMN edu_ai.knowledge_point_result.model_name IS '使用的模型名称，例如 qwen3.5-plus。';
COMMENT ON COLUMN edu_ai.knowledge_point_result.version_no IS '知识点结果版本号，用于重跑后保留历史版本。';
COMMENT ON COLUMN edu_ai.knowledge_point_result.result_status IS '结果状态。';
COMMENT ON COLUMN edu_ai.knowledge_point_result.knowledge_point_code IS '知识点编码，如后续有标准知识图谱可填。';
COMMENT ON COLUMN edu_ai.knowledge_point_result.knowledge_point_name IS '知识点名称。';
COMMENT ON COLUMN edu_ai.knowledge_point_result.english_words_json IS '英语词表JSON数组，仅英语内容时写入。';
COMMENT ON COLUMN edu_ai.knowledge_point_result.importance_level IS '重要程度，建议1到5。';
COMMENT ON COLUMN edu_ai.knowledge_point_result.evidence_text IS '知识点证据文本，便于人工核对。';
COMMENT ON COLUMN edu_ai.knowledge_point_result.confidence_score IS '知识点抽取置信度。';
COMMENT ON COLUMN edu_ai.knowledge_point_result.retry_count IS '该知识点结果所属模块已重跑次数。';
COMMENT ON COLUMN edu_ai.knowledge_point_result.last_review_decision IS '最近一次审核决策，例如 pass、fail_regenerate、fail_rollback。';
COMMENT ON COLUMN edu_ai.knowledge_point_result.last_rollback_target IS '最近一次审核建议的回退目标。';
COMMENT ON COLUMN edu_ai.knowledge_point_result.raw_result_object_id IS '原始模型输出对象ID。';
COMMENT ON COLUMN edu_ai.knowledge_point_result.created_at IS '创建时间。';

CREATE TABLE IF NOT EXISTS edu_ai.explanation_result (
    id BIGSERIAL PRIMARY KEY,
    task_id BIGINT NOT NULL REFERENCES edu_ai.document_task(id),
    section_id BIGINT NOT NULL REFERENCES edu_ai.document_section(id),
    provider_call_id BIGINT NOT NULL REFERENCES edu_ai.provider_call_log(id),
    model_name VARCHAR(64) NOT NULL,
    version_no INTEGER NOT NULL DEFAULT 1,
    audience_type VARCHAR(32) NOT NULL DEFAULT 'beginner',
    result_status VARCHAR(32) NOT NULL,
    outline_object_id BIGINT REFERENCES edu_ai.storage_object(id),
    content_object_id BIGINT REFERENCES edu_ai.storage_object(id),
    quality_score NUMERIC(6,2),
    review_status VARCHAR(32) NOT NULL DEFAULT 'pending',
    retry_count INTEGER NOT NULL DEFAULT 0,
    last_review_decision VARCHAR(32),
    last_rollback_target VARCHAR(32),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

COMMENT ON TABLE edu_ai.explanation_result IS '讲解结果表。保存面向用户展示的章节讲解，包括大纲文件、正文文件、模型信息、版本号和审核状态。';
COMMENT ON COLUMN edu_ai.explanation_result.id IS '主键ID。';
COMMENT ON COLUMN edu_ai.explanation_result.task_id IS '所属任务ID。';
COMMENT ON COLUMN edu_ai.explanation_result.section_id IS '所属章节ID。';
COMMENT ON COLUMN edu_ai.explanation_result.provider_call_id IS '关联的大模型调用流水ID。';
COMMENT ON COLUMN edu_ai.explanation_result.model_name IS '生成讲解时使用的模型名称，例如 qwen3-max。';
COMMENT ON COLUMN edu_ai.explanation_result.version_no IS '讲解版本号，方便后续重生成。';
COMMENT ON COLUMN edu_ai.explanation_result.audience_type IS '讲解目标用户类型，例如 beginner、student。';
COMMENT ON COLUMN edu_ai.explanation_result.result_status IS '讲解结果状态。';
COMMENT ON COLUMN edu_ai.explanation_result.outline_object_id IS '讲解大纲对象ID。';
COMMENT ON COLUMN edu_ai.explanation_result.content_object_id IS '讲解正文对象ID。';
COMMENT ON COLUMN edu_ai.explanation_result.quality_score IS '讲解质量评分。';
COMMENT ON COLUMN edu_ai.explanation_result.review_status IS '审核状态。';
COMMENT ON COLUMN edu_ai.explanation_result.retry_count IS '讲解模块已重跑次数。';
COMMENT ON COLUMN edu_ai.explanation_result.last_review_decision IS '最近一次审核决策。';
COMMENT ON COLUMN edu_ai.explanation_result.last_rollback_target IS '最近一次审核建议的回退目标。';
COMMENT ON COLUMN edu_ai.explanation_result.created_at IS '创建时间。';

CREATE TABLE IF NOT EXISTS edu_ai.exercise_result (
    id BIGSERIAL PRIMARY KEY,
    task_id BIGINT NOT NULL REFERENCES edu_ai.document_task(id),
    section_id BIGINT NOT NULL REFERENCES edu_ai.document_section(id),
    provider_call_id BIGINT NOT NULL REFERENCES edu_ai.provider_call_log(id),
    model_name VARCHAR(64) NOT NULL,
    version_no INTEGER NOT NULL DEFAULT 1,
    difficulty_level VARCHAR(32) NOT NULL DEFAULT 'normal',
    question_count INTEGER NOT NULL DEFAULT 0,
    result_status VARCHAR(32) NOT NULL,
    content_object_id BIGINT REFERENCES edu_ai.storage_object(id),
    answer_object_id BIGINT REFERENCES edu_ai.storage_object(id),
    review_status VARCHAR(32) NOT NULL DEFAULT 'pending',
    retry_count INTEGER NOT NULL DEFAULT 0,
    last_review_decision VARCHAR(32),
    last_rollback_target VARCHAR(32),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

COMMENT ON TABLE edu_ai.exercise_result IS '练习题结果表。保存生成的练习题、答案解析文件、难度、题量和审核状态。';
COMMENT ON COLUMN edu_ai.exercise_result.id IS '主键ID。';
COMMENT ON COLUMN edu_ai.exercise_result.task_id IS '所属任务ID。';
COMMENT ON COLUMN edu_ai.exercise_result.section_id IS '所属章节ID。';
COMMENT ON COLUMN edu_ai.exercise_result.provider_call_id IS '关联的大模型调用流水ID。';
COMMENT ON COLUMN edu_ai.exercise_result.model_name IS '生成练习题时使用的模型名称。';
COMMENT ON COLUMN edu_ai.exercise_result.version_no IS '练习题版本号。';
COMMENT ON COLUMN edu_ai.exercise_result.difficulty_level IS '练习题难度等级。';
COMMENT ON COLUMN edu_ai.exercise_result.question_count IS '题目数量。';
COMMENT ON COLUMN edu_ai.exercise_result.result_status IS '生成结果状态。';
COMMENT ON COLUMN edu_ai.exercise_result.content_object_id IS '练习题内容对象ID。';
COMMENT ON COLUMN edu_ai.exercise_result.answer_object_id IS '答案与解析对象ID。';
COMMENT ON COLUMN edu_ai.exercise_result.review_status IS '审核状态。';
COMMENT ON COLUMN edu_ai.exercise_result.retry_count IS '练习模块已重跑次数。';
COMMENT ON COLUMN edu_ai.exercise_result.last_review_decision IS '最近一次审核决策。';
COMMENT ON COLUMN edu_ai.exercise_result.last_rollback_target IS '最近一次审核建议的回退目标。';
COMMENT ON COLUMN edu_ai.exercise_result.created_at IS '创建时间。';

CREATE TABLE IF NOT EXISTS edu_ai.review_result (
    id BIGSERIAL PRIMARY KEY,
    task_id BIGINT NOT NULL REFERENCES edu_ai.document_task(id),
    section_id BIGINT REFERENCES edu_ai.document_section(id),
    knowledge_result_id BIGINT REFERENCES edu_ai.knowledge_point_result(id),
    explanation_result_id BIGINT REFERENCES edu_ai.explanation_result(id),
    exercise_result_id BIGINT REFERENCES edu_ai.exercise_result(id),
    provider_call_id BIGINT NOT NULL REFERENCES edu_ai.provider_call_log(id),
    review_type VARCHAR(32) NOT NULL,
    model_name VARCHAR(64) NOT NULL,
    result_status VARCHAR(32) NOT NULL,
    review_decision VARCHAR(32),
    rollback_target VARCHAR(32),
    need_regenerate BOOLEAN NOT NULL DEFAULT FALSE,
    reviewed_version_no INTEGER,
    process_status VARCHAR(32) NOT NULL DEFAULT 'pending',
    score NUMERIC(6,2),
    auto_review_score NUMERIC(6,2),
    similarity_score NUMERIC(6,2),
    knowledge_coverage_score NUMERIC(6,2),
    safety_risk_level VARCHAR(32),
    auto_review_decision VARCHAR(32),
    auto_review_policy_version VARCHAR(32),
    auto_review_detail_json JSONB,
    issue_count INTEGER NOT NULL DEFAULT 0,
    review_object_id BIGINT REFERENCES edu_ai.storage_object(id),
    suggested_fix_object_id BIGINT REFERENCES edu_ai.storage_object(id),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

COMMENT ON TABLE edu_ai.review_result IS '审核结果表。保存 DeepSeek 等审核模型对讲解、练习题或难题的校验结果、问题数量、审核报告和修正建议。';
COMMENT ON COLUMN edu_ai.review_result.id IS '主键ID。';
COMMENT ON COLUMN edu_ai.review_result.task_id IS '所属任务ID。';
COMMENT ON COLUMN edu_ai.review_result.section_id IS '所属章节ID。';
COMMENT ON COLUMN edu_ai.review_result.knowledge_result_id IS '被审核的知识点结果ID。';
COMMENT ON COLUMN edu_ai.review_result.explanation_result_id IS '被审核的讲解结果ID。';
COMMENT ON COLUMN edu_ai.review_result.exercise_result_id IS '被审核的练习结果ID。';
COMMENT ON COLUMN edu_ai.review_result.provider_call_id IS '关联的审核调用流水ID。';
COMMENT ON COLUMN edu_ai.review_result.review_type IS '审核类型，例如 hard_problem_check、explanation_check、exercise_check。';
COMMENT ON COLUMN edu_ai.review_result.model_name IS '审核模型名称，例如 deepseek-reasoner。';
COMMENT ON COLUMN edu_ai.review_result.result_status IS '审核状态。';
COMMENT ON COLUMN edu_ai.review_result.review_decision IS '审核决策，例如 pass、warning、fail_regenerate、fail_rollback。';
COMMENT ON COLUMN edu_ai.review_result.rollback_target IS '审核失败后建议回退的目标模块，例如 knowledge、explanation、exercise。';
COMMENT ON COLUMN edu_ai.review_result.need_regenerate IS '是否需要触发重跑。';
COMMENT ON COLUMN edu_ai.review_result.reviewed_version_no IS '被审核结果的版本号。';
COMMENT ON COLUMN edu_ai.review_result.process_status IS '审核后处理状态，例如 pending、rollback_triggered、regenerated、skipped。';
COMMENT ON COLUMN edu_ai.review_result.score IS '审核评分。';
COMMENT ON COLUMN edu_ai.review_result.auto_review_score IS '自动审核综合评分。';
COMMENT ON COLUMN edu_ai.review_result.similarity_score IS '私有内容与公共内容语义相似度评分。';
COMMENT ON COLUMN edu_ai.review_result.knowledge_coverage_score IS '私有内容对知识点覆盖度评分。';
COMMENT ON COLUMN edu_ai.review_result.safety_risk_level IS '安全风险等级，例如 low、medium、high。';
COMMENT ON COLUMN edu_ai.review_result.auto_review_decision IS '自动审核决策，例如 pass、warning、fail。';
COMMENT ON COLUMN edu_ai.review_result.auto_review_policy_version IS '自动审核策略版本号。';
COMMENT ON COLUMN edu_ai.review_result.auto_review_detail_json IS '自动审核明细JSON，例如各项指标、阈值命中情况。';
COMMENT ON COLUMN edu_ai.review_result.issue_count IS '发现的问题数量。';
COMMENT ON COLUMN edu_ai.review_result.review_object_id IS '审核报告对象ID。';
COMMENT ON COLUMN edu_ai.review_result.suggested_fix_object_id IS '修正建议对象ID。';
COMMENT ON COLUMN edu_ai.review_result.created_at IS '创建时间。';

CREATE TABLE IF NOT EXISTS edu_ai.user_feedback (
    id BIGSERIAL PRIMARY KEY,
    task_id BIGINT NOT NULL REFERENCES edu_ai.document_task(id),
    file_id BIGINT REFERENCES edu_ai.document_file(id),
    section_id BIGINT REFERENCES edu_ai.document_section(id),
    feedback_type VARCHAR(32) NOT NULL,
    feedback_text TEXT,
    related_object_id BIGINT REFERENCES edu_ai.storage_object(id),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

COMMENT ON TABLE edu_ai.user_feedback IS '用户反馈表。保存用户对识别结果、讲解结果、练习题结果的纠错和意见，形成后续质量优化闭环。';
COMMENT ON COLUMN edu_ai.user_feedback.id IS '主键ID。';
COMMENT ON COLUMN edu_ai.user_feedback.task_id IS '所属任务ID。';
COMMENT ON COLUMN edu_ai.user_feedback.file_id IS '所属图片ID，可为空。';
COMMENT ON COLUMN edu_ai.user_feedback.section_id IS '所属章节ID，可为空。';
COMMENT ON COLUMN edu_ai.user_feedback.feedback_type IS '反馈类型，例如 preprocess_error、ocr_error、explanation_bad、exercise_wrong。';
COMMENT ON COLUMN edu_ai.user_feedback.feedback_text IS '用户反馈的详细内容。';
COMMENT ON COLUMN edu_ai.user_feedback.related_object_id IS '用户反馈指向的结果对象ID。';
COMMENT ON COLUMN edu_ai.user_feedback.created_at IS '创建时间。';

CREATE TABLE IF NOT EXISTS edu_ai.pipeline_event_log (
    id BIGSERIAL PRIMARY KEY,
    task_id BIGINT NOT NULL REFERENCES edu_ai.document_task(id),
    file_id BIGINT REFERENCES edu_ai.document_file(id),
    stage_name VARCHAR(64) NOT NULL,
    event_type VARCHAR(32) NOT NULL,
    event_status VARCHAR(32) NOT NULL,
    message TEXT,
    related_table_name VARCHAR(128),
    related_record_id BIGINT,
    payload_json JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

COMMENT ON TABLE edu_ai.pipeline_event_log IS '全链路事件日志表。用于记录每个阶段开始、成功、失败、重试等事件，保证处理链路全程可追踪。';
COMMENT ON COLUMN edu_ai.pipeline_event_log.id IS '主键ID。';
COMMENT ON COLUMN edu_ai.pipeline_event_log.task_id IS '所属任务ID。';
COMMENT ON COLUMN edu_ai.pipeline_event_log.file_id IS '所属图片ID，可为空。';
COMMENT ON COLUMN edu_ai.pipeline_event_log.stage_name IS '阶段名称，例如 upload、preprocess、layout、ocr、struct、knowledge、generate、review。';
COMMENT ON COLUMN edu_ai.pipeline_event_log.event_type IS '事件类型，例如 start、finish、fail、retry。';
COMMENT ON COLUMN edu_ai.pipeline_event_log.event_status IS '事件状态，例如 success、failed、running。';
COMMENT ON COLUMN edu_ai.pipeline_event_log.message IS '事件说明。';
COMMENT ON COLUMN edu_ai.pipeline_event_log.related_table_name IS '关联表名。';
COMMENT ON COLUMN edu_ai.pipeline_event_log.related_record_id IS '关联记录ID。';
COMMENT ON COLUMN edu_ai.pipeline_event_log.payload_json IS '扩展事件载荷JSON。';
COMMENT ON COLUMN edu_ai.pipeline_event_log.created_at IS '创建时间。';

CREATE TABLE IF NOT EXISTS edu_ai.retry_control (
    id BIGSERIAL PRIMARY KEY,
    task_id BIGINT NOT NULL REFERENCES edu_ai.document_task(id),
    section_id BIGINT REFERENCES edu_ai.document_section(id),
    module_name VARCHAR(32) NOT NULL,
    current_retry_count INTEGER NOT NULL DEFAULT 0,
    max_retry_count INTEGER NOT NULL DEFAULT 1,
    last_review_decision VARCHAR(32),
    last_rollback_target VARCHAR(32),
    last_retry_reason TEXT,
    allow_retry BOOLEAN NOT NULL DEFAULT TRUE,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

COMMENT ON TABLE edu_ai.retry_control IS '模块级重跑控制表。用于限制知识点、讲解、练习和审核模块的最大重跑次数，并记录最近一次审核决策与回退原因。';
COMMENT ON COLUMN edu_ai.retry_control.id IS '主键ID。';
COMMENT ON COLUMN edu_ai.retry_control.task_id IS '所属任务ID。';
COMMENT ON COLUMN edu_ai.retry_control.section_id IS '所属章节ID。';
COMMENT ON COLUMN edu_ai.retry_control.module_name IS '模块名称，例如 knowledge、explanation、exercise、review。';
COMMENT ON COLUMN edu_ai.retry_control.current_retry_count IS '当前已重跑次数。';
COMMENT ON COLUMN edu_ai.retry_control.max_retry_count IS '最大允许重跑次数。';
COMMENT ON COLUMN edu_ai.retry_control.last_review_decision IS '最近一次审核决策。';
COMMENT ON COLUMN edu_ai.retry_control.last_rollback_target IS '最近一次审核建议的回退目标。';
COMMENT ON COLUMN edu_ai.retry_control.last_retry_reason IS '最近一次重跑原因。';
COMMENT ON COLUMN edu_ai.retry_control.allow_retry IS '当前是否允许继续重跑。';
COMMENT ON COLUMN edu_ai.retry_control.updated_at IS '更新时间。';
COMMENT ON COLUMN edu_ai.retry_control.created_at IS '创建时间。';

CREATE TABLE IF NOT EXISTS edu_ai.api_stage_timing (
    id BIGSERIAL PRIMARY KEY,
    task_id BIGINT NOT NULL REFERENCES edu_ai.document_task(id),
    file_id BIGINT REFERENCES edu_ai.document_file(id),
    section_id BIGINT REFERENCES edu_ai.document_section(id),
    stage_name VARCHAR(64) NOT NULL,
    process_name VARCHAR(64) NOT NULL,
    provider_name VARCHAR(32) NOT NULL,
    interface_name VARCHAR(128) NOT NULL,
    model_name VARCHAR(128),
    provider_request_id VARCHAR(128),
    http_status INTEGER,
    latency_ms INTEGER NOT NULL,
    success_flag BOOLEAN NOT NULL DEFAULT FALSE,
    error_code VARCHAR(128),
    error_message TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

COMMENT ON TABLE edu_ai.api_stage_timing IS '外部接口耗时明细表。按任务记录每个阶段调用到的具体接口耗时，仅统计第三方接口调用时长，不包含本地业务代码执行时间。';
COMMENT ON COLUMN edu_ai.api_stage_timing.stage_name IS '阶段名，例如 ocr、knowledge、explanation、exercise、review。';
COMMENT ON COLUMN edu_ai.api_stage_timing.process_name IS '流程阶段名，例如 OCR阶段、理解阶段、讲解生成阶段、练习生成阶段、难题校验阶段。';
COMMENT ON COLUMN edu_ai.api_stage_timing.interface_name IS '具体接口名，例如 baidu.ocr.general_basic、dashscope.chat.completions。';
COMMENT ON COLUMN edu_ai.api_stage_timing.model_name IS '调用模型名（如适用），例如 qwen-plus、deepseek-reasoner。';
COMMENT ON COLUMN edu_ai.api_stage_timing.latency_ms IS '接口耗时（毫秒），仅统计外部接口调用时间。';

CREATE TABLE IF NOT EXISTS edu_ai.public_content (
    id BIGSERIAL PRIMARY KEY,
    subject VARCHAR(64),
    grade VARCHAR(64),
    edition VARCHAR(64),
    unit VARCHAR(128),
    course_unique_key VARCHAR(512),
    content_object_id BIGINT REFERENCES edu_ai.storage_object(id),
    knowledge_object_id BIGINT REFERENCES edu_ai.storage_object(id),
    explanation_object_id BIGINT REFERENCES edu_ai.storage_object(id),
    exercise_object_id BIGINT REFERENCES edu_ai.storage_object(id),
    answer_object_id BIGINT REFERENCES edu_ai.storage_object(id),
    current_version_no INTEGER NOT NULL DEFAULT 1,
    last_version_no INTEGER,
    pending_version_no INTEGER,
    status VARCHAR(32) NOT NULL DEFAULT 'active',
    created_by BIGINT,
    updated_by BIGINT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

COMMENT ON TABLE edu_ai.public_content IS '公共内容主表。保存课程的公共生效内容与当前版本信息。';
COMMENT ON COLUMN edu_ai.public_content.subject IS '学科。';
COMMENT ON COLUMN edu_ai.public_content.grade IS '年级。';
COMMENT ON COLUMN edu_ai.public_content.edition IS '教材版本。';
COMMENT ON COLUMN edu_ai.public_content.unit IS '单元。';
COMMENT ON COLUMN edu_ai.public_content.course_unique_key IS '课程唯一标识（subject+grade+edition+unit）。';
COMMENT ON COLUMN edu_ai.public_content.content_object_id IS '课程内容对象。';
COMMENT ON COLUMN edu_ai.public_content.knowledge_object_id IS '重点知识对象。';
COMMENT ON COLUMN edu_ai.public_content.explanation_object_id IS '讲解内容对象。';
COMMENT ON COLUMN edu_ai.public_content.exercise_object_id IS '课后练习对象。';
COMMENT ON COLUMN edu_ai.public_content.answer_object_id IS '答案解析对象。';
COMMENT ON COLUMN edu_ai.public_content.current_version_no IS '当前生效版本号。';
COMMENT ON COLUMN edu_ai.public_content.last_version_no IS '最近一个历史版本号，用于回滚。';
COMMENT ON COLUMN edu_ai.public_content.pending_version_no IS '待审核的版本号（如存在）。';
COMMENT ON COLUMN edu_ai.public_content.status IS '状态，例如 active、locked。';
COMMENT ON COLUMN edu_ai.public_content.created_by IS '创建人（老师或管理员）。';
COMMENT ON COLUMN edu_ai.public_content.updated_by IS '最近修改人。';
COMMENT ON COLUMN edu_ai.public_content.created_at IS '创建时间。';
COMMENT ON COLUMN edu_ai.public_content.updated_at IS '更新时间。';

CREATE TABLE IF NOT EXISTS edu_ai.public_content_version (
    id BIGSERIAL PRIMARY KEY,
    public_content_id BIGINT NOT NULL REFERENCES edu_ai.public_content(id),
    version_no INTEGER NOT NULL,
    content_object_id BIGINT REFERENCES edu_ai.storage_object(id),
    knowledge_object_id BIGINT REFERENCES edu_ai.storage_object(id),
    explanation_object_id BIGINT REFERENCES edu_ai.storage_object(id),
    exercise_object_id BIGINT REFERENCES edu_ai.storage_object(id),
    answer_object_id BIGINT REFERENCES edu_ai.storage_object(id),
    change_application_id BIGINT,
    status VARCHAR(32) NOT NULL DEFAULT 'pending',
    approved_by BIGINT,
    approved_at TIMESTAMPTZ,
    created_by BIGINT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

COMMENT ON TABLE edu_ai.public_content_version IS '公共内容版本表。用于保存公共内容历史版本，支持回滚。';
COMMENT ON COLUMN edu_ai.public_content_version.public_content_id IS '公共内容主表ID。';
COMMENT ON COLUMN edu_ai.public_content_version.version_no IS '版本号。';
COMMENT ON COLUMN edu_ai.public_content_version.change_application_id IS '关联修改申请ID。';
COMMENT ON COLUMN edu_ai.public_content_version.status IS '版本状态，例如 pending、approved。';
COMMENT ON COLUMN edu_ai.public_content_version.approved_by IS '审核人。';
COMMENT ON COLUMN edu_ai.public_content_version.approved_at IS '审核通过时间。';
COMMENT ON COLUMN edu_ai.public_content_version.created_by IS '版本创建人。';
COMMENT ON COLUMN edu_ai.public_content_version.created_at IS '创建时间。';

CREATE TABLE IF NOT EXISTS edu_ai.teacher_content (
    id BIGSERIAL PRIMARY KEY,
    teacher_id BIGINT NOT NULL,
    public_content_id BIGINT NOT NULL REFERENCES edu_ai.public_content(id),
    course_unique_key VARCHAR(512),
    content_object_id BIGINT REFERENCES edu_ai.storage_object(id),
    knowledge_object_id BIGINT REFERENCES edu_ai.storage_object(id),
    explanation_object_id BIGINT REFERENCES edu_ai.storage_object(id),
    exercise_object_id BIGINT REFERENCES edu_ai.storage_object(id),
    answer_object_id BIGINT REFERENCES edu_ai.storage_object(id),
    current_version_no INTEGER NOT NULL DEFAULT 1,
    last_version_no INTEGER,
    pending_version_no INTEGER,
    status VARCHAR(32) NOT NULL DEFAULT 'active',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

COMMENT ON TABLE edu_ai.teacher_content IS '老师私有内容表。每位老师每门课程只能保留一份私有内容。';
COMMENT ON COLUMN edu_ai.teacher_content.teacher_id IS '老师ID。';
COMMENT ON COLUMN edu_ai.teacher_content.public_content_id IS '对应的公共内容ID。';
COMMENT ON COLUMN edu_ai.teacher_content.course_unique_key IS '课程唯一标识（subject+grade+edition+unit）。';
COMMENT ON COLUMN edu_ai.teacher_content.current_version_no IS '当前生效版本号。';
COMMENT ON COLUMN edu_ai.teacher_content.last_version_no IS '最近一个历史版本号，用于回滚。';
COMMENT ON COLUMN edu_ai.teacher_content.pending_version_no IS '待审核的版本号（如存在）。';
COMMENT ON COLUMN edu_ai.teacher_content.status IS '状态，例如 active、locked。';
COMMENT ON COLUMN edu_ai.teacher_content.created_at IS '创建时间。';
COMMENT ON COLUMN edu_ai.teacher_content.updated_at IS '更新时间。';

CREATE TABLE IF NOT EXISTS edu_ai.teacher_content_version (
    id BIGSERIAL PRIMARY KEY,
    teacher_content_id BIGINT NOT NULL REFERENCES edu_ai.teacher_content(id),
    version_no INTEGER NOT NULL,
    content_object_id BIGINT REFERENCES edu_ai.storage_object(id),
    knowledge_object_id BIGINT REFERENCES edu_ai.storage_object(id),
    explanation_object_id BIGINT REFERENCES edu_ai.storage_object(id),
    exercise_object_id BIGINT REFERENCES edu_ai.storage_object(id),
    answer_object_id BIGINT REFERENCES edu_ai.storage_object(id),
    change_application_id BIGINT,
    status VARCHAR(32) NOT NULL DEFAULT 'pending',
    approved_by BIGINT,
    approved_at TIMESTAMPTZ,
    created_by BIGINT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

COMMENT ON TABLE edu_ai.teacher_content_version IS '老师私有内容版本表。用于保存私有内容历史版本，支持回滚。';
COMMENT ON COLUMN edu_ai.teacher_content_version.teacher_content_id IS '老师私有内容主表ID。';
COMMENT ON COLUMN edu_ai.teacher_content_version.version_no IS '版本号。';
COMMENT ON COLUMN edu_ai.teacher_content_version.change_application_id IS '关联修改申请ID。';
COMMENT ON COLUMN edu_ai.teacher_content_version.status IS '版本状态，例如 pending、approved。';
COMMENT ON COLUMN edu_ai.teacher_content_version.approved_by IS '审核人。';
COMMENT ON COLUMN edu_ai.teacher_content_version.approved_at IS '审核通过时间。';
COMMENT ON COLUMN edu_ai.teacher_content_version.created_by IS '版本创建人。';
COMMENT ON COLUMN edu_ai.teacher_content_version.created_at IS '创建时间。';

CREATE TABLE IF NOT EXISTS edu_ai.change_application (
    id BIGSERIAL PRIMARY KEY,
    application_type VARCHAR(32) NOT NULL,
    target_type VARCHAR(32) NOT NULL,
    target_id BIGINT NOT NULL,
    course_unique_key VARCHAR(512),
    applicant_id BIGINT NOT NULL,
    applicant_role VARCHAR(32) NOT NULL,
    reason TEXT NOT NULL,
    change_mode VARCHAR(32) NOT NULL DEFAULT 'modify',
    auto_review_decision VARCHAR(32),
    auto_review_score NUMERIC(6,2),
    auto_review_detail_json JSONB,
    auto_review_policy_version VARCHAR(32),
    auto_reviewed_at TIMESTAMPTZ,
    status VARCHAR(32) NOT NULL DEFAULT 'pending',
    submitted_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    reviewed_by BIGINT,
    reviewed_at TIMESTAMPTZ,
    review_comment TEXT
);

COMMENT ON TABLE edu_ai.change_application IS '修改申请主表。记录公共内容修复或老师私有内容修改的审核流程。';
COMMENT ON COLUMN edu_ai.change_application.application_type IS '申请类型，例如 repair_public、update_teacher。';
COMMENT ON COLUMN edu_ai.change_application.target_type IS '目标类型，例如 public_content、teacher_content。';
COMMENT ON COLUMN edu_ai.change_application.target_id IS '目标ID。';
COMMENT ON COLUMN edu_ai.change_application.course_unique_key IS '课程唯一标识。';
COMMENT ON COLUMN edu_ai.change_application.applicant_id IS '申请人ID。';
COMMENT ON COLUMN edu_ai.change_application.applicant_role IS '申请人角色，例如 teacher、admin。';
COMMENT ON COLUMN edu_ai.change_application.reason IS '修改原因。';
COMMENT ON COLUMN edu_ai.change_application.change_mode IS '变更类型，例如 supplement_only、modify。';
COMMENT ON COLUMN edu_ai.change_application.auto_review_decision IS '自动审核决策，例如 pass、warning、fail。';
COMMENT ON COLUMN edu_ai.change_application.auto_review_score IS '自动审核综合评分。';
COMMENT ON COLUMN edu_ai.change_application.auto_review_detail_json IS '自动审核明细JSON。';
COMMENT ON COLUMN edu_ai.change_application.auto_review_policy_version IS '自动审核策略版本号。';
COMMENT ON COLUMN edu_ai.change_application.auto_reviewed_at IS '自动审核完成时间。';
COMMENT ON COLUMN edu_ai.change_application.status IS '审核状态，例如 pending、approved、rejected。';
COMMENT ON COLUMN edu_ai.change_application.submitted_at IS '提交时间。';
COMMENT ON COLUMN edu_ai.change_application.reviewed_by IS '审核人ID。';
COMMENT ON COLUMN edu_ai.change_application.reviewed_at IS '审核时间。';
COMMENT ON COLUMN edu_ai.change_application.review_comment IS '审核意见。';

CREATE TABLE IF NOT EXISTS edu_ai.change_application_detail (
    id BIGSERIAL PRIMARY KEY,
    application_id BIGINT NOT NULL REFERENCES edu_ai.change_application(id),
    field_name VARCHAR(128) NOT NULL,
    before_value TEXT,
    after_value TEXT
);

COMMENT ON TABLE edu_ai.change_application_detail IS '修改申请明细表。记录具体字段的改前与改后值。';

CREATE TABLE IF NOT EXISTS edu_ai.content_lock (
    id BIGSERIAL PRIMARY KEY,
    target_type VARCHAR(32) NOT NULL,
    target_id BIGINT NOT NULL,
    locked_by BIGINT NOT NULL,
    locked_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    expires_at TIMESTAMPTZ,
    lock_reason TEXT,
    lock_status VARCHAR(32) NOT NULL DEFAULT 'locked',
    unlocked_by BIGINT,
    unlocked_at TIMESTAMPTZ,
    unlock_reason TEXT
);

COMMENT ON TABLE edu_ai.content_lock IS '内容锁表。用于防止公共内容并发修改（当前不设置超时自动释放）。';
COMMENT ON COLUMN edu_ai.content_lock.lock_reason IS '加锁原因。';
COMMENT ON COLUMN edu_ai.content_lock.lock_status IS '锁状态，例如 locked、unlocked。';
COMMENT ON COLUMN edu_ai.content_lock.unlocked_by IS '解锁人ID（管理员强制解锁时填写）。';
COMMENT ON COLUMN edu_ai.content_lock.unlocked_at IS '解锁时间。';
COMMENT ON COLUMN edu_ai.content_lock.unlock_reason IS '解锁原因。';

CREATE TABLE IF NOT EXISTS edu_ai.rollback_log (
    id BIGSERIAL PRIMARY KEY,
    target_type VARCHAR(32) NOT NULL,
    public_content_id BIGINT REFERENCES edu_ai.public_content(id),
    teacher_content_id BIGINT REFERENCES edu_ai.teacher_content(id),
    from_version_no INTEGER NOT NULL,
    to_version_no INTEGER NOT NULL,
    rollback_by BIGINT NOT NULL,
    rollback_reason TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

COMMENT ON TABLE edu_ai.rollback_log IS '内容回滚记录表。记录公共内容或老师私有内容的回滚操作。';
COMMENT ON COLUMN edu_ai.rollback_log.target_type IS '回滚目标类型，例如 public_content、teacher_content。';
COMMENT ON COLUMN edu_ai.rollback_log.public_content_id IS '公共内容ID（回滚公共内容时填写）。';
COMMENT ON COLUMN edu_ai.rollback_log.teacher_content_id IS '老师私有内容ID（回滚私有内容时填写）。';

CREATE TABLE IF NOT EXISTS edu_ai.conflict_resolution (
    id BIGSERIAL PRIMARY KEY,
    application_id BIGINT NOT NULL REFERENCES edu_ai.change_application(id),
    course_unique_key VARCHAR(512),
    action VARCHAR(32) NOT NULL,
    target_public_content_id BIGINT REFERENCES edu_ai.public_content(id),
    new_public_content_id BIGINT REFERENCES edu_ai.public_content(id),
    resolved_by BIGINT NOT NULL,
    resolved_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    resolve_reason TEXT
);

COMMENT ON TABLE edu_ai.conflict_resolution IS '课程唯一键冲突处理记录表。用于记录补齐后冲突的合并/替换/拒绝结果。';
COMMENT ON COLUMN edu_ai.conflict_resolution.application_id IS '对应的修改申请ID。';
COMMENT ON COLUMN edu_ai.conflict_resolution.course_unique_key IS '冲突的课程唯一标识。';
COMMENT ON COLUMN edu_ai.conflict_resolution.action IS '处理动作，例如 merge、replace、reject。';
COMMENT ON COLUMN edu_ai.conflict_resolution.target_public_content_id IS '冲突时既有公共内容ID。';
COMMENT ON COLUMN edu_ai.conflict_resolution.new_public_content_id IS '新产生或被保留的公共内容ID。';
COMMENT ON COLUMN edu_ai.conflict_resolution.resolved_by IS '处理人ID（管理员）。';
COMMENT ON COLUMN edu_ai.conflict_resolution.resolve_reason IS '处理原因说明。';

CREATE TABLE IF NOT EXISTS edu_ai.ai_config (
    id BIGSERIAL PRIMARY KEY,
    config_key VARCHAR(128) NOT NULL UNIQUE,
    config_value JSONB NOT NULL,
    status VARCHAR(32) NOT NULL DEFAULT 'active',
    updated_by BIGINT,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

COMMENT ON TABLE edu_ai.ai_config IS 'AI模块配置表。用于存放关键页阈值、审核阈值等可调参数。';
COMMENT ON COLUMN edu_ai.ai_config.config_key IS '配置键，例如 critical_page_thresholds。';
COMMENT ON COLUMN edu_ai.ai_config.config_value IS '配置值JSON。';
COMMENT ON COLUMN edu_ai.ai_config.status IS '配置状态，例如 active、inactive。';
COMMENT ON COLUMN edu_ai.ai_config.updated_by IS '更新人ID（管理员）。';
COMMENT ON COLUMN edu_ai.ai_config.updated_at IS '更新时间。';
COMMENT ON COLUMN edu_ai.ai_config.created_at IS '创建时间。';

CREATE TABLE IF NOT EXISTS edu_ai.content_gate_rule (
    id BIGSERIAL PRIMARY KEY,
    rule_type VARCHAR(32) NOT NULL,
    keyword VARCHAR(255) NOT NULL,
    weight INTEGER NOT NULL DEFAULT 1,
    priority INTEGER NOT NULL DEFAULT 100,
    enabled BOOLEAN NOT NULL DEFAULT TRUE,
    source VARCHAR(32) NOT NULL DEFAULT 'manual',
    note TEXT,
    created_by BIGINT,
    updated_by BIGINT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

COMMENT ON TABLE edu_ai.content_gate_rule IS '内容准入规则库。用于管理教育类图片准入白名单与黑名单关键词，支持页面化增删改查。';
COMMENT ON COLUMN edu_ai.content_gate_rule.rule_type IS '规则类型，whitelist 或 blacklist。';
COMMENT ON COLUMN edu_ai.content_gate_rule.keyword IS '规则关键词。';
COMMENT ON COLUMN edu_ai.content_gate_rule.weight IS '关键词权重分。';
COMMENT ON COLUMN edu_ai.content_gate_rule.priority IS '规则优先级，值越小越优先。';
COMMENT ON COLUMN edu_ai.content_gate_rule.enabled IS '是否启用。';
COMMENT ON COLUMN edu_ai.content_gate_rule.source IS '来源，manual 或 suggestion。';

CREATE TABLE IF NOT EXISTS edu_ai.content_gate_rule_suggestion (
    id BIGSERIAL PRIMARY KEY,
    suggestion_date DATE NOT NULL,
    rule_type VARCHAR(32) NOT NULL,
    token VARCHAR(255) NOT NULL,
    frequency INTEGER NOT NULL DEFAULT 0,
    sample_text TEXT,
    status VARCHAR(32) NOT NULL DEFAULT 'pending',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

COMMENT ON TABLE edu_ai.content_gate_rule_suggestion IS '内容准入建议规则表。由每日定时任务从OCR文本统计生成，供人工采纳或拒绝。';
COMMENT ON COLUMN edu_ai.content_gate_rule_suggestion.rule_type IS '建议规则类型，whitelist 或 blacklist。';
COMMENT ON COLUMN edu_ai.content_gate_rule_suggestion.token IS '建议关键词。';
COMMENT ON COLUMN edu_ai.content_gate_rule_suggestion.frequency IS '关键词出现频次。';
COMMENT ON COLUMN edu_ai.content_gate_rule_suggestion.status IS '处理状态，pending/approved/rejected。';

CREATE TABLE IF NOT EXISTS edu_ai.generation_gate_alert (
    id BIGSERIAL PRIMARY KEY,
    task_id BIGINT NOT NULL REFERENCES edu_ai.document_task(id),
    section_id BIGINT NOT NULL REFERENCES edu_ai.document_section(id),
    model_name VARCHAR(128) NOT NULL DEFAULT 'qwen-plus',
    content_gate_passed BOOLEAN NOT NULL DEFAULT TRUE,
    generation_supported BOOLEAN NOT NULL DEFAULT FALSE,
    unsupported_reason TEXT,
    unsupported_confidence NUMERIC(6,2),
    raw_result_object_id BIGINT REFERENCES edu_ai.storage_object(id),
    ocr_excerpt TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

COMMENT ON TABLE edu_ai.generation_gate_alert IS '门控冲突告警表。记录content_gate通过但generation返回supported=false的详细原因与原始结果。';
COMMENT ON COLUMN edu_ai.generation_gate_alert.content_gate_passed IS 'content_gate是否通过（当前固定为true）。';
COMMENT ON COLUMN edu_ai.generation_gate_alert.generation_supported IS 'generation返回的supported字段。';
COMMENT ON COLUMN edu_ai.generation_gate_alert.unsupported_reason IS 'generation返回的拒绝原因。';
COMMENT ON COLUMN edu_ai.generation_gate_alert.raw_result_object_id IS 'generation原始JSON对象ID。';

CREATE INDEX IF NOT EXISTS idx_document_task_task_no ON edu_ai.document_task(task_no);
CREATE INDEX IF NOT EXISTS idx_document_task_user_created_at ON edu_ai.document_task(user_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_document_file_task_page ON edu_ai.document_file(task_id, page_no);
CREATE INDEX IF NOT EXISTS idx_preprocess_record_file_created_at ON edu_ai.preprocess_record(file_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_provider_call_log_task_stage_created_at ON edu_ai.provider_call_log(task_id, stage_name, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_layout_block_result_order ON edu_ai.layout_block(layout_result_id, reading_order_no);
CREATE INDEX IF NOT EXISTS idx_ocr_content_result_line ON edu_ai.ocr_content(ocr_result_id, line_no);
CREATE INDEX IF NOT EXISTS idx_document_section_task_sort ON edu_ai.document_section(task_id, sort_no);
CREATE INDEX IF NOT EXISTS idx_knowledge_point_result_section ON edu_ai.knowledge_point_result(section_id);
CREATE INDEX IF NOT EXISTS idx_knowledge_point_result_section_version ON edu_ai.knowledge_point_result(section_id, version_no DESC);
CREATE INDEX IF NOT EXISTS idx_explanation_result_section_version ON edu_ai.explanation_result(section_id, version_no DESC);
CREATE INDEX IF NOT EXISTS idx_exercise_result_section_version ON edu_ai.exercise_result(section_id, version_no DESC);
CREATE INDEX IF NOT EXISTS idx_review_result_task_type_created_at ON edu_ai.review_result(task_id, review_type, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_retry_control_task_section_module ON edu_ai.retry_control(task_id, section_id, module_name);
CREATE INDEX IF NOT EXISTS idx_api_stage_timing_task_created_at ON edu_ai.api_stage_timing(task_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_api_stage_timing_task_stage ON edu_ai.api_stage_timing(task_id, stage_name, process_name);
CREATE INDEX IF NOT EXISTS idx_pipeline_event_log_task_created_at ON edu_ai.pipeline_event_log(task_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_content_gate_rule_type_enabled_priority ON edu_ai.content_gate_rule(rule_type, enabled, priority ASC);
CREATE UNIQUE INDEX IF NOT EXISTS uq_content_gate_rule_type_keyword ON edu_ai.content_gate_rule(rule_type, keyword);
CREATE INDEX IF NOT EXISTS idx_content_gate_rule_suggestion_date_status ON edu_ai.content_gate_rule_suggestion(suggestion_date, status);
CREATE UNIQUE INDEX IF NOT EXISTS uq_content_gate_rule_suggestion_day_type_token ON edu_ai.content_gate_rule_suggestion(suggestion_date, rule_type, token);
CREATE INDEX IF NOT EXISTS idx_generation_gate_alert_task_created_at ON edu_ai.generation_gate_alert(task_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_generation_gate_alert_section ON edu_ai.generation_gate_alert(section_id);
CREATE UNIQUE INDEX IF NOT EXISTS uq_public_content_course_key
ON edu_ai.public_content(course_unique_key)
WHERE subject IS NOT NULL
  AND grade IS NOT NULL
  AND edition IS NOT NULL
  AND unit IS NOT NULL
  AND course_unique_key IS NOT NULL;

CREATE UNIQUE INDEX IF NOT EXISTS uq_teacher_content_unique_course
ON edu_ai.teacher_content(teacher_id, course_unique_key)
WHERE course_unique_key IS NOT NULL;
CREATE UNIQUE INDEX IF NOT EXISTS uq_public_content_version ON edu_ai.public_content_version(public_content_id, version_no);
CREATE UNIQUE INDEX IF NOT EXISTS uq_teacher_content_version ON edu_ai.teacher_content_version(teacher_content_id, version_no);
