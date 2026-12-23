# Part 5 可运行示例代码

本目录全部 14 个示例都可直接离线运行：无需 API key、不访问外网、确定性输出。
依赖只有 Python 3.10+ 标准库，以及已安装的 `numpy`（RAG 两个文件用）。

## 文件清单

| 文件 | 对应章节 | 是否可运行 | 依赖 | 运行命令 | 你会看到什么 |
|---|---|---|---|---|---|
| `tool_calling.py` | Ch23 23.4 / 23.6 | 是 | 标准库 | `python3 code/part-5/tool_calling.py` | 本地玩具模型完成多轮工具调用闭环：工具声明 → 同时选两个工具 → 执行与结果回填 → 故意缺参触发 `ToolExecutionError` → 错误作为观察回填 → 最终答案 |
| `naive_rag.py` | Ch23 23.8–23.9 | 是 | 标准库 + numpy | `python3 code/part-5/naive_rag.py` | 4 篇文档切块、本地 TF-IDF 向量建立索引（字符 unigram + bigram）、检索 top-2、拼提示词、离线抽取式回答 |
| `agentic_rag.py` | Ch23 23.11 | 是 | 标准库 + numpy | `python3 code/part-5/agentic_rag.py` | 模型自主决定检索轮次：制度问题分两轮检索（住宿费 / 报销期限）后作答；闲聊问题 0 轮检索直接回答 |
| `memory_short_term.py` | Ch24 24.2 | 是 | 标准库 | `python3 code/part-5/memory_short_term.py` | 观察遮罩：大输出截断留头尾、失败归一为 `[失败：权限不足]`；预算 4 条时驱逐最早的观察、第一条任务原点保留；渲染消息列表 |
| `memory_long_term.py` | Ch24 24.4 / 24.6 | 是 | 标准库 | `python3 code/part-5/memory_long_term.py` | 同一槽位更新时旧值只标失效不删除（`5000` 失效、`3000` 生效）、时间线两段、行级权限过滤、向量去重、检索流水线非空召回与摘要 |
| `plan_and_execute.py` | Ch24 24.9–24.10 | 是 | 标准库 | `python3 code/part-5/plan_and_execute.py` | 初始计划 → 执行 → 空结果触发 `result_invalid` replan → 前提被推翻触发 `premise_broken` replan → 最终答案；`judge` 四类信号；Reflection 采纳更好稿、丢弃更差稿 |
| `multi_agent_crew.py` | Ch25 25.4 | 是 | 标准库 | `python3 code/part-5/multi_agent_crew.py` | 角色/任务/依赖清单；研究员 → 写手交接上游产物；审稿人首次异常后带着反馈重试成功；打印执行日志与各任务产出 |
| `multi_agent_langgraph.py` | Ch25 25.5 | 是 | 标准库 | `python3 code/part-5/multi_agent_langgraph.py` | 图式状态流转：plan → code → check(FAIL) → 回边重做 code → check(PASS) → finish；节点历史黑匣子；临时目录检查点与 `resume_from` 恢复 |
| `code_exec_e2b.py` | Ch26 26.5–26.10 | 是 | 标准库 | `python3 code/part-5/code_exec_e2b.py` | 固定形状 `ExecResult` 契约、AST 白名单解释器安全执行算术/列表代码、拒绝 `import` / `open` / `__import__` / 属性访问 / 幂炸弹、输出截断留说明、`Session` 复用变量与 `close()` |
| `mcp_server.py` | Ch27 27.3 | 是 | 标准库（最小等价实现；官方 SDK 对应 `mcp>=2.0`） | `python3 code/part-5/mcp_client.py`（自动拉起 `--http`）；也可 `python3 code/part-5/mcp_server.py --http --port 3001` | 三种原语一次写齐：`tools`（`search_notes` / `create_note` / `delete_note`）、`resources`（固定 URI + 模板 URI + JSON 资源）、`prompts`（多轮消息模板） |
| `mcp_client.py` | Ch27 27.4 | 是 | 标准库（最小等价实现；官方 SDK 对应 `mcp>=2.0`） | `python3 code/part-5/mcp_client.py` | 3001 端口无服务时自动拉起 server；发现工具 → 调用 `create_note` / `search_notes` → 不存在工具 `is_error=True` → 列表/读取资源与模板 → 渲染提示模板；再验证 stdio 与进程内两种连接 |
| `a2a_server.py` | Ch27 27.5 | 是 | 标准库 | `python3 code/part-5/a2a_client.py`（自动拉起）；或 `python3 code/part-5/a2a_server.py`（持续监听 `127.0.0.1:9100`） | Agent Card 自述页（v1.0 的 `supportedInterfaces` 数组）；JSON-RPC `SendMessage` / `GetTask`；未找到任务返回 `-32001`；任务停在 `INPUT_REQUIRED` 后交付 artifact |
| `a2a_client.py` | Ch27 27.6 | 是 | 标准库 | `python3 code/part-5/a2a_client.py` | 9100 端口无服务时自动拉起 server；发现 Agent Card → 挑技能 → `SendMessage` 派活 → 处理反问再发 → `GetTask` 到完成 → 打印成果 → 清理子进程 |
| `x402_demo.py` | Ch27 27.7 | 是 | 标准库 | `python3 code/part-5/x402_demo.py` | 第一次 GET 撞 402 并读到 `PAYMENT-REQUIRED` 报价；构造假支付凭据重试带 `PAYMENT-SIGNATURE`；服务端先验后干返回 200 与 `PAYMENT-RESPONSE` 回执。⚠️ 流程与三个头名已核对，报价/支付凭据两个 JSON 对象的字段名是教学骨架，接入前需按 x402 规范目录逐字段核对 |

## 说明

- 正文每章（Ch23–Ch27）的 demo 段落都给了运行命令、5–10 行预期输出和“只需看懂哪几行”的导读；本目录表格里的“你会看到什么”与正文一致，可对照阅读。
- 全部示例无需 API key、无需联网、不启动外部服务；临时文件只落在 `tempfile` 临时目录并在结束时清理。
- `naive_rag.py` 与 `agentic_rag.py` 用本地 TF-IDF 向量替代 embedding API 与向量库；`tool_calling.py`、`agentic_rag.py` 用确定性的本地玩具模型替代大模型 API，保留原教学函数名、类名与调用契约。
- `code_exec_e2b.py` 是离线安全演示，用 AST 白名单解释器展示 `ExecResult` / `run_python` / `Session` 契约与隔离边界，**不是真正的沙箱**，不能替代 E2B / 容器 / 微型虚拟机 / 远程沙箱；它不使用 `exec`/`eval`，也不执行任意模型输出。
- `mcp_server.py` / `mcp_client.py` 因默认环境未安装官方 SDK（尝试安装 `mcp>=2.0` 不可用），采用纯标准库的 MCP-like JSON-RPC 最小等价实现；保留官方 SDK 2.x 的 `MCPServer`、`@mcp.tool`、`@mcp.resource`、`@mcp.prompt`、`Client`、`StdioServerParameters` 写法与三种原语概念，装饰器下的函数体与正文一致。装好官方 SDK 后只需替换导入/客户端壳。
- `a2a_server.py`、`mcp_server.py --http` 是服务进程，单独运行会阻塞监听；推荐用对应 client 一键自动拉起并自动清理。
- 文件头统一为：`# runnable: yes` / `# depends: ...` / `# usage: ...` + 中文说明。