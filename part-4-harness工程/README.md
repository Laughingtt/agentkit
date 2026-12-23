# Part 4 Harness 工程

> 从"零件清单"到"生产可用的外壳"——Agent 循环外面那层工程壳。

## 章节

| 章 | 标题 | 字数 | 阅读时长 |
|---|---|---|---|
| [Ch17](ch17-harness导览.md) | Harness 导览 | ~8.7k | 25 分钟 |
| [Ch18](ch18-mcp协议.md) | MCP 协议 | ~10.6k | 30 分钟 |
| [Ch19](ch19-a2a协议.md) | A2A 协议 | ~7.9k | 23 分钟 |
| [Ch20](ch20-上下文工程与记忆.md) | 上下文工程与记忆 | ~10.4k | 30 分钟 |
| [Ch21](ch21-hooks-permissions-sandbox.md) | 权限、隔离与钩子 | ~12.5k | 36 分钟 |
| [Ch22](ch22-harness小结与衔接.md) | 小结与衔接：把 Part 4 装回一条线 | ~6.7k | 19 分钟 |

> 字数为中文正文口径（`wc -m` ÷ 2），阅读时长按每分钟 350 字估算。全 Part 约 5.7 万字、2.7 小时。

## 配套代码

见 [`code/part-4/`](../code/part-4/)——十份可直接运行的 demo（`# runnable: yes`，纯标准库、离线可跑）：`harness_loop.py`（Ch17 最小 harness 循环）、`mcp_server_min.py` / `mcp_client_min.py`（Ch18 MCP 最小实现）、`a2a_server_min.py` / `a2a_client_min.py`（Ch19 A2A 最小实现）、`compaction_demo.py` 与 `session_tree_demo.py`（Ch20 压缩策略与会话树）、`permission_policy.py`、`hooks_register.py`、`sandbox_demo.py`（Ch21 权限/钩子/隔离边界）。在仓库根目录运行 `python3 code/part-4/文件名.py`；每个文件的命令和预期输出见该目录 README。

## 一句话简介

Part 3 讲清了 Agent 由哪些零件组成。Part 4 回答下一个问题：**这些零件装到生产环境里，外面为什么要包一层壳？** 主流 Agent 产品——不管哪个——都在解同一组工程问题：工具怎么标准化接入、上下文怎么不被撑爆、危险动作怎么拦得住、会话中断了怎么恢复。这个 Part 把这层壳拆成七大职责，再把里面已经标准化的部分（工具协议、Agent 间协作协议）和没标准化的部分（权限、沙箱、钩子）分别讲清楚；具体的实现选择以 MIT 开源的 Pi 1.10 作为对照基准，同时不把它的取舍当成唯一答案。