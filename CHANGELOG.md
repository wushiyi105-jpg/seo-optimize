# Changelog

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
