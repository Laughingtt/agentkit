# mini coding agent：从零组装一个会改代码的 Agent

> 一个给零基础读者看的、离线可运行的教学版 coding agent。配套《Agent原理及实践》Ch36。

## 1. 它是什么，不是什么

一句话：**模型负责出主意，外壳负责把主意变成安全、可回看、可恢复的行动。**

我们可以把 coding agent 想成一位“会自己查资料、动手改东西的实习助手”：

- **模型（model）** 是它的大脑，负责说“我先搜一下文件，再改第 3 行，然后跑测试”。
- **harness（外壳）** 是它身边的规则和工具：给什么工具、能不能改、在哪个目录里改、每步记不记账、出错怎么恢复。

这个项目故意做得很小，却保留了真实 coding agent 的核心零件：

1. 真的能读文件、搜索、改文件、跑受限命令；
2. 模型提出工具调用后，主循环会先过**权限**、再过**钩子**、最后进**沙箱**执行；
3. 上下文有预算，超出后会把旧消息折叠成摘要；
4. 会话保存成**JSONL 会话树**，能恢复、分叉、切换分支；
5. 每一步都写进 **trace**，可以回答“它刚才到底做了什么”；
6. 有独立的**验收评测**，只看结果和轨迹，不听模型自夸；
7. 默认离线、确定性、零第三方依赖；也可以按需配置真实模型接口。

它**不是**生产级安全沙箱，不能直接拿来历不明的模型输出去操作真实机器或重要仓库。原因见第 8 节。

---

## 2. 一分钟跑起来

要求：Python 3.10 及以上，只需要标准库，不需要 `pip install`。

### 2.1 从仓库根目录运行离线演示

```bash
python3 code/mini-coding-agent/run_demo.py
```

会发生什么：

1. 把 `examples/workspace/` 复制到**临时目录**，不会改动仓库里的示例文件；
2. 用离线 `ToyModel`（模型名 `deepseek-flash`）完成一次任务：
   `find` / `grep` 搜索 → `read` 读文件 → `edit` 精确替换 → `bash` 跑测试 → 给出结论；
3. 把每一步的中文时间线、权限审批、工具结果、验收结果和 trace 摘要打印出来；
4. 把会话写入 JSONL，再重新加载验证恢复，并演示一次分叉（fork）与切换；
5. 全部成功时退出码是 `0`。

预期最后能看到类似输出（每次运行一致）：

```text
[3] 验收与评测
  验收 [fix-add]：3/3 项通过，总分 100%
    [通过] calculator.py 包含 'return a + b'
    [通过] calculator.py 不再包含 'return a - b'
    [通过] 测试命令：python3 test_calculator.py：命令成功退出
...
演示成功：读文件 → 搜索 → 改文件 → 跑测试 → trace → 会话恢复，全部完成。
```

### 2.2 运行全部离线测试

在仓库根目录执行：

```bash
python3 -m unittest discover -s code/mini-coding-agent/tests -v
```

测试不联网、不需要 API key。它们覆盖沙箱路径逃逸、命令白名单、超时、工具契约、权限三档与审批、会话保存/恢复/分叉、上下文压缩、钩子、trace、主循环、验收评测和 CLI。

### 2.3 单独使用命令行入口

进入项目目录后运行：

```bash
cd code/mini-coding-agent
python3 -m mini_coding_agent.cli demo
```

不带子命令时默认也是 `demo`。还可以显式运行任务或恢复会话。**注意：`run` 会真的修改 `--workspace` 指定的目录**，练习时请先复制一份：

```bash
cp -r examples/workspace /tmp/mini-agent-practice

python3 -m mini_coding_agent.cli run \
  --offline --yes \
  --workspace /tmp/mini-agent-practice \
  --session /tmp/mini-session.jsonl \
  --trace /tmp/mini-trace.jsonl

python3 -m mini_coding_agent.cli resume --session /tmp/mini-session.jsonl
```

- `--offline` 强制离线 `ToyModel`；`--yes` 自动同意 `ask` 档审批（只适合演示和练习）；
- 不加 `--yes` 时，写文件和跑命令会在终端里询问 `y/N`；
- `resume` 不加 `--task` 只查看恢复出的历史；加 `--task "..."` 则接着当前分支继续干活；
- 不在项目目录时，也可以用 `PYTHONPATH=code/mini-coding-agent python3 -m mini_coding_agent.cli ...`。

---

## 3. 整体架构：一圈循环，几个闸门

```mermaid
flowchart TD
    U[用户任务] --> CLI[cli.py]
    CLI --> LOOP[loop.py 主循环]
    LOOP --> CTX[context.py 上下文]
    CTX --> MODEL[model.py 模型]
    MODEL -->|工具调用| PERM[permissions.py 权限]
    PERM --> HOOK[hooks.py 钩子]
    HOOK --> BOX[sandbox.py 沙箱]
    BOX --> TOOLS[tools 工具]
    TOOLS -->|结果回填| LOOP
    MODEL -->|最终回答| EVAL[eval.py 验收]
    LOOP --> TRACE[trace.py 留痕]
    LOOP --> SESS[session.py 会话树]
```

读图提示：模型并不直接碰电脑。它只会说“我想调用 `read`，参数是 `{"path": "a.py"}`”。

- **工具调用（tool call）** 就像模型递来一张点菜单：菜名是工具名，备注是参数。
- **主循环（loop）** 是服务员：接单 → 检查权限 → 过安检 → 让厨房做 → 把结果端回去。
- **harness** 就是这家店的整套规则、动线和记录系统；换一个模型，店仍然能开。

一次任务的时间线大致这样：

```text
用户任务
  │
  ▼
[1] 装配上下文 ──> 调用模型 ──> 模型说“要调用工具”
                                  │
                                  ▼
                 权限判定 allow / ask / deny
                                  │
                                  ▼
                 钩子 before_tool（可拦截）
                                  │
                                  ▼
                 沙箱 + 工具执行（有超时、输出上限）
                                  │
                                  ▼
                 钩子 after_tool + trace 记录
                                  │
                                  ▼
                 结果写成 tool 消息回填历史 ──> 回到 [1]
                                  │
                          模型不再调用工具
                                  ▼
                              最终回答 + 验收
```

---

## 4. 目录与模块说明

```text
code/mini-coding-agent/
├── README.md                  # 本文件
├── pyproject.toml             # 包信息与命令行入口；没有第三方依赖
├── run_demo.py                # 一键离线演示入口
├── mini_coding_agent/
│   ├── __init__.py
│   ├── cli.py                 # 命令行：demo / run / resume
│   ├── loop.py                # Agent 主循环与 RunResult
│   ├── model.py               # 离线 ToyModel + 可选真实接口适配
│   ├── context.py             # 上下文装配、预算与简单压缩
│   ├── session.py             # JSONL 会话树：保存、恢复、分叉、切换
│   ├── permissions.py         # allow / ask / deny 规则与审批回调
│   ├── sandbox.py             # 工作区路径约束、命令白名单、超时、输出上限
│   ├── hooks.py               # 生命周期事件与回调
│   ├── trace.py               # JSONL trace 与粗略 token 估算
│   ├── eval.py                # 任务验收与 trace 验收
│   └── tools/
│       ├── __init__.py        # 工具注册表
│       ├── _common.py         # ToolSpec、ToolError、JSON Schema 小工具
│       ├── read.py            # read：读文本文件，可选行范围
│       ├── write.py           # write：写完整文件
│       ├── edit.py            # edit：精确文本替换（默认要求唯一匹配）
│       ├── bash.py            # bash：受限命令
│       ├── grep.py            # grep：按行搜索
│       └── find.py            # find：按通配符找文件
├── examples/
│   ├── README.md
│   ├── task.json              # 默认任务与验收标准
│   └── workspace/             # 故意带 bug 的小项目
│       ├── calculator.py
│       ├── test_calculator.py
│       └── README.md
└── tests/                     # 离线 unittest 测试
```

### 4.1 六个工具：契约先行

所有工具都遵守同一个契约：

```python
handler(args: dict, sandbox: Sandbox) -> dict
```

- 可预期错误（没找到文件、替换文本不唯一、正则写错）抛 `ToolError`；
- 越过工作区或违反命令规则抛 `SandboxViolation`；
- 成功结果里一定有 `"ok": True`；命令退出码非 0 或超时时，`bash` 返回 `"ok": False` 并附上 `returncode`、`stderr`。

| 工具 | 作用 | 主要参数 | 默认动作类别 |
|---|---|---|---|
| `read` | 读取工作区内 UTF-8 文本 | `path`，可选 `start_line` / `end_line` | 只读 |
| `write` | 写入完整文件，自动建父目录 | `path`、`content` | 修改 |
| `edit` | 精确替换文本；默认要求 `old_text` 只出现一次 | `path`、`old_text`、`new_text`、可选 `replace_all` | 修改 |
| `bash` | 执行一条受限命令 | `command`，可选 `timeout` | 执行 |
| `grep` | 按行搜索，默认正则 | `pattern`、可选 `path` / `include` / `regex` / `ignore_case` / `max_matches` | 只读 |
| `find` | 按通配符列文件 | 可选 `pattern` / `path` / `max_depth` / `max_results` | 只读 |

为什么 `edit` 默认不允许“找到多处就随便改第一处”？因为模型记错上下文时，很容易把文件改花。**先读、再用足够长的原文定位、只替换唯一匹配**，比“大胆重写整个文件”可靠得多。

每个工具模块顶部有中文注释，参数结构写在 `SPEC.parameters`（JSON Schema）里。模型看到的只有名字、说明和参数，看不到内部实现。

### 4.2 权限：先问“该不该做”

`permissions.py` 的三档：

- `allow`：自动放行；
- `ask`：先问审批回调，没人批准就拒绝；
- `deny`：直接拒绝，连问都不问。

默认规则很朴素：

- `read` / `grep` / `find` 只读，自动放行；
- `write` / `edit` / `bash` 要人确认；
- 碰 `.git`、`.env`，以及 `rm`、`sudo`、`curl`、`wget`、里层 shell 等危险命令，直接拒绝。

规则匹配的优先级和书写顺序无关：**`deny` 永远优先**；同一档里更具体的规则优先；`ask` 和 `allow` 一样具体时，选更安全的 `ask`。

审批回调就是一个普通函数：

```python
from mini_coding_agent.permissions import auto_approve, auto_deny, interactive_approver

approver = auto_approve          # 离线演示：总是同意
approver = auto_deny             # 测试拒绝路径
approver = interactive_approver()  # 终端里输入 y/N
```

没有审批回调时，`ask` 默认按拒绝处理。安全性默认选“保守”，而不是“方便”。

### 4.3 沙箱：再看“做的时候能被关住多少”

`sandbox.py` 管三件事：

1. **路径约束**：只允许工作区内相对路径；拒绝绝对路径、任何 `..` 分量，以及解析后指向工作区外的符号链接；
2. **命令白名单**：默认只放行 `python3` / `python` / `pytest` / `ls` / `cat` / `echo` / `pwd`；不经过 shell，拒绝 `;`、`|`、`>`、`$` 等 shell 元字符；
3. **资源边界**：命令有超时和输出上限；Python 只允许运行工作区内的 `.py` 脚本，或 `-m unittest` / `-m pytest` / `-m py_compile`，不允许 `-c` 直接执行一行代码；传给子进程的环境变量会去掉含 `KEY` / `TOKEN` / `SECRET` / `PASSWORD` 的项，也不会把 `.pyc` 缓存写进工作区。

我们再用生活场景记一遍：

- 权限是门口的保安，问“这件事该不该做”；
- 沙箱是练习场的围栏和限速牌，问“做的时候能跑多远、跑多久”；
- 两层独立存在，权限规则写漏了，沙箱还能挡一下；但这里的围栏只是教学级，不等于真正的隔离（见第 8 节）。

### 4.4 上下文：模型每次只能看一小张“桌面”

模型不是把整本聊天记录都带在身上，而是每一轮重新装一次“桌面”：

1. 系统提示（行为规则）；
2. 历史消息（用户、助手、工具结果）；
3. 最近几条原文。

这个桌面有预算。超过预算时，`context.py` 做一件很朴素的事：

- 保留最近的消息；
- 把更早的消息折叠成一段**确定性摘要**（不调用模型）：保留用户原始要求、工具调用概况、失败记录、最近结论；
- 还不够就继续少留几条，必要时截短最长内容。

压缩只影响“发给模型的视图”，**会话文件里的原文一条都不删**。这样既能省预算，又不会把真相弄丢。

### 4.5 会话树：可恢复、可回看、可分叉

`session.py` 把每一步追加成一行 JSON（JSONL）：

```json
{"id":"n0002","parentId":"n0001","type":"message","data":{"role":"user","content":"修 bug"}}
```

每条记录只有自己的 `id` 和指向上一条的 `parentId`。顺着 `parentId` 往回走，就能重建某条分支的完整历史；同一个父节点下挂两个子节点，就是一次分叉。

```text
n0001 meta
└─ n0002 message user: 起点
   ├─ n0003 branch 尝试A
   │  └─ n0004 message assistant: A 回答
   └─ n0005 branch 尝试B
      └─ n0006 message assistant: B 回答
```

- 绑定文件路径时，每次 `append` 立刻追加落盘，不覆盖旧行；
- `Session.load(path)` 从文件恢复，默认回到最后追加的节点；
- `fork(name)` 从当前节点开新分支；
- `switch_branch(name)` 切到该分支最新的叶子节点；
- `switch_to(entry_id)` 精确切到任意历史节点；
- `messages(entry_id)` 只返回该路径上的聊天消息，忽略 `meta` / `branch` 辅助节点。

### 4.6 钩子：固定时刻响起的提醒铃

钩子不是模型能随时按的按钮。触发点在主循环里，固定在这些时刻：

`session_start`、`before_model`、`after_model`、`before_tool`、`after_tool`、`error`、`session_end`。

回调返回 `None` 或 `"pass"` 就继续；返回 `"block"` 或 `("block", "原因")` 就拦下。`before_tool` 被拦下时，工具根本不会执行，错误会回填给模型；回调自己出错或返回奇怪的东西，也按拦截处理，绝不静默放行。

```python
hooks = Hooks()

@hooks.on(BEFORE_TOOL)
def block_git(event):
    if ".git" in event["target"].split("/"):
        return "block", "禁止碰版本库内部"
    return None
```

### 4.7 trace：Agent 的“行车记录仪”

`trace.py` 每一步写一行 JSONL，字段至少有：

- `seq`：递增序号；
- `time`：UTC 时间；
- `event`：事件名；
- `duration_ms`：耗时（没有就 `null`）；
- `tokens`：token 用量或估算（没有就 `null`）；
- `error`：错误信息（没有就 `null`）。

主循环会记下 `run_start`、`step_start`、`model_call`、`context_compacted`、`permission_decision`、`hook`、`tool_result`、`run_end` 等事件。诊断 Agent 的第一步不是猜，而是打开 trace 看时间线。

token 数是**粗略估算**：中文按大约 1 字 1 token，英文和符号按 4 字符 1 token。真实接口若返回了 `usage`，会优先使用接口给的数字。

### 4.8 评测：只认结果，不认嘴硬

`eval.py` 读取 `examples/task.json`，做两类检查：

1. **工作区验收**：文件是否包含正确内容、是否不再包含错误内容、测试命令是否退出 0；
2. **trace 验收**：是否记录了关键事件、是否真的调用过 `find` / `grep` / `read` / `edit` / `bash`。

模型说“我修好了”不算数；文件改对了、测试过了、轨迹里也留下了证据，才算过。

---

## 5. 离线 `ToyModel` 怎么工作

`ToyModel` 不是一个真正的大模型，它不会理解任意自然语言。它有两个用途：

1. **默认剧本**：看到“修复 calculator.py 的 add 函数”这类任务时，按历史里已经出现过的工具结果，决定下一步：
   `find + grep` → `read` → `edit`（把 `return a - b` 改成 `return a + b`）→ `bash`（跑 `python3 test_calculator.py`）→ 最终回答；
2. **自定义剧本**：测试时可以传入 `ToyModel(script=[...])`，精确控制第几步说什么、调用什么工具、甚至故意报错。

为什么离线模型要写成确定性的？因为学习阶段最怕“每次跑出来都不一样，不知道哪一步坏了”。固定剧本让主循环、权限、沙箱、压缩、trace、恢复都能被稳定观察和测试。换模型只是换 `model.py` 里的适配器，主循环不需要改。

示例模型名统一使用 `deepseek-flash`。

---

## 6. 可选：接入真实模型接口

默认完全离线，不联网、不读 API key。真实接口分支放在 `model.py` 的 `ChatCompletionsModel` 里，用标准库 `urllib` 发请求，不引入第三方 SDK，也没有写死任何服务地址或密钥。

设置下面两个环境变量即可启用（`auto` 模式下，只有接口地址和密钥**同时**存在才会走真实接口）：

| 环境变量 | 含义 | 默认 |
|---|---|---|
| `MINI_AGENT_API_BASE` | 兼容 Chat Completions 的接口根地址，由使用者自己填写 | 空 |
| `MINI_AGENT_API_KEY` | 接口密钥 | 空 |
| `MINI_AGENT_MODEL` | 模型名 | `deepseek-flash` |
| `MINI_AGENT_API_TIMEOUT` | 请求超时秒数 | `60` |

示例（地址和密钥都是占位符，请换成自己的配置）：

```bash
export MINI_AGENT_API_BASE="https://your-endpoint.example/v1"
export MINI_AGENT_API_KEY="replace-with-your-own-key"
export MINI_AGENT_MODEL="deepseek-flash"

# 先复制示例工作区，再用真实接口运行
cp -r examples/workspace /tmp/mini-agent-live
python3 -m mini_coding_agent.cli run \
  --live \
  --workspace /tmp/mini-agent-live \
  --session /tmp/live-session.jsonl \
  --trace /tmp/live-trace.jsonl
```

行为说明：

- `--offline` 始终强制使用 `ToyModel`，即使环境变量已设置；
- `--live` 要求 `MINI_AGENT_API_BASE` 和 `MINI_AGENT_API_KEY` 同时存在，否则直接报错；
- 不指定时是 `auto`：两个变量都配了就调用真实接口，否则离线；
- 接口地址末尾会自动补 `/chat/completions`（如果本身已经以它结尾则保持不变）；
- 响应会解析 `message.content`、`message.tool_calls` 和 `usage`；工具参数不是合法 JSON 对象时会报 `ModelError`，不会把坏参数硬塞给工具；
- 真实接口可能收费，也会把对话内容和工具结果发给所配置的服务商。运行前请确认数据边界与费用，不要把密钥写进代码、README、trace 或提交到仓库。

---

## 7. 分阶段练习与验收（对应 Ch36）

每一阶段都可以单独完成，也可以照着验收命令自查。

### 阶段 1（36.3）：工具契约与工作区

- 读 `sandbox.py` 和 `tools/read.py`、`tools/edit.py`；
- 运行工具相关测试：`python3 -m unittest discover -s code/mini-coding-agent/tests -p 'test_tools.py' -v`；
- **动手**：新增一个 `list_dir` 工具，只列出目录内容，并注册进 `tools/__init__.py`。

验收：新增工具也有明确参数 Schema 和中文说明；`../`、绝对路径仍被沙箱拒绝；现有测试全部通过。

### 阶段 2（36.4）：主循环与工具结果回填

- 读 `loop.py` 的 `AgentLoop.run`，找到模型调用、结果回填、`max_steps` 的位置；
- 用 `ToyModel(script=[...])` 写一个小测试：第一步调用 `read`，第二步给出最终回答；
- **动手**：让模型第一步故意调用不存在的工具，确认错误能回填给模型，循环继续而不是崩溃。

验收：`test_loop.py` 通过；trace 中每个 `tool_calls` 都有对应的 `tool_result`；`max_steps` 到时返回 `max_steps` 状态而不是死循环。

### 阶段 3（36.5）：权限、审批与沙箱边界

- 读 `permissions.py` 和 `sandbox.py`；
- **动手一**：新增一条规则，拒绝写入 `secrets/` 目录；
- **动手二**：在临时工作区里创建指向工作区外文件的符号链接，确认 `read` 被拒绝；
- **动手三**：把审批回调换成 `auto_deny`，确认写文件不会落盘，且模型收到“权限未通过”的反馈。

验收：`deny` 永远优先；没有审批回调时 `ask` 默认拒绝；命令超时、输出截断、shell 元字符拒绝都有测试。

### 阶段 4（36.6）：上下文压缩与 JSONL 会话树

- 读 `context.py` 和 `session.py`；
- **动手一**：把 `ContextManager(max_tokens=...)` 调小，运行一个小任务，在 trace 里找到 `context_compacted` 事件，比较压缩前后的估算 token；
- **动手二**：用 `Session` 画一棵两分支的树，保存后重新加载，确认两条分支互不污染；
- **动手三**：在会话文件里故意删掉一行的 `parentId`，确认加载时报出具体行号。

验收：压缩不修改 `session.jsonl` 里的原文；`fork` 后旧的历史前缀一个字节都不变；`switch_branch` 能回到对应分支最新的叶子。

### 阶段 5（36.7）：hooks、trace 与可观测性

- 读 `hooks.py`、`trace.py` 和 `loop.py` 里调用它们的位置；
- **动手一**：写一个 `before_tool` 钩子，拦截所有 `bash` 调用；
- **动手二**：写一个 `after_tool` 钩子，统计每个工具被调用多少次；
- **动手三**：打开一份 trace，按事件时间线回答“模型第几步调用了 `edit`？权限判定是什么？耗时和错误字段有没有值？”

验收：被钩子拦截的工具不执行；trace 每个事件都有 `seq`、`time`、`event`、`duration_ms`、`tokens`、`error`；模型报错时 `run_end` 里有错误记录。

### 阶段 6（36.8）：测试与评测闭环

- 读 `eval.py`、`examples/task.json` 和 `run_demo.py`；
- **动手一**：给 `task.json` 增加一条新要求，比如文件里必须包含某个注释，确认评测会检查它；
- **动手二**：故意把 `calculator.py` 改回错误版本，运行 `evaluate_workspace`，确认验收失败；
- **动手三**：给项目再加一个可复现的小任务（例如修复 `multiply`），写出它的 `task.json` 和测试。

验收：`python3 code/mini-coding-agent/run_demo.py` 退出码 0；全部 `unittest` 通过；评测既能判通过，也能判失败。

### 阶段 7（36.9，可选）：接真实模型接口

- 按第 6 节配置环境变量；
- 先用 `--offline` 跑通，再用 `--live` 在临时工作区运行；
- **动手**：在 trace 里核对真实接口返回的 token 用量，估算一次任务成本；
- **动手**：故意填错密钥或超时，确认错误被记录且不会把密钥打印到终端或 trace 里。

验收：没有配置环境变量时完全不联网；配置后只调用使用者指定的接口；错误信息可读但不泄漏密钥。

### 最终验收清单（36.10）

```bash
# 1. 演示离线完整闭环，退出码应为 0
python3 code/mini-coding-agent/run_demo.py

# 2. 全部离线测试通过
python3 -m unittest discover -s code/mini-coding-agent/tests -v

# 3. 示例工作区保持“修复前”状态（demo 不会污染仓库）
grep -n "return a - b" code/mini-coding-agent/examples/workspace/calculator.py
```

自查项：

- [ ] 能用自己的话解释模型、harness、工具调用、权限、沙箱、上下文、会话树、trace、验收各管什么；
- [ ] 知道为什么 `ask` 没有审批回调时默认拒绝；
- [ ] 知道为什么 `edit` 默认要求唯一匹配；
- [ ] 知道压缩只改变发给模型的视图，不删除会话原文；
- [ ] 知道为什么模型说“修好了”不能作为验收通过的依据；
- [ ] 知道这个项目的沙箱为什么不是生产级安全边界。

---

## 8. 安全警告：这是教学项目

请务必记住下面几条：

1. **路径牢笼不是操作系统沙箱。** `Sandbox` 会拒绝绝对路径、`..` 和指向外部的符号链接，也限制了命令白名单；但白名单里的 `python3` 仍然以当前用户权限运行，工作区里的脚本理论上可以做该用户能做的很多事情（读其它文件、访问网络等）。它拦不住真正恶意的代码。
2. **不要拿它跑不可信模型或不可信仓库。** 真实生产环境需要容器、虚拟机、独立低权限用户、系统调用过滤、网络出口控制、资源配额、磁盘配额等隔离手段。
3. **默认不要无脑 `--yes`。** `--yes` 会把 `ask` 全部自动通过，只适合演示和测试。真实使用时保留交互审批，或写成更细的 allow/deny 规则。
4. **真实接口会外发数据。** 对话、文件内容、命令输出都会发到所配置的接口；运行前确认数据合规和费用。密钥只放环境变量，不要写进代码或提交到仓库。
5. **`.git` 和 `.env` 默认拒绝读写。** 这是教学上的安全默认值；如果确实需要访问，应该先想清楚风险，而不是直接删规则。
6. **工具输出有上限，命令有超时。** 这能防“卡死”和“刷屏”，但不能阻止脚本在超时前做坏事。

---

## 9. 已知边界与可扩展点

当前项目的边界（有意保持简单）：

- 离线 `ToyModel` 只内置了 `examples/workspace` 的计算器修复剧本，或使用测试传入的固定 `script`，不理解任意自然语言任务；
- 上下文压缩用确定性摘要，不调用模型生成摘要；
- 权限匹配用 Python `fnmatch`，不是完整的路径规范化/ACL 引擎；
- 会话分支切换按“最新子节点”找分支叶子，复杂交叉分叉场景可以进一步记录每个分支的 head；
- `bash` 白名单范围很小，不支持管道、重定向、多条命令；
- 工具按顺序串行执行，没有并行调用、流式输出和取消接口；
- 真实接口只实现了 Chat Completions 风格的请求与响应解析；
- 评测只覆盖一个示例任务，没有多任务基准和成本统计；
- 没有实现 MCP / A2A 协议接入、git 操作、diff 审核、OS 级沙箱。

如果想继续扩展，可以从这些方向入手：

1. 新增工具：`list_dir`、`apply_patch`、带 diff 预览的 `edit`；
2. 给工具参数做更严格的 JSON Schema 校验；
3. 把 `ToyModel` 换成真实接口，并记录真实 token 成本和延迟分布；
4. 给主循环加取消、重试与退避；
5. 把 `trace` 画成时间线或汇总成指标（模型调用次数、工具错误率、平均步数）；
6. 把 `Sandbox` 替换成容器/远程执行后端，同时保持工具契约不变；
7. 在会话树里记录每个分支的 head，支持更复杂的分叉工作流；
8. 把 hooks 做成可配置策略文件，或用它接审计日志。

---

## 10. 常见问题

**Q：为什么我直接运行 `python3 -m mini_coding_agent.cli` 提示找不到模块？**

A：`mini_coding_agent` 是一个包，需要让 Python 能找到它。可以进入 `code/mini-coding-agent/` 再运行，或者设置 `PYTHONPATH=code/mini-coding-agent`。最省事的是直接运行仓库根目录的 `python3 code/mini-coding-agent/run_demo.py`。

**Q：为什么演示没有联网，却显示模型 `deepseek-flash`？**

A：离线演示故意使用统一示例模型名 `deepseek-flash` 来代表“模型位置”。实际执行推理的是确定性的 `ToyModel`，输出行里会明确标注“离线 ToyModel”。

**Q：运行测试会不会改动 `examples/workspace/calculator.py`？**

A：不会。演示和测试都会先复制到临时目录再操作；`examples/workspace/` 保持“修复前”的 bug 状态，方便反复演示。

**Q：为什么写文件要审批两次，而不是所有工具一次问完？**

A：每个工具调用单独判定、单独审批、单独留痕，更接近真实系统的做法，也方便针对单个危险动作拒绝。离线演示想省事可以用 `--yes` 或 `auto_approve`。

**Q：上下文压缩后，模型记不住原来任务怎么办？**

A：摘要会优先保留第一条用户要求、工具概况、失败记录和最近结论；会话 JSONL 里也仍保存完整原文。需要更强的记忆时，可以在压缩策略里保留更多约束，或接入长期记忆模块。
