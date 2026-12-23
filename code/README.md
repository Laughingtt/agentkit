# 配套示例代码

全部示例都按 Part 分目录，**每个文件都可直接运行**（文件头有 `# runnable: yes`、`# depends:`、`# usage:`）。默认不联网、不需要 API key；需要真实外部服务的模块提供了本地确定性模拟或说明。Part 7 另有 `part-7/` 与综合项目 `mini-coding-agent/`（运行方式见下）。

## 运行方式

在仓库根目录执行：

```bash
python3 code/part-1/attention.py          # 运行单个 demo
python3 code/part-4/mcp_client_min.py     # 会自动拉起对应的最小 server
python3 tools/run_demos.py                # 一次跑完全部 demo（跳过常驻 server 文件）
python3 tools/run_demos.py part-5         # 只跑某个 Part
```

Part 7 的代码路径：

```bash
python3 code/part-7/reliability_demo.py      # Ch35 失败重试、幂等、checkpoint 恢复
python3 code/part-7/debug_lab_demo.py        # Ch37 故意出错的迷你 Agent + 修复对照
python3 code/part-7/structured_output_demo.py  # Ch38 结构化输出
python3 code/part-7/agent_eval_demo.py       # Ch39 Agent 级评测
python3 code/part-7/computer_use_demo.py     # Ch41 网页状态机模拟

# Ch36 综合项目：mini coding agent（默认离线 mock 模型，配置 API key 后可接真实兼容接口）
python3 code/mini-coding-agent/run_demo.py
```

每个 Part 的 `README.md` 列了该目录**每个文件对应的章节、依赖、运行命令与预期输出**；建议按章节顺序边读边跑，遇到抽象的段落先看 demo 输出再回头看文字。

## Python / 虚拟环境 / 安装

默认 demo 只用 Python 标准库（建议 **Python 3.10+**）；只有 `part-1` / `part-2` 的少数 demo 需要 NumPy 或 PyTorch。先在仓库根目录确认：

```bash
python3 --version        # Windows 可试：py -3 --version
```

推荐为项目建一个独立虚拟环境（venv），避免装包冲突：

```bash
# macOS / Linux
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install --upgrade pip

# Windows PowerShell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1

# Windows cmd
py -3 -m venv .venv
.venv\Scripts\activate.bat
```

需要可选依赖时再装：

```bash
python3 -m pip install numpy      # 少数 Part 1 / Part 2 demo
python3 -m pip install torch      # 个别训练/注意力 demo（体积较大）
```

**离线 / 无 API key：** 所有默认 demo 都不联网、不需要 API key；MCP/A2A/评测/路由等需要外部服务的地方都用本地确定性替身。Part 7 的 mini coding agent 默认用离线 mock 模型；只有显式配置环境变量（如 `LLM_API_KEY`、`LLM_BASE_URL`，以该项目 README 为准）才会走真实 API。**不要把密钥写进代码或提交到仓库。**

### 常见报错

| 现象 | 原因 | 处理 |
|---|---|---|
| `python3: command not found` / `不是内部或外部命令` | Python 未安装或未加入 PATH | 重装并勾选 Add to PATH；Windows 试 `py -3` |
| `No such file or directory: 'code/...'` | 不在仓库根目录 | 先 `cd` 到仓库根目录再运行 |
| `ModuleNotFoundError: No module named 'numpy'` / `'torch'` | 缺可选依赖 | 激活 venv 后 `python3 -m pip install numpy`（或 `torch`） |
| `externally-managed-environment` | 系统 Python 禁止直接装包 | 用 `venv`，在虚拟环境里装 |
| `Address already in use` | 端口被旧进程占用 | 关掉旧终端/进程；示例默认只绑本机 |
| 运行 server 脚本后一直不退出 | 常驻服务在等待连接 | 按 `Ctrl+C` 停止，或改跑配套的 client 脚本 |
| PowerShell 禁止运行 Activate.ps1 | 执行策略限制 | 改用 cmd 的 `activate.bat`，或按提示调整策略 |

更多零基础说明见 [`../part-0-读前须知/README.md`](../part-0-读前须知/README.md) 第 9 节。

## 目录

| 目录 | 内容 | 依赖 |
|---|---|---|
| [`part-1/`](part-1/) | 大模型基础（AI/ML/DL、MLP、注意力、分词、偏好对齐） | Python 标准库 / NumPy / PyTorch |
| [`part-2/`](part-2/) | LLM 与 Agent 演进（LLM 演进、现代组件、Agent 史、协议角色、ReAct） | Python 标准库 / NumPy / PyTorch |
| [`part-3/`](part-3/) | Agent 原理（认知架构、三大范式、记忆、多 Agent、混合路由） | Python 标准库 |
| [`part-4/`](part-4/) | Harness 工程（主循环、MCP、A2A、压缩、会话树、权限、钩子、隔离） | Python 标准库 |
| [`part-5/`](part-5/) | Agent 功能实现（工具调用、RAG、记忆、规划、多 Agent、代码执行、协议集成） | Python 标准库（可选官方 MCP SDK） |
| [`part-6/`](part-6/) | 工业落地（可观测性、评测、红队、路由成本、合规、上线门禁） | Python 标准库 |
| `part-7/` | 实战与进阶（Ch35–Ch42：部署可靠性、调试实验、结构化输出、Agent 级评测、computer-use 等） | Python 标准库（可选） |
| `mini-coding-agent/` | Ch36 综合项目：mini coding agent（CLI、主循环、工具、权限、沙箱、会话 JSONL、hooks、trace、评测；默认离线，可选接真实模型） | Python 标准库（可选真实模型 SDK，见项目 README） |

## 约定

- 文件头：`# runnable: yes` / `# depends: <依赖>` / `# usage: python code/part-N/xxx.py`
- 注释用中文，说明**意图**而不是复述语法
- 默认离线、确定性；外部 API/服务通过本地玩具模型或可选分支处理
- 修改代码后请至少运行一次，并同步正文里引用的代码片段与输出描述