# runnable: yes
# depends: 无（Python 3.10+ 标准库）
# usage: python code/part-5/plan_and_execute.py
#
# Ch24 24.9 / 24.10 规划：Plan-and-Execute 的四个接口 + Reflection 的评审循环。
# 运行 demo 可以看到：计划 → 执行 → 遇到空结果触发 replan → 前提被推翻再 replan
# → 收尾；以及 Reflection 的「改完必须和改之前比分数」。
#
# 这个文件里最重要的一件事不是算法，是「谁不许调模型」：
# judge() 是全链路唯一一处纯代码判据。模型只负责填内容和写清单，
# 「这条路是不是死了」这件事永远不交给模型判断。

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Callable, Protocol

# 停滞判据的硬阈值。写死在这里，不交给模型——这类阈值一旦让模型估，
# 它会在无解问题上给出「再试试」并一直试下去，直到超时。
STALL_LIMIT = 3


class EscalationSignal(Enum):
    """升级信号。有限、可枚举、能写成 if —— 这是它能被测试的前提。"""
    RESULT_INVALID = "result_invalid"      # 空值 / 报错 / 形状不对
    PREMISE_BROKEN = "premise_broken"      # 拿到了推翻前提的事实
    STALLED = "stalled"                    # 连续 N 步没有新信息


def judge(obs, stall_count):
    if obs.is_empty or obs.is_error:
        return EscalationSignal.RESULT_INVALID
    if obs.contradicts_plan:
        return EscalationSignal.PREMISE_BROKEN
    if stall_count >= STALL_LIMIT:           # 硬阈值，不交给模型判断
        return EscalationSignal.STALLED
    return None


@dataclass
class Observation:
    """一步执行的结果。执行器只负责产出它，不负责解释它。

    注意 judge() 排在它前面：信号判定不依赖任何数据结构的定义，
    它只读 obs 上的四个布尔。这是为了让「判据」这一层可以被单独测。
    """

    value: object = None
    is_empty: bool = False
    is_error: bool = False
    contradicts_plan: bool = False   # 这一条由工具或校验器标，不由模型说
    summary: str = ""


@dataclass
class Step:
    """清单上的一条。刻意拆成结构体而不是一整句 prompt 字符串：

    「这句话已经用过了」和「这句话真的完成了」是两件事，
    结构体才能让前者被程序判、后者被模型判。
    """

    action: str
    args: dict = field(default_factory=dict)
    note: str = ""          # 重规划时记下来的发现，避免下一轮重犯


class Planner(Protocol):
    def plan(self, goal: str, tools: list[str]) -> list[Step]: ...
    def replan(self, steps: list[Step], obs: Observation,
               signal: EscalationSignal) -> list[Step]: ...


class Executor(Protocol):
    def execute(self, step: Step) -> Observation: ...


@dataclass
class RunResult:
    plan: list[Step]
    results: dict[int, Observation]
    signals: list[EscalationSignal]
    answer: str

    @property
    def model_calls(self) -> int:
        """账单用。20 步机械任务的对照：裸 ReAct 约 21 次，这里约 2 次。"""
        return len(self.signals) + 2


def run(goal: str, tools: list[str], planner: Planner,
        executor: Executor) -> RunResult:
    """主循环。四个接口里只有 execute 是平凡的，难的是 replan 何时触发。

    循环变量刻意只有四个：清单、当前步、结果字典、停滞计数。
    不设「当前计划之外的知识」这种全局缓存——清单本身就是全部状态。
    """
    steps = planner.plan(goal, tools)
    initial_plan = list(steps)       # 保留最初清单，免得循环跑完后 RunResult.plan 变成空
    results: dict[int, Observation] = {}
    signals: list[EscalationSignal] = []
    stall_count = 0

    while steps:
        step = steps[0]
        obs = executor.execute(step)
        results[len(results)] = obs
        stall_count = stall_count + 1 if obs.is_empty else 0

        signal = judge(obs, stall_count)
        if signal is not None:
            signals.append(signal)
            # 发现写进备注，否则下一轮重规划会重复犯同一个错。
            step.note = f"{signal.value}: {obs.summary}"
            # 当前步连同 note 一起交给 replan：它没被 pop 掉，重规划器才知道试过了。
            # （原骨架误写成 steps[1:]，会把当前步和刚写下的 note 一起丢掉。）
            steps = planner.replan(steps, obs, signal)
            continue          # ← 第一处顺序：回到顶部再判一次

        # 第二处顺序：pop 写在信号检查之后。触发重规划时当前步没被划掉，
        # 因为它可能只是换了参数而不是做完了——留着它重规划器才知道试过了。
        steps.pop(0)

    return RunResult(plan=initial_plan, results=results, signals=signals,
                     answer=finish(steps, results))


def finish(steps: list[Step], results: dict[int, Observation]) -> str:
    """收尾：把结果拼成答案。真实系统里这一步也要调模型，
    但它的输入是已经跑完的事实，不是在途判断。"""
    return "；".join(o.summary for o in results.values() if o.summary)


# ---- Reflection 的两件工具（24.10）----

@dataclass
class Review:
    """评审的输出必须是一个可比较的分数，不是一段评价。

    v2 存在不代表 v2 更好——生成式模型非常容易改 A 的时候弄坏 B。
    没有这个分数，修改循环只会把回退固化成最终产出。
    """

    issues: list[str]
    score: float          # 越高越差：缺陷条数 + 模型自评的加权

    @classmethod
    def from_issues(cls, issues: list[str], self_rating: float = 0.0) -> "Review":
        return cls(issues=issues, score=float(len(issues)) + self_rating)


def revise_once(draft: str, reviewer: Callable[[str], Review],
                reviser: Callable[[str, Review], str],
                accept_better_only: bool = True) -> str:
    """改一版，并且和改之前比分数。

    accept_better_only=True 时分数没下降就丢弃修改稿——两轮必须用同一个
    评审员、同一把尺子，否则比较本身不成立。
    """
    before = reviewer(draft)
    candidate = reviser(draft, before)
    after = reviewer(candidate)
    if accept_better_only:
        # 分数没下降（持平或变差）就丢弃修改稿
        return candidate if after.score < before.score else draft
    return candidate


# ---- 演示：Plan-and-Execute 主循环 --------------------------------------

class ToyPlanner:
    """确定性规划器：先查 A、再查 B、最后比较。遇信号就改清单。"""

    def plan(self, goal: str, tools: list[str]) -> list[Step]:
        return [
            Step("查 A 家年费", {"provider": "A"}),
            Step("查 B 家年费", {"provider": "B"}),
            Step("比较并给出结论", {}),
        ]

    def replan(self, steps: list[Step], obs: Observation,
               signal: EscalationSignal) -> list[Step]:
        tried = steps[0] if steps else None
        if signal is EscalationSignal.RESULT_INVALID:
            # 当前步返回空值：换成备用渠道再试，后面的步骤保留
            return [Step("查 B 家年费（备用渠道）", {"provider": "B", "backup": True})] + steps[1:]
        if signal is EscalationSignal.PREMISE_BROKEN:
            # 备用渠道拿到推翻前提的事实：B 已下架，不必再比较，直接收尾
            return [Step("汇总 A 家报价并说明 B 不可比",
                         {"依据": tried.note if tried else ""})]
        if signal is EscalationSignal.STALLED:
            return []
        return steps[1:]


class ToyExecutor:
    """确定性执行器：返回 Observation，不负责解释结果对不对（那是 judge 的活）。"""

    def execute(self, step: Step) -> Observation:
        if step.action == "查 A 家年费":
            return Observation(value=4800, summary="A 家年费 4800 元")
        if step.action == "查 B 家年费":
            return Observation(is_empty=True, summary="B 家报价页返回空值")
        if "备用渠道" in step.action:
            return Observation(contradicts_plan=True,
                               summary="B 家已下架该产品，前提不成立")
        if "汇总" in step.action:
            return Observation(value="A",
                               summary="结论：A 家年费 4800 元；B 家已下架，无法直接比较")
        return Observation(is_empty=True, summary=f"未知步骤：{step.action}")


def demo_plan_execute():
    print("===== 1. Plan-and-Execute：计划 → 执行 → replan =====")
    goal = "比较两家云厂商的按年报价，选出更便宜的一家"
    tools = ["查报价", "比较"]
    planner = ToyPlanner()
    executor = ToyExecutor()
    result = run(goal, tools, planner, executor)
    print("目标：", goal)
    print("最初计划：", [(s.action, s.args) for s in result.plan])
    for idx, obs in sorted(result.results.items()):
        print(f"  执行结果 #{idx}：summary={obs.summary!r} empty={obs.is_empty} "
              f"error={obs.is_error} contradicts={obs.contradicts_plan}")
    print("触发的升级信号：", [s.value for s in result.signals])
    print("最终答案：", result.answer)
    print("模型调用估算（model_calls）：", result.model_calls)


def demo_judge():
    print("\n===== 2. 信号层 judge：纯代码判据，不交给模型 =====")
    cases = [
        ("空结果", Observation(is_empty=True, summary="空")),
        ("报错", Observation(is_error=True, summary="报错")),
        ("推翻前提", Observation(contradicts_plan=True, summary="前提破了")),
        ("连续空 3 次", Observation(summary="连续空后仍无新信息")),
    ]
    for label, obs in cases:
        stall = STALL_LIMIT if label == "连续空 3 次" else 0
        signal = judge(obs, stall)
        print(f"  {label:9} -> {signal.value if signal else None}")


def demo_reflection():
    print("\n===== 3. Reflection：改完必须和改之前比分数 =====")
    def reviewer(draft: str) -> Review:
        issues = []
        if "显著提升" in draft:
            issues.append("“显著提升”没有给出数据来源")
        if "绝对" in draft:
            issues.append("“绝对”表述过满")
        if "零风险" in draft:
            issues.append("“零风险”缺乏依据")
        return Review.from_issues(issues, self_rating=0.0)

    def reviser(draft: str, review: Review) -> str:
        return draft.replace("显著提升", "提升 12%（见附录表 2）")

    def worse_reviser(draft: str, review: Review) -> str:
        return draft + "，而且绝对零风险。"

    draft = "本方案能显著提升效率，绝对没问题。"
    print("  初稿：", draft, "｜ 分数：", reviewer(draft).score,
          "｜ 问题：", reviewer(draft).issues)
    revised = revise_once(draft, reviewer, reviser)
    print("  采纳修改稿：", revised, "｜ 分数：", reviewer(revised).score)
    kept = revise_once(draft, reviewer, worse_reviser)
    print("  更差修改被丢弃、保留初稿：", kept == draft)


def main():
    demo_plan_execute()
    demo_judge()
    demo_reflection()


if __name__ == "__main__":
    main()