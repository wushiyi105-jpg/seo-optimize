"""Flow tests: run, edit, confirm, evidence, CLI and web."""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from typer.testing import CliRunner

from seo_optimize.domain.engine import (
    AlreadyConfirmedError,
    EditRejectedError,
    TamperError,
    apply_edits,
    confirm_report,
    run_report,
)
from seo_optimize.domain.model import ModelConfigError
from seo_optimize.domain.store import Store
from seo_optimize.iface.cli import app
from seo_optimize.iface.web import app as web_app
from tests.conftest import SAMPLE_PATH
from tests.fixture_model import StubModel

runner = CliRunner()


def test_run_report_writes_draft(
    case: dict[str, Any], store: Store, model_env: StubModel
) -> None:
    record = run_report(case, store)
    assert record["status"] == "draft"
    assert record["gates_passed"] == record["gates_total"] == 31
    assert record["coverage_after"] == 3
    assert record["report_id"].startswith("SEO-")
    assert store.get(record["report_id"]) is not None


def test_run_report_is_deterministic(
    case: dict[str, Any], model_env: StubModel, tmp_path: Path
) -> None:
    first_store = Store(tmp_path / "a.sqlite3")
    second_store = Store(tmp_path / "b.sqlite3")
    try:
        first = run_report(case, first_store)
        second = run_report(case, second_store)
    finally:
        first_store.close()
        second_store.close()
    assert first["report_id"] == second["report_id"]
    assert first["proof"] == second["proof"]


def test_report_has_eight_sections_and_change_rows(
    case: dict[str, Any], store: Store, model_env: StubModel
) -> None:
    record = run_report(case, store)
    for header in (
        "## 1. 修订结论",
        "## 2. 原稿与硬事实",
        "## 3. 标题与摘要对照",
        "## 4. H1 对照",
        "## 5. 正文修订稿",
        "## 6. 查询覆盖表",
        "## 7. 改动清单",
        "## 8. 校验与风险",
    ):
        assert header in record["report"]
    assert sum(1 for line in record["report"].splitlines() if line.startswith("| C-")) == 4


def test_evidence_file_records_one_request(
    case: dict[str, Any], store: Store, model_env: StubModel, tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    target = tmp_path / "evidence.json"
    monkeypatch.setenv("SEO_OPTIMIZE_SYNTHETIC_EVIDENCE", str(target))
    record = run_report(case, store)
    payload = json.loads(target.read_text(encoding="utf-8"))
    assert payload["http_requests"] == 1
    assert payload["report_id"] == record["report_id"]
    assert payload["gates"] == {"passed": 31, "total": 31}
    assert payload["coverage_before"] == 1
    assert payload["coverage_after"] == 3


def test_apply_edits_bumps_version(
    case: dict[str, Any], store: Store, model_env: StubModel
) -> None:
    record = run_report(case, store)
    edited = apply_edits(
        store,
        record["report_id"],
        {"title": "团队知识库选型：青柚协作的落地做法"},
    )
    assert edited["version"] == 2
    assert edited["title"] == "团队知识库选型：青柚协作的落地做法"
    assert edited["edits"][-1]["fields"] == ["title"]


def test_apply_edits_syncs_coverage_claims(
    case: dict[str, Any], store: Store, model_env: StubModel
) -> None:
    record = run_report(case, store)
    edited = apply_edits(
        store,
        record["report_id"],
        {"h1": "青柚协作：团队知识库的文档协作约定"},
    )
    claims = {
        item["query_id"]: item["claimed_slots"]
        for item in edited["payload"]["query_coverage"]
    }
    assert claims["Q-03"] == 3
    assert edited["gates_passed"] == 31


def test_apply_edits_rejects_unknown_field(
    case: dict[str, Any], store: Store, model_env: StubModel
) -> None:
    record = run_report(case, store)
    with pytest.raises(EditRejectedError):
        apply_edits(store, record["report_id"], {"canonical": "x"})


def test_apply_edits_rejects_gate_break(
    case: dict[str, Any], store: Store, model_env: StubModel
) -> None:
    record = run_report(case, store)
    with pytest.raises(EditRejectedError) as exc:
        apply_edits(store, record["report_id"], {"title": "团队知识库"})
    assert "G2-1" in str(exc.value)
    stored = store.get(record["report_id"])
    assert stored is not None and stored["version"] == 1


def test_confirm_locks_the_revision(
    case: dict[str, Any], store: Store, model_env: StubModel
) -> None:
    record = run_report(case, store)
    confirmed = confirm_report(store, record["report_id"])
    assert confirmed["status"] == "confirmed"
    with pytest.raises(AlreadyConfirmedError):
        confirm_report(store, record["report_id"])
    with pytest.raises(AlreadyConfirmedError):
        apply_edits(store, record["report_id"], {"title": "团队知识库选型：青柚协作的落地做法"})


def test_tampered_report_is_refused(
    case: dict[str, Any], store: Store, model_env: StubModel
) -> None:
    record = run_report(case, store)
    conn = sqlite3.connect(store.path)
    try:
        conn.execute(
            "UPDATE seo_revisions SET report = ? WHERE report_id = ?",
            (record["report"] + "\n篡改一行\n", record["report_id"]),
        )
        conn.commit()
    finally:
        conn.close()
    with pytest.raises(TamperError):
        confirm_report(store, record["report_id"])


def test_run_without_configuration_fails(
    case: dict[str, Any], store: Store, monkeypatch: pytest.MonkeyPatch
) -> None:
    for key in ("BASE_URL", "API_KEY", "NAME"):
        monkeypatch.delenv(f"SEO_OPTIMIZE_MODEL_{key}", raising=False)
    with pytest.raises(ModelConfigError):
        run_report(case, store)


def test_cli_round_trip(
    case: dict[str, Any], model_env: StubModel, tmp_path: Path
) -> None:
    db = tmp_path / "cli.sqlite3"
    draft = tmp_path / "draft.json"
    assert (
        runner.invoke(app, ["intake", "--input", str(SAMPLE_PATH), "--out", str(draft)]).exit_code
        == 0
    )
    run = runner.invoke(app, ["run", "--input", str(SAMPLE_PATH), "--db", str(db)])
    assert run.exit_code == 0, run.output
    report_id = run.output.split()[0].strip()
    assert report_id.startswith("SEO-")
    assert runner.invoke(app, ["show", report_id, "--db", str(db)]).exit_code == 0
    out = tmp_path / "sheet.md"
    assert runner.invoke(
        app, ["export", report_id, "--out", str(out), "--db", str(db)]
    ).exit_code == 0
    assert out.read_text(encoding="utf-8").startswith("# SEO 修订对照稿")
    assert runner.invoke(app, ["history", "--db", str(db)]).exit_code == 0
    assert runner.invoke(app, ["doctor"]).exit_code == 0


def test_cli_revise_rejects_broken_edit(
    case: dict[str, Any], model_env: StubModel, tmp_path: Path
) -> None:
    db = tmp_path / "cli2.sqlite3"
    run = runner.invoke(app, ["run", "--input", str(SAMPLE_PATH), "--db", str(db)])
    assert run.exit_code == 0, run.output
    report_id = run.output.split()[0].strip()
    patch = tmp_path / "edits.json"
    patch.write_text(json.dumps({"title": "太短"}), encoding="utf-8")
    result = runner.invoke(app, ["revise", report_id, "--edits", str(patch), "--db", str(db)])
    assert result.exit_code == 6


def test_web_round_trip(
    case: dict[str, Any], model_env: StubModel, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SEO_OPTIMIZE_DB", str(tmp_path / "web.sqlite3"))
    client = TestClient(web_app)
    created = client.post("/reports", json=case)
    assert created.status_code == 200, created.text
    report_id = created.json()["report_id"]
    assert client.get("/").status_code == 200
    assert client.get("/reports").json()["items"]
    detail = client.get(f"/reports/{report_id}")
    assert detail.json()["gates_passed"] == 31
    assert client.get(f"/page?report_id={report_id}").status_code == 200
    assert "team" not in client.get(f"/revision/{report_id}").text
    coverage = client.get(f"/coverage/{report_id}").json()
    assert coverage["coverage_after"] == 3
    edited = client.post(
        "/edits",
        json={"report_id": report_id, "edits": {"title": "团队知识库选型：青柚协作的落地做法"}},
    )
    assert edited.json()["version"] == 2
    confirmed = client.post("/confirm", json={"report_id": report_id})
    assert confirmed.json()["status"] == "confirmed"
    assert client.post("/confirm", json={"report_id": report_id}).status_code == 409
    assert client.get("/sample").json()["case_id"] == "seo-optimize-synthetic-001"
    assert client.get("/reports/SEO-NOPE").status_code == 404
