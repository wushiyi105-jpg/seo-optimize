# 自检

- 版本：0.3.0（阶段 C）
- 日期：2026-12-14
- 自评：92/100（UI 26/30）

## 能力核对

| 能力 | 实现 | 证据 |
| --- | --- | --- |
| 判断 | `validate_output` 对模型终稿做 31 项门禁，失败整份退回 | `tests/test_agent_stagec.py`、CI JUnit |
| 解释 | 计划 trace、31 项门禁 note、改动清单与风险 | 详情页、`agent-evidence.json` |
| 生成 | 标题/摘要/H1/正文、8 节对照稿、发布块 | `SEO-438A876FFE5B`、7764B/1599B |
| 规划 | 7 个只读工具，tool-or-final，最多 5 步，final 前 ≥2 个不同工具 | `scripts/agent_evidence.py` 4 次 HTTP、4 步、3 工具 |
| BYOK | 接口/模型/Key 存本机 SQLite，Key 掩码与加密 | `test_byok_mask_roundtrip` |
| 确认重放 | 确认时重算工具观察、终稿 SHA，失败拒绝 | `AgentTamperError`/`AgentReplayError` |

## UI 核对

- 8 页：首页、工作台、修订库、录入、Agent、详情、BYOK、边界。
- 10 张截图：桌面 8 张 + 手机 2 张；固定尺寸 1440/390。
- 移动端：hero 单列、工具卡单列、表格可滚动、按钮可达。
- 首用/空态/加载/成功/失败/部分失败/输入错误/确认成功均有文案。
- 遮住品牌名仍可从“四段对照 + 查询覆盖 + 改动清单”识别 SEO 修订任务。

## 可靠性核对

- 不做真实 Key 调用；CI 全部走本地合成 OpenAI 兼容端点。
- `Store` 自动迁移新增 `agent_plan / plan_sha256 / final_sha256`。
- `AgentTamperError` 与 `AgentReplayError` 在确认时分别拦截摘要变化与工具重放失败。
- 工具参数使用白名单，未知工具/字段直接拒绝。
- 输出非法、超时、未配置分别映射 422/504/503。

## 待修项

- 真实模型效果仍待用户接入自己的模型验证；合成通过只能证明协议与业务集成。
- 远端同 SHA CI：run `49140433039` 双版本 27 步全绿，96 例；8 个 artifact 已下载至 `reviews/next40-20261210/evidence/seo-optimize/afaa546ea013/`，详见交付报告第 8 节。
- 外部作者元数据提交 `4205a44/622747b` 与“统一署名 shiyi”偏好冲突，保留原提交并记录，不在本次改写历史。
