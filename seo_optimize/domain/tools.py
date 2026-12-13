"""Read-only evidence tools for the SEO revision sheet."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from typing import Any

from seo_optimize.domain import spec
from seo_optimize.domain.facts import count_chars, count_hits, split_paragraphs

TOOL_VERSION = "1.0"
TOOL_STEP_LIMIT = 5
SECTIONS = ("title", "meta_description", "h1", "body")


class ToolError(ValueError):
    """Unknown tool, bad arguments or unavailable object."""


class ToolNotFoundError(ToolError):
    """The requested tool is not registered."""


class ToolArgumentError(ToolError):
    """Arguments do not match the tool contract."""


def _sha(value: Any) -> str:
    payload = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _str(args: dict[str, Any], key: str) -> str:
    value = args.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ToolArgumentError(f"argument {key} must be a non-empty string")
    return value.strip()


def _only(args: dict[str, Any], keys: tuple[str, ...]) -> None:
    extra = [key for key in args if key not in keys]
    if extra:
        raise ToolArgumentError(f"unexpected arguments: {sorted(extra)}")


class ToolRegistry:
    """Deterministic read-only view over the recomputed SEO facts."""

    def __init__(
        self, facts: dict[str, Any], source_refs: list[dict[str, Any]] | None = None
    ) -> None:
        self.facts = facts
        self.source_refs = source_refs or []
        self._queries = {row["id"]: row for row in facts["queries"]}
        self._sources = {row["id"]: row for row in facts["sources"]}
        self._tools: dict[str, tuple[str, Callable[[dict[str, Any]], dict[str, Any]]]] = {
            "seo_overview": (
                "总览：页面地址、四段字数、段落数、目标查询、原稿覆盖、数字/链接数量与五个锚点",
                self._overview,
            ),
            "query_detail": (
                "按 Q 编号读取查询词、意图、原稿四槽位命中、总命中、覆盖位置与字数",
                self._query,
            ),
            "section_detail": (
                "按 title/meta_description/h1/body 读取原文、字数、查询命中、数字与链接",
                self._section,
            ),
            "coverage_detail": (
                "读取全部目标查询的原稿逐槽命中矩阵、覆盖状态与五个锚点",
                self._coverage,
            ),
            "number_detail": (
                "读取原稿正文的数字 token、出现次数与所在段落，供改写时原样保留",
                self._numbers,
            ),
            "link_detail": ("读取原稿正文的全部链接、出现次数与所在段落", self._links),
            "revision_candidates": (
                "按章节给出原稿、长度上下限、主查询要求与候选修订方向，不生成成稿",
                self._candidates,
            ),
        }

    def describe(self) -> list[dict[str, Any]]:
        return [
            {"name": name, "description": desc} for name, (desc, _) in sorted(self._tools.items())
        ]

    def call(self, name: Any, args: Any) -> dict[str, Any]:
        if not isinstance(name, str) or name not in self._tools:
            raise ToolNotFoundError(f"unknown tool: {name!r}")
        if not isinstance(args, dict):
            raise ToolArgumentError("arguments must be an object")
        _, handler = self._tools[name]
        observation = handler(args)
        return {
            "tool": name,
            "args": args,
            "observation": observation,
            "observation_sha256": _sha(observation),
        }

    def _overview(self, args: dict[str, Any]) -> dict[str, Any]:
        _only(args, ())
        facts = self.facts
        return {
            "case_id": facts.get("case_id", ""),
            "page_url": facts["page_url"],
            "title_chars": facts["title_chars"],
            "description_chars": facts["description_chars"],
            "body_chars": facts["body_chars"],
            "body_min_chars": facts["body_min_chars"],
            "body_max_chars": facts["body_max_chars"],
            "paragraph_count": facts["paragraph_count"],
            "coverage_before": facts["coverage_before"],
            "counts": dict(facts["counts"]),
            "primary_query": {
                "id": facts["primary_query_id"],
                "query": facts["primary_query"],
            },
            "query_ids": [item["id"] for item in facts["queries"]],
            "number_tokens": list(facts["number_tokens"]),
            "link_urls": list(facts["link_urls"]),
            "must_keep": list(facts["must_keep"]),
            "source_ids": [item["id"] for item in facts["sources"]],
            "anchors": list(facts["anchors"]),
        }

    def _query(self, args: dict[str, Any]) -> dict[str, Any]:
        query_id = _str(args, "query_id")
        _only(args, ("query_id",))
        row = self._queries.get(query_id)
        if row is None:
            raise ToolArgumentError(f"unknown query_id: {query_id}")
        return {
            "query_id": row["id"],
            "query": row["query"],
            "intent": row["intent"],
            "intent_label": row["intent_label"],
            "chars": row["chars"],
            "before": dict(row["before"]),
            "slots_min": spec.SLOTS_MIN,
            "density_max": spec.DENSITY_MAX,
        }

    def _section(self, args: dict[str, Any]) -> dict[str, Any]:
        section = _str(args, "section")
        _only(args, ("section",))
        if section not in SECTIONS:
            raise ToolArgumentError(f"unknown section: {section}")
        text = {
            "title": self.facts["title"],
            "meta_description": self.facts["description"],
            "h1": self.facts["h1"],
            "body": self.facts["body"],
        }[section]
        hits = {item["id"]: count_hits(text, item["query"]) for item in self.facts["queries"]}
        item = {
            "section": section,
            "label": spec.SECTION_LABELS[section],
            "text": text,
            "chars": (
                self.facts["title_chars"]
                if section == "title"
                else self.facts["description_chars"]
                if section == "meta_description"
                else count_chars(text)
                if section == "h1"
                else self.facts["body_chars"]
            ),
            "hits": hits,
            "number_tokens": [
                token for token in self.facts["number_tokens"] if token in text
            ],
            "link_urls": [url for url in self.facts["link_urls"] if url in text],
        }
        if section == "body":
            item["paragraphs"] = split_paragraphs(text)
        return item

    def _coverage(self, args: dict[str, Any]) -> dict[str, Any]:
        _only(args, ())
        return {
            "queries": [
                {
                    "query_id": item["id"],
                    "query": item["query"],
                    "intent": item["intent_label"],
                    "chars": item["chars"],
                    "before": dict(item["before"]),
                }
                for item in self.facts["queries"]
            ],
            "coverage_before": self.facts["coverage_before"],
            "anchors": list(self.facts["anchors"]),
            "slots_min": spec.SLOTS_MIN,
            "max_per_slot": spec.QUERY_MAX_PER_SLOT,
            "density_max": spec.DENSITY_MAX,
        }

    def _numbers(self, args: dict[str, Any]) -> dict[str, Any]:
        _only(args, ())
        rows = []
        paragraphs = split_paragraphs(self.facts["body"])
        for token in self.facts["number_tokens"]:
            positions = [
                index for index, paragraph in enumerate(paragraphs, start=1) if token in paragraph
            ]
            rows.append(
                {
                    "token": token,
                    "occurrences": self.facts["body"].count(token),
                    "paragraphs": positions,
                }
            )
        return {
            "tokens": rows,
            "count": len(rows),
            "rule": "修订后正文必须原样保留每个数字 token，不得新增输入未给出的数字",
        }

    def _links(self, args: dict[str, Any]) -> dict[str, Any]:
        _only(args, ())
        rows = []
        paragraphs = split_paragraphs(self.facts["body"])
        for url in self.facts["link_urls"]:
            positions = [
                index for index, paragraph in enumerate(paragraphs, start=1) if url in paragraph
            ]
            rows.append(
                {"url": url, "occurrences": self.facts["body"].count(url), "paragraphs": positions}
            )
        return {
            "links": rows,
            "count": len(rows),
            "rule": "修订后正文必须原样保留每条链接，不得替换域名或删除",
        }

    def _candidates(self, args: dict[str, Any]) -> dict[str, Any]:
        _only(args, ())
        rows = []
        for section in SECTIONS:
            if section == "title":
                limits = [spec.TITLE_MIN, spec.TITLE_MAX]
                must = self.facts["primary_query"]
                direction = "标题前置主查询原文，保留选型意图，不写极限词"
            elif section == "meta_description":
                limits = [spec.DESC_MIN, spec.DESC_MAX]
                must = self.facts["primary_query"]
                direction = "摘要补齐主查询与次要查询意图，给读者可执行的信息"
            elif section == "h1":
                limits = [spec.H1_MIN, spec.H1_MAX]
                must = ""
                direction = "H1 与标题分工，避免完全重复"
            else:
                limits = [self.facts["body_min_chars"], self.facts["body_max_chars"]]
                must = ""
                direction = "正文只补必要句，保留全部数字、链接与原有段落结构"
            rows.append(
                {
                    "section": section,
                    "label": spec.SECTION_LABELS[section],
                    "original": {
                        "title": self.facts["title"],
                        "meta_description": self.facts["description"],
                        "h1": self.facts["h1"],
                        "body": self.facts["body"],
                    }[section],
                    "chars": {
                        "title": self.facts["title_chars"],
                        "meta_description": self.facts["description_chars"],
                        "h1": self.facts["h1"],
                        "body": self.facts["body_chars"],
                    }[section],
                    "limit": limits,
                    "must_contain": must,
                    "direction": direction,
                }
            )
        return {
            "sections": rows,
            "query_slots": [item["id"] for item in self.facts["queries"]],
            "change_count": [spec.CHANGES_MIN, spec.CHANGES_MAX],
            "note": "候选仅给方向；最终标题、摘要、H1、正文由模型按 output schema 一次给出",
        }


__all__ = [
    "SECTIONS",
    "TOOL_STEP_LIMIT",
    "TOOL_VERSION",
    "ToolArgumentError",
    "ToolError",
    "ToolNotFoundError",
    "ToolRegistry",
]
