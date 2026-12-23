# Part 2 大模型与 Agent 的演进

> 从 LLM 架构路线编年史到 MCP/A2A 协议诞生——建立 2026 年 LLM 与 Agent 世界的地图。

## 章节

| 章 | 标题 | 字数 | 阅读时长 |
|---|---|---|---|
| [Ch6](ch06-llm家族编年史.md) | LLM 家族编年史 | ~8.3k | 24 分钟 |
| [Ch7](ch07-现代llm关键变体.md) | 现代 LLM 的关键变体 | ~7.0k | 20 分钟 |
| [Ch8](ch08-agent五十年演进.md) | Agent 五十年演进 | ~6.6k | 19 分钟 |
| [Ch9](ch09-协议层mcp与a2a.md) | 协议层的诞生：MCP 与 A2A | ~7.7k | 22 分钟 |
| [Ch10](ch10-从模型到agent.md) | 从模型到 Agent：必备的工程组件 | ~6.2k | 18 分钟 |

> 字数为中文正文口径（`wc -m` ÷ 2），阅读时长按每分钟 350 字估算（按有基础读者）。全 Part 约 3.6 万字、1.7 小时；零基础首次阅读建议按 2–3 倍时间预留，看不懂的电脑词先查附录 A 术语表（A.0）和读前须知。

## 一句话简介

Part 1 讲了"LLM 是怎么训练出来的"，Part 2 讲"这一路是怎么走过来的"：LLM 路线与关键阶段的演变、Agent 的 50 年思想积淀、以及 2024 年起为何突然冒出 MCP / A2A 协议。读完你能在脑中画出一张 2026 年 LLM 与 Agent 世界的地图。

## 配套代码

见 [`code/part-2/`](../code/part-2/)——五份可直接运行的 demo（`# runnable: yes`），覆盖 Ch6–Ch10：`llm_evolution_demo.py`（LLM 演进）、`modern_variants_demo.py`（现代变体组件）、`agent_history_demo.py`（Agent 五十年演进）、`protocol_roles_demo.py`（MCP/A2A 角色）、`react_loop.py`（最小 ReAct 循环）。在仓库根目录运行 `python3 code/part-2/文件名.py`；依赖与预期输出见该目录 README。
