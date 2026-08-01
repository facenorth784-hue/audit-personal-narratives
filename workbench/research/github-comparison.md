# GitHub 对标研究与实现映射

状态：`ENGINEERING_BASELINE_INPUT`

本文件记录产品所有者提供的 GitHub 对标研究。它是工程方案的外部参考，不替代当前 Skill 的产品契约、安全规则和用户主权边界。

## 对标项目

| 项目 | 可借鉴能力 | 当前采用方式 | 当前不采用 | 不采用原因 |
| --- | --- | --- | --- | --- |
| [Memex](https://github.com/memex-lab/memex) | 本地优先、SQLite/文件系统、事件驱动、任务恢复、Agent 权限边界 | 当前先使用 JSONL 审计源、pending recovery 和 host adapter | companion、自动评论、角色记忆 | 可能形成替代性关系；洞察缺少证据约束 |
| [Khoj](https://github.com/khoj-ai/khoj) | 自托管、文档检索、多入口、Agent/模型适配 | 当前使用确定性 Reference 路由和可插拔 PASS callbacks | 默认 RAG 上下文和多入口应用 | 检索结果不能直接成为事件证据；当前仍是 Skill 阶段 |
| [Logseq](https://github.com/logseq/logseq) | 文件主权、Markdown/Org、时间线、反向链接、可迁移数据 | 当前使用本地账本和可回放记录；SQLite/graph 暂缓 | DB graph、RTC、复杂插件生态 | 需要独立产品与迁移决策；相关实现仍有成熟度风险 |
| [Mem0](https://github.com/mem0ai/mem0) | 长期记忆、去重、实体链接、混合检索、时间推理 | 当前使用 evidence/revision/replay 的可追溯记录 | 直接把 memory 当判断证据 | “记住”不等于“支持判断”；会削弱用户争议权 |
| [LangGraph](https://github.com/langchain-ai/langgraph) | 显式状态图、checkpoint、durable execution、人工介入 | 当前由标准库 host adapter、ledger pending 和 state hash 实现核心边界 | 立即引入框架依赖 | 当前运行图规模有限，标准库实现更易审计 |
| [Gnothi](https://github.com/ocdevel/gnothi) | AI 自我发现日记的产品形态启发 | 只作为产品形态参考 | 作为技术底座 | 项目维护状态不适合作为当前底座 |

## 当前实现对应关系

| 当前代码 | 对标启发 | 本地契约来源 | 结论 |
| --- | --- | --- | --- |
| `scripts/ledger_runtime.py` | Memex/Logseq 的本地持久化；LangGraph 的 checkpoint 思路 | `references/runtime-contract.md` | 保留 JSONL 审计源和原子 state，不引入数据库 |
| `scripts/host_runtime.py` | LangGraph 的显式两阶段编排 | `SKILL.md` PASS_ONE/LOCAL_COMMIT/PASS_TWO | 继续使用 callback，不绑定模型厂商 |
| `scripts/load_planner.py` | Khoj/Mem0 的检索分层启发 | `references/reference-routing.md` | 检索只负责候选加载，不裁决证据 |
| `scripts/developer_runtime.py` | 长期复盘和可恢复工作流启发 | `references/developer-mode.md` | 只生成候选和历史，不自动晋级 |
| `workbench/test-runs/` | 本地优先和可回放运行轨迹 | `references/testing-protocol.md` | 测试失败保留，不覆盖历史 |

## 暂缓到产品讨论的能力

- SQLite 物化查询层、graph/backlink 和同步。
- Khoj 式 Web/Obsidian/移动端多入口。
- Mem0 式长期记忆抽取、混合召回和跨议题候选记忆。
- LangGraph 依赖替换当前标准库编排器。
- 独立 App、伴侣人格、自动评论和关系记忆。

以上能力需要单独讨论数据主权、隐私、跨议题边界、迁移、可回滚和产品体验，不在本轮工程修改范围内。
