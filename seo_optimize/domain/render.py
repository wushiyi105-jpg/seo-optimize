"""Markdown rendering for the SEO revision comparison sheet."""
from __future__ import annotations

from typing import Any

from seo_optimize.domain import spec
from seo_optimize.domain.facts import count_chars
from seo_optimize.domain.gate import after_metrics


def _cell(text: Any) -> str:
    value = str(text).replace("\r", " ").replace("\n", " ").replace("|", "／").strip()
    return value or "—"


def render_report(
    facts: dict[str, Any],
    output: dict[str, Any],
    gates: list[dict[str, Any]],
    report_id: str,
) -> str:
    metrics = after_metrics(facts, output)
    passed = sum(1 for item in gates if item["passed"])
    total = len(gates)
    lines: list[str] = []
    lines.append(f"# SEO 修订对照稿 {report_id}")
    lines.append("")
    lines.append(f"- 策略版本：`{spec.POLICY_VERSION}`")
    lines.append(f"- 页面：{facts['page_url']}")
    lines.append(f"- 目标查询：{facts['counts']['queries']} 条")
    lines.append("")
    lines.append(spec.REPORT_SECTIONS[0])
    lines.append("")
    lines.append(
        f"原稿覆盖 {facts['coverage_before']}/{facts['counts']['queries']} 条目标查询，"
        f"修订后覆盖 {metrics['covered']}/{facts['counts']['queries']} 条；"
        f"标题 {facts['title_chars']} → {metrics['title_chars']} 字，"
        f"正文 {facts['body_chars']} → {metrics['body_chars']} 字。"
    )
    lines.append(f"程序门禁 {passed}/{total} 通过，改动 {len(output['change_log'])} 条。")
    lines.append("")
    lines.append(spec.REPORT_SECTIONS[1])
    lines.append("")
    lines.append("| 项目 | 原稿 | 修订后 |")
    lines.append("| --- | --- | --- |")
    lines.append(f"| 标题字数 | {facts['title_chars']} | {metrics['title_chars']} |")
    lines.append(f"| 摘要字数 | {facts['description_chars']} | {metrics['description_chars']} |")
    lines.append(f"| 正文字数 | {facts['body_chars']} | {metrics['body_chars']} |")
    lines.append(f"| 段落数 | {facts['paragraph_count']} | {len(metrics['paragraphs'])} |")
    numbers = facts["counts"]["numbers"]
    links = facts["counts"]["links"]
    lines.append(f"| 数字 token | {numbers} | {numbers}（锁定） |")
    lines.append(f"| 链接 | {links} | {links}（锁定） |")
    lines.append("")
    lines.append("| 查询 | 原稿命中 | 原稿覆盖位置 |")
    lines.append("| --- | --- | --- |")
    for item in facts["queries"]:
        before = item["before"]
        lines.append(
            f"| {_cell(item['query'])}（{item['id']}） | {before['total']} | {before['slots']} |"
        )
    lines.append("")
    lines.append(spec.REPORT_SECTIONS[2])
    lines.append("")
    lines.append("| 项目 | 原稿 | 修订后 | 字数 |")
    lines.append("| --- | --- | --- | --- |")
    lines.append(
        f"| 标题 | {_cell(facts['title'])} | {_cell(metrics['title'])} | "
        f"{facts['title_chars']} → {metrics['title_chars']} |"
    )
    lines.append(
        f"| 摘要 | {_cell(facts['description'])} | {_cell(metrics['meta_description'])} | "
        f"{facts['description_chars']} → {metrics['description_chars']} |"
    )
    lines.append("")
    lines.append(spec.REPORT_SECTIONS[3])
    lines.append("")
    lines.append("| 项目 | 原稿 | 修订后 |")
    lines.append("| --- | --- | --- |")
    lines.append(f"| H1 | {_cell(facts['h1'])} | {_cell(metrics['h1'])} |")
    lines.append("")
    lines.append(spec.REPORT_SECTIONS[4])
    lines.append("")
    for paragraph in metrics["paragraphs"]:
        lines.append(paragraph)
        lines.append("")
    lines.append(spec.REPORT_SECTIONS[5])
    lines.append("")
    lines.append("| 查询 | 意图 | 原稿命中 | 修订后槽位 | 密度 | 判定 |")
    lines.append("| --- | --- | --- | --- | --- | --- |")
    for row, item in zip(metrics["rows"], facts["queries"], strict=False):
        verdict = "达标" if row["slots"] >= spec.SLOTS_MIN else "不足"
        share = f"{row['density'] * 100:.2f}%"
        lines.append(
            f"| {_cell(item['query'])}（{item['id']}） | {item['intent_label']} | "
            f"{item['before']['total']} | {row['slots']} | {share} | {verdict} |"
        )
    lines.append("")
    lines.append(spec.REPORT_SECTIONS[6])
    lines.append("")
    lines.append("| 编号 | 章节 | 原稿片段 | 修订后 | 理由 | 关联查询 |")
    lines.append("| --- | --- | --- | --- | --- | --- |")
    for index, change in enumerate(output["change_log"], start=1):
        lines.append(
            f"| C-{index:02d} | {spec.SECTION_LABELS[change['section']]} | "
            f"{_cell(change['before'])} | {_cell(change['after'])} | "
            f"{_cell(change['reason'])} | {_cell('、'.join(change['query_ids']))} |"
        )
    lines.append("")
    lines.append(spec.REPORT_SECTIONS[7])
    lines.append("")
    lines.append("| 门禁 | 说明 | 结果 |")
    lines.append("| --- | --- | --- |")
    for item in gates:
        lines.append(
            f"| {item['gate']} | {_cell(spec.CHECK_LABELS[item['gate']])} | "
            f"{'通过' if item['passed'] else '未通过'}：{_cell(item['note'])} |"
        )
    lines.append("")
    lines.append("风险与限制：")
    lines.append("")
    for item in output["risks"]:
        lines.append(f"- {item.strip()}")
    lines.append("")
    sources = "；".join(
        f"{src['id']} {src['name']}（{src['version']}）" for src in facts["sources"]
    )
    lines.append("来源：" + sources)
    lines.append("")
    lines.append(
        "说明：字数、命中、密度、数字与链接全部由程序测算；模型只产出改写文本与改动说明，"
        "任一硬指标越界即整份退回。"
    )
    lines.append("")
    return "\n".join(lines)


def render_revision(facts: dict[str, Any], output: dict[str, Any]) -> str:
    metrics = after_metrics(facts, output)
    lines = [
        f"title: {metrics['title']}",
        f"meta_description: {metrics['meta_description']}",
        f"h1: {metrics['h1']}",
        "",
        metrics["body"],
        "",
        "---",
        f"title_chars={metrics['title_chars']} description_chars={metrics['description_chars']} "
        f"body_chars={metrics['body_chars']} paragraphs={len(metrics['paragraphs'])}",
    ]
    for row in metrics["rows"]:
        lines.append(
            f"{row['query_id']} slots={row['slots']} hits={row['total']} "
            f"density={row['density'] * 100:.2f}%"
        )
    lines.append(f"counts: numbers={len(facts['number_tokens'])} links={len(facts['link_urls'])}")
    return "\n".join(lines) + "\n"


def revision_bytes(facts: dict[str, Any], output: dict[str, Any]) -> int:
    return len(render_revision(facts, output).encode("utf-8"))


__all__ = ["render_report", "render_revision", "revision_bytes", "count_chars"]
