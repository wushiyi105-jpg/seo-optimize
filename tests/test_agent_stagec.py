"""Stage C tests for tool planning, agent run and BYOK settings."""

from __future__ import annotations

import copy
import os
from pathlib import Path

import pytest

from seo_optimize.domain.agent import (
    AgentTamperError,
    build_agent_messages,
    confirm_agent_report,
    run_agent_report,
)
from seo_optimize.domain.ai_settings import (
    apply_env,
    clear_key,
    load_settings,
    save_settings,
    settings_view,
)
from seo_optimize.domain.plan import PlanError, run_agent_plan
from seo_optimize.domain.tools import ToolArgumentError, ToolNotFoundError, ToolRegistry


def _facts(facts: dict) -> dict:
    data = copy.deepcopy(facts)
    data["case_id"] = "CASE-SEO-01"
    return data


def _decider(output: dict, tools: list[tuple[str, dict, str]]):
    def decide(_ctx: dict, trace: list) -> dict:
        if len(trace) < len(tools):
            name, args, reason = tools[len(trace)]
            return {"action": "tool", "tool": name, "args": args, "reason": reason}
        return {"action": "final", "output": output, "reason": "事实已够"}

    return decide


def test_overview_and_query_detail_expose_measured_facts(facts: dict) -> None:
    registry = ToolRegistry(_facts(facts))
    overview = registry.call("seo_overview", {})
    query = registry.call("query_detail", {"query_id": "Q-01"})
    assert overview["observation"]["coverage_before"] == 1
    assert overview["observation"]["counts"]["queries"] == 3
    assert len(overview["observation"]["number_tokens"]) == 5
    assert query["observation"]["query_id"] == "Q-01"
    assert query["observation"]["before"]["slots"] == 1
    assert len(overview["observation_sha256"]) == 64


def test_tool_arguments_are_strict(facts: dict) -> None:
    registry = ToolRegistry(_facts(facts))
    with pytest.raises(ToolNotFoundError):
        registry.call("drop_table", {})
    with pytest.raises(ToolArgumentError):
        registry.call("query_detail", {"query_id": "Q-01", "extra": 1})
    with pytest.raises(ToolArgumentError):
        registry.call("section_detail", {"section": "footer"})


def test_final_with_one_tool_is_rejected(facts: dict, output: dict) -> None:
    decider = _decider(output, [("seo_overview", {}, "先看总览")])
    with pytest.raises(PlanError, match="two distinct tools"):
        run_agent_plan(_facts(facts), facts.get("sources"), decider)


def test_final_before_any_tool_is_rejected(facts: dict, output: dict) -> None:
    def decide(_ctx: dict, _trace: list) -> dict:
        return {"action": "final", "output": output, "reason": "直接给稿"}

    with pytest.raises(PlanError, match="before any successful tool"):
        run_agent_plan(_facts(facts), facts.get("sources"), decide)


def test_agent_run_and_confirm_replays_three_tools(
    case: dict, facts: dict, output: dict, store
) -> None:
    tools = [
        ("seo_overview", {}, "先看总览"),
        ("coverage_detail", {}, "核对覆盖"),
        ("section_detail", {"section": "body"}, "核对正文"),
    ]
    record = run_agent_report(case, store, _decider(output, tools))
    assert record["status"] == "model_validated"
    assert record["agent_summary"]["tool_calls"] == 3
    assert record["agent_summary"]["step_count"] == 4
    assert len(record["plan_sha256"]) == 64
    assert record["gates_passed"] == 31
    confirmed = confirm_agent_report(store, record["report_id"])
    assert confirmed["status"] == "confirmed"
    assert confirmed["version"] == 2


def test_tampered_final_digest_is_rejected(
    case: dict, facts: dict, output: dict, store
) -> None:
    tools = [("seo_overview", {}, "先看总览"), ("number_detail", {}, "核对数字")]
    record = run_agent_report(case, store, _decider(output, tools))
    stored = store.get(record["report_id"])
    assert stored is not None
    stored["payload"]["title"] = "被篡改的标题"
    store.save(stored)
    with pytest.raises(AgentTamperError, match="摘要被篡改"):
        confirm_agent_report(store, record["report_id"])


def test_byok_mask_roundtrip(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("SEO_OPTIMIZE_DB", str(tmp_path / "settings.sqlite3"))
    saved = save_settings("https://example.com/v1", "demo-model", "sk-demo-2026")
    assert saved["key_masked"] == "****2026"
    assert saved["source"] == "sqlite"
    assert load_settings()["api_key"] == "sk-demo-2026"
    apply_env()
    assert os.environ["SEO_OPTIMIZE_MODEL_NAME"] == "demo-model"
    assert os.environ["SEO_OPTIMIZE_MODEL_API_KEY"] == "sk-demo-2026"
    cleared = clear_key()
    assert cleared["key_masked"] == ""
    assert settings_view()["source"] == "none"


def test_agent_messages_expose_seven_tools_and_final_protocol(facts: dict) -> None:
    registry = ToolRegistry(_facts(facts))
    messages = build_agent_messages(_facts(facts), registry.describe())
    assert len(messages) == 2
    assert "最多 5 步" in messages[0]["content"]
    assert "final" in messages[0]["content"]
    assert "seo_overview" in messages[1]["content"]
    assert len(registry.describe()) == 7
