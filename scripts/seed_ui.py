"""Seed a local demo database for UI screenshots; no network calls."""
# ruff: noqa: E402

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from seo_optimize.domain.agent import confirm_agent_report, run_agent_report
from seo_optimize.domain.ai_settings import save_settings
from seo_optimize.domain.engine import _facts_of, load_case
from seo_optimize.domain.store import Store
from tests.fixture_model import build_output

SAMPLE = ROOT / "examples" / "seo-optimize-case.json"


def main() -> None:
    case = load_case(SAMPLE)
    facts = _facts_of(case)
    facts["case_id"] = case["case_id"]
    output = build_output(facts)
    steps = [
        ("seo_overview", {}, "先看页面总览与原稿覆盖"),
        ("coverage_detail", {}, "核对三条查询的逐槽命中"),
        ("section_detail", {"section": "body"}, "检查正文段落与锁定数字"),
    ]

    def decide(ctx: dict, trace: list) -> dict:
        if len(trace) < len(steps):
            tool, args, reason = steps[len(trace)]
            return {"action": "tool", "tool": tool, "args": args, "reason": reason}
        return {"action": "final", "output": output, "reason": "事实已核对，给出修订终稿"}

    path = Path(os.environ.get("SEO_OPTIMIZE_DB", "build/seo-optimize.sqlite3"))
    path.parent.mkdir(parents=True, exist_ok=True)
    store = Store(path)
    try:
        record = run_agent_report(case, store, decide)
        record = confirm_agent_report(store, record["report_id"])
        summary = {"report_id": record["report_id"], "status": record["status"]}
        print(json.dumps(summary, ensure_ascii=False))
    finally:
        store.close()
    save_settings("https://example.com/v1", "demo-model", "sk-demo-2026")


if __name__ == "__main__":
    main()
