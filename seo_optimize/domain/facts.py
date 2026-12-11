"""Deterministic fact computation for the SEO revision case."""
from __future__ import annotations

import hashlib
import re
import unicodedata
from typing import Any

from seo_optimize.domain import spec

NUMBER_RE = re.compile(r"\d+(?:[.,]\d+)*%?")
LINK_RE = re.compile(r"https?://[^\s，。；、）)\]】]+")
LATIN_RE = re.compile(r"[A-Za-z0-9]+(?:[._%+-][A-Za-z0-9]+)*")
SLOTS = ("title", "meta_description", "h1", "body")


class FactsError(ValueError):
    """Raised when the case facts cannot be measured deterministically."""


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def count_chars(text: str) -> int:
    """Count CJK characters plus latin/number tokens; punctuation and spaces do not count."""
    if not isinstance(text, str):
        raise FactsError("text must be a string")
    tokens = LATIN_RE.findall(text)
    rest = LATIN_RE.sub(" ", text)
    cjk = sum(1 for ch in rest if unicodedata.category(ch)[0] not in ("P", "Z", "S", "C"))
    return cjk + len(tokens)


def numbers_in(text: str) -> list[str]:
    return NUMBER_RE.findall(text or "")


def links_in(text: str) -> list[str]:
    return LINK_RE.findall(text or "")


def count_hits(text: str, query: str) -> int:
    if not query:
        return 0
    return (text or "").count(query)


def split_paragraphs(body: str) -> list[str]:
    parts = [item.strip() for item in re.split(r"\n\s*\n", body or "")]
    return [item for item in parts if item]


def _need_text(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise FactsError(f"{field} must be a non-empty string")
    return value.strip()


def _normalize_sources(raw: Any) -> list[dict[str, str]]:
    if not isinstance(raw, list) or not raw:
        raise FactsError("sources must be a non-empty array")
    seen: set[str] = set()
    result: list[dict[str, str]] = []
    for index, item in enumerate(raw):
        if not isinstance(item, dict):
            raise FactsError(f"sources[{index}] must be an object")
        source_id = _need_text(item.get("id", ""), f"sources[{index}].id")
        if not source_id.startswith("SRC-"):
            raise FactsError(f"sources[{index}].id must start with SRC-")
        if source_id in seen:
            raise FactsError(f"duplicate source id: {source_id}")
        seen.add(source_id)
        result.append(
            {
                "id": source_id,
                "name": _need_text(item.get("name"), f"sources[{index}].name"),
                "version": _need_text(item.get("version"), f"sources[{index}].version"),
            }
        )
    return result


def _normalize_queries(raw: Any) -> list[dict[str, Any]]:
    if not isinstance(raw, list) or not raw:
        raise FactsError("facts.target_queries must be a non-empty array")
    seen: set[str] = set()
    queries: list[dict[str, Any]] = []
    for index, item in enumerate(raw):
        if not isinstance(item, dict):
            raise FactsError(f"target_queries[{index}] must be an object")
        query_id = _need_text(item.get("id"), f"target_queries[{index}].id")
        if not query_id.startswith("Q-"):
            raise FactsError(f"target_queries[{index}].id must start with Q-")
        if query_id in seen:
            raise FactsError(f"duplicate query id: {query_id}")
        seen.add(query_id)
        query = _need_text(item.get("query"), f"target_queries[{index}].query")
        intent = _need_text(item.get("intent"), f"target_queries[{index}].intent")
        if intent not in spec.INTENTS:
            raise FactsError(f"target_queries[{index}].intent must be one of {spec.INTENTS}")
        queries.append(
            {
                "id": query_id,
                "query": query,
                "intent": intent,
                "intent_label": spec.INTENT_LABELS[intent],
                "chars": count_chars(query),
            }
        )
    return queries


def _hit_block(page: dict[str, str], query: str) -> dict[str, int]:
    per_slot = {slot: count_hits(page[slot], query) for slot in SLOTS}
    total = sum(per_slot.values())
    slots = sum(1 for slot in SLOTS if per_slot[slot] > 0)
    return {**per_slot, "total": total, "slots": slots}


def compute_facts(case: dict[str, Any]) -> dict[str, Any]:
    facts = case.get("facts")
    if not isinstance(facts, dict) or not facts:
        raise FactsError("facts must be a non-empty object")
    page_raw = facts.get("page")
    if not isinstance(page_raw, dict):
        raise FactsError("facts.page must be an object")
    page = {
        "url": _need_text(page_raw.get("url"), "facts.page.url"),
        "title": _need_text(page_raw.get("title"), "facts.page.title"),
        "meta_description": _need_text(
            page_raw.get("meta_description"), "facts.page.meta_description"
        ),
        "h1": _need_text(page_raw.get("h1"), "facts.page.h1"),
        "body": _need_text(page_raw.get("body"), "facts.page.body"),
    }
    paragraphs = split_paragraphs(page["body"])
    if len(paragraphs) < 2:
        raise FactsError("facts.page.body must contain at least two paragraphs")
    queries = _normalize_queries(facts.get("target_queries"))
    sources = _normalize_sources(case.get("sources"))
    must_keep_raw = facts.get("must_keep", [])
    if not isinstance(must_keep_raw, list):
        raise FactsError("facts.must_keep must be an array")
    must_keep = [_need_text(item, "facts.must_keep[]") for item in must_keep_raw]
    haystack = page["title"] + page["meta_description"] + page["h1"] + page["body"]
    missing_keep = [term for term in must_keep if term not in haystack]
    if missing_keep:
        raise FactsError("must_keep terms absent from page: " + ", ".join(missing_keep))

    body_chars = count_chars(page["body"])
    title_chars = count_chars(page["title"])
    description_chars = count_chars(page["meta_description"])
    for item in queries:
        item["before"] = _hit_block(page, item["query"])
    coverage_before = sum(1 for item in queries if item["before"]["slots"] > 0)
    number_tokens: list[str] = []
    for token in numbers_in(page["body"]):
        if token not in number_tokens:
            number_tokens.append(token)
    link_urls: list[str] = []
    for url in links_in(page["body"]):
        if url not in link_urls:
            link_urls.append(url)
    min_chars = int(body_chars * spec.BODY_RATIO_MIN)
    max_chars = int(body_chars * spec.BODY_RATIO_MAX)
    primary = queries[0]
    anchors = [
        f"原稿标题 {title_chars} 字",
        f"原稿摘要 {description_chars} 字",
        f"原稿正文 {body_chars} 字",
        f"目标查询 {len(queries)} 条",
        f"原稿覆盖 {coverage_before} 条",
    ]
    return {
        "page_url": page["url"],
        "title": page["title"],
        "description": page["meta_description"],
        "h1": page["h1"],
        "body": page["body"],
        "paragraphs": paragraphs,
        "title_chars": title_chars,
        "description_chars": description_chars,
        "body_chars": body_chars,
        "paragraph_count": len(paragraphs),
        "body_min_chars": min_chars,
        "body_max_chars": max_chars,
        "queries": queries,
        "primary_query_id": primary["id"],
        "primary_query": primary["query"],
        "coverage_before": coverage_before,
        "number_tokens": number_tokens,
        "link_urls": link_urls,
        "must_keep": must_keep,
        "sources": sources,
        "anchors": anchors,
        "counts": {
            "queries": len(queries),
            "numbers": len(number_tokens),
            "links": len(link_urls),
            "paragraphs": len(paragraphs),
        },
    }


def draft_text(facts: dict[str, Any]) -> str:
    """Stable text form used for the report id seed."""
    parts = [
        facts["page_url"],
        facts["title"],
        facts["description"],
        facts["h1"],
        facts["body"],
        *[f"{item['id']}:{item['before']['total']}" for item in facts["queries"]],
        *facts["number_tokens"],
        *facts["link_urls"],
    ]
    return "\n".join(parts)


def trace_text(facts: dict[str, Any]) -> str:
    parts = [
        f"title_chars={facts['title_chars']}",
        f"description_chars={facts['description_chars']}",
        f"body_chars={facts['body_chars']}",
        f"paragraph_count={facts['paragraph_count']}",
        f"coverage_before={facts['coverage_before']}",
        *[f"{item['id']}={item['before']['total']}/{item['before']['slots']}"
          for item in facts["queries"]],
        "numbers=" + ",".join(facts["number_tokens"]),
        "links=" + ",".join(facts["link_urls"]),
        "anchors=" + "|".join(facts["anchors"]),
    ]
    return "\n".join(parts)
