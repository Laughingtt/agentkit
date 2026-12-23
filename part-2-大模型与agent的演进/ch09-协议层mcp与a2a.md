# Ch9 协议层的诞生：MCP 与 A2A

> 全书位置：Part 2（大模型与 Agent 的演进） · 第 9/42 章 · 上一站：Ch8 Agent 五十年演进 → 下一站：Ch10 从模型到 Agent：必备的工程组件

> 一句话简介：Agent 时代的"USB-C 时刻"——工具与协作的统一接口。

## 本章目标

读完本章你应当能：
- 用"每台打印机都要专用驱动"的痛点解释协议层为什么会出现
- 说出 MCP 的起源（时间、发起方、灵感来源）与三大原语（Tools / Resources / Prompts）
- 看懂一张 MCP 客户端调用工具的四步时序图
- 说出 A2A 的起源与它和 MCP 的分工（Agent↔工具 vs Agent↔Agent）
- 用一张表列出 x402 / AP2 / AG-UI 的一句话定位

## 本章导览

![Ch9 协议层的诞生：MCP 与 A2A 本章导览](../assets/images/guides/ch09-guide.svg)

*图：Ch9 本章导览。*

全图只讲一件事：Agent 时代冒出的四类"接口需求"各自由哪个协议接住。图上有两个 Agent 方块，靠左那个伸出三条边，分别通向 MCP（**用工具**——查数据库、跑代码、读文件）、x402 / AP2（**支付**）、AG-UI（**界面**）；另一个通向 A2A（**Agent 与 Agent 协作**——把任务委托给另一个厂商的 Agent）。支付和界面这两条本章只点名（见 9.8）。先把这张图当**回顾图**记个形状：9.1 到 9.8 走完后，你应该能指着图上任意一条边说出——谁在和谁通信、由哪个协议负责、它是谁在什么时候发起的。

本章的读法：9.0 先看读前提示，9.1 讲清“为什么需要协议”，9.2–9.5 走完 MCP 的起源与定位（原语与传输细节见 Part 4 Ch18），9.6–9.7 走完 A2A 的起源与 MCP/A2A 分工，9.8 一句话点名其余协议。赶时间可以只读三处——9.1 的 N×M 问题、9.3 的三原语表、9.7 的 MCP vs A2A 对比表。本章只讲“从哪来、为什么”，不写实现代码；协议细节在 Ch18–Ch19，动手实现在 Part 5 Ch27。

## 9.0 读前提示：不认识的电脑词去哪里查

本章会出现终端、客户端/服务器、HTTP、JSON、进程/子进程等基础词。**所有名词解释统一收在 [附录 A 术语表](../appendix-glossary.md)**（见 A.0「电脑与网络基础词」）；零基础也可以先回看 [读前须知](../part-0-读前须知/README.md)。正文不再重复放术语表，直接开始。

## 9.1 引子：为什么突然冒出"协议"

2024 年之前，想让一个 AI 应用用上外部工具，通行做法是写"专属胶水"：这个模型接那个数据库，要写一套对接；换个模型，再写一套；换个工具，从头再来。假设有 3 个模型、4 个工具，理论上最多要维护 3×4 = 12 套互不通用的对接代码——模型和工具各自增长，胶水代码就爆炸式增长。这个困境有个通行叫法：**N×M 问题**。画出来是这样的：

```
           工具1   工具2   工具3   工具4
模型A   ───×───────×───────×───────×
模型B   ───×───────×───────×───────×
模型C   ───×───────×───────×───────×

每个 × = 一套专属对接代码（最多 N×M 套）
```

类比打印机时代：每买一台新打印机，都要装一遍它专属的驱动；换了操作系统，驱动可能还得重装。后来有了通用打印标准，操作系统自带驱动，打印机插上就能用——接头也从五花八门收拢成 USB-C 一种。Agent 面对的正是同一种病：**接头不统一，所以每一种组合都要单独适配**。

出路也一样：定一个双方事先约好的通信规矩——消息长什么样、先问什么后答什么，只要照这个格式写，谁和谁都能直接对上话。打个比方，这就像说普通话：南腔北调，但都按同一套发音和语法来说，才互相听得懂。落到程序里，可以先约定"第一句必须报自己的协议版本，第二句再报名字"，两边都照这个顺序发消息——**双方事先约定好的这套消息格式和问答规矩，就叫协议（Protocol）**。这正是 2024 年底起陆续诞生的几个 Agent 协议要做的事。本章只讲其中最重要的两个：**MCP（Model Context Protocol，模型上下文协议）**——好比工具世界的 USB-C 插口，给"Agent 怎么统一地用工具"定的接口；**A2A（Agent-to-Agent，智能体到智能体协议）**——好比两家公司签的合作协议，给"Agent 怎么找 Agent 派活"定的接口。一个管伸手，一个管通话；各自的完整讲法与类比，分别见 9.2 与 9.6。

## 9.2 MCP 起源：从 LSP 到 Model Context Protocol

上一节说要"定一个所有模型和工具都遵守的接口标准"。这不是拍脑袋——编辑器世界十年前就为同一种病定过一次规矩，药方几乎原样管用。

先看那个先例。程序员都熟悉这种痛：编辑器想支持代码补全、跳转定义、报错提示，以前得为每种编程语言单独写一个插件——10 个编辑器配 10 种语言，又是 N×M。解法是定一套统一的问答格式：编辑器怎么问、语言怎么答，全部事先说好。格式统一之后，一门语言只需写一个"专管这门语言的小进程"，任何编辑器接上就能用。再打一个生活比方：这就像快递面单格式全国统一——打印软件只用写一次，哪家快递都能打；具体到代码，VS Code 想支持跳转定义，不必为每种语言重写功能，发一条标准问句给对方即可。这套编辑器与编程语言之间的通信标准，叫 **LSP（Language Server Protocol，语言服务器协议）**，微软 2016 年随 VS Code 推出。

把同一张药方开给 Agent 圈，就是 2024 年 11 月 25 日 Anthropic 发布的 **MCP**：给程序用工具定的一套统一接口，谁照它写，谁就能被所有 AI 助手直接用。类比大家每天都在用的 USB-C——换了这一个标准口，充电器、硬盘、耳机全都通用，不再一家一个接头。小例子：数据库工具方按 MCP 格式写一次"查数据库"的服务，支持 MCP 的各家 Agent 客户端连上就能用。顺带拆一下名字里的"上下文"：它指送进模型的那包资料（对话、文件、查回来的数据都算）——MCP 管的，就是这包资料怎么在模型和工具之间来回传递。

两边对齐看一遍：

| | LSP（2016） | MCP（2024） |
|---|---|---|
| 统一之前 | 每个编辑器 × 每种语言都要写专属插件 | 每个模型 × 每个工具都要写专属胶水 |
| 统一之后 | 语言实现一次协议，所有支持 LSP 的编辑器都能用 | 工具实现一次协议，所有支持 MCP 的 Agent 都能用 |
| 类比 | 一个编辑器通吃所有语言 | 一个 Agent 通吃所有工具 |

看清这张表就明白了：MCP 对工具做的事，正是 LSP 对语言做过的事——一边写一次，处处能用；它解决的也正是 LSP 当年解决过的 N×M 问题。发布细节作为回顾：公告见[《Introducing the Model Context Protocol》](https://www.anthropic.com/news/model-context-protocol)，当年主创这份协议的两位 Anthropic 工程师 **David Soria Parra** 与 **Justin Spahr-Summers**，后来在访谈中确认 MCP 的设计"大量借鉴了 LSP"。协议自发布起即开源，官网与规范托管在 [modelcontextprotocol.io](https://modelcontextprotocol.io)，代码在 [GitHub 组织](https://github.com/modelcontextprotocol)下。理解了"它从 LSP 学了什么"，下一节看它具体规定了哪三类东西可以让 Agent 用。

## 9.3 MCP 三大原语介绍

MCP 把“能递过来哪几类东西”分成三类最基础的消息，叫**原语（Primitives）**：

| 原语 | 方向 | 一句话 | 例子 |
|---|---|---|---|
| Tools（工具） | Agent → 工具（执行） | 能动手做的动作 | 查数据库、跑代码、发邮件 |
| Resources（资源） | Agent ← 数据（读取） | 能读到的内容 | 读文件、看日志 |
| Prompts（提示模板） | 服务端 → Agent（模板） | 预写好的指令套路 | 网页总结模板 |

三类里只有 Tools 是“模型点名要执行的动作”，所以宿主通常只对 Tools 过权限与审批（协议本身不强制；产品差异见 Part 4 Ch21）。本章只回答“从哪来、是什么”；三种原语的消息格式、角色分工和完整实现，统一见 **Part 4 Ch18 §18.4** 与 **Part 5 Ch27 §27.3**。

## 9.4 MCP 传输层：消息怎么走

**传输层（Transport）** 决定消息怎么送：本地用 **stdio**（宿主把 server 当子进程拉起，通过标准输入/输出对话），远程用 **Streamable HTTP**（走 HTTP，可持续推送进度）。一次调用叫 **“连接 → 报家门 → 问有什么 → 调一个”**；2026-07-28 版规范已经改版了握手与发现消息。

这些细节统一放到 **Part 4 Ch18 §18.5–18.6**（传输与能力发现）和 **Part 5 Ch27 §27.3–27.4**（完整代码）。读本章只需记住：原语管“说什么”，传输层管“话怎么走”。

## 9.5 生态发展时间线介绍

一个协议是不是"行业标准"，最终看对手愿不愿意接——发布只是起点。MCP 发布后一年半里发生了三件层层递进的事。先是**对手接入**：2025 年上半年，OpenAI、Google、微软先后宣布支持——再坚持一套私有接口，只会在对手全部互通时自绝于生态，协议的网络效应——用的人越多越有用——逼着所有人上车。接着是**下沉到操作系统**：Windows 原生支持意味着它从"某个聊天应用的功能"变成"电脑的基础能力"，就像 USB 接口最终被写进主板而不是某个软件。最后是**交出控制权**：2025 年 12 月 9 日，Anthropic 把 MCP 捐赠给 Linux Foundation（Linux 基金会——由多家科技公司共同出资、中立运营开源项目的行业组织）旗下新成立的 Agentic AI Foundation（AAIF）——协议不再由发起公司一家说了算，改由行业共同治理，这是"公共基础设施"的法定成人礼。把这一年半按时间排成回顾表（五个关键节点）：

| 时间 | 事件 | 意义 |
|---|---|---|
| 2024.11.25 | Anthropic 发布 MCP | 协议诞生，首先用于 Anthropic 自家产品生态 |
| 2025.03 | OpenAI 宣布采纳，接入其桌面产品 | 最大竞争者之一跟进，脱离"一家专属" |
| 2025.04 | Google 宣布支持 MCP | 三巨头到齐，事实标准成形 |
| 2025.05 | 微软在 Build 大会宣布 Windows 原生支持 MCP | 从应用层下沉到操作系统层 |
| 2025.12.09 | Anthropic 将 MCP 捐赠给 Linux Foundation 旗下新成立的 Agentic AI Foundation（AAIF） | 控制权交出，改由行业共同管理 |

对照表格走完三步，结论只有一句：MCP 已经不是 Anthropic 的 MCP，而是行业的 MCP。

## 9.6 A2A 起源：Google 发起的协作协议

MCP 解决了"一个 Agent 怎么用工具"，但另一个问题还在：**两个各自独立的 Agent，怎么把活儿分给对方干**？看一个具体场景——你让自己的 Agent 办出差：它用 MCP 查完公司日历、读完差旅制度，要把"订机票"这活儿委托给航空公司的 Agent。可两家的 Agent 是不同厂商、不同框架造的，内部结构完全不一样，怎么互相认识、怎么把活儿交接清楚、怎么让对方随时查得到进度？没有规矩的话，每一对厂商又得两两私聊对接——9.1 的 N×M 灾难，在"Agent 找 Agent"上重演一遍。

**先把 A2A 管什么说成一句话：它管的是"跨厂商、跨框架的两个 Agent 怎么互相发现、互相派活"**——不管工具，也不要求两边是同一个程序里的零件。

2025 年 4 月 9 日，Google 发布了这个问题的答案——**A2A（Agent-to-Agent Protocol，智能体到智能体协议）**：不同家做的 AI 助手互相介绍自己、互相派活干的一套约定。就像两家公司签的合作协议——约定怎么接洽、怎么交付、怎么验收。小例子：你的 Agent 把"订机票"委托给航司的 Agent，对方进度可查，你的 Agent 不用看见它的内部。Google 联合 50 余家创始合作伙伴共同公布（涵盖 Salesforce、SAP、ServiceNow 等企业软件厂商与咨询公司）——数字不算爆炸，看重的是覆盖面：发起即横跨软件、云、咨询三类玩家。给 A2A 定的目标一句话说得清：让**不同厂商、不同框架**造出来的 Agent 能互相发现、互相委托任务，而不必暴露各自的内部记忆和工具。协议的两个核心抽象也只需一句话点名，都很好懂：

- **Agent Card（能力名片）**：一张公开的"我会什么"名片。Agent 在自己网址上公开一份 JSON 名片（JSON 见附录 A 术语表：用花括号写的文本清单），写明"我是谁、我会干什么、怎么连我"。类比公司官网的"关于我们"页——合作前先看名片。
- **Task（任务）**：一张记录派活进度的单子。一次委托从提交、进行、到完成或失败，状态可查询。类比工单系统里的一张单——派出去的活有据可查。

它的时间线比 MCP 短，但走得很快（回顾表）：

| 时间 | 事件 |
|---|---|
| 2025.04.09 | Google 发起，50 余家伙伴共同公布 |
| 2025.06 | 捐赠给 Linux Foundation 治理 |
| 2026.03.12 | 发布 v1.0——首个稳定、可上生产的规范版本 |
| 2026.04 | 发布一周年：150 余家组织支持，Google / 微软 / AWS 三大云平台均已集成 |
| 2026.08 | A2A 加入 Linux Foundation 旗下的 Agentic AI Foundation（AAIF） |

A2A 和 MCP 管的根本不是同一件事；它们的正式分工，下一节用一张表说清。

## 9.7 A2A 与 MCP 对比介绍

初学者最常见的误解是把两者放进同一个格子里比较，甚至以为"A2A 是 MCP 的升级版"。错在哪里？看这张表：

| 维度 | MCP | A2A |
|---|---|---|
| 解决什么问题 | Agent 怎么**使用**工具与数据 | Agent 怎么**与** Agent 协作 |
| 通信双方 | Agent ↔ 工具（进程、API、数据源） | Agent ↔ Agent（跨厂商、跨框架） |
| 发起方 | Anthropic，2024.11 | Google，2025.04 |
| 核心抽象 | Tools / Resources / Prompts | Agent Card / Task |
| 归属（截至 2026） | Linux Foundation AAIF | Linux Foundation（AAIF） |

看清"通信双方"一行，分工就明白了：MCP 的另一头是**工具**——死的、按指令执行的程序；A2A 的另一头是**Agent**——活的、会自己决策的系统。一个管 Agent 的"手"，一个管 Agent 之间的"电话"：手再灵巧，也不能替你打电话；电话打得再好，也变不出手来干活。二者在同一套系统里同时出现、各管一层。

所以"A2A 是 MCP 的升级版"这句话错在**层级**：它们不在同一层，没有替代关系——升级是同层换代（拨号 → 宽带），而 MCP 与 A2A 是两层各司其职（手 + 电话）。一个同时用到工具和协作的系统会两者都装：就像 9.6 开头那个出差场景——先用 MCP 查日历、读制度，再用 A2A 把"订机票"委托给航空公司的 Agent。两者都已进入 Linux Foundation 治理，共同构成多 Agent 系统的底层接口——这也是为什么 Part 4 讲外壳工程时，两个都要讲。

## 9.8 一句话点名其他协议

协议层不止 MCP 和 A2A 两块拼图。2025-2026 年还冒出一批各管一段的小协议，本章只做点名——第二列把"白话定位"和"没有它会出什么事故"合在一起写在一格里：

| 协议 | 白话定位（含「没有它会怎样」） | 详见 |
|---|---|---|
| x402 | 让 Agent 在网页请求**当场自动付钱**买数据：服务器回一句"402：请付款"（HTTP 里"需要付款"的暗号），Agent 自动用加密货币付掉再重试——像投币洗衣机，收到报价自动投币才出水。没有它，Agent 撞上收费接口只能停机，等人手动付款 | （见 Part 5 Ch27） |
| AP2 | 给"Agent 替人下单"发一张**可查账的授权条**：能刷多少钱、买什么，事先写死。没有它，Agent 刷爆了卡，也说不清是谁批准的 | 本书未展开（本章只点名） |
| AG-UI | 把 AI 干的每一步**实时变成网页上看得见的**按钮、进度和更新——像网约车地图，司机每挪一寸，车标跟着挪一寸。没有它，网页只能干瞪眼，等 AI 全部干完才刷新 | 本书只做一句话点名，不展开实现 |

它们的共同点是都试图为 Agent 时代补齐"缺的那一个接口"：缺支付接口的补支付（x402、AP2），缺界面接口的补界面（AG-UI）——正对应导览图上通向 x402 / AP2 和 AG-UI 的那两条边。其中 **x402 在 Part 5 Ch27 用最小示例实现了一遍**；**AG-UI 本书只做点名、不展开实现，AP2 本书也不展开**——你要记的只有它解决的是"钱和授权"这一层。

本章不展开任何实现——你现在只需要记住一件事：**工具、协作、支付、界面，每一层都在被协议化**，而其中最先成熟、今天最绕不开的两个，就是刚讲完的 MCP 与 A2A。

> **配套可运行 demo（Ch9）：** 运行 `python3 code/part-2/protocol_roles_demo.py`（只用 Python 标准库，不联网）。它把 MCP 和 A2A 的消息一条条打印出来；每个用花括号 `{ ... }` 包住的大块就是一条 JSON 消息，**不用逐字读**，先认字段名就行。

预期输出（节选，真实运行结果——为了省地方，这里把每条 JSON 压成了一行）：

```text
--- 1. Client -> Server: initialize 请求 ---
{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18", ...}}
--- 3. Client -> Server: tools/list ---
{"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}}
--- 4. Client -> Server: tools/call（模型决定调用 add） ---
{"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "add", "arguments": {"a": 2, "b": 3}}}
--- 5. 错误分支：调用不存在的工具 ---
{"jsonrpc": "2.0", "id": 4, "error": {"code": -32602, "message": "未知工具: teleport"}}
...
--- 2. Client -> Server: tasks/send（第一次） ---
  服务端状态迁移：
    [Task task-001] 创建任务，状态 submitted
    [Task task-001] submitted      -> working | 正在分析目的地与天数…
    [Task task-001] working        -> input-required | 请问几个人出行？
```

（真实运行时会分成多行缩进打印；上面的 `...` 表示省略了中间字段。）

只需看懂三处：① MCP 的每条请求里有 `method`（要干什么）和 `id`（编号），响应带着同一个 `id` 回来，用编号配对；② A2A 先打印一张 Agent Card（能力名片），再围绕 `task-001` 看状态怎么变：`submitted → working → input-required → working → completed`；③ 错误分支里回的是 `error` 而不是 `result`。

**教学简化说明：** 这个热身 demo 为了让你先看懂“先报家门、再问工具、再调用”的顺序，用了旧版的 `initialize` 握手；A2A 部分也沿用了旧的 JSON-RPC（用 JSON 格式写请求和返回的约定） 方法名（`tasks/send`、`tasks/get`）。现行 MCP 2026-07-28 版已移除 `initialize`；A2A v1.0 则改用 HTTP 的 `POST /message:send`、`GET /tasks/{id}` 等接口，状态名也写作 `TASK_STATE_*`——真实客户端如 Pi 1.10 为兼容老服务端仍会先试 `initialize`。两边的完整现状分别见 Part 4 Ch18 与 Ch19；**先把流程看懂，实现细节以后按规范更新**。

### 读完只要记住 3 件事

1. **协议就是双方事先约好的消息格式和问答规矩**；有了统一协议，模型接工具、Agent 找 Agent 就不用每家写一套。
2. **MCP 管“Agent 怎么用工具”**：工具由模型点名、资源由应用读取、提示模板由用户选；传输有本地的 stdio 和远程的 Streamable HTTP。
3. **A2A 管“Agent 怎么找另一个 Agent 派活”**：用 Agent Card 介绍自己，用任务（Task）记录进度和结果；它和 MCP 是互补关系，不是升级关系。

## 本章小结

- 2024 年前的 N×M 问题（每个模型 × 每个工具一套胶水）逼出了协议层——Agent 时代的"USB-C 时刻"：接头统一，对接代码从 N×M 变成 N+M。
- 协议 = 双方事先约定的消息格式和问答规矩；MCP 由 Anthropic 于 2024.11.25 发布（主创 David Soria Parra、Justin Spahr-Summers），灵感直接来自 LSP；三大原语 Tools / Resources / Prompts 分别对应"执行的动作 / 可读的数据 / 指令模板"。
- MCP 传输层分本地 stdio 与远程 Streamable HTTP；2024–2025 年常见四步是连接、握手（`initialize`）、列清单（`tools/list`）、调工具（`tools/call`）；现行 2026-07-28 规范已移除 `initialize`、改用 `server/discover` 与每请求自报版本（真实客户端如 Pi 1.10 为兼容仍会先试 `initialize`）。早期独立 SSE 传输与 Sampling 在现行规范里均已废弃。
- 生态时间线（2025.03 OpenAI → 2025.04 Google → 2025.05 Windows → 2025.12 捐给 Linux Foundation AAIF）标记了 MCP 从一家接口到行业公共基础设施的全程。
- A2A 由 Google 于 2025.04.09 联合 50 余家伙伴发起，核心抽象是 Agent Card 与 Task；它与 MCP 互补不竞争——MCP 是"手"（Agent ↔ 工具），A2A 是"电话"（Agent ↔ Agent），不是升级关系。
- 协议层的拼图还没完：x402 管支付（Part 5 Ch27 有最小实现），AP2 和 AG-UI 本书只做点名、不展开。下一章（Ch10）的问题顺理成章：接口标准有了，一个最小可用的 Agent 还差哪几块积木？

## 本章参考

### 必读
- [Model Context Protocol 官网](https://modelcontextprotocol.io)
- [Introducing the Model Context Protocol（Anthropic, 2024.11）](https://www.anthropic.com/news/model-context-protocol)
- [MCP GitHub 组织](https://github.com/modelcontextprotocol)
- [A2A GitHub（a2aproject/A2A）](https://github.com/a2aproject/A2A)
- [A2A Protocol 官网](https://a2a-protocol.org)
- [Model Context Protocol - Wikipedia](https://en.wikipedia.org/wiki/Model_Context_Protocol)

### 推荐博客 / 教程
- [Announcing the Agent2Agent Protocol (A2A)（Google Developers Blog, 2025.04.09）](https://developers.googleblog.com/en/a2a-a-new-era-of-agent-interoperability)
- [Linux Foundation Announces the Formation of the Agentic AI Foundation（2025.12.09）](https://www.linuxfoundation.org/press/linux-foundation-announces-the-formation-of-the-agentic-ai-foundation)
- [The Creators of Model Context Protocol（Latent Space 访谈，主创亲述 LSP 灵感）](https://www.latent.space/p/mcp)

### 视频 / 课程
- [The Model Context Protocol (MCP)（Anthropic 官方频道，2025.06）](https://www.youtube.com/watch?v=CQywdSdi5iA)
