"""CI agent evidence: drive the real plan loop over a synthetic HTTP stub."""
from __future__ import annotations

import hashlib
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from seo_optimize.domain.agent import (  # noqa: E402
    AgentTamperError,
    confirm_agent_report,
    decide_with_model,
    run_agent_report,
)
from seo_optimize.domain.engine import _facts_of  # noqa: E402
from seo_optimize.domain.model import HttpTransport  # noqa: E402
from seo_optimize.domain.plan import PlanError, explain_trace, run_agent_plan  # noqa: E402
from seo_optimize.domain.store import Store  # noqa: E402
from tests.fixture_model import StubModel, build_output  # noqa: E402

BUILD = ROOT / "build"
BUILD.mkdir(exist_ok=True)
CASE = json.loads((ROOT / "examples" / "seo-optimize-case.json").read_text(encoding="utf-8"))


def main() -> int:
    facts = _facts_of(CASE)
    facts["case_id"] = CASE["case_id"]
    output = build_output(facts)
    actions = [
        {"action": "tool", "tool": "seo_overview", "args": {}, "reason": "先看页面总览"},
        {"action": "tool", "tool": "coverage_detail", "args": {}, "reason": "核对逐槽覆盖"},
        {
            "action": "tool",
            "tool": "revision_candidates",
            "args": {},
            "reason": "读取四段长度与主查询要求",
        },
        {"action": "final", "output": output, "reason": "事实已核对，提交终稿"},
    ]
    evidence_path = BUILD / "agent-evidence.json"
    db_path = BUILD / "agent.sqlite3"
    if db_path.exists():
        db_path.unlink()
    with StubModel() as stub:
        stub.contents = [json.dumps(item, ensure_ascii=False) for item in actions]
        os.environ["SEO_OPTIMIZE_MODEL_BASE_URL"] = stub.base_url
        os.environ["SEO_OPTIMIZE_MODEL_API_KEY"] = "synthetic-key"
        os.environ["SEO_OPTIMIZE_MODEL_NAME"] = "synthetic-model"
        os.environ["SEO_OPTIMIZE_MODEL_TIMEOUT"] = "5"
        os.environ["SEO_OPTIMIZE_DB"] = str(db_path)
        store = Store(db_path)
        try:
            record = run_agent_report(CASE, store, decide_with_model(HttpTransport()))
            confirmed = confirm_agent_report(store, record["report_id"])
        finally:
            store.close()
        requests = len(stub.requests)

    bad_trace = ""
    try:
        run_agent_plan(
            facts,
            facts["sources"],
            lambda _ctx, _trace: {"action": "final", "output": output, "reason": "跳过工具"},
        )
    except PlanError as exc:
        bad_trace = str(exc)
    if "before any successful tool" not in bad_trace:
        raise SystemExit(f"final-before-tool was not rejected: {bad_trace}")

    one_tool = ""
    try:
        run_agent_plan(
            facts,
            facts["sources"],
            lambda ctx, trace: (
                {"action": "tool", "tool": "seo_overview", "args": {}, "reason": "只看总览"}
                if not trace
                else {"action": "final", "output": output, "reason": "一工具后终稿"}
            ),
        )
    except PlanError as exc:
        one_tool = str(exc)
    if "two distinct tools" not in one_tool:
        raise SystemExit(f"one-tool final was not rejected: {one_tool}")

    tamper = ""
    store = Store(db_path)
    try:
        stored = store.get(record["report_id"])
        assert stored is not None
        stored["status"] = "model_validated"
        stored["payload"]["body"] = stored["payload"]["body"].replace("1200", "一千二")
        store.save(stored)
        try:
            confirm_agent_report(store, record["report_id"])
        except AgentTamperError as exc:
            tamper = str(exc)
    finally:
        store.close()
    if "篡改" not in tamper:
        raise SystemExit(f"tamper was not rejected: {tamper}")

    summary = record["agent_summary"]
    payload = {
        "report_id": record["report_id"],
        "status": confirmed["status"],
        "version": confirmed["version"],
        "policy": "SEO-POL-2026.4",
        "http_requests": requests,
        "plan": {
            "step_count": summary["step_count"],
            "tool_calls": summary["tool_calls"],
            "tools": summary["tools"],
            "tool_version": summary["tool_version"],
            "step_limit": summary["step_limit"],
            "trace_text": explain_trace(record["agent_plan"]),
        },
        "gates": {"passed": confirmed["gates_passed"], "total": confirmed["gates_total"]},
        "counts": record["facts"]["counts"],
        "coverage_before": record["facts"]["coverage_before"],
        "coverage_after": record["coverage_after"],
        "title_chars": record["title_chars"],
        "body_chars": record["body_chars"],
        "bytes": {
            "report": len(record["report"].encode("utf-8")),
            "revision": len(record["revision"].encode("utf-8")),
        },
        "digests": {
            "input_sha256": record["input_sha256"],
            "plan_sha256": record["plan_sha256"],
            "final_sha256": record["final_sha256"],
            "report_sha256": hashlib.sha256(record["report"].encode("utf-8")).hexdigest(),
            "revision_sha256": hashlib.sha256(record["revision"].encode("utf-8")).hexdigest(),
            "proof_sha256": record["proof"],
        },
        "failure_modes": {
            "final_before_tool": "PlanError",
            "one_tool_final": "PlanError",
            "tamper_confirm": "AgentTamperError",
        },
        "replay": "pass",
    }
    evidence_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
