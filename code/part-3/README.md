# Part 3 示例代码

本目录是 Part 3 概念的最小可运行教学实现，所有脚本都可直接运行：离线、确定性、仅用标准库、不需要 API key 或网络服务。
**请从仓库根目录执行**（Python ≥ 3.10，已在 Python 3.12 验证）；生产工程实现见 Part 4 / Part 5。

依赖：Python 标准库（无第三方依赖）。

| 文件 | 对应章节 | 是否可运行 | 依赖 | 运行命令 | 你会看到什么 |
|---|---|---|---|---|---|
| [`cognitive_arch_demo.py`](cognitive_arch_demo.py) | Ch11 | 是 | stdlib | `python3 code/part-3/cognitive_arch_demo.py [可选的一句话]` | 感知 → 记忆 → 规划 → 行动 → 观察 的三轮认知闭环：查天气、判断下雨、发出提醒并结束；也可传入任意一句话（如 `"你好"` 或不认识的城市），会走聊天 / 查不到数据的温和分支，不会报 KeyError |
| [`reflexion_demo.py`](reflexion_demo.py) | Ch12 | 是 | stdlib | `python3 code/part-3/reflexion_demo.py` | 第一次点餐因超预算/缺素食失败，反思写入“错题本”，第二次带教训重试并通过的完整循环 |
| [`plan_execute.py`](plan_execute.py) | Ch12 | 是 | stdlib | `python3 code/part-3/plan_execute.py` | Planner / Executor / Replanner 状态机执行过程：B 家取价失败触发重规划，改用备用源后完成比较 |
| [`memory_store.py`](memory_store.py) | Ch13 | 是 | stdlib | `python3 code/part-3/memory_store.py` | 写入 4 条记忆、按“重要度 ÷ 距今时间”检索排序、按阈值遗忘低分记忆的结果 |
| [`multi_agent_min.py`](multi_agent_min.py) | Ch14 | 是 | stdlib | `python3 code/part-3/multi_agent_min.py` | researcher 产出材料并通过 handoff 消息交给 writer，writer 生成成稿的过程 |
| [`cascade_router.py`](cascade_router.py) | Ch15 | 是 | stdlib | `python3 code/part-3/cascade_router.py` | 规则层（白名单）→ 小模型替身（用规则模拟）→ 中心大模型替身 的四组对比：白名单指令留在规则层、短句由“小模型（模拟）”处理、问句与长复杂请求升级到中心 LLM |