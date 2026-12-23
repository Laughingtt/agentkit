# 配套示例代码

全部示例都按 Part 分目录，**每个文件都可直接运行**（文件头有 `# runnable: yes`、`# depends:`、`# usage:`）。默认不联网、不需要 API key；需要真实外部服务的模块提供了本地确定性模拟或说明。

## 运行方式

在仓库根目录执行：

```bash
python3 code/part-1/attention.py          # 运行单个 demo
python3 code/part-4/mcp_client_min.py     # 会自动拉起对应的最小 server
python3 tools/run_demos.py                # 一次跑完全部 demo（跳过常驻 server 文件）
python3 tools/run_demos.py part-5         # 只跑某个 Part
```

每个 Part 的 `README.md` 列了该目录**每个文件对应的章节、依赖、运行命令与预期输出**；建
议按章节顺序边读边跑，遇到抽象的段落先看 demo 输出再回头看文字。

## 目录

| 目录 | 内容 | 依赖 |
|---|---|---|
| [`part-1/`](part-1/) | 大模型基础（AI/ML/DL、MLP、注意力、分词、偏好对齐） | Python 标准库 / NumPy / PyTorch |
| [`part-2/`](part-2/) | LLM 与 Agent 演进（LLM 演进、现代组件、Agent 史、协议角色、ReAct） | Python 标准库 / NumPy / PyTorch |
| [`part-3/`](part-3/) | Agent 原理（认知架构、三大范式、记忆、多 Agent、混合路由） | Python 标准库 |
| [`part-4/`](part-4/) | Harness 工程（主循环、MCP、A2A、压缩、会话树、权限、钩子、隔离） | Python 标准库 |
| [`part-5/`](part-5/) | Agent 功能实现（工具调用、RAG、记忆、规划、多 Agent、代码执行、协议集成） | Python 标准库（可选官方 MCP SDK） |
| [`part-6/`](part-6/) | 工业落地（可观测性、评测、红队、路由成本、合规、上线门禁） | Python 标准库 |

## 约定

- 文件头：`# runnable: yes` / `# depends: <依赖>` / `# usage: python code/part-N/xxx.py`
- 注释用中文，说明**意图**而不是复述语法
- 默认离线、确定性；外部 API/服务通过本地玩具模型或可选分支处理
- 修改代码后请至少运行一次，并同步正文里引用的代码片段与输出描述