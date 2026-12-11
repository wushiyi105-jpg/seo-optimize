"""CI evidence: one synthetic HTTP run, gate checks and failure modes."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from seo_optimize.domain.engine import run_report  # noqa: E402
from seo_optimize.domain.facts import compute_facts  # noqa: E402
from seo_optimize.domain.gate import GateFailure  # noqa: E402
from seo_optimize.domain.model import ModelConfigError  # noqa: E402
from seo_optimize.domain.store import Store  # noqa: E402
from tests.fixture_model import StubModel, build_output  # noqa: E402

BUILD = ROOT / "build"
BUILD.mkdir(exist_ok=True)
CASE = json.loads((ROOT / "examples" / "seo-optimize-case.json").read_text(encoding="utf-8"))


def configure(stub: StubModel, db_name: str, evidence: Path) -> None:
    os.environ["SEO_OPTIMIZE_MODEL_BASE_URL"] = stub.base_url
    os.environ["SEO_OPTIMIZE_MODEL_API_KEY"] = "synthetic-key"
    os.environ["SEO_OPTIMIZE_MODEL_NAME"] = "synthetic-model"
    os.environ["SEO_OPTIMIZE_MODEL_TIMEOUT"] = "5"
    os.environ["SEO_OPTIMIZE_DB"] = str(BUILD / db_name)
    os.environ["SEO_OPTIMIZE_SYNTHETIC_EVIDENCE"] = str(evidence)


def main() -> int:
    facts = compute_facts(CASE)
    evidence_path = BUILD / "synthetic-http-evidence.json"
    with StubModel() as stub:
        configure(stub, "ci.sqlite3", evidence_path)
        first = Store(BUILD / "ci.sqlite3")
        try:
            record = run_report(CASE, first)
        finally:
            first.close()
        (BUILD / "sheet.md").write_text(record["report"], encoding="utf-8")
        (BUILD / "revision.txt").write_text(record["revision"], encoding="utf-8")

        second_store = Store(BUILD / "ci-repeat.sqlite3")
        try:
            repeat = run_report(CASE, second_store)
        finally:
            second_store.close()
        if repeat["report_id"] != record["report_id"] or repeat["proof"] != record["proof"]:
            raise SystemExit("determinism broken: report_id or proof changed")

        tampered = json.loads(json.dumps(build_output(facts), ensure_ascii=False))
        tampered["body"] = tampered["body"].replace("1200", "一千二百")
        stub.raw_content = json.dumps(tampered, ensure_ascii=False)
        gate_error = ""
        try:
            broken = Store(BUILD / "ci-broken.sqlite3")
            try:
                run_report(CASE, broken)
            finally:
                broken.close()
        except GateFailure as exc:
            gate_error = str(exc)
        if "G3-3" not in gate_error:
            raise SystemExit(f"dropped number was not gated: {gate_error}")
        stub.raw_content = None

        for key in ("BASE_URL", "API_KEY", "NAME"):
            os.environ.pop(f"SEO_OPTIMIZE_MODEL_{key}", None)
        try:
            missing = Store(BUILD / "ci-missing.sqlite3")
            try:
                run_report(CASE, missing)
            finally:
                missing.close()
        except ModelConfigError:
            pass
        else:
            raise SystemExit("missing model configuration did not fail")

    payload = json.loads(evidence_path.read_text(encoding="utf-8"))
    summary = {
        "report_id": payload["report_id"],
        "coverage_before": payload["coverage_before"],
        "coverage_after": payload["coverage_after"],
        "title_chars": payload["title_chars"],
        "body_chars": payload["body_chars"],
        "body_window": [facts["body_min_chars"], facts["body_max_chars"]],
        "numbers": facts["counts"]["numbers"],
        "links": facts["counts"]["links"],
        "gates": payload["gates"],
        "bytes": payload["bytes"],
        "http_requests": payload["http_requests"],
        "report_sha256": payload["digests"]["report_sha256"],
        "revision_sha256": payload["digests"]["revision_sha256"],
        "deterministic": True,
        "gate_failure": gate_error,
        "missing_config": "ModelConfigError",
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
