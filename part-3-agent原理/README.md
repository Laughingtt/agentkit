# Part 3 Agent 原理

> 从"积木清单"到"装配图"——一个 Agent 内部是什么在运转。

## 章节

| 章 | 标题 |
|---|---|
| [Ch11](ch11-agent认知架构.md) | Agent 认知架构：四件套怎么协作 |
| [Ch12](ch12-三大范式.md) | 三大范式：ReAct / Reflexion / Plan-and-Execute |
| [Ch13](ch13-记忆机制.md) | 记忆机制：记住什么、怎么找回来、什么时候忘 |
| [Ch14](ch14-多agent协作.md) | 多 Agent 协作：什么时候该拆，拆了又怎么不塌 |
| [Ch15](ch15-混合系统.md) | 混合系统：规则 + 检索 + 小模型 + 中心 LLM |
| [Ch16](ch16-小结与衔接.md) | 小结与衔接：Agent 原理回顾与常见误解 |

> 这里的“范式”就是“跑法”：同一套零件，三种不同的推进方式。不必赶进度——每章读完能用自己的话说出本章小结的要点就够了。

## 一句话简介

Part 1 讲了 LLM 怎么训练出来，Part 2 讲了这一路怎么走过来、Agent 的积木有哪些。Part 3 回答"这些积木怎么装起来"：感知、记忆、规划、行动四件套如何在运行时协作；ReAct、Reflexion、Plan-and-Execute 三种跑法各自在什么情况下好用；以及为什么真实的 Agent 系统往往不是"一个大模型"，而是几类部件各司其职。

## 配套代码

见 [`code/part-3/`](../code/part-3/)——六份可直接运行的 demo（`# runnable: yes`，纯标准库、离线可跑）：`cognitive_arch_demo.py`（Ch11 认知架构闭环）、`plan_execute.py` 与 `reflexion_demo.py`（Ch12 规划/反思范式）、`memory_store.py`（Ch13 记忆写读忘）、`multi_agent_min.py`（Ch14 最小多 Agent 交接）、`cascade_router.py`（Ch15 级联路由）。在仓库根目录运行 `python3 code/part-3/文件名.py`（第一次用先看 [读前须知第 5 节](../part-0-读前须知/README.md)）；依赖与预期输出见该目录 README。
