# Part 7 示例代码

> 本目录的示例都是**可直接运行的离线 demo**：Python 3.10+ 标准库，默认不需要 API key、外网或外部服务，输出确定可复现（同一份代码跑两次结果一致）。

## 文件清单

| 文件 | 对应章节 | 是否可运行 | 依赖 | 运行命令 | 你会看到什么 |
|---|---|---|---|---|---|
| `reliability_demo.py` | Ch35 部署与运行可靠性 | 是 | 标准库 | `python3 code/part-7/reliability_demo.py` | 三个场景：① 无保护时 `order-1` 被重复执行；② 加入重试退避、限流等待、checkpoint 与幂等键后，`order-3` 在副作用后崩溃，恢复时幂等键命中，账本仍只有 3 条、无重复；③ 预算 3/3 用尽时保存进度暂停，增加预算后继续完成 5 单。 |
| `debug_lab_demo.py` | Ch37 调试 Agent：从 trace 到最小复现 | 是 | 标准库 | `python3 code/part-7/debug_lab_demo.py` | 一个故意写坏的玩具 Agent 分 4 轮演示：第 1 轮 trace 暴露 `BUG-1 循环不推进`；第 2 轮暴露 `BUG-2 错误被吞`；第 3 轮暴露 `BUG-3 状态污染`；第 4 轮全部修复，最终回归检查 5/5 通过。stdout 含每轮 trace、诊断与验收结果。 |
| `structured_output_demo.py` | Ch38 指令、提示词与结构化输出设计 | 是 | 标准库 | `python3 code/part-7/structured_output_demo.py` | 离线 ToyModel 演示工具调用 JSON → 校验 → 把错误清单交回模型 → 修复重试；演示结构化输出的 schema、校验与重试上限（示例模型名 `deepseek-flash`）。 |
| `agent_eval_demo.py` | Ch39 Agent 级评测与基准 | 是 | 标准库 | `python3 code/part-7/agent_eval_demo.py` | 6 个任务 × 2 次运行的离线评测：记录工具轨迹、成功/失败、步数、工具错误、模拟成本与延迟，汇总任务成功率、pass@k、工具错误率、恢复率等指标。 |
| `computer_use_demo.py` | Ch41 浏览器与 Computer-use Agent | 是 | 标准库 | `python3 code/part-7/computer_use_demo.py` | 假网页状态机演示"看 → 想 → 做 → 验"：报名场景自动纠错邮箱并拿到报名号；支付场景被安全闸门拦下，默认拒绝，加 `--approve` 可模拟人工批准。 |

> Ch36 的综合项目不在本目录，而是单独的 [`code/mini-coding-agent/`](../mini-coding-agent/) 目录（含独立的 README、测试与一键离线演示 `run_demo.py`）。运行方式与预期输出见 [`code/mini-coding-agent/README.md`](../mini-coding-agent/README.md)。

## 约定

- 文件头固定三行：`# runnable: yes` / `# depends: <依赖说明>` / `# usage: python code/part-7/<file>.py`
- 注释用中文，说明**意图**而不是复述语法
- 所有示例默认离线、确定性、退出码 0；不依赖 API key、外网服务或危险操作
- 需要真实模型的示例（如可选的 Ch36 真实 API 分支）只作为可选配置，默认仍走离线替身；示例模型名统一写 `deepseek-flash`，不写具体模型版本
- 修 bug 时先看 trace 再猜：`debug_lab_demo.py` 里的三个 bug（循环不推进、错误被吞、状态污染）可以直接当作 Ch37 的练习靶子

## 关于版本与数据的时效性

Part 7 涉及的外部框架（如 Ch35 对照的 LangChain Deep Agents）更新很快。正文只对照**能力维度**与官方文档入口，不把某个版本的 API 当成不变规范；动手前请核对官方文档当前版本。本目录 demo 只抽取不随版本变化的结构与流程。