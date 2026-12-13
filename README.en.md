# SEO 优化

Give the runtime model a live page plus target queries, and get back a title, meta description, H1 and body
revision that can be checked item by item. This repository is an independent task tool for the
"content and creation" domain, not a generic chat wrapper.

## Stage

Stage C is complete: the model reads via seven read-only tools, follows a tool-or-final protocol for at most
five steps, and only then submits a final revision. 31 program-side gates guard the result; confirmation
replays tool observations and the final digest. BYOK settings stay in a local SQLite database.

- Measured facts (characters, paragraphs, query hits, numbers, links) are computed by code; the model may only
  read or echo them back, never rewrite them.
- The model produces title, meta description, H1, body and a change log; any hard limit violation rejects the whole run.
- Missing model configuration, timeouts, invalid output and gate failures keep an explicit failure state.
- Eight Web pages: home, workbench, revision library, intake, agent, detail, BYOK, boundaries.

## Core model task

> Turn a page and its target queries into a grounded title/body revision candidate

Formal artifact: an SEO revision comparison sheet with eight sections.

## Seven read-only tools

`seo_overview`, `query_detail`, `section_detail`, `coverage_detail`, `number_detail`, `link_detail`,
`revision_candidates`. The protocol allows `tool` or `final` only; final needs at least two distinct tools
and at most five decisions. Tool arguments are whitelisted.

## Measured facts

| Item | How it is computed | Gate |
| --- | --- | --- |
| Character count | CJK chars plus latin/number tokens, punctuation ignored | title 8–30, description 60–120, H1 6–40 |
| Body length | same counter | 60%–160% of the original |
| Paragraphs | split on blank lines | 3–12 |
| Query hits | substring count across title/description/H1/body | at least 2 slots per query, at most 2 hits per slot |
| Density | body hits × query length ÷ body length | ≤ 3% |
| Numbers | digit tokens and percentages, deduplicated | every original token must survive |
| Links | http(s) URLs, deduplicated | every original URL must survive |

## Quick start

```bash
python -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
python -m seo_optimize run --input examples/seo-optimize-case.json
uvicorn seo_optimize.iface.web:app --reload
```

UI demo data (synthetic, no real model call):

```bash
SEO_OPTIMIZE_DB=build/demo.sqlite3 python scripts/seed_ui.py
```

Model settings come from `SEO_OPTIMIZE_MODEL_BASE_URL`, `_API_KEY`, `_NAME`, `_TIMEOUT`; storage uses
`SEO_OPTIMIZE_DB`. Tests and CI only use a synthetic OpenAI-compatible endpoint, never a real key.
Agent evidence: four synthetic HTTP calls, four planning steps, three read-only tools, 31/31 gates, replay pass.

## Author

Alistair Monroe · GitHub @wushiyi105-jpg · ValterRandy@outlook.com
