"""SEO pipeline: facts, runtime model, gates, storage and evidence."""
from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from seo_optimize.domain import spec
from seo_optimize.domain.facts import (
    FactsError,
    compute_facts,
    draft_text,
    sha256_text,
    trace_text,
)
from seo_optimize.domain.gate import GateFailure, after_metrics, run_gates
from seo_optimize.domain.model import (
    HttpTransport,
    ModelOutputError,
    build_messages,
    parse_output,
)
from seo_optimize.domain.render import render_report, render_revision
from seo_optimize.domain.store import Store

ENV_EVIDENCE = "SEO_OPTIMIZE_SYNTHETIC_EVIDENCE"
EDITABLE_FIELDS = ("title", "meta_description", "h1", "body")


class CaseValidationError(ValueError):
    """Raised when an input case misses required facts or sources."""


class EditRejectedError(ValueError):
    """Raised when an edit targets an unknown field or breaks a gate."""

    def __init__(self, message: str, gates: list[dict[str, Any]] | None = None) -> None:
        super().__init__(message)
        self.gates = gates or []


class AlreadyConfirmedError(RuntimeError):
    """Raised when a confirmed revision is edited again."""


class TamperError(RuntimeError):
    """Raised when the stored report no longer matches its proof hash."""


def load_case(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise CaseValidationError("case root must be a JSON object")
    return data


def _text(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise CaseValidationError(f"{field} must be a non-empty string")
    return value.strip()


def validate_case(case: dict[str, Any]) -> None:
    for field in ("case_id", "title", "context", "facts", "sources"):
        if field not in case:
            raise CaseValidationError(f"missing field: {field}")
    for field in ("case_id", "title", "context"):
        _text(case[field], field)
    if not isinstance(case["facts"], dict) or not case["facts"]:
        raise CaseValidationError("facts must be a non-empty object")
    if not isinstance(case["sources"], list) or not case["sources"]:
        raise CaseValidationError("sources must be a non-empty array")
    for index, source in enumerate(case["sources"]):
        if not isinstance(source, dict):
            raise CaseValidationError(f"sources[{index}] must be an object")
        _text(source.get("name"), f"sources[{index}].name")
        _text(source.get("version"), f"sources[{index}].version")


def canonical_digest(case: dict[str, Any]) -> str:
    payload = json.dumps(case, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _facts_of(case: dict[str, Any]) -> dict[str, Any]:
    try:
        return compute_facts(case)
    except FactsError as exc:
        raise CaseValidationError(str(exc)) from exc


def build_draft(case: dict[str, Any]) -> dict[str, Any]:
    validate_case(case)
    facts = _facts_of(case)
    return {
        "schema_version": spec.SCHEMA_VERSION,
        "case_id": case["case_id"].strip(),
        "status": "model_pending",
        "stage": "bootstrap",
        "artifact_kind": spec.ARTIFACT_KIND,
        "model_task": spec.MODEL_TASK,
        "input_sha256": canonical_digest(case),
        "hard_fact_summary": {
            "title_chars": facts["title_chars"],
            "description_chars": facts["description_chars"],
            "body_chars": facts["body_chars"],
            "paragraph_count": facts["paragraph_count"],
            "coverage_before": facts["coverage_before"],
            "queries": facts["counts"]["queries"],
            "numbers": facts["counts"]["numbers"],
            "links": facts["counts"]["links"],
        },
        "queries": [
            {"id": item["id"], "query": item["query"], "before": item["before"]}
            for item in facts["queries"]
        ],
        "anchors": facts["anchors"],
        "source_refs": [{"id": item["id"], "name": item["name"]} for item in facts["sources"]],
        "notice": (
            "阶段 A 只做输入校验与硬事实测算；正式修订稿必须由运行时模型生成，"
            "经 31 项门禁校验后才可确认保存。"
        ),
    }


def _report_id(case: dict[str, Any], facts: dict[str, Any]) -> str:
    seed = canonical_digest(case) + ":" + sha256_text(draft_text(facts))
    return spec.REPORT_PREFIX + sha256_text(seed)[:12].upper()


def _now() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def _stored_facts(facts: dict[str, Any]) -> dict[str, Any]:
    payload = json.loads(json.dumps(facts, ensure_ascii=False))
    payload["draft_sha256"] = sha256_text(trace_text(facts))
    return payload


def _write_evidence(record: dict[str, Any]) -> None:
    target = os.environ.get(ENV_EVIDENCE, "").strip()
    if not target:
        return
    path = Path(target)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "report_id": record["report_id"],
        "case_id": record["case_id"],
        "http_requests": 1,
        "policy": spec.POLICY_VERSION,
        "counts": record["facts"]["counts"],
        "coverage_before": record["facts"]["coverage_before"],
        "coverage_after": record["coverage_after"],
        "title_chars": record["title_chars"],
        "body_chars": record["body_chars"],
        "body_min_chars": record["facts"]["body_min_chars"],
        "body_max_chars": record["facts"]["body_max_chars"],
        "anchors": record["facts"]["anchors"],
        "gates": {
            "passed": record["gates_passed"],
            "total": record["gates_total"],
        },
        "bytes": {
            "report": len(record["report"].encode("utf-8")),
            "revision": len(record["revision"].encode("utf-8")),
        },
        "digests": {
            "input_sha256": record["input_sha256"],
            "draft_sha256": record["facts"]["draft_sha256"],
            "report_sha256": record["proof"],
            "revision_sha256": sha256_text(record["revision"]),
        },
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _record_from(
    case: dict[str, Any],
    facts: dict[str, Any],
    output: dict[str, Any],
    report_id: str,
    version: int = 1,
) -> dict[str, Any]:
    metrics = after_metrics(facts, output)
    report = render_report(facts, output, [], report_id)
    gates = run_gates(facts, output, report)
    if not all(item["passed"] for item in gates):
        raise GateFailure(gates)
    report = render_report(facts, output, gates, report_id)
    return {
        "report_id": report_id,
        "case_id": case["case_id"].strip(),
        "title": output["title"].strip(),
        "input_sha256": canonical_digest(case),
        "version": version,
        "status": "draft",
        "title_chars": metrics["title_chars"],
        "body_chars": metrics["body_chars"],
        "coverage_after": metrics["covered"],
        "gates_passed": sum(1 for item in gates if item["passed"]),
        "gates_total": len(gates),
        "payload": output,
        "facts": _stored_facts(facts),
        "gates": gates,
        "report": report,
        "revision": render_revision(facts, output),
        "proof": sha256_text(report),
        "edits": [],
        "updated_at": _now(),
    }


def run_report(
    case: dict[str, Any],
    store: Store,
    transport: Any | None = None,
) -> dict[str, Any]:
    validate_case(case)
    facts = _facts_of(case)
    if transport is None:
        transport = HttpTransport()
    content = transport.complete(build_messages(facts))
    output = parse_output(content)
    record = _record_from(case, facts, output, _report_id(case, facts))
    store.save(record)
    _write_evidence(record)
    return record


def _sync_claims(facts: dict[str, Any], output: dict[str, Any]) -> None:
    metrics = after_metrics(facts, output)
    rows = {row["query_id"]: row for row in metrics["rows"]}
    for item in output["query_coverage"]:
        if item["query_id"] in rows:
            item["claimed_slots"] = rows[item["query_id"]]["slots"]


def apply_edits(store: Store, report_id: str, edits: dict[str, Any]) -> dict[str, Any]:
    record = store.get(report_id)
    if record is None:
        raise KeyError(report_id)
    if record["status"] == "confirmed":
        raise AlreadyConfirmedError("confirmed revisions are locked")
    if not isinstance(edits, dict) or not edits:
        raise EditRejectedError("edits must be a non-empty object")
    unknown = [key for key in edits if key not in EDITABLE_FIELDS]
    if unknown:
        raise EditRejectedError("fields not editable: " + ", ".join(unknown))
    output = json.loads(json.dumps(record["payload"], ensure_ascii=False))
    for field, value in edits.items():
        if not isinstance(value, str) or not value.strip():
            raise EditRejectedError(f"{field} must be a non-empty string")
        output[field] = value.strip()
    _sync_claims(record["facts"], output)
    metrics = after_metrics(record["facts"], output)
    report = render_report(record["facts"], output, [], report_id)
    gates = run_gates(record["facts"], output, report)
    failed = [item for item in gates if not item["passed"]]
    if failed:
        raise EditRejectedError(
            "edit breaks gates: " + ", ".join(item["gate"] for item in failed), gates
        )
    report = render_report(record["facts"], output, gates, report_id)
    record.update(
        {
            "title": output["title"].strip(),
            "version": record["version"] + 1,
            "payload": output,
            "gates": gates,
            "gates_passed": sum(1 for item in gates if item["passed"]),
            "gates_total": len(gates),
            "report": report,
            "revision": render_revision(record["facts"], output),
            "proof": sha256_text(report),
            "title_chars": metrics["title_chars"],
            "body_chars": metrics["body_chars"],
            "coverage_after": metrics["covered"],
            "updated_at": _now(),
        }
    )
    record["edits"].append(
        {"version": record["version"], "fields": sorted(edits), "note": "手动改稿"}
    )
    store.save(record)
    return record


def confirm_report(store: Store, report_id: str) -> dict[str, Any]:
    record = store.get(report_id)
    if record is None:
        raise KeyError(report_id)
    if record["status"] == "confirmed":
        raise AlreadyConfirmedError("revision already confirmed")
    if sha256_text(record["report"]) != record["proof"]:
        raise TamperError("report was modified outside the pipeline")
    failed = [item for item in record["gates"] if not item["passed"]]
    if failed or len(record["gates"]) != len(spec.CHECK_LABELS):
        raise GateFailure(record["gates"])
    record["status"] = "confirmed"
    record["updated_at"] = _now()
    store.save(record)
    return record


__all__ = [
    "AlreadyConfirmedError",
    "CaseValidationError",
    "EditRejectedError",
    "ModelOutputError",
    "TamperError",
    "apply_edits",
    "build_draft",
    "canonical_digest",
    "confirm_report",
    "load_case",
    "run_report",
    "validate_case",
]
