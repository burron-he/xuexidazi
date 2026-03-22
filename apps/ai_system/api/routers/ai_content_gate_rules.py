from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from apps.ai_system.core.database import SessionLocal
from apps.ai_system.models.ai_content_gate_rule import AiContentGateRule
from apps.ai_system.models.ai_content_gate_rule_suggestion import AiContentGateRuleSuggestion
from apps.ai_system.schemas.ai_content_gate import (
    ContentGateRuleCreate,
    ContentGateRuleUpdate,
    ContentGateSuggestionGenerateRequest,
    ContentGateSuggestionReviewRequest,
)
from apps.ai_system.services.content_gate_rule_service import ContentGateRuleService


router = APIRouter()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@router.get("/content-gate/rules")
def list_content_gate_rules(
    rule_type: Optional[str] = None,
    enabled: Optional[bool] = None,
    db: Session = Depends(get_db),
):
    svc = ContentGateRuleService(db)
    rows = svc.list_rules(rule_type=rule_type, enabled=enabled)
    return {
        "items": [
            {
                "id": r.id,
                "rule_type": r.rule_type,
                "keyword": r.keyword,
                "weight": r.weight,
                "priority": r.priority,
                "enabled": r.enabled,
                "source": r.source,
                "note": r.note,
                "created_at": r.created_at.isoformat() if r.created_at else None,
                "updated_at": r.updated_at.isoformat() if r.updated_at else None,
            }
            for r in rows
        ]
    }


@router.post("/content-gate/rules")
def create_content_gate_rule(payload: ContentGateRuleCreate, db: Session = Depends(get_db)):
    if payload.rule_type not in {"whitelist", "blacklist"}:
        raise HTTPException(status_code=400, detail="rule_type must be whitelist or blacklist")
    if payload.source not in {"manual", "suggestion"}:
        raise HTTPException(status_code=400, detail="source must be manual or suggestion")
    svc = ContentGateRuleService(db)
    row = AiContentGateRule(
        rule_type=payload.rule_type,
        keyword=payload.keyword.strip(),
        weight=payload.weight,
        priority=payload.priority,
        enabled=payload.enabled,
        source=payload.source,
        note=payload.note,
        created_by=payload.created_by,
        updated_by=payload.created_by,
    )
    svc.create_rule(row)
    db.commit()
    return {"id": row.id}


@router.put("/content-gate/rules/{rule_id}")
def update_content_gate_rule(rule_id: int, payload: ContentGateRuleUpdate, db: Session = Depends(get_db)):
    svc = ContentGateRuleService(db)
    row = svc.get_rule(rule_id)
    if row is None:
        raise HTTPException(status_code=404, detail="rule not found")
    if payload.rule_type is not None:
        if payload.rule_type not in {"whitelist", "blacklist"}:
            raise HTTPException(status_code=400, detail="rule_type must be whitelist or blacklist")
        row.rule_type = payload.rule_type
    if payload.keyword is not None:
        row.keyword = payload.keyword.strip()
    if payload.weight is not None:
        row.weight = payload.weight
    if payload.priority is not None:
        row.priority = payload.priority
    if payload.enabled is not None:
        row.enabled = payload.enabled
    if payload.note is not None:
        row.note = payload.note
    if payload.updated_by is not None:
        row.updated_by = payload.updated_by
    db.commit()
    return {"success": True}


@router.delete("/content-gate/rules/{rule_id}")
def delete_content_gate_rule(rule_id: int, db: Session = Depends(get_db)):
    svc = ContentGateRuleService(db)
    ok = svc.delete_rule(rule_id)
    if not ok:
        raise HTTPException(status_code=404, detail="rule not found")
    db.commit()
    return {"success": True}


@router.get("/content-gate/suggestions")
def list_content_gate_suggestions(status: Optional[str] = "pending", limit: int = 200, db: Session = Depends(get_db)):
    svc = ContentGateRuleService(db)
    rows = svc.list_suggestions(status=status, limit=limit)
    return {
        "items": [
            {
                "id": r.id,
                "suggestion_date": r.suggestion_date.isoformat() if r.suggestion_date else None,
                "rule_type": r.rule_type,
                "token": r.token,
                "frequency": r.frequency,
                "sample_text": r.sample_text,
                "status": r.status,
            }
            for r in rows
        ]
    }


@router.post("/content-gate/suggestions/generate")
def generate_content_gate_suggestions(payload: ContentGateSuggestionGenerateRequest, db: Session = Depends(get_db)):
    svc = ContentGateRuleService(db)
    result = svc.generate_suggestions(days=payload.days, top_n=payload.top_n)
    db.commit()
    return {"success": True, **result}


@router.post("/content-gate/suggestions/{suggestion_id}/review")
def review_content_gate_suggestion(
    suggestion_id: int,
    payload: ContentGateSuggestionReviewRequest,
    db: Session = Depends(get_db),
):
    row = (
        db.query(AiContentGateRuleSuggestion)
        .filter(AiContentGateRuleSuggestion.id == suggestion_id)
        .one_or_none()
    )
    if row is None:
        raise HTTPException(status_code=404, detail="suggestion not found")
    if payload.action == "reject":
        row.status = "rejected"
        db.commit()
        return {"success": True, "status": row.status}
    if payload.action != "approve":
        raise HTTPException(status_code=400, detail="action must be approve or reject")

    # approve -> write into rule table
    row.status = "approved"
    exists = (
        db.query(AiContentGateRule)
        .filter(
            AiContentGateRule.rule_type == row.rule_type,
            AiContentGateRule.keyword == row.token,
        )
        .one_or_none()
    )
    if exists is None:
        db.add(
            AiContentGateRule(
                rule_type=row.rule_type,
                keyword=row.token,
                weight=1,
                priority=200,
                enabled=True,
                source="suggestion",
                note=payload.note,
                created_by=payload.created_by,
                updated_by=payload.created_by,
            )
        )
    db.commit()
    return {"success": True, "status": row.status}


@router.get("/content-gate/rules-page", response_class=HTMLResponse)
def content_gate_rules_page():
    return """
<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Content Gate 规则管理</title>
  <style>
    body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; margin: 20px; background: #f5f6f8; color:#111; }
    .wrap { max-width: 1180px; margin: 0 auto; }
    .card { background:#fff; border:1px solid #e8eaef; border-radius:12px; padding:16px; margin-bottom:16px; }
    .grid { display:grid; grid-template-columns: 1fr 1fr; gap:12px; }
    table { width:100%; border-collapse: collapse; font-size: 13px; }
    th, td { border-bottom:1px solid #eee; text-align:left; padding:8px; vertical-align: top; }
    input, select, button, textarea { font-size:13px; padding:6px 8px; border:1px solid #d4d7de; border-radius:8px; }
    textarea { width:100%; min-height:66px; }
    button { cursor:pointer; background:#111827; color:#fff; border:none; }
    button.secondary { background:#6b7280; }
    .row { display:flex; gap:8px; flex-wrap:wrap; align-items:center; }
    .muted { color:#666; font-size:12px; }
    @media (max-width: 900px) { .grid { grid-template-columns: 1fr; } }
  </style>
</head>
<body>
  <div class="wrap">
    <h2>Content Gate 规则知识库</h2>
    <div class="card">
      <div class="row">
        <select id="ruleType"><option value="whitelist">whitelist</option><option value="blacklist">blacklist</option></select>
        <input id="keyword" placeholder="关键词" />
        <input id="weight" type="number" value="1" min="1" max="20" />
        <input id="priority" type="number" value="100" min="1" max="9999" />
        <button onclick="createRule()">新增规则</button>
      </div>
      <div class="muted">建议：whitelist 放教材/题目/学科词，blacklist 放业务/工单/研发词。</div>
    </div>
    <div class="grid">
      <div class="card">
        <h3>规则列表</h3>
        <div class="row"><button class="secondary" onclick="loadRules()">刷新</button></div>
        <table><thead><tr><th>ID</th><th>type</th><th>keyword</th><th>enabled</th><th>操作</th></tr></thead><tbody id="ruleRows"></tbody></table>
      </div>
      <div class="card">
        <h3>建议规则</h3>
        <div class="row">
          <input id="days" type="number" value="1" min="1" max="30" />
          <input id="topN" type="number" value="80" min="10" max="500" />
          <button onclick="generateSuggestions()">生成建议</button>
          <button class="secondary" onclick="loadSuggestions()">刷新</button>
        </div>
        <table><thead><tr><th>ID</th><th>type</th><th>token</th><th>freq</th><th>操作</th></tr></thead><tbody id="suggestRows"></tbody></table>
      </div>
    </div>
  </div>
  <script>
    function esc(v) {
      return String(v ?? '')
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#39;');
    }
    async function loadRules() {
      const r = await fetch('/api/v1/ai-system/content-gate/rules');
      const j = await r.json();
      const rows = j.items || [];
      document.getElementById('ruleRows').innerHTML = rows.map(x => `
        <tr>
          <td>${esc(x.id)}</td><td>${esc(x.rule_type)}</td><td>${esc(x.keyword)}</td><td>${esc(x.enabled)}</td>
          <td>
            <button onclick="toggleRule(${x.id}, ${!x.enabled})">${x.enabled ? '禁用' : '启用'}</button>
            <button class="secondary" onclick="delRule(${x.id})">删除</button>
          </td>
        </tr>`).join('');
    }
    async function createRule() {
      const payload = {
        rule_type: document.getElementById('ruleType').value,
        keyword: document.getElementById('keyword').value,
        weight: Number(document.getElementById('weight').value || 1),
        priority: Number(document.getElementById('priority').value || 100),
        enabled: true
      };
      await fetch('/api/v1/ai-system/content-gate/rules', { method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify(payload) });
      document.getElementById('keyword').value = '';
      await loadRules();
    }
    async function toggleRule(id, enabled) {
      await fetch(`/api/v1/ai-system/content-gate/rules/${id}`, { method:'PUT', headers:{'Content-Type':'application/json'}, body: JSON.stringify({enabled}) });
      await loadRules();
    }
    async function delRule(id) {
      await fetch(`/api/v1/ai-system/content-gate/rules/${id}`, { method:'DELETE' });
      await loadRules();
    }
    async function generateSuggestions() {
      const days = Number(document.getElementById('days').value || 1);
      const top_n = Number(document.getElementById('topN').value || 80);
      await fetch('/api/v1/ai-system/content-gate/suggestions/generate', { method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({days, top_n}) });
      await loadSuggestions();
    }
    async function loadSuggestions() {
      const r = await fetch('/api/v1/ai-system/content-gate/suggestions?status=pending&limit=200');
      const j = await r.json();
      const rows = j.items || [];
      document.getElementById('suggestRows').innerHTML = rows.map(x => `
        <tr>
          <td>${esc(x.id)}</td><td>${esc(x.rule_type)}</td><td title="${esc(x.sample_text || '')}">${esc(x.token)}</td><td>${esc(x.frequency)}</td>
          <td>
            <button onclick="reviewSuggestion(${x.id}, 'approve')">采纳</button>
            <button class="secondary" onclick="reviewSuggestion(${x.id}, 'reject')">拒绝</button>
          </td>
        </tr>`).join('');
    }
    async function reviewSuggestion(id, action) {
      await fetch(`/api/v1/ai-system/content-gate/suggestions/${id}/review`, { method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({action}) });
      await loadSuggestions();
      await loadRules();
    }
    loadRules();
    loadSuggestions();
  </script>
</body>
</html>
"""
