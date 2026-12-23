# Part 4 可运行示例代码

本目录所有示例都可直接离线运行：无需 API key、不访问外网、确定性输出。
运行环境为 Python 3.10+；全部文件只依赖标准库。

## 文件清单

| 文件 | 对应章节 | 是否可运行 | 依赖 | 运行命令 | 你会看到什么 |
|---|---|---|---|---|---|
| `harness_loop.py` | Ch17 17.2 | 是 | 标准库 | `python3 code/part-4/harness_loop.py` | 迷你 harness 跑两轮：玩具模型、工具注册表、权限 allow/ask/deny、沙箱路径拦截、钩子、上下文记忆与留痕日志 |
| `mcp_server_min.py` | Ch18 18.8 | 是 | 标准库 | `python3 code/part-4/mcp_client_min.py`（由客户端拉起）；也可 `python3 code/part-4/mcp_server_min.py < in.jsonl` | stdio MCP 服务端：能力发现、工具清单、搜索笔记（标题 + 正文命中）、未知方法标准错误码 |
| `mcp_client_min.py` | Ch18 18.8 | 是 | 标准库 | `python3 code/part-4/mcp_client_min.py` | 客户端按 stdio 拉起 server，依次打印能力发现 → 列 3 个工具 → 调用 `search_notes` 命中笔记 |
| `a2a_server_min.py` | Ch19 19.7.1 | 是 | 标准库 | `python3 code/part-4/a2a_client_min.py`（自动拉起）；或 `python3 code/part-4/a2a_server_min.py`（持续监听 `127.0.0.1:9000`） | Agent Card 自述页；接单后停在 `TASK_STATE_INPUT_REQUIRED` 反问，收到补充后交付 artifact |
| `a2a_client_min.py` | Ch19 19.7.2 | 是 | 标准库 | `python3 code/part-4/a2a_client_min.py` | 9000 端口无服务时自动拉起 server；发现 Agent → 派活 → 回答反问 → 打印终态与交付物 → 清理子进程 |
| `compaction_demo.py` | Ch20 20.4 / 20.7 | 是 | 标准库 | `python3 code/part-4/compaction_demo.py` | 同一份 7 条上下文分别跑滑窗、摘要、淘汰、外置四种策略：压缩前后长度、保留条目、限定条件原样保留、外置取回工具 |
| `session_tree_demo.py` | Ch20 20.6 | 是 | 标准库 | `python3 code/part-4/session_tree_demo.py` | JSONL 只追加落盘、树形分支与分叉、从磁盘恢复某分支、摘要与原文并排保留（含原话“不能停机”） |
| `hooks_register.py` | Ch21 21.5 / 21.7.2 | 是 | 标准库 | `python3 code/part-4/hooks_register.py` | 四个时刻的钩子触发：PATCH 补 `已格式化`/`留痕`、`.git` 落点被 BLOCK 拦下、错误时刻名注册即报错、`hooks.fired` 黑匣子 |
| `permission_policy.py` | Ch21 21.2 / 21.3.4 / 21.7.1 | 是 | 标准库 | `python3 code/part-4/permission_policy.py` | allow/ask/deny 三档判定与优先级、规则倒序结果不变、路径穿越 `real_path` 归一、意图与展开命令取更严 |
| `sandbox_demo.py` | Ch21 21.4 / Ch26 26.4 | 是 | 标准库 | `python3 code/part-4/sandbox_demo.py` | 临时工作区的路径牢笼（`..`、绝对路径、软链逃逸均拦截）、只读/可写工作区两档、命令白名单、shell 元字符拒绝、超时终止、输出截断与审计日志 |

## 说明

- 所有文件头统一为三行：`# runnable: yes` / `# depends: ...` / `# usage: ...`，后面附中文说明。
- 所有 `.py` 都能直接运行；`harness_loop.py` / `compaction_demo.py` / `session_tree_demo.py` / `hooks_register.py` / `permission_policy.py` / `sandbox_demo.py` 直接 `python3` 即可。
- `a2a_server_min.py` 是服务进程，单独运行会阻塞在 `127.0.0.1:9000` 提供服务（Ctrl-C 结束）；推荐用 `a2a_client_min.py` 一键拉起并自动清理。
- `mcp_server_min.py` 通常由 `mcp_client_min.py` 以子进程方式拉起；直接运行会打印一条内置 `tools/list` 自检结果后退出。
- `sandbox_demo.py` 只在 `tempfile` 临时目录中演示隔离边界；它展示的是教学层面的契约与边界，不等于真正的操作系统沙箱（真正沙箱需要操作系统提供的隔离机制：命名空间 / 换根、系统调用过滤 / 能力位、资源配额，或容器 / 微型虚拟机 / 远程沙箱服务，见 Ch21 21.4 与 Ch26）。
- 注释用中文，说明**意图**而不是复述语法；函数名、变量名、类名一律用英文，中文只出现在注释、演示数据与输出里。
- 正文引用代码时保持与本目录文件的核心函数名、类名一致（例如权限策略的 `decide`、`decide_expanded`、`_normalize_target`、`real_path`，钩子的 `Hooks`、`auto_format`、`block_git_write`、`append_trace`）。