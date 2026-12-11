"""Model-layer tests: prompt payload, output parsing and transport failures."""
from __future__ import annotations

import json
from typing import Any

import pytest

from seo_optimize.domain.model import (
    HttpTransport,
    ModelConfigError,
    ModelHTTPError,
    ModelOutputError,
    ModelTimeoutError,
    build_messages,
    parse_output,
)
from tests.fixture_model import StubModel, build_output


def _content(output: dict[str, Any]) -> str:
    return json.dumps(output, ensure_ascii=False)


def test_build_messages_carries_system_and_payload(facts: dict[str, Any]) -> None:
    messages = build_messages(facts)
    assert messages[0]["role"] == "system"
    payload = json.loads(messages[1]["content"])
    assert payload["page"]["title"] == facts["title"]
    assert payload["measured"]["body_chars"] == facts["body_chars"]


def test_payload_lists_queries_limits_and_anchors(facts: dict[str, Any]) -> None:
    payload = json.loads(build_messages(facts)[1]["content"])
    assert [item["id"] for item in payload["target_queries"]] == ["Q-01", "Q-02", "Q-03"]
    assert payload["limits"]["title"] == [8, 30]
    assert payload["anchors"][2] == "原稿正文 242 字"
    assert payload["primary_query"]["query"] == "团队知识库"


def test_parse_output_accepts_valid_envelope(facts: dict[str, Any]) -> None:
    parsed = parse_output(_content(build_output(facts)))
    assert parsed["before_facts"]["body_chars"] == facts["body_chars"]
    assert len(parsed["change_log"]) == 4


def test_parse_output_rejects_missing_field(facts: dict[str, Any]) -> None:
    output = build_output(facts)
    output.pop("query_coverage")
    with pytest.raises(ModelOutputError) as exc:
        parse_output(_content(output))
    assert "query_coverage" in str(exc.value)


def test_parse_output_rejects_non_integer_metrics(facts: dict[str, Any]) -> None:
    output = build_output(facts)
    output["before_facts"]["body_chars"] = "242"
    with pytest.raises(ModelOutputError):
        parse_output(_content(output))


def test_parse_output_rejects_empty_coverage(facts: dict[str, Any]) -> None:
    output = build_output(facts)
    output["query_coverage"] = []
    with pytest.raises(ModelOutputError):
        parse_output(_content(output))


def test_parse_output_rejects_bad_change_entry(facts: dict[str, Any]) -> None:
    output = build_output(facts)
    output["change_log"][0].pop("reason")
    with pytest.raises(ModelOutputError):
        parse_output(_content(output))


def test_parse_output_rejects_non_string_checks(facts: dict[str, Any]) -> None:
    output = build_output(facts)
    output["checks"] = [1, 2]
    with pytest.raises(ModelOutputError):
        parse_output(_content(output))


def test_parse_output_rejects_invalid_json() -> None:
    with pytest.raises(ModelOutputError):
        parse_output("not json")


def test_transport_requires_configuration(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SEO_OPTIMIZE_MODEL_BASE_URL", raising=False)
    monkeypatch.delenv("SEO_OPTIMIZE_MODEL_API_KEY", raising=False)
    monkeypatch.delenv("SEO_OPTIMIZE_MODEL_NAME", raising=False)
    with pytest.raises(ModelConfigError):
        HttpTransport().complete([{"role": "user", "content": "hi"}])


def test_transport_surfaces_http_error(stub: StubModel, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SEO_OPTIMIZE_MODEL_BASE_URL", stub.base_url)
    monkeypatch.setenv("SEO_OPTIMIZE_MODEL_API_KEY", "synthetic-key")
    monkeypatch.setenv("SEO_OPTIMIZE_MODEL_NAME", "synthetic-model")
    stub.fail_status = 500
    with pytest.raises(ModelHTTPError):
        HttpTransport(timeout=5).complete([{"role": "user", "content": "hi"}])


def test_transport_surfaces_timeout(stub: StubModel, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SEO_OPTIMIZE_MODEL_BASE_URL", stub.base_url)
    monkeypatch.setenv("SEO_OPTIMIZE_MODEL_API_KEY", "synthetic-key")
    monkeypatch.setenv("SEO_OPTIMIZE_MODEL_NAME", "synthetic-model")
    stub.delay = 1.0
    with pytest.raises(ModelTimeoutError):
        HttpTransport(timeout=0.2).complete([{"role": "user", "content": "hi"}])


def test_transport_round_trip_returns_content(facts: dict[str, Any], stub: StubModel) -> None:
    transport = HttpTransport(timeout=5)
    transport.base_url = stub.base_url
    transport.api_key = "synthetic-key"
    transport.model = "synthetic-model"
    content = transport.complete(build_messages(facts))
    parsed = parse_output(content)
    assert parsed["title"] == "团队知识库怎么选：青柚协作的落地做法"
    assert len(stub.requests) == 1
