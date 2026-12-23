# 《Agent原理及实践》内容补充与图片化计划

> 日期：2026-12-23
> 依据：新读者价值/缺口评估报告（`.superpowers/sdd/reader-value-gap-review-2026-12-23.md`）与用户最新要求
> 目标读者：从未接触 AI/Agent/ML/算法的初中生水平读者
> 约束：保持现有 Ch1–Ch34 编号与链接不变；示例模型统一写 `deepseek-flash`；所有 demo 默认可离线运行，真实 API 为可选分支；不写具体产品模型版本。

## 一、总体方案

现有 6 个 Part 保持不动，**在 Part 6 之后新增 Part 7「实战、工程化与进阶」**（建议 Ch35–Ch42），把“能读能懂”推进到“能做成、能上线、能调试、能评估”。这样不破坏 Ch1–Ch34 的章号、交叉引用和已有读者阅读路径。

- Part 1–6：继续作为主线，补少量新小节、练习、图、真实案例和跨章链接；
- Part 7：新增 8 章，作为实战与进阶路线；
- `code/mini-coding-agent/`：新增完整的 mini coding agent 示例项目；
- `assets/images/`：新增 12–16 张统一风格的可视化插画/信息图；
- `appendix-*.md` / `docs/`：术语表、速查卡、练习答案、错误更正与更新说明。

## 二、新增 Part 7：实战、工程化与进阶（Ch35–Ch42）

### Ch35 部署与运行可靠性：从 harness 到 runtime

> 结合 Deep Agents 框架能力讲解；写作前先核对 LangChain Deep Agents 2026 官方文档与版本。

- 35.1 harness 与 runtime 的区别：循环 vs 让循环跨崩溃、跨部署继续跑
- 35.2 持久化执行与恢复：checkpoint、任务状态、长任务、队列、幂等键、重试与退避
- 35.3 执行环境与文件系统后端：虚拟文件系统、沙箱、资源限制、网络/凭据边界
- 35.4 记忆的作用域与持久化：会话/用户/租户隔离，长期记忆的写入、清理与治理
- 35.5 人在环路（HITL）：中断、恢复、审批、接管与拒绝路径
- 35.6 可观测性与运行指标：trace、指标、日志、成本、错误分类
- 35.7 发布与回滚：版本、灰度、开关、兼容迁移、故障演练
- 35.8 Deep Agents 框架能力对照：planning/todos、虚拟文件系统与 backends、subagents、memory/skills、middleware、managed/self-hosted、HITL、observability
- 35.9 一个本地可运行的可靠性 demo：`code/part-7/reliability_demo.py`（失败重试、幂等、checkpoint 恢复）
- 35.10 本章小结、参考与练习

### Ch36 mini coding agent 综合项目：从零组装一个能改代码的 Agent

> 配套项目：`code/mini-coding-agent/`（新建目录，离线 mock 模型可直接跑；配置 API key 后可接真实兼容接口，默认示例模型 `deepseek-flash`）

- 36.1 项目目标与能力边界：能读仓库、改文件、跑命令、恢复会话、记录 trace
- 36.2 项目架构图：CLI / 主循环 / 模型适配层 / 工具层 / 权限 / 沙箱 / 会话 / 上下文压缩 / hooks / trace / 评测
- 36.3 第一步：工具契约与工作区
- 36.4 第二步：Agent 主循环与工具结果回填
- 36.5 第三步：权限、审批与沙箱边界
- 36.6 第四步：上下文压缩与 JSONL 会话树
- 36.7 第五步：hooks、trace 与可观测性
- 36.8 第六步：加一个测试与评测闭环
- 36.9 可选：接真实模型 API（配置项、错误处理、成本记录）
- 36.10 分阶段练习与验收清单

### Ch37 调试 Agent：从 trace 到最小复现

- 37.1 为什么 Agent 的 bug 难查：随机性、长链路、外部工具、状态污染
- 37.2 先看 trace 再猜：读事件、时间线、token、工具参数与返回值
- 37.3 最小复现：固定输入/模型/工具桩/随机种子
- 37.4 二分法与变量隔离：模型、提示词、工具、记忆、上下文
- 37.5 常见故障清单：循环不结束、工具调用错、上下文溢出、权限误拦、死循环、幻觉链
- 37.6 Debug Lab：`code/part-7/debug_lab_demo.py`（故意出错的迷你 Agent + 修复对照）
- 37.7 把修复变成回归用例

### Ch38 指令、提示词与结构化输出设计

- 38.1 系统提示、用户提示、工具描述各自管什么
- 38.2 好提示词的检查清单：任务、约束、例子、输出格式、失败处理
- 38.3 结构化输出：JSON Schema、枚举、必填/可选、校验与修复
- 38.4 工具描述就是接口文档：何时用、何时不用、参数说明
- 38.5 提示词版本化与 A/B 评测
- 38.6 用 `deepseek-flash` 写的离线可运行示例：`code/part-7/structured_output_demo.py`
- 38.7 常见坑与小结

### Ch39 Agent 级评测与基准

- 39.1 为什么单轮答案打分不够：Agent 要测轨迹、工具、成本、恢复
- 39.2 基准地图：SWE-bench、GAIA、WebArena、OSWorld、τ-bench 等（只讲测什么与局限，不写版本排名）
- 39.3 指标：任务成功率、pass@k、步数、工具错误率、成本、延迟、恢复率
- 39.4 评测环境：固定工具桩、隔离沙箱、可复现、可重放
- 39.5 私有评测集与线上失败回流
- 39.6 离线/在线评测与 LLM-as-judge 的关系
- 39.7 一个端到端评测 demo：`code/part-7/agent_eval_demo.py`
- 39.8 小结

### Ch40 Coding Agent 设计与主流产品对照

> 以 Claude Code、Pi、Codex CLI、OpenCode、Goose 等作为设计参照，不写具体模型版本。

- 40.1 一个 coding agent 的完整循环：读 → 改 → 跑 → 验 → 记录
- 40.2 文件编辑格式与 diff 审核
- 40.3 仓库检索：grep/find/符号/文件地图
- 40.4 git、worktree、检查点与回滚
- 40.5 技能、指令与渐进披露
- 40.6 plan mode、审批、权限 UX 与人类中断
- 40.7 无头模式、RPC、SDK 与嵌入式调用
- 40.8 产品设计对照表：各产品选择了什么、放弃了什么（框架无关的要素）
- 40.9 框架/SDK 生态选型地图：LangGraph、Deep Agents、Claude Agent SDK、Pi、OpenAI Agents SDK 等（能力维度对照，不做教程）
- 40.10 小结与练习

### Ch41 浏览器与 Computer-use Agent

- 41.1 从调用 API 到操作界面：为什么需要浏览器/桌面 Agent
- 41.2 观测与动作：截图/DOM/控件树/坐标点击/键盘输入
- 41.3 循环控制：看 → 想 → 点 → 验
- 41.4 安全与可撤销：登录态、支付、隐私、人机确认
- 41.5 离线模拟 demo：`code/part-7/computer_use_demo.py`（模拟网页状态机，不真实联网）
- 41.6 失败模式与评测
- 41.7 小结

### Ch42 Agent 后训练与微调选读

- 42.1 什么时候该改提示词/检索，什么时候才该微调
- 42.2 轨迹数据、SFT、偏好优化与可验证奖励强化学习（RLVR/GRPO 等）
- 42.3 环境与奖励设计，奖励黑客（reward hacking）
- 42.4 评测驱动的迭代闭环
- 42.5 小模型/本地模型与成本取舍
- 42.6 小结（标“选读 / 进阶”）

## 三、现有章节的补丁计划

| 位置 | 补什么 |
|---|---|
| `README.md`、`part-0-读前须知/README.md`、Ch1 §1.0 | 知识树加入 Part 7（Ch35–42）；增加按读者类型的阅读路线 |
| Ch17 / Ch21 | 投递接口与人在环路 UX 的小节；与 Deep Agents / Ch35 的 HITL 对接 |
| Ch18 / Ch19 / Ch27 | 补 MCP/A2A 生产化安全：OAuth、tool poisoning、恶意 server/供应链；补一个“生产检查单” |
| Ch28 | 末尾明确衔接“下一步：Part 7 的 mini coding agent 项目” |
| Ch30 | 增加指向 Ch39 的 Agent 级评测链接 |
| Ch34 | 全书知识地图与“六个 Part”表述更新为七个 Part；链接 Part 7 |
| 全书每章 | 加“3 问自测 + 1 个动手题”，答案与验收放附录；统一字数/时长口径 |
| `part-1`–`part-6` | 适度压缩文字、增加图与速查卡；把次要细节标选读或放附录 |
| `code/part-1`–`code/part-6` | 统一 README 的环境/安装/常见错误说明；为可接真实 API 的模块增加可选 `--live` 分支（默认仍离线） |

## 四、`code/mini-coding-agent/` 目录设计

```text
code/mini-coding-agent/
├── README.md                 # 运行方式、离线/真实 API、分阶段练习
├── pyproject.toml            # 可选依赖与包信息
├── mini_coding_agent/
│   ├── __init__.py
│   ├── cli.py                # 命令行入口
│   ├── loop.py               # Agent 主循环
│   ├── model.py              # 默认离线 ToyModel + 可选 API 适配
│   ├── context.py            # 上下文装配、预算与压缩
│   ├── session.py            # JSONL 会话树、恢复/分叉
│   ├── tools/
│   │   ├── read.py
│   │   ├── write.py
│   │   ├── edit.py
│   │   ├── bash.py
│   │   ├── grep.py
│   │   └── find.py
│   ├── permissions.py        # allow / ask / deny 与审批回调
│   ├── sandbox.py            # 工作区路径约束、命令黑名单、超时
│   ├── hooks.py              # 生命周期事件
│   ├── trace.py              # JSONL trace
│   └── eval.py               # 任务验收与评测
├── examples/                 # 示例任务/输入仓库
├── tests/                    # 离线单元测试与集成测试
└── run_demo.py               # 一键离线演示
```

核心能力：真实工具契约、权限/审批、受控工作区、会话恢复/分叉、压缩、hooks、trace、评测；默认 `deepseek-flash` 作为示例模型名，真实 API 仅作为可选配置，不把密钥写进仓库。

## 五、图片/插画计划

目标：在现有 mermaid 流程图之外，补充**统一风格、带中文标注的 SVG 信息图/插画**，降低文字密度；放在 `assets/images/`（或 VitePress 可解析的图片目录），每张图紧邻解释段落，带 alt 文本与图注。

| 图片文件（建议） | 放哪里 | 画面内容 |
|---|---|---|
| `01-agent-loop.svg` | Ch11 / Ch17 | 用户 → 感知 → 记忆 → 规划 → 行动 → 工具 → 观察 回环 |
| `02-harness-seven.svg` | Ch17 / Ch22 | 中间“模型” + 外圈七项 Harness 职责 |
| `03-context-window.svg` | Ch20 | 一个“窗口/书架”装六块上下文，满了如何压缩 |
| `04-memory-layers.svg` | Ch13 / Ch24 | 短时/中时/长时三层记忆与“四类内容+长期柜子” |
| `05-tool-call.svg` | Ch23 | 模型递工具卡片 → 外壳执行 → 结果回填 |
| `06-mcp-a2a.svg` | Ch18 / Ch19 | MCP（Agent↔工具）与 A2A（Agent↔Agent）对照 |
| `07-three-gates.svg` | Ch21 | 权限 → 沙箱 → 钩子 三层闸门 |
| `08-mini-coding-agent.svg` | Ch36 | mini coding agent 模块图与一次改代码的流程 |
| `09-runtime-durable.svg` | Ch35 | harness vs runtime、checkpoint/恢复/队列/HITL |
| `10-debug-loop.svg` | Ch37 | trace → 最小复现 → 隔离变量 → 修复 → 回归 |
| `11-agent-eval.svg` | Ch39 | 任务/轨迹/成本/延迟/恢复的 Agent 级评测 |
| `12-multi-agent.svg` | Ch25 | 编排者 + 子 Agent + 交接/共享/冲突 |
| `13-security-map.svg` | Ch31 | 输入、模型、工具、执行四层风险与防御 |
| `14-reading-map.svg` | README / Ch1 | 7 个 Part + 34+8 章的全景学习地图（插画版） |

执行顺序：先做 1–8 张核心图，再补 9–14；统一配色、字号、中文标签与图注风格。

## 六、让书更受欢迎的配套补齐

1. **练习体系**：
   - 每章增加“3 问自测（答案在附录） + 1 个动手题”；
   - 三个分级项目：入门（跑通 demo）、进阶（mini coding agent）、挑战（自定义一项能力并评测）；
   - Debug Lab 与参考答案/验收清单。
2. **案例与故事**：
   - 补充可核实的一手案例/事故复盘（不编数字；无法核实标“需核实”）；
   - 每 Part 加 1 个“真实工程现场/失败故事”小专栏。
3. **术语表、速查卡、索引**：
   - `appendix-glossary.md`：中文名/英文名/白话/类比/例子/首见章节；
   - `appendix-cheatsheets.md`：每 Part 一页速查卡；
   - 章节交叉引用与索引全量核对。
4. **阅读路线与环境说明**：
   - 按“零基础 / 有编程基础 / 已有 Agent 经验 / 平台开发者”给路线；
   - `code/README.md` 增加 Python/venv/pip 安装、常见报错、无网络/无 API key 说明；
   - 统一每 Part 字数与阅读时长口径。
5. **活书机制**：
   - 增加 `ERRATA.md` / 更新日志说明和协议版本核对入口；
   - 标注“截至写作时”的事实与“需核实”项。
6. **视觉与排版**：
   - 长段改短、每节 1 个核心点；
   - 图片/流程图/表格紧邻正文，统一图注；
   - 章节开头统一“本章位置 / 3 个问题 / 一句话总结”。

## 七、实施顺序与验收

1. **阶段 A**：写 `code/mini-coding-agent/`（离线可运行 + 测试 + README + 可选 API 分支）。
2. **阶段 B**：新增 Part 7 章节框架与 Ch35–Ch42 正文（先 Ch35、Ch36、Ch39、Ch40，重点补部署/可靠性 + mini agent + 评测 + coding agent 对照）。
3. **阶段 C**：现有章节补丁（Ch28/30/34/1/README/Part0、MCP/A2A 安全、HITL UX、练习与答案）。
4. **阶段 D**：制作 12–16 张 SVG 信息图并嵌入正文，适度压缩文字。
5. **阶段 E**：全套 demo 可运行性、链接/事实、可读性与独立复审 Agent 复审。

验收标准：
- `code/mini-coding-agent/` 离线 demo 与测试可运行，README 清楚，live API 为可选；
- 新 Part 7 每章符合书籍模板、术语先行解释、有图/例子/练习/小结；
- 所有章节模型示例统一为 `deepseek-flash`，不出现过时模型版本名；
- 全部图片可加载、有 alt 文本/图注；demo 与独立复审均通过。