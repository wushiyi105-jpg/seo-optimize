# SEO 优化

把现有页面和目标查询交给运行时模型，产出可逐项核对的标题、摘要、H1 与正文修订候选。
本仓是「内容/创作」场景的独立任务工具，不做通用聊天壳。

## 当前阶段

阶段 B 已完成：模型真实参与核心任务，31 项程序门禁把关，改稿与确认落库，CLI 与 Web 均可独立接任务、执行、返回结果。

- 硬事实（字数、段落数、查询命中、数字、链接）由程序测算，模型只能回显，不能改写。
- 模型只产出标题、摘要、H1、正文和改动说明；任一硬指标越界整份退回。
- 无模型配置、超时、非法输出、门禁失败都有明确失败状态，不伪造成功。

## 核心模型任务

> 结合页面与目标查询生成有依据的标题正文修订候选

正式产物：SEO修订对照稿（8 节，含原稿/修订后对照、查询覆盖表、改动清单与门禁结果）。

## 硬事实口径

| 项目 | 计算方式 | 门禁 |
| --- | --- | --- |
| 字数 | 汉字逐字 + 英数 token 计 1，标点与空白不计 | 标题 8–30、摘要 60–120、H1 6–40 |
| 正文字数 | 同上 | 原稿字数的 60%–160% |
| 段落数 | 按空行切分 | 3–12 段 |
| 查询命中 | 子串计数，分标题/摘要/H1/正文四个位置 | 每条查询至少覆盖 2 个位置，同位置不超过 2 次 |
| 密度 | 正文命中数 × 查询字数 ÷ 正文字数 | ≤ 3% |
| 数字 | 数字与百分号抽取并去重 | 原稿每个 token 必须保留 |
| 链接 | http/https URL 抽取并去重 | 原稿每条 URL 必须保留 |

## 快速开始

```bash
python -m venv .venv
. .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e ".[dev]"

python -m seo_optimize intake --input examples/seo-optimize-case.json --out draft.json
python -m seo_optimize run --input examples/seo-optimize-case.json
python -m seo_optimize show SEO-XXXXXXXXXXXX
python -m seo_optimize export SEO-XXXXXXXXXXXX --out sheet.md --format md
python -m seo_optimize revise SEO-XXXXXXXXXXXX --edits edits.json
python -m seo_optimize confirm SEO-XXXXXXXXXXXX
python -m seo_optimize history --limit 5
python -m seo_optimize doctor

uvicorn seo_optimize.iface.web:app --reload
```

模型环境变量（`.env.example` 只列名，不填真值）：

```bash
SEO_OPTIMIZE_MODEL_BASE_URL=https://api.example.invalid/v1
SEO_OPTIMIZE_MODEL_NAME=example-model
SEO_OPTIMIZE_MODEL_API_KEY=
SEO_OPTIMIZE_MODEL_TIMEOUT=30
SEO_OPTIMIZE_DB=build/seo-optimize.sqlite3
SEO_OPTIMIZE_SYNTHETIC_EVIDENCE=
```

## 接口

CLI 8 个命令：`intake / run / show / export / revise / confirm / history / doctor`。
退出码：2 输入无效、3 模型未配置、4 超时、5 门禁或输出非法、6 改稿被拒、7 找不到、8 已确认或篡改。

Web 12 个端点：`GET /`、`POST /intake`、`GET /reports`、`POST /reports`、`GET /reports/{id}`、
`GET /page`、`GET /revision/{id}`、`GET /coverage/{id}`、`POST /edits`、`POST /confirm`、
`GET /sample`、`GET /healthz`。

## 输入样例

`examples/seo-optimize-case.json` 是合成样例：虚拟产品「青柚协作」的帮助页，3 条目标查询、5 个数字 token、2 条链接。
它只用于演示与回归，不代表真实站点或真实业务数据。

## 目录

```text
seo_optimize/
  domain/       spec / facts / model / gate / render / store / engine
  iface/        Typer CLI / FastAPI Web
  templates/    首页与对照页
examples/       合成输入
scripts/        CI 合成证据
docs/           商用标准、AI 能力边界、构建状态
tests/          契约 / 事实 / 模型 / 门禁 / 流程测试
```

## 开发边界

- Python 3.10+；测试只走合成 OpenAI 兼容端点，不使用真实 Key。
- 阶段 B 的证据由 `scripts/ci_evidence.py` 产出：一次合成 HTTP、31/31 门禁、确定性复跑、失败模式。
- 商用标准见 `docs/PRODUCT_STANDARD.md`，能力边界见 `docs/AI_CAPABILITIES.md`。

## 作者

Alistair Monroe · GitHub @wushiyi105-jpg · ValterRandy@outlook.com
