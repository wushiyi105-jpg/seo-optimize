"""Fact-layer tests: measurement, parsing and case validation."""
from __future__ import annotations

from typing import Any

import pytest

from seo_optimize.domain.facts import (
    FactsError,
    compute_facts,
    count_chars,
    count_hits,
    links_in,
    numbers_in,
    split_paragraphs,
    trace_text,
)


def test_count_chars_ignores_punctuation() -> None:
    assert count_chars("团队知识库，怎么选？") == 8


def test_count_chars_counts_latin_tokens_once() -> None:
    assert count_chars("上线 2026 年") == 4


def test_numbers_in_keeps_percent_and_decimals() -> None:
    assert numbers_in("覆盖 12% 与 3.5 倍、1200 个") == ["12%", "3.5", "1200"]


def test_links_in_stops_at_chinese_punctuation() -> None:
    text = "见 https://example.invalid/a ，另见 https://example.invalid/b 。"
    assert links_in(text) == ["https://example.invalid/a", "https://example.invalid/b"]


def test_split_paragraphs_handles_blank_lines() -> None:
    assert split_paragraphs("甲\n\n乙\r\n\r\n丙") == ["甲", "乙", "丙"]


def test_count_hits_multiple_occurrences() -> None:
    assert count_hits("知识库、知识库、文档", "知识库") == 2


def test_title_and_body_chars_match_source(facts: dict[str, Any]) -> None:
    assert facts["title_chars"] == count_chars(facts["title"])
    assert facts["body_chars"] == count_chars(facts["body"])
    assert facts["description_chars"] == count_chars(facts["description"])


def test_paragraph_count_matches_split(facts: dict[str, Any]) -> None:
    assert facts["paragraph_count"] == 4 == len(facts["paragraphs"])


def test_query_before_block_is_measured(facts: dict[str, Any]) -> None:
    rows = {item["id"]: item for item in facts["queries"]}
    assert rows["Q-01"]["before"]["total"] == 0
    assert rows["Q-03"]["before"] == {
        "title": 0,
        "meta_description": 0,
        "h1": 0,
        "body": 1,
        "total": 1,
        "slots": 1,
    }


def test_coverage_before_counts_queries_with_any_slot(facts: dict[str, Any]) -> None:
    assert facts["coverage_before"] == 1


def test_anchors_are_measured_sentences(facts: dict[str, Any]) -> None:
    assert len(facts["anchors"]) == 5
    assert facts["anchors"][0] == "原稿标题 11 字"
    assert facts["anchors"][4] == "原稿覆盖 1 条"


def test_body_window_is_ratio_based(facts: dict[str, Any]) -> None:
    assert facts["body_min_chars"] == int(facts["body_chars"] * 0.6)
    assert facts["body_max_chars"] == int(facts["body_chars"] * 1.6)


def test_trace_text_lists_numbers_and_links(facts: dict[str, Any]) -> None:
    text = trace_text(facts)
    assert "numbers=1200,3,7,12%,3%" in text
    assert "links=https://example.invalid/guide,https://example.invalid/pricing" in text
    assert trace_text(facts) == trace_text(facts)


def test_missing_must_keep_term_is_rejected(case: dict[str, Any]) -> None:
    case["facts"]["must_keep"] = ["不存在的品牌"]
    with pytest.raises(FactsError) as exc:
        compute_facts(case)
    assert "must_keep" in str(exc.value)


def test_bad_query_id_is_rejected(case: dict[str, Any]) -> None:
    case["facts"]["target_queries"][0]["id"] = "X-01"
    with pytest.raises(FactsError):
        compute_facts(case)


def test_unknown_intent_is_rejected(case: dict[str, Any]) -> None:
    case["facts"]["target_queries"][0]["intent"] = "random"
    with pytest.raises(FactsError):
        compute_facts(case)


def test_duplicate_source_id_is_rejected(case: dict[str, Any]) -> None:
    case["sources"][1]["id"] = case["sources"][0]["id"]
    with pytest.raises(FactsError):
        compute_facts(case)


def test_single_paragraph_body_is_rejected(case: dict[str, Any]) -> None:
    case["facts"]["page"]["body"] = "只有一段正文"
    with pytest.raises(FactsError):
        compute_facts(case)
