from fastapi import APIRouter
from fastapi.responses import HTMLResponse


router = APIRouter()


@router.get("/test-page", response_class=HTMLResponse)
def ai_test_page() -> str:
    return """
<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>AI模块联调页</title>
  <style>
    :root { --bg:#f4f6fb; --card:#ffffff; --text:#1f2937; --muted:#6b7280; --primary:#0f766e; --border:#d1d5db; }
    body { margin:0; font-family: "PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif; background:linear-gradient(140deg,#e8f7f5,#f6f7fb 60%); color:var(--text); }
    .wrap { max-width: 920px; margin: 28px auto; padding: 0 16px; }
    .card { background:var(--card); border:1px solid var(--border); border-radius:14px; padding:18px; box-shadow:0 10px 28px rgba(12,20,40,.06); }
    h1 { margin:0 0 8px; font-size:24px; }
    p { margin:0 0 16px; color:var(--muted); }
    .row { display:flex; gap:10px; flex-wrap:wrap; margin-bottom:12px; }
    input[type=file] { flex:1; min-width:260px; padding:8px; border:1px solid var(--border); border-radius:10px; background:#fff; }
    button { border:0; background:var(--primary); color:#fff; border-radius:10px; padding:10px 14px; cursor:pointer; font-weight:600; }
    button:disabled { opacity:.6; cursor:not-allowed; }
    .grid { display:grid; grid-template-columns:1fr; gap:12px; margin-top:12px; }
    table { width:100%; border-collapse: collapse; font-size: 12px; }
    th, td { border:1px solid #dbe1ea; padding:6px 8px; text-align:left; }
    th { background:#f1f5f9; }
    .ok { color:#047857; font-weight:600; }
    .bad { color:#b91c1c; font-weight:600; }
    pre { margin:0; padding:12px; background:#0b1020; color:#c9d8ff; border-radius:10px; overflow:auto; min-height:96px; font-size:12px; white-space:pre-wrap; word-break:break-word; overflow-wrap:anywhere; max-width:100%; box-sizing:border-box; }
    .label { font-size:13px; color:#374151; margin-bottom:6px; font-weight:600; }
  </style>
</head>
<body>
  <div class="wrap">
    <div class="card">
      <h1>AI模块上传测试页</h1>
      <p>仅支持图片格式，一次最多上传15张；单张超过1MB会自动压缩后再进入流程。</p>
      <div class="row">
        <input id="files" type="file" accept="image/*" multiple />
        <button id="runBtn">上传并生成结果</button>
      </div>
      <div class="grid">
        <div><div class="label">任务信息</div><pre id="taskOut"></pre></div>
        <div><div class="label">流程状态</div><pre id="runOut"></pre></div>
        <div><div class="label">生成结果</div><pre id="resultOut"></pre></div>
        <div><div class="label">按你业务字段分区展示</div><pre id="bizOut"></pre></div>
        <div>
          <div class="label">本次各个阶段/接口耗时明细（仅外部API耗时）</div>
          <pre id="timingSummary"></pre>
          <div id="timingTableWrap"></div>
        </div>
      </div>
    </div>
  </div>
  <script>
    const btn = document.getElementById('runBtn');
    const filesInput = document.getElementById('files');
    const taskOut = document.getElementById('taskOut');
    const runOut = document.getElementById('runOut');
    const resultOut = document.getElementById('resultOut');
    const bizOut = document.getElementById('bizOut');
    const timingSummary = document.getElementById('timingSummary');
    const timingTableWrap = document.getElementById('timingTableWrap');

    function setText(el, data) {
      el.textContent = typeof data === 'string' ? data : JSON.stringify(data, null, 2);
    }

    btn.onclick = async () => {
      const files = filesInput.files;
      if (!files || files.length === 0) {
        setText(taskOut, '请先选择图片');
        return;
      }
      if (files.length > 15) {
        setText(taskOut, '一次最多只能上传15张图片');
        return;
      }
      btn.disabled = true;
      setText(taskOut, '上传中...');
      setText(runOut, '');
      setText(resultOut, '');
      setText(bizOut, '');
      setText(timingSummary, '');
      timingTableWrap.innerHTML = '';
      try {
        const form = new FormData();
        for (const f of files) form.append('files', f);
        form.append('user_id', '10001');
        form.append('scene_type', 'textbook');

        const createResp = await fetch('/api/v1/ai-system/textbook-tasks/upload-files', { method: 'POST', body: form });
        const createData = await createResp.json();
        if (!createResp.ok) throw new Error(JSON.stringify(createData));
        setText(taskOut, createData);

        const taskId = createData.task_id;
        setText(runOut, '工作流执行中...');
        const runResp = await fetch(`/api/v1/internal/ai-system/workflows/tasks/${taskId}/run`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: '{}'
        });
        const runData = await runResp.json();
        if (!runResp.ok) throw new Error(JSON.stringify(runData));
        setText(runOut, runData);

        const resultResp = await fetch(`/api/v1/ai-system/textbook-tasks/${taskId}/results`);
        const resultData = await resultResp.json();
        if (!resultResp.ok) throw new Error(JSON.stringify(resultData));
        setText(resultOut, resultData);
        renderBusiness(resultData);

        const timingResp = await fetch(`/api/v1/ai-system/textbook-tasks/${taskId}/api-timings`);
        const timingData = await timingResp.json();
        if (!timingResp.ok) throw new Error(JSON.stringify(timingData));
        renderTiming(timingData);
      } catch (e) {
        setText(runOut, String(e));
      } finally {
        btn.disabled = false;
      }
    };

    function renderBusiness(data) {
      const sections = data.sections || [];
      if (!sections.length) {
        setText(bizOut, '暂无业务字段结果');
        return;
      }
      const text = sections.map((s, idx) => {
        const knowledge = s.knowledge_text || (s.knowledge_points || []).map(k => k.knowledge_point_name).join('；') || '暂无';
        return [
          `===== Section ${idx + 1} =====`,
          `section_id: ${s.section_id ?? ''}`,
          `title: ${s.title || ''}`,
          '',
          '[课程信息]',
          `subject: ${s.subject || ''}`,
          `grade: ${s.grade || ''}`,
          `edition: ${s.edition || ''}`,
          `unit: ${s.unit || ''}`,
          `course_unique_key: ${s.course_unique_key || ''}`,
          '',
          '[课程内容]',
          `${s.course_content_text || '暂无'}`,
          '',
          '[重点知识]',
          `${knowledge}`,
          '',
          '[英语词表]',
          `${(s.english_words || []).join(', ') || '暂无'}`,
          '',
          '[讲解内容]',
          `${s.explanation_text || '暂无'}`,
          '',
          '[课后练习]',
          `${s.exercise_text || '暂无'}`,
          '',
          '[答案解析]',
          `${s.answer_text || '暂无'}`
        ].join('\\n');
      }).join('\\n\\n');
      setText(bizOut, text);
    }

    function renderTiming(data) {
      const slowest = data.slowest_call || {};
      const summary = {
        task_id: data.task_id,
        note: data.note,
        slowest_call: slowest,
        summary_by_stage: data.summary_by_stage || {}
      };
      setText(timingSummary, summary);

      const items = data.items || [];
      if (!items.length) {
        timingTableWrap.innerHTML = '<p style="color:#6b7280">暂无耗时明细</p>';
        return;
      }
      const rows = items.map(it => {
        const okCls = it.success_flag ? 'ok' : 'bad';
        const okText = it.success_flag ? 'success' : 'failed';
        return `<tr>
          <td>${it.stage_name || ''}</td>
          <td>${it.process_name || ''}</td>
          <td>${it.provider_name || ''}</td>
          <td>${it.interface_name || ''}</td>
          <td>${it.model_name || '-'}</td>
          <td>${it.latency_ms}</td>
          <td>${it.cache_hit ? 'yes' : 'no'}</td>
          <td class="${okCls}">${okText}</td>
          <td>${it.http_status ?? '-'}</td>
          <td>${it.error_message || '-'}</td>
        </tr>`;
      }).join('');
      timingTableWrap.innerHTML = `
        <table>
          <thead>
            <tr>
              <th>stage</th>
              <th>process</th>
              <th>provider</th>
              <th>interface</th>
              <th>model</th>
              <th>latency(ms)</th>
              <th>cache_hit</th>
              <th>status</th>
              <th>http</th>
              <th>error</th>
            </tr>
          </thead>
          <tbody>${rows}</tbody>
        </table>
      `;
    }
  </script>
</body>
</html>
"""
