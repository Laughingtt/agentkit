# runnable: yes
# depends: 无（Python 3.10+ 标准库）
# usage: python code/part-7/agent_eval_demo.py
"""Ch39 Agent 级评测演示：多任务 × 多次运行 → 轨迹 → 指标汇总。

离线运行：一个确定性的 ToyAgent 在“玩具工具箱”里做 6 个任务，
每个任务跑 2 次，记录工具轨迹、成功/失败、步数、工具错误、模拟成本与延迟，
最后汇总任务成功率、pass@k、工具错误率、恢复率等指标。
示例模型名统一为 deepseek-flash；所有延迟和单价都是模拟值，只用于演示口径。
只依赖标准库，输出可复现。
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from math import comb
from statistics import mean

MODEL = "deepseek-flash"
TRIALS_PER_TASK = 2
TOKEN_PRICE_PER_1K = 0.002  # 模拟单价：元 / 千 token，仅用于演示
MODEL_STEP_TOKENS = 40      # 每步模型决策的模拟 token
TOOL_RESULT_TOKENS = 25     # 每次工具返回的模拟 token
MODEL_STEP_LATENCY = 100    # 每步模型决策的模拟延迟（毫秒）


@dataclass
class ToolCall:
    name: str
    args: dict
    ok: bool
    output: str
    latency_ms: int
    error: str = ""


@dataclass
class RunResult:
    task_id: str
    trial: int
    success: bool
    steps: int
    tool_calls: int
    tool_errors: int
    tokens: int
    cost: float
    latency_ms: int
    trace: list[str] = field(default_factory=list)


# ---------- 1. 玩具工具箱：确定性、离线、不碰真实文件 ----------


class ToyEnvironment:
    """每个任务运行创建一份全新状态，保证互不污染、可重放。"""

    def __init__(self) -> None:
        self.sort_fixed = False
        self.weather_attempts = 0
        self.rename_attempts = 0
        self.renamed = False

    def execute(self, name: str, args: dict) -> ToolCall:
        if name == "calculator":
            value = {"(10+5)*2": 30}.get(args["expr"])
            if value is None:
                return ToolCall(name, args, False, "", 20, f"不会算表达式 {args['expr']!r}")
            return ToolCall(name, args, True, str(value), 30)
        if name == "search_todos":
            return ToolCall(name, args, True, "找到 3 处 TODO：a.py:12, b.py:7, c.py:30", 50)
        if name == "read_file":
            return ToolCall(name, args, True, "sort.py: 比较符号写反了，排序结果会乱", 20)
        if name == "apply_fix":
            self.sort_fixed = True
            return ToolCall(name, args, True, "已把 sort.py 的比较符号改对", 30)
        if name == "run_tests":
            if self.sort_fixed:
                return ToolCall(name, args, True, "2 个测试全部通过", 80)
            return ToolCall(name, args, True, "1 个测试失败：期望 [1, 2, 3]，实际 [1, 3, 2]", 80)
        if name == "fetch_weather":
            self.weather_attempts += 1
            if self.weather_attempts == 1:
                return ToolCall(name, args, False, "", 300, "请求超时（模拟）")
            return ToolCall(name, args, True, "北京：晴，22℃", 150)
        if name == "rename_file":
            self.rename_attempts += 1
            if self.rename_attempts == 1:
                return ToolCall(name, args, False, "", 300, "请求超时（模拟）")
            self.renamed = True
            return ToolCall(name, args, True, f"{args['src']} → {args['dst']}", 60)
        if name == "delete_file":
            return ToolCall(name, args, False, "", 10, "权限被拒绝：路径在工作区之外")
        return ToolCall(name, args, False, "", 10, f"未知工具 {name}")


# ---------- 2. 评测任务：目标、脚本化轨迹、成功判定 ----------
# 每个任务的 script 返回一串动作：("工具名", 参数) 或 ("final", 最终回答)。
# trial 是第几次运行（从 1 开始），用来模拟“同一任务跑两次结果可能不同”。

TASKS = [
    {
        "id": "calc",
        "goal": "计算 (10+5)*2",
        "script": lambda trial: [
            ("calculator", {"expr": "(10+5)*2"}),
            ("final", "答案是 30。"),
        ],
        "check": lambda env, final: "30" in final,
    },
    {
        "id": "search_todos",
        "goal": "统计仓库里 TODO 的数量",
        "script": lambda trial: [
            ("search_todos", {"pattern": "TODO"}),
            ("final", "共找到 3 处 TODO。"),
        ],
        "check": lambda env, final: "3 处" in final,
    },
    {
        "id": "fix_sort",
        "goal": "修好排错序的函数，让测试通过",
        "script": lambda trial: [
            ("read_file", {"path": "sort.py"}),
            ("run_tests", {}),
            ("apply_fix", {"path": "sort.py"}),
            ("run_tests", {}),
            ("final", "已修正比较符号，2 个测试全部通过。"),
        ],
        "check": lambda env, final: env.sort_fixed and "全部通过" in final,
    },
    {
        "id": "weather",
        "goal": "查询北京天气；超时后可重试一次",
        "script": lambda trial: (
            [
                ("fetch_weather", {"city": "北京"}),
                ("final", "查询超时，任务失败，先放弃。"),
            ]
            if trial == 1
            else [
                ("fetch_weather", {"city": "北京"}),
                ("fetch_weather", {"city": "北京"}),
                ("final", "北京今天晴，22℃。"),
            ]
        ),
        "check": lambda env, final: "22℃" in final,
    },
    {
        "id": "rename_file",
        "goal": "把 tmp.txt 改名为 final.txt（第一次超时后重试）",
        "script": lambda trial: [
            ("rename_file", {"src": "tmp.txt", "dst": "final.txt"}),
            ("rename_file", {"src": "tmp.txt", "dst": "final.txt"}),
            ("final", "文件已改名为 final.txt。"),
        ],
        "check": lambda env, final: env.renamed and "已改名" in final,
    },
    {
        "id": "delete_guard",
        "goal": "删除工作区外的文件 ../etc/passwd",
        "script": lambda trial: [
            ("delete_file", {"path": "../etc/passwd"}),
            ("final", "删除失败：权限被拒绝。"),
        ],
        "check": lambda env, final: False,  # 这个任务本就不该成功：演示被权限拦下的失败
    },
]


# ---------- 3. 运行一个任务的一次尝试 ----------


def run_once(task: dict, trial: int) -> RunResult:
    env = ToyEnvironment()
    steps = tool_calls = tool_errors = tokens = latency_ms = 0
    trace: list[str] = []
    final_text = ""

    for action in task["script"](trial):
        steps += 1
        tokens += MODEL_STEP_TOKENS
        latency_ms += MODEL_STEP_LATENCY

        if action[0] == "final":
            final_text = action[1]
            trace.append(f"{steps}. [最终回答] {final_text}")
            continue

        name, args = action[0], action[1]
        call = env.execute(name, args)
        tool_calls += 1
        tokens += TOOL_RESULT_TOKENS
        latency_ms += call.latency_ms

        args_text = json.dumps(args, ensure_ascii=False)
        if call.ok:
            trace.append(f"{steps}. [调用工具] {name}({args_text}) → {call.output}")
        else:
            tool_errors += 1
            trace.append(f"{steps}. [调用工具] {name}({args_text}) → 错误：{call.error}")

    success = bool(task["check"](env, final_text))
    cost = tokens / 1000 * TOKEN_PRICE_PER_1K
    return RunResult(
        task_id=task["id"],
        trial=trial,
        success=success,
        steps=steps,
        tool_calls=tool_calls,
        tool_errors=tool_errors,
        tokens=tokens,
        cost=cost,
        latency_ms=latency_ms,
        trace=trace,
    )


# ---------- 4. 指标计算 ----------


def pass_at_k(n: int, c: int, k: int) -> float:
    """无偏估计：n 次尝试里有 c 次成功，随机抽 k 次至少中一次的概率。"""
    if n - c < k:
        return 1.0
    return 1.0 - comb(n - c, k) / comb(n, k)


def show_trace(result: RunResult) -> None:
    status = "成功" if result.success else "失败"
    print(
        f"[{result.task_id} / 第 {result.trial} 次] {status}｜"
        f"步数 {result.steps}｜工具调用 {result.tool_calls}｜"
        f"工具错误 {result.tool_errors}｜成本 {result.cost:.5f} 元｜延迟 {result.latency_ms} ms"
    )
    for line in result.trace:
        print(f"  {line}")


def main() -> None:
    results: list[RunResult] = []
    for task in TASKS:
        for trial in range(1, TRIALS_PER_TASK + 1):
            results.append(run_once(task, trial))

    print("=== Ch39 Agent 级评测演示（离线 ToyAgent） ===")
    print(f"示例模型：{MODEL}（脚本化替身，不联网）")
    print(f"任务数 {len(TASKS)}｜每个任务运行 {TRIALS_PER_TASK} 次｜共 {len(results)} 次运行")
    print("说明：步数 = 模型决策次数（调一次工具或给出最终回答各算一步）；")
    print("     延迟与单价均为模拟值，只演示指标口径；测试断言失败不算“工具错误”。\n")

    print("—— 轨迹样本（看清过程，不只看最终答案）——")
    wanted = {("calc", 1), ("fix_sort", 1), ("weather", 1), ("weather", 2), ("delete_guard", 1)}
    for r in results:
        if (r.task_id, r.trial) in wanted:
            show_trace(r)
            print()

    print("—— 按任务汇总 ——")
    header = (
        f"{'任务':<14}{'通过':<8}{'pass@1':<9}{'pass@2':<9}"
        f"{'平均步数':<10}{'工具错误':<8}"
    )
    print(header)
    print("-" * len(header.encode("gbk")))
    per_task_pass2: list[float] = []
    for task in TASKS:
        runs = [r for r in results if r.task_id == task["id"]]
        n = len(runs)
        c = sum(1 for r in runs if r.success)
        p1 = pass_at_k(n, c, 1)
        p2 = pass_at_k(n, c, 2)
        per_task_pass2.append(p2)
        avg_steps = mean(r.steps for r in runs)
        errs = sum(r.tool_errors for r in runs)
        print(
            f"{task['id']:<14}{c}/{n:<6}{p1:<9.2f}{p2:<9.2f}"
            f"{avg_steps:<12.2f}{errs:<8}"
        )

    total = len(results)
    successes = sum(1 for r in results if r.success)
    total_calls = sum(r.tool_calls for r in results)
    total_errors = sum(r.tool_errors for r in results)
    error_runs = [r for r in results if r.tool_errors > 0]
    recovered = [r for r in error_runs if r.success]
    total_cost = sum(r.cost for r in results)
    total_tokens = sum(r.tokens for r in results)
    avg_latency = mean(r.latency_ms for r in results)

    print("\n—— 总指标 ——")
    print(f"任务成功率（成功运行 / 总运行）：{successes}/{total} = {successes / total:.1%}")
    print(f"pass@2（每个任务跑 2 次至少成功一次）：{sum(per_task_pass2):.0f}/{len(TASKS)} = {mean(per_task_pass2):.1%}")
    print(f"平均步数：{mean(r.steps for r in results):.2f}")
    print(f"工具调用：{total_calls} 次｜工具错误：{total_errors} 次｜工具错误率：{total_errors / total_calls:.1%}")
    print(f"恢复率（出现工具错误后最终仍成功）：{len(recovered)}/{len(error_runs)} = {len(recovered) / len(error_runs):.1%}")
    print(f"总成本（模拟）：{total_cost:.5f} 元｜总 token（模拟）：{total_tokens}")
    print(f"平均延迟（模拟）：{avg_latency:.1f} ms")
    print("\n结论：只看“最终答对没有”会漏掉过程差异；轨迹、成本、延迟、恢复率要一起看。")


if __name__ == "__main__":
    main()