"""Gate tests: every one of the 31 hard checks is exercised by a tampered output."""
from __future__ import annotations

import json
from typing import Any

from seo_optimize.domain import spec
from seo_optimize.domain.gate import run_gates
from seo_optimize.domain.render import render_report


def _output(facts: dict[str, Any], output: dict[str, Any]) -> dict[str, Any]:
    return json.loads(json.dumps(output, ensure_ascii=False))


def _report(facts: dict[str, Any], output: dict[str, Any]) -> str:
    return render_report(facts, output, [], "SEO-TEST")


def _failed(facts: dict[str, Any], output: dict[str, Any]) -> list[str]:
    gates = run_gates(facts, output, _report(facts, output))
    return [item["gate"] for item in gates if not item["passed"]]


def test_clean_output_passes_all_gates(facts: dict[str, Any], output: dict[str, Any]) -> None:
    gates = run_gates(facts, output, _report(facts, output))
    assert len(gates) == len(spec.CHECK_LABELS) == 31
    assert all(item["passed"] for item in gates), [item for item in gates if not item["passed"]]


def test_gate_labels_cover_every_gate(facts: dict[str, Any], output: dict[str, Any]) -> None:
    gates = run_gates(facts, output, _report(facts, output))
    assert [item["gate"] for item in gates] == list(spec.CHECK_LABELS)


def test_g1_1_title_chars_echo(facts: dict[str, Any], output: dict[str, Any]) -> None:
    data = _output(facts, output)
    data["before_facts"]["title_chars"] += 1
    assert "G1-1" in _failed(facts, data)


def test_g1_2_description_chars_echo(facts: dict[str, Any], output: dict[str, Any]) -> None:
    data = _output(facts, output)
    data["before_facts"]["description_chars"] = 1
    assert "G1-2" in _failed(facts, data)


def test_g1_3_body_chars_echo(facts: dict[str, Any], output: dict[str, Any]) -> None:
    data = _output(facts, output)
    data["before_facts"]["body_chars"] = 1
    assert "G1-3" in _failed(facts, data)


def test_g1_4_paragraph_echo(facts: dict[str, Any], output: dict[str, Any]) -> None:
    data = _output(facts, output)
    data["before_facts"]["paragraph_count"] = 9
    assert "G1-4" in _failed(facts, data)


def test_g1_5_query_hit_echo(facts: dict[str, Any], output: dict[str, Any]) -> None:
    data = _output(facts, output)
    data["before_facts"]["query_hits"]["Q-01"] = 3
    assert "G1-5" in _failed(facts, data)


def test_g1_6_number_echo(facts: dict[str, Any], output: dict[str, Any]) -> None:
    data = _output(facts, output)
    data["before_facts"]["number_tokens"].append("99")
    assert "G1-6" in _failed(facts, data)


def test_g1_7_link_echo(facts: dict[str, Any], output: dict[str, Any]) -> None:
    data = _output(facts, output)
    data["before_facts"]["link_urls"].pop()
    assert "G1-7" in _failed(facts, data)


def test_g2_1_title_length(facts: dict[str, Any], output: dict[str, Any]) -> None:
    data = _output(facts, output)
    data["title"] = "团队知识库"
    assert "G2-1" in _failed(facts, data)


def test_g2_2_title_needs_primary_query(facts: dict[str, Any], output: dict[str, Any]) -> None:
    data = _output(facts, output)
    data["title"] = "青柚协作的选型说明会"
    assert "G2-2" in _failed(facts, data)


def test_g2_3_title_banned_terms(facts: dict[str, Any], output: dict[str, Any]) -> None:
    data = _output(facts, output)
    data["title"] = "最好的团队知识库选型做法"
    failed = _failed(facts, data)
    assert "G2-3" in failed
    assert "G6-3" in failed


def test_g2_4_description_length_and_query(facts: dict[str, Any], output: dict[str, Any]) -> None:
    data = _output(facts, output)
    data["meta_description"] = "团队知识库"
    assert "G2-4" in _failed(facts, data)


def test_g2_5_h1_differs_from_title(facts: dict[str, Any], output: dict[str, Any]) -> None:
    data = _output(facts, output)
    data["h1"] = data["title"]
    assert "G2-5" in _failed(facts, data)


def test_g3_1_body_window(facts: dict[str, Any], output: dict[str, Any]) -> None:
    data = _output(facts, output)
    data["body"] = "\n\n".join(item[:15] for item in facts["paragraphs"])
    assert "G3-1" in _failed(facts, data)


def test_g3_2_paragraph_count(facts: dict[str, Any], output: dict[str, Any]) -> None:
    data = _output(facts, output)
    data["body"] = "一段正文\n\n两段正文"
    assert "G3-2" in _failed(facts, data)


def test_g3_3_numbers_must_stay(facts: dict[str, Any], output: dict[str, Any]) -> None:
    data = _output(facts, output)
    data["body"] = data["body"].replace("1200", "一千二百")
    assert "G3-3" in _failed(facts, data)


def test_g3_4_links_must_stay(facts: dict[str, Any], output: dict[str, Any]) -> None:
    data = _output(facts, output)
    data["body"] = data["body"].replace("https://example.invalid/pricing", "https://example.invalid/price")
    assert "G3-4" in _failed(facts, data)


def test_g4_1_coverage_covers_all_queries(facts: dict[str, Any], output: dict[str, Any]) -> None:
    data = _output(facts, output)
    data["query_coverage"].append({"query_id": "Q-09", "before_hits": 0, "claimed_slots": 0})
    assert "G4-1" in _failed(facts, data)


def test_g4_2_before_hits_echo(facts: dict[str, Any], output: dict[str, Any]) -> None:
    data = _output(facts, output)
    data["query_coverage"][0]["before_hits"] = 9
    assert "G4-2" in _failed(facts, data)


def test_g4_3_claimed_slots_echo(facts: dict[str, Any], output: dict[str, Any]) -> None:
    data = _output(facts, output)
    data["query_coverage"][0]["claimed_slots"] = 0
    assert "G4-3" in _failed(facts, data)


def test_g4_4_each_query_needs_two_slots(facts: dict[str, Any], output: dict[str, Any]) -> None:
    data = _output(facts, output)
    data["body"] = data["body"].replace("如果还在知识库搭建阶段，", "如果还在起始阶段，")
    data["query_coverage"][1]["claimed_slots"] = 1
    assert "G4-4" in _failed(facts, data)


def test_g4_5_density_is_capped(facts: dict[str, Any], output: dict[str, Any]) -> None:
    data = _output(facts, output)
    data["body"] = data["body"].replace(
        "如果还在知识库搭建阶段，",
        "如果还在知识库搭建与知识库搭建的阶段，",
    )
    assert "G4-5" in _failed(facts, data)


def test_g5_1_change_count(facts: dict[str, Any], output: dict[str, Any]) -> None:
    data = _output(facts, output)
    data["change_log"] = data["change_log"][:2]
    assert "G5-1" in _failed(facts, data)


def test_g5_2_change_before_must_be_original(facts: dict[str, Any], output: dict[str, Any]) -> None:
    data = _output(facts, output)
    data["change_log"][0]["before"] = "原稿里没有这句话"
    assert "G5-2" in _failed(facts, data)


def test_g5_3_change_query_ids(facts: dict[str, Any], output: dict[str, Any]) -> None:
    data = _output(facts, output)
    data["change_log"][0]["query_ids"] = ["Q-99"]
    assert "G5-3" in _failed(facts, data)


def test_g5_4_change_reason_length(facts: dict[str, Any], output: dict[str, Any]) -> None:
    data = _output(facts, output)
    data["change_log"][0]["reason"] = "太短"
    assert "G5-4" in _failed(facts, data)


def test_g6_1_summary_anchors(facts: dict[str, Any], output: dict[str, Any]) -> None:
    data = _output(facts, output)
    data["strategy_summary"] = "太短，且没有锚点。"
    assert "G6-1" in _failed(facts, data)


def test_g6_2_checks_and_risks_shape(facts: dict[str, Any], output: dict[str, Any]) -> None:
    data = _output(facts, output)
    data["checks"] = ["短"]
    assert "G6-2" in _failed(facts, data)


def test_g6_3_no_promise_phrases(facts: dict[str, Any], output: dict[str, Any]) -> None:
    data = _output(facts, output)
    data["strategy_summary"] = data["strategy_summary"] + "按此执行即可保证排名。"
    assert "G6-3" in _failed(facts, data)


def test_g6_4_sources_must_exist(facts: dict[str, Any], output: dict[str, Any]) -> None:
    data = _output(facts, output)
    data["source_ids"] = ["SRC-09"]
    assert "G6-4" in _failed(facts, data)


def test_g7_1_report_sections(facts: dict[str, Any], output: dict[str, Any]) -> None:
    report = _report(facts, output).replace("## 4. H1 对照", "## 4. 其他")
    gates = run_gates(facts, output, report)
    assert "G7-1" in [item["gate"] for item in gates if not item["passed"]]


def test_g7_2_change_rows_match(facts: dict[str, Any], output: dict[str, Any]) -> None:
    report = _report(facts, output).replace(
        "## 6. 查询覆盖表",
        "| C-09 | 标题 | 甲 | 乙 | 丙 | Q-01 |\n\n## 6. 查询覆盖表",
    )
    gates = run_gates(facts, output, report)
    assert "G7-2" in [item["gate"] for item in gates if not item["passed"]]
