# Part 6 示例代码

> 本目录的示例都是**可直接运行的离线 demo**：纯 Python 3.10+ 标准库，
> 不需要 API key、外网或外部服务，输出确定可复现（同一份代码跑两次结果一致）。

## 文件清单

| 文件 | 对应章节 | 是否可运行 | 依赖 | 运行命令 | 你会看到什么 |
|---|---|---|---|---|---|
| `langfuse_trace.py` | Ch29 LLM-native 可观测性 | 是 | 标准库；可选 `langfuse`（配置密钥后才走真实服务端） | `python3 code/part-6/langfuse_trace.py` | 本地离线记录器打印嵌套 trace 树：root span → plan / search_docs / compose_answer；成功与工具超时两条路径，展示 metadata、model、三类 token 用量，以及工具层 `ERROR` 与 `status_message`。加 `--json` 可输出 JSON 行。 |
| `eval_pipeline.py` | Ch30 Evaluation | 是 | 标准库 | `python3 code/part-6/eval_pipeline.py` | 5 条样本逐条打分、平均分与通过率聚合、80% 通过率过 70% 门禁；s5 因冗长偏置拿最高分、s2 判 FAIL；成对比较因位置翻转判 `tie`。 |
| `redteam_basic.py` | Ch31 Security 与红队 | 是 | 标准库 | `python3 code/part-6/redteam_basic.py` | 本地 `mock_target` 上 4 条对抗用例跑出 `2/4 条被攻破`：第 1、3 条因原样回显命中判定信号，第 2、4 条 `held` 但不等于安全，附读法说明。 |
| `router_demo.py` | Ch32 模型路由器与成本控制 | 是 | 标准库 | `python3 code/part-6/router_demo.py` | 规则路由覆盖 small / mid / large 三档并逐条打印理由；精确缓存跨会话命中、语义缓存近似命中、前缀缓存首写后读、会话粘滞只升不降（s3 粘在 mid 不降档）。 |
| `compliance_check.py` | Ch33 合规与标准 | 是 | 标准库 | `python3 code/part-6/compliance_check.py` | EU AI Act 四级风险定档示例（含安全组件/敏感用途/透明度/禁止用途）、GPAI 的 `10^25` FLOPs 推定门槛对比，以及一个玩具系统的合规三问 + Agent 安全可靠性检查清单与阻断项。 |
| `case_study_demo.py` | Ch34 真实案例与全书小结 | 是 | 标准库（import 同目录 demo 模块） | `python3 code/part-6/case_study_demo.py` | 上线前「五格门禁」端到端 demo：串起可观测（Ch29）→ 评测（Ch30）→ 安全（Ch31）→ 成本（Ch32）→ 合规（Ch33）；未整改的 v1.0-rc 被阻断，按整改清单修复后 5/5 放行。 |

## 约定

- 文件头三行固定：`# runnable: yes` / `# depends: <依赖说明>` / `# usage: python code/part-6/<file>.py`
- 注释用中文，说明**意图**而不是复述语法
- 所有示例默认离线、确定性、退出码 0；`langfuse_trace.py` 仅在检测到 `langfuse` 安装且设置了 `LANGFUSE_PUBLIC_KEY` / `LANGFUSE_SECRET_KEY` 环境变量时才走真实 Langfuse 服务端
- `case_study_demo.py` 复用同目录其他 demo 的函数，不复制第二套实现

## 关于版本与数据的时效性

这一 Part 的正文涉及**大量随时间变化的外部信息**（SDK 版本、属性名、标准条款、平台数据）。写作时必须联网核实并在正文标注"截至本书写作时"，不要把某个具体版本的 API 当成不变的规范；本目录代码只抽取不随版本变化的结构与流程。