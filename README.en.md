# SEO 优化

GEO/SEO 双向. This repository is an independent task tool for the "内容/创作" domain, not a generic chat wrapper.

## Stage

Stage A: original repository skeleton. The runtime model path is not implemented yet. The CLI and Web entry points currently validate input, summarize deterministic facts, and emit a `model_pending` draft only. Stage B will add the real model call, confirmation, persistence, and export.

## Core model task

> 结合页面与目标查询生成有依据的标题正文修订候选

Formal artifact: SEO修订对照稿

The model performs semantic judgement, evidence selection, attribution, routing, or generation. Amounts, ratios, thresholds, and eligibility are computed by code first and cannot be rewritten by the model. Missing model configuration, timeouts, invalid output, and unknown references keep an explicit failure state; they never fabricate success.

## Quick start

```bash
python -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
python -m seo_optimize intake --input examples/seo-optimize-case.json --out draft.json
uvicorn seo_optimize.iface.web:app --reload
```

## Author

Luo Zhizhi · GitHub @wushiyi105-jpg · 15071889700
