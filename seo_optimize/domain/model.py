"""Runtime model call for seo_optimize (OpenAI compatible, single request)."""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Any

from seo_optimize.domain import spec

ENV_BASE_URL = "SEO_OPTIMIZE_MODEL_BASE_URL"
ENV_API_KEY = "SEO_OPTIMIZE_MODEL_API_KEY"
ENV_MODEL = "SEO_OPTIMIZE_MODEL_NAME"
ENV_TIMEOUT = "SEO_OPTIMIZE_MODEL_TIMEOUT"

BEFORE_FIELDS = (
    "title_chars",
    "description_chars",
    "body_chars",
    "paragraph_count",
    "query_hits",
    "number_tokens",
    "link_urls",
)
COVERAGE_FIELDS = ("query_id", "before_hits", "claimed_slots")
CHANGE_FIELDS = ("section", "before", "after", "reason", "query_ids")


class ModelConfigError(RuntimeError):
    """Raised when the model endpoint or credentials are not configured."""


class ModelTimeoutError(RuntimeError):
    """Raised when the model call exceeds the configured timeout."""


class ModelHTTPError(RuntimeError):
    """Raised when the model endpoint returns a non-200 response."""


class ModelOutputError(ValueError):
    """Raised when the model payload is not a valid revision envelope."""


SYSTEM_PROMPT = """你是中文 SEO 编辑。用户给你一份现有页面（标题、摘要、H1、正文）、一组目标查询，
以及程序已经算好的原稿硬事实。你要输出标题与正文的修订候选，严格按以下规则输出 JSON，
不要输出任何解释文字：
1. 只允许改写 title、meta_description、h1、body 四个字段，不要新增或删除字段。
2. before_facts 必须逐项照抄输入的硬事实：四个字数/段落数、每个查询的原稿命中数、
   数字 token 列表、链接列表。不得自行重算或改动任一数值。
3. title 8 到 30 字，必须包含主查询原文；meta_description 60 到 120 字，也必须包含主查询。
4. h1 6 到 40 字，且不得与 title 完全相同。
5. body 用空行分段，段落数 3 到 12；总字数必须落在输入给出的字数下限与上限之间。
6. 原稿正文里的每个数字 token 必须原样出现在修订后正文；不得新增输入未给出的数字。
7. 原稿正文里的每条链接必须原样保留在修订后正文，不得替换域名或删除。
8. 每条目标查询在修订后至少覆盖两个位置（标题、摘要、H1、正文），
   且同一查询在同一位置出现不超过两次，正文密度（正文命中数 × 查询字数 ÷ 正文字数）不超过 3%。
9. query_coverage 必须覆盖全部目标查询：query_id 照抄，before_hits 照抄该查询的原稿命中总数，
   claimed_slots 写你修订后该查询实际覆盖的位置数量（0 到 4 的整数）。
10. change_log 写 3 到 8 条：section 只能是 title/meta_description/h1/body；
    before 必须逐字摘自原稿对应字段；after 写修订后文本；reason 8 到 80 字；
    query_ids 至少一条，且只能引用输入的目标查询 id。
11. strategy_summary 120 到 400 字，必须原样包含输入的五个锚点句子，并说明取舍与依据。
12. 标题、摘要与 strategy_summary 不得出现极限词（最、第一、顶级、极致、绝对、永久、100%）
    与承诺话术（保证排名、包上首页、稳赚不赔、零风险、刷量、稳居第一）。
13. checks 写 2 到 4 条自检，每条 12 到 80 字；risks 写 2 到 3 条风险，每条 14 到 100 字。
14. source_ids 列 1 到 3 个输入 sources 里的 id，只能引用给定来源。
"""

SCHEMA_BLOCK = {
    "title": "string",
    "meta_description": "string",
    "h1": "string",
    "body": "string（段落用空行分隔）",
    "before_facts": {
        "title_chars": "int（照抄）",
        "description_chars": "int（照抄）",
        "body_chars": "int（照抄）",
        "paragraph_count": "int（照抄）",
        "query_hits": {"Q-01": "int（照抄）"},
        "number_tokens": ["string（照抄）"],
        "link_urls": ["string（照抄）"],
    },
    "query_coverage": [
        {"query_id": "Q-01", "before_hits": "int（照抄）", "claimed_slots": "int 0-4"}
    ],
    "change_log": [
        {
            "section": "title|meta_description|h1|body",
            "before": "string（原稿子串）",
            "after": "string",
            "reason": "string",
            "query_ids": ["Q-01"],
        }
    ],
    "strategy_summary": "string",
    "checks": ["string"],
    "risks": ["string"],
    "source_ids": ["SRC-01"],
}


def build_messages(facts: dict[str, Any]) -> list[dict[str, str]]:
    payload = {
        "page": {
            "url": facts["page_url"],
            "title": facts["title"],
            "meta_description": facts["description"],
            "h1": facts["h1"],
            "body": facts["body"],
        },
        "measured": {
            "title_chars": facts["title_chars"],
            "description_chars": facts["description_chars"],
            "body_chars": facts["body_chars"],
            "paragraph_count": facts["paragraph_count"],
            "body_min_chars": facts["body_min_chars"],
            "body_max_chars": facts["body_max_chars"],
            "coverage_before": facts["coverage_before"],
        },
        "target_queries": [
            {
                "id": item["id"],
                "query": item["query"],
                "intent": item["intent"],
                "before": item["before"],
            }
            for item in facts["queries"]
        ],
        "primary_query": {"id": facts["primary_query_id"], "query": facts["primary_query"]},
        "number_tokens": facts["number_tokens"],
        "link_urls": facts["link_urls"],
        "must_keep": facts["must_keep"],
        "anchors": facts["anchors"],
        "limits": {
            "title": [spec.TITLE_MIN, spec.TITLE_MAX],
            "meta_description": [spec.DESC_MIN, spec.DESC_MAX],
            "h1": [spec.H1_MIN, spec.H1_MAX],
            "paragraphs": [spec.BODY_PARAGRAPHS_MIN, spec.BODY_PARAGRAPHS_MAX],
            "slots_min": spec.SLOTS_MIN,
            "density_max": spec.DENSITY_MAX,
            "change_log": [spec.CHANGES_MIN, spec.CHANGES_MAX],
            "strategy_summary": [spec.SUMMARY_MIN, spec.SUMMARY_MAX],
        },
        "sources": facts["sources"],
        "output_schema": SCHEMA_BLOCK,
    }
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": json.dumps(payload, ensure_ascii=False, indent=2)},
    ]


def _need(value: Any, field: str, kind: type) -> Any:
    if not isinstance(value, kind):
        raise ModelOutputError(f"{field} must be {kind.__name__}")
    return value


def _int(value: Any, field: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ModelOutputError(f"{field} must be an integer")
    return value


def parse_output(content: str) -> dict[str, Any]:
    try:
        data = json.loads(content)
    except json.JSONDecodeError as exc:
        raise ModelOutputError(f"model output is not JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise ModelOutputError("model output must be an object")
    for field in (
        "title",
        "meta_description",
        "h1",
        "body",
        "before_facts",
        "query_coverage",
        "change_log",
        "strategy_summary",
        "checks",
        "risks",
        "source_ids",
    ):
        if field not in data:
            raise ModelOutputError(f"missing field: {field}")
    for field in ("title", "meta_description", "h1", "body", "strategy_summary"):
        _need(data[field], field, str)
    before = _need(data["before_facts"], "before_facts", dict)
    for field in BEFORE_FIELDS:
        if field not in before:
            raise ModelOutputError(f"before_facts missing {field}")
    for field in ("title_chars", "description_chars", "body_chars", "paragraph_count"):
        _int(before[field], f"before_facts.{field}")
    hits = _need(before["query_hits"], "before_facts.query_hits", dict)
    for key, value in hits.items():
        _int(value, f"before_facts.query_hits.{key}")
    for field in ("number_tokens", "link_urls"):
        values = _need(before[field], f"before_facts.{field}", list)
        if not all(isinstance(item, str) for item in values):
            raise ModelOutputError(f"before_facts.{field} must be an array of strings")
    coverage = _need(data["query_coverage"], "query_coverage", list)
    if not coverage:
        raise ModelOutputError("query_coverage must not be empty")
    for index, item in enumerate(coverage):
        if not isinstance(item, dict):
            raise ModelOutputError(f"query_coverage[{index}] must be an object")
        for field in COVERAGE_FIELDS:
            if field not in item:
                raise ModelOutputError(f"query_coverage[{index}] missing {field}")
        _need(item["query_id"], f"query_coverage[{index}].query_id", str)
        _int(item["before_hits"], f"query_coverage[{index}].before_hits")
        _int(item["claimed_slots"], f"query_coverage[{index}].claimed_slots")
    changes = _need(data["change_log"], "change_log", list)
    if not changes:
        raise ModelOutputError("change_log must not be empty")
    for index, item in enumerate(changes):
        if not isinstance(item, dict):
            raise ModelOutputError(f"change_log[{index}] must be an object")
        for field in CHANGE_FIELDS:
            if field not in item:
                raise ModelOutputError(f"change_log[{index}] missing {field}")
        for field in ("section", "before", "after", "reason"):
            _need(item[field], f"change_log[{index}].{field}", str)
        ids = _need(item["query_ids"], f"change_log[{index}].query_ids", list)
        if not all(isinstance(value, str) for value in ids):
            raise ModelOutputError(f"change_log[{index}].query_ids must be strings")
    for field in ("checks", "risks", "source_ids"):
        values = _need(data[field], field, list)
        if not all(isinstance(item, str) for item in values):
            raise ModelOutputError(f"{field} must be an array of strings")
    return data


class HttpTransport:
    """Single POST /chat/completions call; no retries, explicit failures."""

    def __init__(self, timeout: float | None = None) -> None:
        self.base_url = os.environ.get(ENV_BASE_URL, "").rstrip("/")
        self.api_key = os.environ.get(ENV_API_KEY, "")
        self.model = os.environ.get(ENV_MODEL, "")
        raw_timeout = os.environ.get(ENV_TIMEOUT, "30")
        try:
            self.timeout = float(timeout if timeout is not None else raw_timeout)
        except ValueError as exc:
            raise ModelConfigError(f"{ENV_TIMEOUT} must be numeric") from exc
        self.requests_made = 0

    def ensure_ready(self) -> None:
        missing = [
            name
            for name, value in (
                (ENV_BASE_URL, self.base_url),
                (ENV_API_KEY, self.api_key),
                (ENV_MODEL, self.model),
            )
            if not value
        ]
        if missing:
            raise ModelConfigError("model not configured: " + ", ".join(missing))

    def complete(self, messages: list[dict[str, str]]) -> str:
        self.ensure_ready()
        body = json.dumps(
            {"model": self.model, "messages": messages, "temperature": 0.2},
            ensure_ascii=False,
        ).encode("utf-8")
        request = urllib.request.Request(
            f"{self.base_url}/chat/completions",
            data=body,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
            },
            method="POST",
        )
        try:
            self.requests_made += 1
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", "replace")[:200]
            raise ModelHTTPError(f"model http {exc.code}: {detail}") from exc
        except urllib.error.URLError as exc:
            reason = getattr(exc, "reason", exc)
            if isinstance(reason, TimeoutError) or "timed out" in str(reason):
                raise ModelTimeoutError(f"model timeout after {self.timeout}s") from exc
            raise ModelHTTPError(f"model transport error: {reason}") from exc
        except TimeoutError as exc:
            raise ModelTimeoutError(f"model timeout after {self.timeout}s") from exc
        try:
            return payload["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise ModelOutputError("model response misses choices[0].message.content") from exc


def probe_model(timeout: float | None = None) -> dict[str, Any]:
    """Make one minimal call and return transport evidence without parsing output."""
    transport = HttpTransport(timeout)
    transport.complete([{"role": "user", "content": "只回复 OK"}])
    return {
        "status": "ok",
        "requests": transport.requests_made,
        "detail": f"model response received from {transport.base_url}",
    }


__all__ = [
    "ENV_API_KEY",
    "ENV_BASE_URL",
    "ENV_MODEL",
    "ENV_TIMEOUT",
    "HttpTransport",
    "ModelConfigError",
    "ModelHTTPError",
    "ModelOutputError",
    "ModelTimeoutError",
    "build_messages",
    "parse_output",
    "probe_model",
]

