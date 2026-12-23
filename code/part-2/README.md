# Part 2 示例代码

本目录的所有脚本都可直接运行：离线、确定性、不需要 API key 或网络服务。
**请从仓库根目录执行**（Python ≥ 3.10，已在 Python 3.12 验证）。

依赖：

- 仅标准库：`llm_evolution_demo.py`、`agent_history_demo.py`、`protocol_roles_demo.py`、`react_loop.py`
- `numpy`：`modern_variants_demo.py`

安装第三方依赖：

```bash
pip install numpy
```

| 文件 | 对应章节 | 是否可运行 | 依赖 | 运行命令 | 你会看到什么 |
|---|---|---|---|---|---|
| [`llm_evolution_demo.py`](llm_evolution_demo.py) | Ch6 | 是 | stdlib | `python3 code/part-2/llm_evolution_demo.py` | 同一迷你语料上，Encoder-only 完形填空、Decoder-only 因果续写、Encoder-Decoder 逆序生成的逐步输出与信息流对比 |
| [`modern_variants_demo.py`](modern_variants_demo.py) | Ch7 | 是 | numpy（`pip install numpy`） | `python3 code/part-2/modern_variants_demo.py` | RMSNorm 归一化校验、RoPE 长度保持与相对位置性质、SwiGLU 门控验证、GQA 头共享与 KV 缓存节省比例 |
| [`agent_history_demo.py`](agent_history_demo.py) | Ch8 | 是 | stdlib | `python3 code/part-2/agent_history_demo.py` | 同一“拿钥匙→开锁→送包裹”任务中，Symbolic / Reactive / Hybrid / BDI 四类 Agent 的执行过程与成败差异 |
| [`protocol_roles_demo.py`](protocol_roles_demo.py) | Ch9 | 是 | stdlib | `python3 code/part-2/protocol_roles_demo.py` | 本地 MCP 消息流（教学版 initialize → tools/list → tools/call 及错误信封）和 A2A 消息流（Agent Card、Task 状态机、completed/canceled；演示用旧版 JSON-RPC 方法名，现行规范见 Part 4 Ch18/Ch19） |
| [`react_loop.py`](react_loop.py) | Ch10 | 是 | stdlib | `python3 code/part-2/react_loop.py` | 「法国首都人口两倍」问题的 Thought → Action → Observation 循环（两轮查算 + 一次收尾），最终打印 `420 万` |
