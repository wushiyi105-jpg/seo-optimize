# AI 能力边界

- 批次：`next40-20261210`
- 任务 ID：`next40-35-seo-optimize-20261210`
- 当前阶段：C（运行时模型 + 7 个只读工具 + 31 项程序门禁 + BYOK）
- 核心模型任务：结合页面与目标查询生成有依据的标题正文修订候选
- 正式产物：SEO修订对照稿

## 模型职责

模型在给定页面、目标查询与程序测算事实的范围内完成：
读取只读工具观察；改写标题、摘要、H1 与正文；逐条给出改动说明（原稿片段、修订后文本、理由、关联查询）；
声明每条查询在原稿中的命中数与修订后覆盖的位置数；写 2–4 条自检与 2–3 条风险。

模型输出必须先通过 schema 校验（`domain/model.parse_output`），再经 31 项门禁（`domain/gate.run_gates`），
任一失败整份退回，不写入正式对象。

## 四项能力

| 能力 | 在本产品中的位置 | 输入 | 输出 |
| --- | --- | --- | --- |
| 判断 | Agent final 前 | 页面四段、目标查询、工具观察 | 是否足够写稿、终稿是否过 31 门禁 |
| 解释 | 详情页与计划 trace | 工具结果、门禁 note、改动清单 | 每条改动原因、逐项校验结论、风险 |
| 生成 | `final.output` | 硬事实 + 工具观察 | 标题、摘要、H1、正文、8 节对照稿、发布块 |
| 规划 | `domain/plan.py` | tool-or-final 协议 + 当前 trace | 下一步查哪个工具，或提交终稿 |

## 7 个只读工具

`seo_overview`、`query_detail`、`section_detail`、`coverage_detail`、`number_detail`、`link_detail`、`revision_candidates`。
全部无副作用，参数白名单，返回 `observation` 与 `observation_sha256`；确认时逐项重放并比对摘要。

## 规划协议

- 每步只输出一个 JSON；`action` 只能为 `tool` 或 `final`。
- `tool` 必须带 `tool`、`args`、`reason`；`final` 必须带 `output`、`reason`。
- 最多 5 步；final 前必须成功调用至少两个不同工具；final 的 output 必须过 31 项门禁。
- 工具失败会记录失败步骤并允许模型改选；超过 5 步未 final 直接终止。
- 确认时重放所有成功工具观察，并重算终稿摘要；任一不符拒绝确认。

## 规则职责

`domain/facts.py` 负责全部可复算事实，模型不得改写：

- 字数：汉字逐字 + 英数 token 计 1，标点与空白不计；
- 段落数：按空行切分；
- 查询命中：子串计数，分标题/摘要/H1/正文四个位置，并给出总命中与覆盖位置数；
- 密度：正文命中数 × 查询字数 ÷ 正文字数，上限 3%；
- 数字 token 与链接：抽取去重，必须原样保留在修订后正文；
- 锚点：五条固定句子，策略说明必须逐字包含。

## 门禁分组（31 项）

- G1-1…G1-7：原稿硬事实回显，模型回显值与程序测算逐项相等；
- G2-1…G2-5：标题、摘要、H1 的长度、主查询覆盖、极限词与互不重复；
- G3-1…G3-4：正文长度区间、段落数、数字保留、链接保留；
- G4-1…G4-5：覆盖表完整性、原稿命中回显、声明槽位与实测一致、每查询至少两位、正文密度；
- G5-1…G5-4：改动条数、原稿片段可追溯、关联查询合法、理由长度；
- G6-1…G6-4：策略说明长度与五锚点、自检风险条数、极限词与承诺话术、来源引用；
- G7-1…G7-2：对照稿八节齐全、改动表行数与改动条数一致。

## 明确失败

- 无 `SEO_OPTIMIZE_MODEL_BASE_URL/_API_KEY/_NAME` → `ModelConfigError`，CLI 退出码 3，Web 503；
- 超时 → `ModelTimeoutError`，退出码 4，Web 504；
- 非 JSON 或缺字段或字段类型错 → `ModelOutputError`，退出码 5，Web 422；
- 门禁失败 → `GateFailure`，附逐项 note，退出码 5，Web 422；
- 计划违规 → `PlanError` / `PlanStepLimitError`，Web 422；
- 改稿越界 → `EditRejectedError`，退出码 6；
- 已确认再改、报告被外部篡改、工具重放失败 → 409。

## BYOK

`domain/ai_settings.py` 把接口地址、模型名与 Key 存本机 SQLite；Key 使用固定密钥异或 + Base64 编码，
页面只显示末四位。保存配置不发起请求，用户主动“测一次连通”或运行 Agent 才使用该 Key。
`/settings` 只返回掩码；日志、报告、导出物不写完整 Key。

## 当前证据

- 合成 Agent 运行：4 次 HTTP、4 步计划、3 个只读工具、31/31 门禁、确认重放通过；
- 确定性：同一输入两次运行 `report_id` 与对照稿 SHA256 一致；
- 失败模式：final 前无工具、只用 1 个工具、终稿摘要篡改分别触发 PlanError / PlanError / AgentTamperError；
- 证据脚本 `scripts/agent_evidence.py`；CI 双版本复核同一组断言，并保留 junit / synthetic / sheet / agent 四类 artifact。
- 真实模型效果待用户接入自己的模型验证；合成通过只证明协议与业务集成。
