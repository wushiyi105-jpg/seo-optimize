# Changelog

## 0.3.0 - 2026-12-14

- 阶段 C：新增 `domain/tools.py` 7 个只读工具、`domain/plan.py` tool-or-final 协议与 `domain/agent.py` 运行时计划循环。
- 计划最多 5 步，final 前至少两个不同工具；工具观察带 SHA，确认时重放并重算终稿摘要。
- `domain/ai_settings.py` 支持 BYOK：接口、模型、Key 存本机 SQLite，Key 加密与掩码显示。
- Store 新增 `agent_plan / plan_sha256 / final_sha256`，旧库自动迁移；确认后锁存。
- Web 扩到 26 端点、8 页模板，桌面与手机 10 张截图；新增 Agent 证据脚本与 96 例测试。
- 新增 `docs/PAGES.md`、`docs/SELF_CHECK.md`，README 与能力边界同步到阶段 C。

## 0.2.0 - 2026-12-11

- 阶段 B：运行时模型接入 (`domain/model.py`)，单次 POST `/chat/completions`，无重试、显式失败。
- 硬事实层 (`domain/facts.py`)：字数、段落、查询命中、密度、数字 token、链接与五个锚点全部程序测算。
- 31 项门禁 (`domain/gate.py`)：覆盖回显、长度、覆盖槽位、密度、改动可追溯、合规与结构。
- 对照稿与发布块渲染 (`domain/render.py`)，SQLite 落库 (`domain/store.py`)。
- 编排 (`domain/engine.py`)：`run_report / apply_edits / confirm_report`，改稿重跑门禁，确认前复检哈希。
- CLI 8 命令与 Web 12 端点，两张模板，合成证据脚本与 19 步双版本 CI。
- 样例改为虚拟产品「青柚协作」帮助页，含 3 条目标查询、5 个数字 token、2 条链接。

## 0.1.0 - 2026-12-10

- 阶段 A 原创骨架、输入样例、契约测试与基础 CI。
