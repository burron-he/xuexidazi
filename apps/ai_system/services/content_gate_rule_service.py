from __future__ import annotations

import re
from collections import Counter
from datetime import date, timedelta

from sqlalchemy import and_
from sqlalchemy.orm import Session

from apps.ai_system.models.ai_content_gate_rule import AiContentGateRule
from apps.ai_system.models.ai_content_gate_rule_suggestion import AiContentGateRuleSuggestion
from apps.ai_system.models.ai_ocr_content import AiOcrContent


class ContentGateRuleService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_rules(self, rule_type: str | None = None, enabled: bool | None = None) -> list[AiContentGateRule]:
        q = self.db.query(AiContentGateRule)
        if rule_type:
            q = q.filter(AiContentGateRule.rule_type == rule_type)
        if enabled is not None:
            q = q.filter(AiContentGateRule.enabled == enabled)
        return q.order_by(AiContentGateRule.priority.asc(), AiContentGateRule.id.asc()).all()

    def create_rule(self, row: AiContentGateRule) -> AiContentGateRule:
        self.db.add(row)
        self.db.flush()
        return row

    def get_rule(self, rule_id: int) -> AiContentGateRule | None:
        return self.db.query(AiContentGateRule).filter(AiContentGateRule.id == rule_id).one_or_none()

    def delete_rule(self, rule_id: int) -> bool:
        row = self.get_rule(rule_id)
        if row is None:
            return False
        self.db.delete(row)
        self.db.flush()
        return True

    def list_suggestions(self, status: str | None = None, limit: int = 200) -> list[AiContentGateRuleSuggestion]:
        q = self.db.query(AiContentGateRuleSuggestion)
        if status:
            q = q.filter(AiContentGateRuleSuggestion.status == status)
        return q.order_by(AiContentGateRuleSuggestion.frequency.desc(), AiContentGateRuleSuggestion.id.desc()).limit(limit).all()

    def generate_suggestions(self, days: int = 1, top_n: int = 80) -> dict[str, int]:
        since = date.today() - timedelta(days=max(days, 1))
        rows = (
            self.db.query(AiOcrContent.text_content)
            .filter(AiOcrContent.created_at >= since)
            .all()
        )
        text = "\n".join([r[0] for r in rows if r and r[0]])[:2_000_000]
        white_counter, black_counter, sample_map = self._extract_counters(text)

        existed = {
            (r.rule_type, r.keyword)
            for r in self.db.query(AiContentGateRule.rule_type, AiContentGateRule.keyword).all()
        }
        existing_suggestions = {
            (r.rule_type, r.token)
            for r in self.db.query(AiContentGateRuleSuggestion.rule_type, AiContentGateRuleSuggestion.token)
            .filter(and_(AiContentGateRuleSuggestion.suggestion_date == date.today(), AiContentGateRuleSuggestion.status == "pending"))
            .all()
        }

        created = 0
        for token, freq in white_counter.most_common(top_n):
            key = ("whitelist", token)
            if key in existed or key in existing_suggestions:
                continue
            self.db.add(
                AiContentGateRuleSuggestion(
                    suggestion_date=date.today(),
                    rule_type="whitelist",
                    token=token,
                    frequency=freq,
                    sample_text=sample_map.get(token, ""),
                    status="pending",
                )
            )
            created += 1
        for token, freq in black_counter.most_common(top_n):
            key = ("blacklist", token)
            if key in existed or key in existing_suggestions:
                continue
            self.db.add(
                AiContentGateRuleSuggestion(
                    suggestion_date=date.today(),
                    rule_type="blacklist",
                    token=token,
                    frequency=freq,
                    sample_text=sample_map.get(token, ""),
                    status="pending",
                )
            )
            created += 1
        self.db.flush()
        return {"created": created, "scanned_rows": len(rows)}

    def _extract_counters(self, text: str) -> tuple[Counter[str], Counter[str], dict[str, str]]:
        white_counter: Counter[str] = Counter()
        black_counter: Counter[str] = Counter()
        sample_map: dict[str, str] = {}
        normalized = text.lower()

        white_words = [
            "教材",
            "课本",
            "练习",
            "试卷",
            "题目",
            "数学",
            "语文",
            "英语",
            "物理",
            "化学",
            "生物",
            "历史",
            "地理",
            "english",
            "lesson",
            "unit",
            "read",
            "listen",
            "people's education press",
            "人民教育出版社",
        ]
        black_words = [
            "devops",
            "云效",
            "需求文档",
            "数据仓",
            "ads_",
            "odps",
            "项目",
            "接口文档",
            "支付",
            "指标",
            "口径",
            "开发责任人",
        ]

        for token in white_words:
            cnt = normalized.count(token)
            if cnt > 0:
                white_counter[token] += cnt
                if token not in sample_map:
                    sample_map[token] = token
        for token in black_words:
            cnt = normalized.count(token)
            if cnt > 0:
                black_counter[token] += cnt
                if token not in sample_map:
                    sample_map[token] = token

        # Candidate mining from OCR text to seed "suggestion" rows.
        cjk_tokens = re.findall(r"[\u4e00-\u9fff]{2,8}", text)
        en_tokens = re.findall(r"[A-Za-z][A-Za-z_]{2,24}", text)
        for tok in cjk_tokens[:8000]:
            if tok in {"图片", "内容", "以下", "这个", "一个", "我们", "他们"}:
                continue
            if "课" in tok or "题" in tok or "学" in tok or "练" in tok:
                white_counter[tok] += 1
                sample_map.setdefault(tok, tok)
            if "项目" in tok or "文档" in tok or "开发" in tok or "数据" in tok:
                black_counter[tok] += 1
                sample_map.setdefault(tok, tok)
        for tok in en_tokens[:8000]:
            lower_tok = tok.lower()
            if lower_tok in {"the", "and", "for", "with", "this", "that"}:
                continue
            if lower_tok in {"english", "lesson", "unit", "listen", "read", "exercise", "homework"}:
                white_counter[lower_tok] += 1
                sample_map.setdefault(lower_tok, lower_tok)
            if lower_tok.startswith("ads_") or lower_tok in {"devops", "odps", "metric"}:
                black_counter[lower_tok] += 1
                sample_map.setdefault(lower_tok, lower_tok)

        return white_counter, black_counter, sample_map
