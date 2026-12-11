"""Hard gates for the SEO revision artifact (31 checks, all program-side)."""
from __future__ import annotations

from typing import Any

from seo_optimize.domain import spec
from seo_optimize.domain.facts import count_chars, count_hits, split_paragraphs

SLOTS = ("title", "meta_description", "h1", "body")


class GateFailure(RuntimeError):
    """Raised when one or more gates reject the model output."""

    def __init__(self, gates: list[dict[str, Any]]) -> None:
        failed = [item["gate"] for item in gates if not item["passed"]]
        super().__init__("gates failed: " + ", ".join(failed))
        self.gates = gates


def after_metrics(facts: dict[str, Any], output: dict[str, Any]) -> dict[str, Any]:
    texts = {
        "title": output["title"],
        "meta_description": output["meta_description"],
        "h1": output["h1"],
        "body": output["body"],
    }
    body_chars = count_chars(texts["body"])
    rows = []
    for item in facts["queries"]:
        per_slot = {slot: count_hits(texts[slot], item["query"]) for slot in SLOTS}
        total = sum(per_slot.values())
        slots = sum(1 for slot in SLOTS if per_slot[slot] > 0)
        density = round((per_slot["body"] * item["chars"]) / body_chars, 6) if body_chars else 0.0
        rows.append(
            {
                "query_id": item["id"],
                "query": item["query"],
                "per_slot": per_slot,
                "total": total,
                "slots": slots,
                "density": density,
            }
        )
    covered = sum(1 for row in rows if row["slots"] > 0)
    return {
        "title": texts["title"],
        "meta_description": texts["meta_description"],
        "h1": texts["h1"],
        "body": texts["body"],
        "title_chars": count_chars(texts["title"]),
        "description_chars": count_chars(texts["meta_description"]),
        "body_chars": body_chars,
        "paragraphs": split_paragraphs(texts["body"]),
        "rows": rows,
        "covered": covered,
    }


def _item(gate: str, passed: bool, note: str) -> dict[str, Any]:
    return {"gate": gate, "passed": bool(passed), "note": note}


def _ranges(rows: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {row["query_id"]: row for row in rows}


def run_gates(
    facts: dict[str, Any],
    output: dict[str, Any],
    report_md: str,
) -> list[dict[str, Any]]:
    gates: list[dict[str, Any]] = []
    before = output["before_facts"]
    metrics = after_metrics(facts, output)
    rows = _ranges(metrics["rows"])
    query_ids = [item["id"] for item in facts["queries"]]
    primary = facts["primary_query"]

    gates.append(
        _item(
            "G1-1",
            before["title_chars"] == facts["title_chars"],
            f"回显 {before['title_chars']} / 实测 {facts['title_chars']}",
        )
    )
    gates.append(
        _item(
            "G1-2",
            before["description_chars"] == facts["description_chars"],
            f"回显 {before['description_chars']} / 实测 {facts['description_chars']}",
        )
    )
    gates.append(
        _item(
            "G1-3",
            before["body_chars"] == facts["body_chars"],
            f"回显 {before['body_chars']} / 实测 {facts['body_chars']}",
        )
    )
    gates.append(
        _item(
            "G1-4",
            before["paragraph_count"] == facts["paragraph_count"],
            f"回显 {before['paragraph_count']} / 实测 {facts['paragraph_count']}",
        )
    )
    expected_hits = {item["id"]: item["before"]["total"] for item in facts["queries"]}
    gates.append(
        _item(
            "G1-5",
            before["query_hits"] == expected_hits,
            "回显命中与实测一致" if before["query_hits"] == expected_hits else "命中回显被改动",
        )
    )
    gates.append(
        _item(
            "G1-6",
            sorted(before["number_tokens"]) == sorted(facts["number_tokens"]),
            f"回显 {len(before['number_tokens'])} 个 / 实测 {len(facts['number_tokens'])} 个",
        )
    )
    gates.append(
        _item(
            "G1-7",
            sorted(before["link_urls"]) == sorted(facts["link_urls"]),
            f"回显 {len(before['link_urls'])} 条 / 实测 {len(facts['link_urls'])} 条",
        )
    )

    title = metrics["title"]
    desc = metrics["meta_description"]
    h1 = metrics["h1"]
    gates.append(
        _item(
            "G2-1",
            spec.TITLE_MIN <= metrics["title_chars"] <= spec.TITLE_MAX,
            f"{metrics['title_chars']} 字",
        )
    )
    gates.append(_item("G2-2", primary in title, f"主查询「{primary}」"))
    banned_in_title = [term for term in spec.BANNED_TERMS if term in title]
    gates.append(
        _item(
            "G2-3",
            not banned_in_title,
            "标题干净" if not banned_in_title else "标题含极限词",
        )
    )
    gates.append(
        _item(
            "G2-4",
            spec.DESC_MIN <= metrics["description_chars"] <= spec.DESC_MAX and primary in desc,
            f"{metrics['description_chars']} 字，含主查询 {primary in desc}",
        )
    )
    gates.append(
        _item(
            "G2-5",
            spec.H1_MIN <= count_chars(h1) <= spec.H1_MAX and h1.strip() != title.strip(),
            f"{count_chars(h1)} 字，与标题不同 {h1.strip() != title.strip()}",
        )
    )

    body = metrics["body"]
    gates.append(
        _item(
            "G3-1",
            facts["body_min_chars"] <= metrics["body_chars"] <= facts["body_max_chars"],
            f"{metrics['body_chars']} 字，区间 {facts['body_min_chars']}–{facts['body_max_chars']}",
        )
    )
    gates.append(
        _item(
            "G3-2",
            spec.BODY_PARAGRAPHS_MIN <= len(metrics["paragraphs"]) <= spec.BODY_PARAGRAPHS_MAX,
            f"{len(metrics['paragraphs'])} 段",
        )
    )
    missing_numbers = [token for token in facts["number_tokens"] if token not in body]
    gates.append(
        _item(
            "G3-3",
            not missing_numbers,
            "数字全部保留" if not missing_numbers else "缺数字 " + ",".join(missing_numbers),
        )
    )
    missing_links = [url for url in facts["link_urls"] if url not in body]
    gates.append(
        _item(
            "G3-4",
            not missing_links,
            "链接全部保留" if not missing_links else "缺链接 " + ",".join(missing_links),
        )
    )

    coverage_ids = [item["query_id"] for item in output["query_coverage"]]
    gates.append(
        _item(
            "G4-1",
            sorted(coverage_ids) == sorted(query_ids),
            f"覆盖表 {len(coverage_ids)} 条 / 目标 {len(query_ids)} 条",
        )
    )
    expected_before = {item["id"]: item["before"]["total"] for item in facts["queries"]}
    before_match = all(
        item["query_id"] in expected_before
        and item["before_hits"] == expected_before[item["query_id"]]
        for item in output["query_coverage"]
    )
    gates.append(
        _item("G4-2", before_match, "原稿命中逐条一致" if before_match else "原稿命中被改动")
    )
    claimed_match = all(
        item["query_id"] in rows and item["claimed_slots"] == rows[item["query_id"]]["slots"]
        for item in output["query_coverage"]
    )
    gates.append(
        _item(
            "G4-3",
            claimed_match,
            "声明槽位与实测一致" if claimed_match else "声明槽位与实测不符",
        )
    )
    slot_ok = all(
        row["slots"] >= spec.SLOTS_MIN
        and all(value <= spec.QUERY_MAX_PER_SLOT for value in row["per_slot"].values())
        for row in metrics["rows"]
    )
    gates.append(
        _item(
            "G4-4",
            slot_ok,
            "每条查询至少两个位置且单位置不超过两次" if slot_ok else "覆盖不足或堆叠",
        )
    )
    density_ok = all(row["density"] <= spec.DENSITY_MAX for row in metrics["rows"])
    worst = max((row["density"] for row in metrics["rows"]), default=0.0)
    gates.append(_item("G4-5", density_ok, f"最高密度 {worst:.4f}"))

    changes = output["change_log"]
    gates.append(
        _item(
            "G5-1",
            spec.CHANGES_MIN <= len(changes) <= spec.CHANGES_MAX,
            f"{len(changes)} 条",
        )
    )
    originals = {
        "title": facts["title"],
        "meta_description": facts["description"],
        "h1": facts["h1"],
        "body": facts["body"],
    }
    bad_sections = [
        str(index)
        for index, item in enumerate(changes)
        if item["section"] not in originals or item["before"] not in originals[item["section"]]
    ]
    gates.append(
        _item(
            "G5-2",
            not bad_sections,
            "片段均可追溯" if not bad_sections else "不可追溯条目 " + ",".join(bad_sections),
        )
    )
    bad_queries = [
        str(index)
        for index, item in enumerate(changes)
        if not item["query_ids"] or any(value not in query_ids for value in item["query_ids"])
    ]
    gates.append(
        _item(
            "G5-3",
            not bad_queries,
            "查询引用合法" if not bad_queries else "引用越界条目 " + ",".join(bad_queries),
        )
    )
    bad_reason = [
        str(index)
        for index, item in enumerate(changes)
        if not spec.REASON_MIN <= count_chars(item["reason"]) <= spec.REASON_MAX
    ]
    gates.append(
        _item(
            "G5-4",
            not bad_reason,
            "理由长度合法" if not bad_reason else "理由越界 " + ",".join(bad_reason),
        )
    )

    summary = output["strategy_summary"]
    missing_anchors = [item for item in facts["anchors"] if item not in summary]
    gates.append(
        _item(
            "G6-1",
            spec.SUMMARY_MIN <= count_chars(summary) <= spec.SUMMARY_MAX and not missing_anchors,
            f"{count_chars(summary)} 字，缺锚点 {len(missing_anchors)} 条",
        )
    )
    checks_ok = (
        2 <= len(output["checks"]) <= 4
        and all(
            spec.CHECK_TEXT_MIN <= count_chars(item) <= spec.CHECK_TEXT_MAX
            for item in output["checks"]
        )
    )
    risks_ok = (
        2 <= len(output["risks"]) <= 3
        and all(
            spec.RISK_TEXT_MIN <= count_chars(item) <= spec.RISK_TEXT_MAX
            for item in output["risks"]
        )
    )
    gates.append(
        _item(
            "G6-2",
            checks_ok and risks_ok,
            f"checks {len(output['checks'])} / risks {len(output['risks'])}",
        )
    )
    banned_hit = [term for term in spec.BANNED_TERMS if term in title or term in summary]
    phrase_hit = [term for term in spec.FORBIDDEN_PHRASES if term in title or term in summary]
    gates.append(
        _item(
            "G6-3",
            not banned_hit and not phrase_hit,
            "无极限词与承诺话术" if not banned_hit and not phrase_hit else "命中禁用表述",
        )
    )
    source_ids = [item["id"] for item in facts["sources"]]
    cited = output["source_ids"]
    cited_ok = (
        bool(cited)
        and len(cited) <= spec.SOURCE_IDS_MAX
        and all(item in source_ids for item in cited)
    )
    gates.append(_item("G6-4", cited_ok, f"引用 {len(cited)} 条"))

    missing_sections = [item for item in spec.REPORT_SECTIONS if item not in report_md]
    gates.append(
        _item(
            "G7-1",
            not missing_sections,
            "八节齐全" if not missing_sections else f"缺 {len(missing_sections)} 节",
        )
    )
    change_rows = sum(1 for line in report_md.splitlines() if line.startswith("| C-"))
    gates.append(
        _item(
            "G7-2",
            change_rows == len(changes),
            f"表行 {change_rows} / 改动 {len(changes)}",
        )
    )
    if len(gates) != len(spec.CHECK_LABELS):
        raise AssertionError(f"gate count {len(gates)} != {len(spec.CHECK_LABELS)}")
    return gates
