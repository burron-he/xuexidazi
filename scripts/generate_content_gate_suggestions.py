#!/usr/bin/env python3
from __future__ import annotations

import argparse

from apps.ai_system.core.database import SessionLocal
from apps.ai_system.services.content_gate_rule_service import ContentGateRuleService


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate daily content gate rule suggestions from OCR text.")
    parser.add_argument("--days", type=int, default=1, help="scan OCR text from recent N days")
    parser.add_argument("--top-n", type=int, default=80, help="top N suggestions for whitelist and blacklist")
    args = parser.parse_args()

    db = SessionLocal()
    try:
        svc = ContentGateRuleService(db)
        result = svc.generate_suggestions(days=args.days, top_n=args.top_n)
        db.commit()
        print(f"done created={result['created']} scanned_rows={result['scanned_rows']}")
    finally:
        db.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
