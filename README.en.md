# SEO 优化

Give the runtime model a live page plus target queries, and get back a title, meta description, H1 and body
revision that can be checked item by item. This repository is an independent task tool for the
"content and creation" domain, not a generic chat wrapper.

## Stage

Stage B is complete: the runtime model does the real core work, 31 program-side gates guard the result,
edits and confirmation are persisted, and both the CLI and the Web app accept a task, run it and return a result.

- Measured facts (characters, paragraphs, query hits, numbers, links) are computed by code; the model may only
  echo them back, never rewrite them.
- The model produces title, meta description, H1, body and a change log; any hard limit violation rejects the whole run.
- Missing model configuration, timeouts, invalid output and gate failures keep an explicit failure state.

## Core model task

> Turn a page and its target queries into a grounded title/body revision candidate

Formal artifact: an SEO revision comparison sheet with eight sections.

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

Model settings come from `SEO_OPTIMIZE_MODEL_BASE_URL`, `_API_KEY`, `_NAME`, `_TIMEOUT`; storage uses
`SEO_OPTIMIZE_DB`. Tests and CI only use a synthetic OpenAI-compatible endpoint, never a real key.

## Author

Alistair Monroe · GitHub @wushiyi105-jpg · ValterRandy@outlook.com
