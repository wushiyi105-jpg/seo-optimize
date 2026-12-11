"""Contract tests: sample shape, intake shells and interface wiring."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient
from typer.testing import CliRunner

from seo_optimize.domain.engine import CaseValidationError, build_draft, canonical_digest
from seo_optimize.domain.facts import compute_facts
from seo_optimize.iface.cli import app
from seo_optimize.iface.web import app as web_app
from tests.conftest import SAMPLE_PATH

runner = CliRunner()
client = TestClient(web_app)


def sample() -> dict[str, Any]:
    return json.loads(SAMPLE_PATH.read_text(encoding="utf-8"))


def test_sample_is_synthetic_and_complete() -> None:
    case = sample()
    assert case["case_id"] == "seo-optimize-synthetic-001"
    assert case["facts"]["synthetic"] is True
    assert case["sources"][0]["id"] == "SRC-01"


def test_draft_is_model_pending_and_carries_measured_facts() -> None:
    draft = build_draft(sample())
    assert draft["status"] == "model_pending"
    assert draft["artifact_kind"] == "SEO修订对照稿"
    assert draft["hard_fact_summary"]["body_chars"] > 0
    assert draft["hard_fact_summary"]["coverage_before"] == 1
    assert len(draft["input_sha256"]) == 64


def test_draft_lists_query_baselines() -> None:
    draft = build_draft(sample())
    rows = {item["id"]: item for item in draft["queries"]}
    assert rows["Q-03"]["before"]["total"] == 1
    assert rows["Q-01"]["before"]["slots"] == 0


def test_missing_sources_is_rejected() -> None:
    case = sample()
    case["sources"] = []
    try:
        build_draft(case)
    except CaseValidationError as exc:
        assert "sources" in str(exc)
    else:
        raise AssertionError("empty sources must be rejected")


def test_digest_is_stable() -> None:
    assert canonical_digest(sample()) == canonical_digest(sample())


def test_facts_detect_numbers_and_links() -> None:
    facts = compute_facts(sample())
    assert facts["number_tokens"] == ["1200", "3", "7", "12%", "3%"]
    assert facts["link_urls"] == [
        "https://example.invalid/guide",
        "https://example.invalid/pricing",
    ]


def test_cli_writes_draft(tmp_path: Path) -> None:
    out = tmp_path / "draft.json"
    result = runner.invoke(app, ["intake", "--input", str(SAMPLE_PATH), "--out", str(out)])
    assert result.exit_code == 0, result.output
    assert json.loads(out.read_text(encoding="utf-8"))["status"] == "model_pending"


def test_web_intake_rejects_empty_sources() -> None:
    case = sample()
    case["sources"] = []
    response = client.post("/intake", json=case)
    assert response.status_code == 422
    assert "sources" in response.json()["detail"]


def test_web_index_and_healthz() -> None:
    index = client.get("/")
    assert index.status_code == 200
    assert "SEO 修订对照稿" in index.text
    health = client.get("/healthz")
    assert health.json()["status"] == "ok"


def test_web_intake_returns_draft() -> None:
    response = client.post("/intake", json=sample())
    assert response.status_code == 200
    assert response.json()["hard_fact_summary"]["queries"] == 3
