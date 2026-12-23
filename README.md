# Agent原理及实践

一本从原理到实践的中文技术书籍，面向有初步电脑/编程基础、没有 AI/ML 背景的初学者——**表达按“初中生也能读懂”的标准来写**。全书共 **7 个 Part、42 章**（Ch1–Ch42）：Part 1–6 把 Agent 从原理讲到工业落地，新增的 Part 7「实战与进阶」带你部署、调试、评测，并动手组装一个 mini coding agent。

> **零基础先读：** [读前须知](part-0-读前须知/README.md)——用 10 分钟先把终端、文件、进程、端口、API、JSON、HTTP 这些电脑词讲白，再开始正文。

## 全书知识树：42 章全景图

把整本书想成一棵从零长起来的树：**先认识“模型”这个零件 → 看人们怎么把它变成 Agent → 拆开 Agent 的内部 → 给 Agent 套上工程外壳 → 亲手写功能 → 上线运行 → 实战、调试与进阶**。图中每个方框是一章，第二行是这一章用白话回答的问题；沿着箭头从上往下读，就是推荐顺序。

```mermaid
graph TD
    subgraph P1["Part 1 大模型基础：模型是什么、怎么训练"]
        C1["Ch1 AI / ML / DL 概览<br/>AI、机器学习、深度学习是什么关系"]
        C2["Ch2 神经网络与深度学习<br/>机器怎么从例子里学会参数"]
        C3["Ch3 Transformer 与注意力<br/>模型怎么看懂一句话里词与词的关系"]
        C4["Ch4 预训练与微调<br/>怎么把文字训练成模型，再教它做事"]
        C5["Ch5 RLHF 与对齐<br/>怎么让模型更符合人的偏好"]
        C1 --> C2 --> C3 --> C4 --> C5
    end

    subgraph P2["Part 2 演进：怎么从模型走到 Agent"]
        C6["Ch6 LLM 家族编年史<br/>这十年出现过哪些模型路线"]
        C7["Ch7 现代 LLM 的关键变体<br/>现代模型省了哪些力、加了哪些部件"]
        C8["Ch8 Agent 五十年演进<br/>Agent 的想法从哪来、怎么走到 LLM"]
        C9["Ch9 MCP 与 A2A 的诞生<br/>工具和 Agent 之间为什么要定协议"]
        C10["Ch10 从模型到 Agent<br/>光有模型还缺哪些工程组件"]
        C6 --> C7 --> C8 --> C9 --> C10
    end

    subgraph P3["Part 3 Agent 原理：内部由哪些零件组成"]
        C11["Ch11 Agent 认知架构<br/>感知、记忆、规划、行动怎么转一圈"]
        C12["Ch12 三大范式<br/>ReAct、反思、计划执行分别怎么跑"]
        C13["Ch13 记忆机制<br/>记什么、怎么找回来、什么时候忘"]
        C14["Ch14 多 Agent 协作<br/>什么时候该拆成多个 Agent"]
        C15["Ch15 混合系统<br/>规则、检索、小模型、大模型怎么分工"]
        C16["Ch16 小结与衔接<br/>把 Part 3 的知识装回一张图"]
        C11 --> C12 --> C13 --> C14 --> C15 --> C16
    end

    subgraph P4["Part 4 Harness 工程：模型之外的外壳"]
        C17["Ch17 Harness 导览<br/>工程外壳到底管哪七件事"]
        C18["Ch18 MCP 协议<br/>Agent 怎么用统一方式接工具"]
        C19["Ch19 A2A 协议<br/>Agent 之间怎么互相派活"]
        C20["Ch20 上下文工程与记忆<br/>每轮给模型看哪些字、满了怎么办"]
        C21["Ch21 权限、隔离与钩子<br/>怎么管住 Agent 不乱来、不漏做"]
        C22["Ch22 小结与衔接<br/>把七项职责装回一条线"]
        C17 --> C18 --> C19 --> C20 --> C21 --> C22
    end

    subgraph P5["Part 5 Agent 功能实现：亲手写出来"]
        C23["Ch23 Tool Calling 与 RAG<br/>模型怎么调工具、怎么查资料"]
        C24["Ch24 记忆与规划<br/>怎么让 Agent 记得住、有计划"]
        C25["Ch25 多 Agent 协作<br/>多个 Agent 怎么分工与传话"]
        C26["Ch26 Code Execution<br/>让 Agent 写代码并安全执行"]
        C27["Ch27 协议集成<br/>把 MCP、A2A、x402 接起来"]
        C28["Ch28 小结与衔接<br/>把 Part 5 收成一张能跑的图"]
        C23 --> C24 --> C25 --> C26 --> C27 --> C28
    end

    subgraph P6["Part 6 工业落地：安全上线与长期运行"]
        C29["Ch29 LLM-native 可观测性<br/>Agent 为什么慢、为什么贵"]
        C30["Ch30 Evaluation<br/>怎么给 Agent 的好坏打分"]
        C31["Ch31 Security 与红队<br/>上线前怎么主动找它的漏洞"]
        C32["Ch32 模型路由器与成本控制<br/>怎么选合适档位、把成本管住"]
        C33["Ch33 合规与标准<br/>监管要求怎么变成工程检查"]
        C34["Ch34 真实案例与全书小结<br/>看案例、收全书知识地图"]
        C29 --> C30 --> C31 --> C32 --> C33 --> C34
    end

    subgraph P7["Part 7 实战与进阶：把它做成、跑稳、调好"]
        C35["Ch35 部署与运行可靠性<br/>怎么让 Agent 跨崩溃、跨部署继续跑"]
        C36["Ch36 mini coding agent 综合项目<br/>从零组装一个能改代码的 Agent"]
        C37["Ch37 调试 Agent<br/>怎么从 trace 走到最小复现"]
        C38["Ch38 指令、提示词与结构化输出设计<br/>怎么把要求写清楚、让输出可校验"]
        C39["Ch39 Agent 级评测与基准<br/>怎么评一次任务而不只是一条回答"]
        C40["Ch40 Coding Agent 设计与主流产品对照<br/>主流产品各自做了什么、放弃什么"]
        C41["Ch41 浏览器与 Computer-use Agent<br/>怎么让 Agent 看界面、点按钮"]
        C42["Ch42 Agent 后训练与微调选读<br/>什么时候才该微调而不是改提示词"]
        C35 --> C36 --> C37 --> C38 --> C39 --> C40 --> C41 --> C42
    end

    C5 --> C6
    C10 --> C11
    C16 --> C17
    C22 --> C23
    C28 --> C29
    C34 --> C35
```

**读图方法：**

- **纵轴是深度**：越往下越接近“把 Agent 真正做出来并上线”；Part 1–3 是基础与原理，Part 4–5 是工程与实现，Part 6 是运营，Part 7 是实战与进阶。
- **每个 Part 里按章号顺序往下走**：前几章先建立直觉，最后的小结章把这一 Part 收拢。
- **每章标题下都有“全书位置”一行**：例如 `Part 4（Harness 工程）· 第 18/42 章 · 上一站：Ch17 → 下一站：Ch19`。读到哪一章，抬头就能知道自己在树上的哪个位置。
- **不需要背完整棵树**：先知道自己现在在 Part 1 的 Ch1 就够了；每进入下一个 Part，回头看一眼这张图，知道它接在谁后面。

| 你的位置 | 章 | 这一 Part 只回答一个问题 | 读完你能做到 |
|---|---|---|---|
| **Part 1 大模型基础** | Ch1–5 | 模型是什么、怎么从语料训练出来、怎么对齐 | 看懂 AI/ML/DL/LLM 的关系，知道模型为什么会说话 |
| **Part 2 演进** | Ch6–10 | 从只有模型，到能自己干活的 Agent，中间发生了什么 | 说清 LLM 家族、Agent 历史和 MCP/A2A 的来历 |
| **Part 3 Agent 原理** | Ch11–16 | Agent 内部由哪些零件组成、怎么配合 | 能画出一个 Agent 的工作循环，说出三种范式的区别 |
| **Part 4 Harness 工程** | Ch17–22 | 模型之外为什么还要套一层“外壳” | 理解工具、权限、隔离、上下文、协议、钩子、会话各管什么 |
| **Part 5 Agent 功能实现** | Ch23–28 | 这些功能怎么写出来 | 跑通工具调用、RAG、记忆、规划、多 Agent、代码执行、协议集成 |
| **Part 6 工业落地** | Ch29–34 | 怎么让 Agent 上线后看得见、评得出、守得住、花得起 | 会做可观测、评测、红队、成本控制和合规检查 |
| **Part 7 实战与进阶** | Ch35–42 | 怎么把它真正做成、跑稳、调好、评准 | 会做部署与恢复、mini coding agent、调试、指令设计、Agent 级评测、产品对照与 computer-use |

![全书学习地图：从读前须知到 Part 7](assets/images/14-reading-map.svg)

*图：全书学习地图——读完读前须知后，按 Part 1→Part 7 逐步从“模型是什么”走到“能上线、能调试、能评估”。*

### 先认识四个后面会反复出现的词

这些词在后面的章节会反复出现，**现在不用背定义，先混个脸熟**；第一次讲到它们时，还会再详细解释。

| 词 | 用白话说是啥 | 生活里像什么 | 一个具体小例子 |
|---|---|---|---|
| **审批** | Agent 想做一个可能改变东西的动作前，先停下来问人“可以吗？” | 手机银行转账前弹出一个确认框 | Agent 刚要删除文件，先问你；你点“同意”它才删 |
| **沙箱** | 给模型写出来的命令或代码准备一个“隔离的小房间”，让它只能碰允许的东西，出事也炸不到外面 | 儿童沙坑，或者拆弹间：怎么闹都在那一块里 | 模型写的代码只在一个临时文件夹里运行，默认上不了网 |
| **子 Agent** | 一个 Agent 把一部分活交给另一个“小 Agent”去做，再把结果收回来 | 组长把任务分给组员，组员做完把结果交回 | 主 Agent 让子 Agent 去查资料，子 Agent 返回一段摘要 |
| **A2A** | Agent-to-Agent 的缩写，一种“Agent 和 Agent 之间协作”的协议 | 两个公司的同事互相发消息、派任务、等回复 | 你的行程 Agent 把“订酒店”这件事委派给另一个公司的酒店 Agent |

> 审批、沙箱、子 Agent、A2A 在不同产品里不一定是默认都有的功能；有的产品内置它们，有的产品把其中一部分留给扩展或外部隔离。后面讲到具体产品时会说明差别。

## 零基础怎么读这本书

- **不需要先懂 AI 术语。** 每个专有名词第一次出现前，都会先用白话讲一句、给一个生活类比、再举一个具体小例子，然后才出现术语名。
- **不需要先买模型 API。** 每章的配套 demo 默认只依赖 Python 标准库（少数用到 NumPy / PyTorch），不联网、不需要 API key，在仓库根目录复制命令就能跑。
- **遇到卡住的地方，先翻图。** 每章开头有一张“全图导览”，关键流程都有 mermaid 图或 ASCII 图；也可以先跑对应 demo，看输出再回读文字。
- **每章都能用一句话转述。** 读完后试着回答每章“本章小结”的第一条；答不上来就回到对应小节和 demo 再看一遍。
- **读完主线想动手，就去 Part 7。** Part 1–6 建立原理与工程判断；Part 7 从 Ch35 的部署与运行可靠性走到 Ch36 的 mini coding agent 综合项目，再到调试、评测、产品对照与选读进阶。第一次读可以先完成 Part 1–6，再按需要挑 Part 7 的章节。

## 可运行 demo 一览

每个 Part 的 `code/part-N/` 都配有可直接运行的 demo；文件头写着 `# runnable: yes`、`# depends:`、`# usage:`。运行方式统一为：

```bash
python3 code/part-N/文件名.py
```

各目录的 `README.md` 列了每个文件对应的章节、依赖、运行命令和预期看到的输出。也可以一次跑完全部 demo（自动跳过需要常驻的 server 进程）：

```bash
python3 tools/run_demos.py
```

Part 7 另有两处配套代码：

- `code/part-7/`：各章可独立运行的小 demo，例如 `reliability_demo.py`（Ch35 失败重试、幂等、checkpoint 恢复）、`debug_lab_demo.py`（Ch37 故意出错的迷你 Agent）、`structured_output_demo.py`（Ch38 结构化输出）、`agent_eval_demo.py`（Ch39 Agent 级评测）、`computer_use_demo.py`（Ch41 网页状态机模拟）。
- `code/mini-coding-agent/`：Ch36 的综合项目，一个能读仓库、改文件、跑命令、恢复会话、记录 trace 的 mini coding agent；默认离线 mock 模型可直接跑，配置 API key 后可接真实兼容接口。

环境安装、虚拟环境（venv）、常见报错与离线说明统一见 [`code/README.md`](code/README.md)。

## 阅读路线

| Part | 主题 | 状态 |
|---|---|---|
| 读前须知 | 零基础预备知识 | ✅ 已补充 |
| 1 | 大模型基础 | ✅ 已完稿 |
| 2 | 大模型与 Agent 的演进 | ✅ 已完稿 |
| 3 | Agent 原理 | ✅ 已完稿 |
| 4 | Harness 工程 | ✅ 已完稿 |
| 5 | Agent 功能实现 | ✅ 已完稿 |
| 6 | 工业落地 | ✅ 已完稿 |
| 7 | 实战与进阶 | ✅ 已完稿（Ch35–Ch42） |

全书共 7 个 Part、42 章（Ch1–Ch42）。Part 1–6（Ch1–Ch34）共 34 章已完稿，Part 7（Ch35–Ch42）是新增的实战与进阶路线，章节、demo 与综合项目均已完成；全书 42 章正文合计约 37.3 万字（中文正文口径，`wc -m` ÷ 2；原始字符数约 74.6 万）。另有 `part-0-读前须知` 的零基础预备内容；每个章节/模块的可运行示例代码在 `code/part-N/`，Part 7 的配套代码在 `code/part-7/` 与 `code/mini-coding-agent/`。

## 配套附录

- [术语表](appendix-glossary.md)：核心术语的白话、类比、小例子和首见章节。
- [速查卡](appendix-cheatsheets.md)：Part 1–Part 7 一页速查。
- [自测与练习](appendix-exercises.md)：Ch1–Ch42 每章 3 个自测问题与参考答案要点。

## 仓库结构

- `CLAUDE.md`：写作规范与项目宪法
- `part-0-读前须知/`：零基础读前预备知识（终端、文件、JSON、HTTP/API、Python/venv、demo 怎么跑）
- `part-N-.../`：第 N 个 Part 的章节文件（Part 1–6 主线）
- `part-7-实战与进阶/`：Part 7 章节（Ch35–Ch42：部署与运行可靠性、mini coding agent、调试、评测等）
- `code/part-N/`：第 N 个 Part 的示例代码
- `code/part-7/`：Part 7 各章独立 demo
- `code/mini-coding-agent/`：Ch36 配套的 mini coding agent 综合项目（默认离线可跑，可选接真实模型）
- `docs/superpowers/specs/`：设计 spec
- `docs/superpowers/plans/`：实现 plan

## 本地构建与预览

依赖 Node.js 24（`^22.13.0 || >=24.0.0`）。

```bash
npm ci          # 首次或依赖锁文件变更后安装依赖
npm run build   # 构建静态站点（含死链与 Mermaid 校验），输出到 .vitepress/dist
npm run preview # 本地预览构建产物，访问 http://localhost:4173/
```

写作时可改用 `npm run dev` 启动热更新开发服务器（默认 5173 端口），改动 Markdown 即时生效。

## 当前进度

- ✅ Part 1–6 spec 与 plan
- ✅ Part 1–6 章节写作（Ch1–Ch34 全部完稿）
- ✅ 新增 Part 7 实战与进阶（Ch35–Ch42）及其配套 `code/part-7/`、`code/mini-coding-agent/`
- ✅ Part 1–6 每个章节/模块都有可直接运行的 demo（`code/part-1` 至 `code/part-6`，`python3 tools/run_demos.py` 一键验证）
- ✅ Part 7 的 `code/part-7/` 与 `code/mini-coding-agent/` 已完成
- ✅ 正文中 harness / coding agent 的实现表述已对照 Pi 1.10.0 开源实现核对
- ✅ 正文中的示例路径、行数与运行说明已与 `code/` 同步
- ✅ Part 1–6 全书外链核查
- 🚧 出版排版与最终校样

## 各章速查

| 章 | 标题 | 读它回答什么问题 |
|---|---|---|
| Ch1-5 | 大模型基础 | 模型是怎么被造出来的？它到底在算什么？ |
| Ch6-10 | 大模型与 Agent 的演进 | Agent 这个想法从哪来？协议为什么长成今天这样？ |
| Ch11-16 | Agent 原理 | Agent 由哪些零件组成？它们怎么配合？ |
| Ch17-22 | Harness 工程 | 零件装到生产环境，外面为什么要包一层壳？ |
| Ch23-28 | Agent 功能实现 | 怎么亲手把工具、检索、记忆、协作、协议写出来？ |
| Ch29-34 | 工业落地 | 怎么在生产环境里把它管住、看清、算得过来账？ |
| Ch35-42 | 实战与进阶 | 怎么把它部署稳、做成 mini coding agent、调好、评准？ |