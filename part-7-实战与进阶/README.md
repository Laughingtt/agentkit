# Part 7 实战与进阶

> 从"读得懂、说得出"到"做得出、跑得住、查得清"——把前六个 Part 的知识装进一个能运行、能部署、能调试的 Agent。

## 一句话简介

前六个 Part 回答"Agent 是什么、由什么组成、怎么造、怎么管住"；Part 7 回答最后一个问题：**把它真正做出来、跑起来、查明白**。这里有一条完整的实战路线：先看部署与运行可靠性（Ch35），再把前文零件组装成一个能改代码的 mini coding agent（Ch36），然后学会用 trace 和最小复现调试 Agent（Ch37）；后面接着补上提示词与结构化输出设计（Ch38）、Agent 级评测与基准（Ch39）、coding agent 产品对照（Ch40）、浏览器/Computer-use Agent（Ch41）以及后训练与微调选读（Ch42）。

## 章节

| 章 | 标题 | 一句话简介 |
|---|---|---|
| [Ch35](ch35-部署与运行可靠性.md) | 部署与运行可靠性：从 harness 到 runtime | 崩溃能续、重复不乱、出事能查、随时能停；对照 Deep Agents 官方能力理解 runtime 的每一格。 |
| [Ch36](ch36-mini-coding-agent综合项目.md) | mini coding agent 综合项目：从零组装一个能改代码的 Agent | 按"工具契约 → 主循环 → 权限沙箱 → 压缩会话 → hooks/trace → 测试评测"组装配套项目。 |
| [Ch37](ch37-调试agent从trace到最小复现.md) | 调试 Agent：从 trace 到最小复现 | 用 trace 定位循环、错误被吞和状态污染，再做最小复现与回归用例。 |
| [Ch38](ch38-指令提示词与结构化输出设计.md) | 指令、提示词与结构化输出设计 | 系统提示、工具描述、JSON Schema 与校验修复；配套 `structured_output_demo.py`。 |
| [Ch39](ch39-agent级评测与基准.md) | Agent 级评测与基准 | 不只看单轮答案分，还要测轨迹、工具、成本、恢复；配套 `agent_eval_demo.py`。 |
| [Ch40](ch40-coding-agent设计与产品对照.md) | Coding Agent 设计与主流产品对照 | 以 Claude Code、Pi、Codex CLI 等为参照，提炼框架无关的设计要素。 |
| [Ch41](ch41-浏览器与computer-use-agent.md) | 浏览器与 Computer-use Agent | 从调用 API 到操作界面：看 → 想 → 点 → 验，以及安全与可撤销；配套 `computer_use_demo.py`。 |
| [Ch42](ch42-agent后训练与微调选读.md) | Agent 后训练与微调选读 | 什么时候该改提示词/检索，什么时候才值得微调；轨迹数据、偏好优化与奖励设计。 |

> Part 7 的章节、配套 demo 与综合项目均已完成，可直接按各章命令运行。

## 配套代码

- [`code/part-7/`](../code/part-7/)：与各章对应的离线 demo
  - [`reliability_demo.py`](../code/part-7/reliability_demo.py)——Ch35：失败重试、幂等、checkpoint 恢复、限流与预算
  - [`debug_lab_demo.py`](../code/part-7/debug_lab_demo.py)——Ch37：故意出错的玩具 Agent，按轮修复并跑回归检查
  - [`structured_output_demo.py`](../code/part-7/structured_output_demo.py)——Ch38：结构化输出校验与修复重试
  - [`agent_eval_demo.py`](../code/part-7/agent_eval_demo.py)——Ch39：多任务 Agent 级评测指标汇总
  - [`computer_use_demo.py`](../code/part-7/computer_use_demo.py)——Ch41：离线网页状态机的"看 → 想 → 做 → 验"与支付拦截
- [`code/mini-coding-agent/`](../code/mini-coding-agent/)：Ch36 的综合项目（独立目录、独立 README、默认离线可跑，真实 API 为可选分支，示例模型名统一写 `deepseek-flash`）
- 详细文件清单、依赖与预期输出见 [`code/part-7/README.md`](../code/part-7/README.md)

## 与其他 Part 的关系

| 来源 | 在 Part 7 里被用在哪 |
|---|---|
| Part 4 Harness 工程（Ch17–Ch22） | Ch35 讲清 harness 与 runtime 的分工；Ch36 的权限、沙箱、上下文压缩、会话树、hooks 都是 Part 4 的落地版 |
| Part 5 Agent 功能实现（Ch23–Ch28） | Ch36 的工具契约、代码执行、协议接入；Ch38 的工具描述设计；Ch41 的界面操作 |
| Part 6 工业落地（Ch29–Ch34） | Ch35 的可观测性与发布回滚、Ch37 的 trace、Ch39 的评测体系都建立在此基础上 |
| Part 3 Agent 原理（Ch11–Ch16） | Ch37 的常见故障对应认知架构、记忆与多 Agent 协作里的典型失效；Ch42 的选读往后延伸到训练阶段 |

一句话读法：**Part 4–6 教你每一层为什么这样设计，Part 7 让你按顺序把它装起来，再学会在它坏掉时把它救回来。**

## 学习路线建议

1. **先修地基**：如果还不清楚 harness、权限、上下文压缩、trace 是什么，先回看 Part 4 Ch17、Ch20、Ch21 和 Part 6 Ch29。
2. **主线一（推荐按顺序）**：Ch35 运行时可靠性 → Ch36 mini coding agent 项目 → Ch37 调试与回归。三章连起来就是一次完整的"设计 → 组装 → 排障"闭环，配套代码都能直接运行。
3. **主线二（偏设计与评测）**：Ch38 提示词与结构化输出 → Ch39 Agent 级评测 → Ch40 产品设计对照 → Ch41 浏览器/Computer-use → Ch42 后训练选读。
4. **动手优先**：每章先跑配套 demo、看预期输出，再回头读正文里对应的解释；`debug_lab_demo.py` 特别适合反复开关修复项当练习题。
5. **上线之前**：Ch36 的 mini coding agent 是训练场，不是生产沙箱；真要上线，请按 Ch35 的检查单补齐持久化、隔离、审批、监控、灰度与故障演练。

## 边界（设计约定）

- 讲通用要素，不写成某一款框架或产品的使用教程；Ch35 的 Deep Agents 只做能力维度对照，具体接口与版本以官方文档为准。
- 示例模型名统一写 `deepseek-flash`，不写具体模型版本；所有 demo 默认离线、确定性、纯标准库优先。
- 不编造精确 API、版本号或统计数据；随时间变化的信息标注"截至写作时"并以官方来源为准。