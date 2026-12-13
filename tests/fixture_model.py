"""Synthetic OpenAI-compatible stub used by tests and CI evidence."""
from __future__ import annotations

import json
import re
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any

from seo_optimize.domain.facts import count_chars

TITLE = "团队知识库怎么选：青柚协作的落地做法"
DESC = (
    "团队知识库该怎么搭？青柚协作把文档协作、目录约定与权限规则放进同一个空间，"
    "附知识库搭建的三步清单、版本对比与席位说明，适合中小团队照着做。"
)
H1 = "青柚协作：团队知识库的存放与权限约定"
APPEND = {
    1: "我们把这套目录约定写成了团队知识库的默认模板，新空间可以直接套用。",
    2: "如果还在知识库搭建阶段，可以先按这三类问题自查，再决定权限层级。",
}


def _slots(texts: tuple[str, str, str, str], query: str) -> int:
    return sum(1 for text in texts if query in text)


def facts_from_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """Rebuild the fact view the stub needs from the request payload."""
    body = payload["page"]["body"]
    paragraphs = [item.strip() for item in re.split(r"\n\s*\n", body) if item.strip()]
    measured = payload["measured"]
    return {
        "title": payload["page"]["title"],
        "description": payload["page"]["meta_description"],
        "h1": payload["page"]["h1"],
        "body": body,
        "paragraphs": paragraphs,
        "title_chars": measured["title_chars"],
        "description_chars": measured["description_chars"],
        "body_chars": measured["body_chars"],
        "paragraph_count": measured["paragraph_count"],
        "queries": [
            {"id": item["id"], "query": item["query"], "before": item["before"]}
            for item in payload["target_queries"]
        ],
        "number_tokens": payload["number_tokens"],
        "link_urls": payload["link_urls"],
        "anchors": payload["anchors"],
    }


def build_output(facts: dict[str, Any]) -> dict[str, Any]:
    paragraphs = list(facts["paragraphs"])
    for index, extra in APPEND.items():
        paragraphs[index] = paragraphs[index] + extra
    body = "\n\n".join(paragraphs)
    texts = (TITLE, DESC, H1, body)
    coverage = []
    for item in facts["queries"]:
        coverage.append(
            {
                "query_id": item["id"],
                "before_hits": item["before"]["total"],
                "claimed_slots": _slots(texts, item["query"]),
            }
        )
    anchors = "；".join(facts["anchors"])
    summary = (
        f"{anchors}。修订围绕三点：标题前置主查询并保留原有选型意图，"
        "摘要把三类查询的意图一次说清，正文只补必要的一句模板说明，不改数字与链接。"
        "按此顺序改写，读者从标题就能判断页面是否对题，正文再承担解释职责。"
    )
    while count_chars(summary) < 130:
        summary += "全文保持克制语气，不写承诺与排名话术。"
    return {
        "title": TITLE,
        "meta_description": DESC,
        "h1": H1,
        "body": body,
        "before_facts": {
            "title_chars": facts["title_chars"],
            "description_chars": facts["description_chars"],
            "body_chars": facts["body_chars"],
            "paragraph_count": facts["paragraph_count"],
            "query_hits": {item["id"]: item["before"]["total"] for item in facts["queries"]},
            "number_tokens": list(facts["number_tokens"]),
            "link_urls": list(facts["link_urls"]),
        },
        "query_coverage": coverage,
        "change_log": [
            {
                "section": "title",
                "before": facts["title"],
                "after": TITLE,
                "reason": "标题前置主查询，同时保留原有选型意图",
                "query_ids": ["Q-01"],
            },
            {
                "section": "meta_description",
                "before": facts["description"],
                "after": DESC,
                "reason": "摘要补齐主查询与搭建、协作两类意图",
                "query_ids": ["Q-01", "Q-02", "Q-03"],
            },
            {
                "section": "h1",
                "before": facts["h1"],
                "after": H1,
                "reason": "H1 与标题分工，避免两处完全重复",
                "query_ids": ["Q-01"],
            },
            {
                "section": "body",
                "before": facts["paragraphs"][1],
                "after": paragraphs[1],
                "reason": "正文补一句默认模板说明，承接主查询",
                "query_ids": ["Q-01"],
            },
        ],
        "strategy_summary": summary,
        "checks": [
            "标题、摘要与 H1 三处都含主查询，未堆叠重复",
            "正文保留全部原稿数字与两条链接，未新增统计",
            "改动清单逐条给出原稿片段，可回滚核对",
        ],
        "risks": [
            "合成样例的查询来自演示清单，正式使用需替换为真实关键词与搜索量数据",
            "主查询前置可能改变点击意图，上线后需观察两周的停留与转化",
        ],
        "source_ids": ["SRC-01", "SRC-02"],
    }


def envelope(output: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": "chatcmpl-stub",
        "object": "chat.completion",
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": json.dumps(output, ensure_ascii=False)},
                "finish_reason": "stop",
            }
        ],
    }


class StubModel:
    """Local HTTP stub: one POST /chat/completions, builds a revision from facts."""

    def __init__(self) -> None:
        self.requests: list[dict[str, Any]] = []
        self.fail_status: int | None = None
        self.raw_content: str | None = None
        self.contents: list[str] = []
        self.delay = 0.0
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:  # noqa: N802
                length = int(self.headers.get("Content-Length", "0"))
                body = json.loads(self.rfile.read(length).decode("utf-8"))
                outer.requests.append(body)
                if outer.delay:
                    time.sleep(outer.delay)
                if outer.fail_status:
                    self.send_response(outer.fail_status)
                    self.end_headers()
                    self.wfile.write(b'{"error":"stub"}')
                    return
                try:
                    if outer.contents:
                        content = outer.contents.pop(0)
                    elif outer.raw_content is not None:
                        content = outer.raw_content
                    else:
                        payload = json.loads(body["messages"][-1]["content"])
                        if payload.get("target_queries"):
                            result = build_output(facts_from_payload(payload))
                        else:
                            result = {"ok": True, "note": "stub echo"}
                        content = json.dumps(result, ensure_ascii=False)
                except Exception as exc:  # noqa: BLE001 - stub must answer, never drop
                    data = json.dumps({"error": str(exc)}).encode("utf-8")
                    self.send_response(500)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                    return
                data = json.dumps(envelope(json.loads(content)), ensure_ascii=False).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, *_: Any) -> None:
                return None

        self.server = HTTPServer(("127.0.0.1", 0), Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)

    @property
    def base_url(self) -> str:
        host, port = self.server.server_address[:2]
        return f"http://{host}:{port}/v1"

    def __enter__(self) -> StubModel:
        self.thread.start()
        return self

    def __exit__(self, *_: object) -> None:
        self.server.shutdown()
        self.server.server_close()
