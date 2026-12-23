# runnable: yes
# depends: 无（Python 3.10+ 标准库）
# usage: python code/part-7/reliability_demo.py
"""Part 7 Ch35 配套 demo：失败重试、幂等、checkpoint 恢复、限流与预算。

这是一个离线、确定性的"玩具运行时"。它不调用真实模型和真实仓库，只用
一个模拟时钟、一个内存账本和一份 JSON 检查点，把 Ch35 里最容易被忽略的
几件事跑给你看：

1. 天真重跑会造成重复扣款（没有幂等键）；
2. 短暂失败要重试，但重试前要等一会儿（退避），被限流时也要等；
3. 进程在"副作用已经发生、checkpoint 还没写"时崩溃，恢复后靠幂等键
   保证同一笔订单不会被处理第二次；
4. 预算用尽时应该保存进度并停下，而不是硬跑或丢掉进度。

真实系统里这些状态通常放在数据库、队列和对象存储里；这里的"假时钟"
不会真的 sleep，所以每次运行输出完全一致。
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field


# ---------------------------------------------------------------------------
# 基础零件：模拟时钟、检查点存储、错误、预算
# ---------------------------------------------------------------------------

class SimClock:
    """假时钟：sleep 只是把 now 往前拨，不真的等待，保证 demo 可复现。"""

    def __init__(self) -> None:
        self.now = 0

    def sleep(self, ticks: int) -> None:
        self.now += ticks


class TransientError(Exception):
    """临时错误：等一会儿再试可能就好了（比如网络抖动、服务短暂不可用）。"""


class SimulatedCrash(Exception):
    """模拟进程突然被杀：后面的代码（包括写 checkpoint）都来不及执行。"""


class BudgetExceeded(Exception):
    """预算用尽：本次运行必须优雅停下，但已完成的进度不能丢。"""


class CheckpointStore:
    """最小的检查点存储：task_id -> 一段 JSON 文本。

    真实项目常把这里换成数据库表、Redis 或对象存储；接口只要保住
    "按任务保存/读取一份可序列化状态"即可。
    """

    def __init__(self) -> None:
        self._data: dict[str, str] = {}

    def save(self, task_id: str, state: dict) -> None:
        self._data[task_id] = json.dumps(state, ensure_ascii=False, sort_keys=True)

    def load(self, task_id: str) -> dict | None:
        raw = self._data.get(task_id)
        return json.loads(raw) if raw is not None else None


@dataclass
class Budget:
    """预算护栏：限制一次运行最多做多少次工具调用（真实系统还会限 token/钱/时间）。"""

    max_tool_calls: int
    tokens_per_call: int = 150
    tool_calls_used: int = 0

    def spend_tool_call(self) -> None:
        if self.tool_calls_used >= self.max_tool_calls:
            raise BudgetExceeded(
                f"工具调用预算用尽（{self.tool_calls_used}/{self.max_tool_calls}）"
            )
        self.tool_calls_used += 1

    @property
    def tokens_used(self) -> int:
        return self.tool_calls_used * self.tokens_per_call


class RateLimiter:
    """滑动窗口限流：window 个时间单位内最多放行 limit 次调用。"""

    def __init__(self, limit: int = 2, window: int = 10, clock: SimClock | None = None,
                 log=None) -> None:
        self.limit = limit
        self.window = window
        self.clock = clock or SimClock()
        self.log = log or (lambda msg: None)
        self.calls: list[int] = []

    def acquire(self) -> None:
        now = self.clock.now
        self.calls = [t for t in self.calls if t + self.window > now]
        if len(self.calls) >= self.limit:
            wait = self.calls[0] + self.window - now
            self.log(f"t={now} [限流] 本窗口已用满 {self.limit}/{self.limit}，等待 {wait} 个时间单位")
            self.clock.sleep(wait)
            now = self.clock.now
            self.calls = [t for t in self.calls if t + self.window > now]
        self.calls.append(now)


# ---------------------------------------------------------------------------
# 外部世界：账本（副作用）与幂等键
# ---------------------------------------------------------------------------

class Ledger:
    """模拟"真正发生了的外部动作"，例如发货、扣款、发短信。

    - transient_failures: {order_id: 前几次调用失败}，用来模拟网络抖动；
    - done_keys: 已经成功处理过的幂等键，用来挡住重复执行。
    """

    def __init__(self, transient_failures: dict[str, int] | None = None) -> None:
        self.transient_failures = dict(transient_failures or {})
        self.actions: list[str] = []
        self.done_keys: dict[str, str] = {}
        self.duplicates = 0

    def deliver(self, order_id: str, idempotency_key: str | None) -> str:
        # 先查幂等键：同一件事做过一次，就直接返回上一次的结果
        if idempotency_key is not None and idempotency_key in self.done_keys:
            self.duplicates += 1
            return "duplicate"
        left = self.transient_failures.get(order_id, 0)
        if left > 0:
            self.transient_failures[order_id] = left - 1
            raise TransientError(f"模拟网络抖动（还剩 {left - 1} 次失败）")
        self.actions.append(order_id)
        if idempotency_key is not None:
            self.done_keys[idempotency_key] = order_id
        return "executed"


# ---------------------------------------------------------------------------
# 天真版：失败就退出、重跑从头来
# ---------------------------------------------------------------------------

def naive_attempt(ledger: Ledger, orders: list[str], log) -> list[str]:
    """没有任何保护：每一步直接调用一次，失败就整个退出，重跑从第一单开始。"""
    completed: list[str] = []
    for order in orders:
        try:
            # 故意不传幂等键：模拟没有任何去重保护的"天真调用"
            ledger.deliver(order, idempotency_key=None)
        except TransientError as exc:
            log(f"  [失败] {order}：{exc}，整个任务退出")
            break
        completed.append(order)
        log(f"  [完成] {order}")
    return completed


# ---------------------------------------------------------------------------
# 可靠版：checkpoint + 重试退避 + 幂等键 + 限流 + 预算
# ---------------------------------------------------------------------------

@dataclass
class TaskState:
    cursor: int = 0
    completed: list[str] = field(default_factory=list)
    retries_total: int = 0

    def to_dict(self) -> dict:
        return {
            "cursor": self.cursor,
            "completed": self.completed,
            "retries_total": self.retries_total,
        }


@dataclass
class RunResult:
    status: str          # finished / paused_budget
    state: TaskState
    log_lines: list[str] = field(default_factory=list)


class ReliableRunner:
    """把"每一步可能失败"的长任务跑成"崩溃后还能接着跑"的任务。"""

    def __init__(self, task_id: str, state_store: CheckpointStore, ledger: Ledger,
                 clock: SimClock, limiter: RateLimiter, log, crash_on: str | None = None,
                 max_steps: int = 20) -> None:
        self.task_id = task_id
        self.state_store = state_store
        self.ledger = ledger
        self.clock = clock
        self.limiter = limiter
        self.log = log
        self.crash_on = crash_on
        self.crashed = False
        self.max_steps = max_steps

    def _save(self, state: TaskState) -> None:
        self.state_store.save(self.task_id, state.to_dict())
        self.log(f"t={self.clock.now} [checkpoint] 已保存进度：{state.completed}")

    def _call_with_retry(self, order: str, state: TaskState, budget: Budget) -> str:
        """调用一次外部动作；失败按 1、2、4… 退避重试，最多 4 次。"""
        idempotency_key = f"deliver-{order}"
        backoff = 1
        for attempt in range(1, 5):
            # 先过限流闸门；被限流时假时钟会往前走
            self.limiter.acquire()
            budget.spend_tool_call()
            self.log(
                f"t={self.clock.now} [{order}] 第 {attempt} 次调用 deliver"
                f"（幂等键={idempotency_key}，tokens={budget.tokens_per_call}）"
            )
            try:
                status = self.ledger.deliver(order, idempotency_key)
            except TransientError as exc:
                state.retries_total += 1
                self.log(f"t={self.clock.now} [{order}] 临时失败：{exc}；等待 {backoff} 后重试")
                self.clock.sleep(backoff)
                backoff *= 2
                continue
            if status == "duplicate":
                self.log(
                    f"t={self.clock.now} [{order}] 幂等键命中：上次已经做过，"
                    "不重复扣款/发货，直接补写 checkpoint"
                )
            else:
                self.log(f"t={self.clock.now} [{order}] 外部动作成功：{order} 已记入账本")
                # 关键时刻：副作用已经发生，但 checkpoint 还没写
                if self.crash_on == order and not self.crashed:
                    self.crashed = True
                    self.log(
                        f"t={self.clock.now} [崩溃] 进程在写 checkpoint 之前被杀掉！"
                    )
                    raise SimulatedCrash(f"模拟崩溃于 {order} 之后、checkpoint 之前")
            return status
        raise RuntimeError(f"{order} 重试 4 次仍失败")

    def run(self, orders: list[str], budget: Budget) -> RunResult:
        saved = self.state_store.load(self.task_id)
        state = TaskState(**saved) if saved else TaskState()
        if saved is None:
            self._save(state)
        self.log(
            f"t={self.clock.now} [启动] 任务={self.task_id}，"
            f"从 checkpoint 恢复：completed={state.completed}，cursor={state.cursor}"
        )
        while state.cursor < len(orders):
            order = orders[state.cursor]
            if order in state.completed:
                state.cursor += 1
                continue
            try:
                self._call_with_retry(order, state, budget)
            except BudgetExceeded as exc:
                self.log(f"t={self.clock.now} [停止] {exc}；进度已保存在 checkpoint，可稍后继续")
                return RunResult("paused_budget", state)
            except SimulatedCrash:
                # 崩溃时来不及保存；恢复后从上一个 checkpoint 继续
                return RunResult("crashed", state)
            state.completed.append(order)
            state.cursor += 1
            self._save(state)
        return RunResult("finished", state)


# ---------------------------------------------------------------------------
# 演示脚本
# ---------------------------------------------------------------------------

def main() -> int:
    print("=== Part 7 Ch35 可靠性 demo：重试 / 幂等 / checkpoint / 限流 / 预算 ===")
    print("说明：t 是模拟时钟（1 tick 约等于 1 秒）；假时钟不真的 sleep，输出可复现。\n")

    # 场景 1：没有保护，失败就退出、重跑从头来
    print("【场景 1】没有保护：失败就退出，重跑再从第一单开始")
    ledger1 = Ledger(transient_failures={"order-2": 2})

    def log1(msg: str) -> None:
        print(msg)

    print("  — 第 1 次运行 —")
    naive_attempt(ledger1, ["order-1", "order-2", "order-3"], log1)
    print("  — 运维看到失败，重新跑一遍（没有幂等键）—")
    naive_attempt(ledger1, ["order-1", "order-2", "order-3"], log1)
    repeated = ledger1.actions.count("order-1") - 1
    print(f"  结果：账本={ledger1.actions}，order-1 被重复执行 {repeated} 次，"
          f"order-2 和 order-3 仍未完成")
    print("  症结：既不会重试，也没有记录已经做完到哪；重跑就会把 order-1 又做一次。\n")

    # 场景 2：有保护的一整套
    print("【场景 2】加上限流等待、重试退避、checkpoint 与幂等键")
    clock = SimClock()
    store = CheckpointStore()
    ledger = Ledger(transient_failures={"order-2": 2})
    limiter = RateLimiter(limit=2, window=10, clock=clock, log=print)
    orders = ["order-1", "order-2", "order-3"]
    budget = Budget(max_tool_calls=20)

    runner = ReliableRunner(
        task_id="job-42", state_store=store, ledger=ledger, clock=clock,
        limiter=limiter, log=print, crash_on="order-3",
    )
    result = runner.run(orders, budget)
    print(f"  第 1 次运行结束状态：{result.status}；账本={ledger.actions}")

    print("  — 进程重启，使用同一个 task_id 和同一个账本，从 checkpoint 恢复 —")
    # 重启后换一个新的限流器，模拟新进程；账本和 checkpoint 存储保留
    limiter2 = RateLimiter(limit=2, window=10, clock=clock, log=print)
    runner2 = ReliableRunner(
        task_id="job-42", state_store=store, ledger=ledger, clock=clock,
        limiter=limiter2, log=print, crash_on="order-3",
    )
    result2 = runner2.run(orders, Budget(max_tool_calls=20))
    print(f"  第 2 次运行结束状态：{result2.status}；账本={ledger.actions}")
    print(f"  checkpoint 当前内容：{store.load('job-42')}")
    print(f"  对账：真实外部动作 {len(ledger.actions)} 条（期望 3 条，且无重复），"
          f"幂等键命中 {ledger.duplicates} 次，累计重试 {result2.state.retries_total} 次，"
          f"总耗时 {clock.now} ticks\n")

    # 场景 3：预算耗尽时优雅停止，之后可继续
    print("【场景 3】预算护栏：钱/调用次数用到上限就保存进度并停下")
    store3 = CheckpointStore()
    ledger3 = Ledger()
    clock3 = SimClock()
    limiter3 = RateLimiter(limit=10, window=10, clock=clock3, log=print)
    orders3 = ["order-1", "order-2", "order-3", "order-4", "order-5"]
    runner3 = ReliableRunner(
        task_id="job-budget", state_store=store3, ledger=ledger3, clock=clock3,
        limiter=limiter3, log=print,
    )
    first = runner3.run(orders3, Budget(max_tool_calls=3))
    print(f"  第 1 次运行结束状态：{first.status}；已完成={first.state.completed}；"
          f"checkpoint={store3.load('job-budget')}")
    print("  — 增加预算后恢复 —")
    second = runner3.run(orders3, Budget(max_tool_calls=5))
    print(f"  第 2 次运行结束状态：{second.status}；已完成={second.state.completed}；"
          f"账本={ledger3.actions}")
    print("  要点：预算用尽不是失败，而是「暂停」——进度没丢，下次接着跑。\n")

    print("=== 对照总结 ===")
    print("1) 重试：临时失败等一会儿再试（退避 1→2→4），不要立刻猛敲。")
    print("2) 幂等：给每件事一个固定幂等键；崩溃后重放时先查「做没做过」。")
    print("3) checkpoint：每完成一步就存进度，恢复时从最后存档继续，而不是从头再来。")
    print("4) 限流与预算：限流让你「等一等」，预算让你「停一停并保存」，两者都是护栏。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
