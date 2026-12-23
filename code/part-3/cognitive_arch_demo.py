# runnable: yes
# depends: stdlib
# usage: python code/part-3/cognitive_arch_demo.py [可选的一句话]
# 说明：Ch11 配套演示——认知架构四件套闭环：
#       感知(Perception) → 记忆(Memory) → 规划(Planning) → 行动(Action) → 观察(Observation)
#       再用观察更新记忆、进入下一轮规划。默认任务：查北京明天天气，下雨则提醒带伞。
#       全程本地、确定性；真实系统中感知/规划由 LLM 与工具共同完成。
#       输入可以换：不认识的输入会走“直接聊天回复”；查不到的城市会如实说查不到，
#       不会因为缺少某个字段而崩溃（也避免把最终回复写死成一句固定答案）。

import sys

WEATHER = {
    "北京": {"明天": {"condition": "中雨", "temp": "12~18℃"}},
    "上海": {"明天": {"condition": "晴", "temp": "15~22℃"}},
}


class WorkingMemory:
    """工作记忆：保存结构化事实和最近事件，供规划阶段读取。"""

    def __init__(self) -> None:
        self.facts: list[dict] = []
        self.events: list[str] = []

    def add_fact(self, fact: dict) -> None:
        self.facts.append(fact)

    def log(self, text: str) -> None:
        self.events.append(text)

    def find(self, kind: str) -> list[dict]:
        return [f for f in self.facts if f.get("type") == kind]

    def summary(self) -> list[str]:
        recent = [f"事件:{e}" for e in self.events[-1:]]
        return [f"事实:{f['type']}={f['text']}" for f in self.facts] + recent


def perceive(raw_text: str) -> dict:
    """感知：把杂乱输入整形成结构化目标（真实系统可用 LLM 做抽取）。"""
    if "天气" in raw_text:
        # 在已知城市里找一个；找不到就记为未知城市，后续如实回复“查不到”
        city = next((c for c in WEATHER if c in raw_text), "未知城市")
        day = "今天" if "今天" in raw_text else "明天"
        return {"goal": "weather_reminder", "city": city, "day": day,
                "condition": "下雨则提醒带伞", "raw": raw_text}
    return {"goal": "chat", "raw": raw_text}


# ---------- 模拟工具 ----------
def get_weather(city: str, day: str) -> dict:
    data = WEATHER.get(city, {}).get(day)
    if data is None:
        return {"ok": False, "text": f"暂无{city}{day}的天气数据"}
    return {"ok": True, "condition": data["condition"],
            "text": f"{city}{day}{data['condition']}，{data['temp']}"}


def send_reminder(item: str) -> dict:
    return {"ok": True, "text": f"已提醒用户：{item}"}


TOOLS = {"get_weather": get_weather, "send_reminder": send_reminder}


def plan(goal: dict, memory: WorkingMemory) -> tuple[str, str | None, dict, str]:
    """规划：读取目标和记忆，决定下一步行动（返回 类型, 工具名, 参数, 理由）。"""
    if goal["goal"] == "chat":
        return ("finish", None, {}, "不需要外部动作，直接回复用户")

    weather_facts = memory.find("weather")
    error_facts = memory.find("weather_error")
    if not weather_facts and not error_facts:
        return ("tool", "get_weather", {"city": goal["city"], "day": goal["day"]},
                "还缺天气信息，先查天气")
    if error_facts and not weather_facts:
        return ("finish", None, {}, "查不到天气数据，如实告知用户")

    weather = weather_facts[-1]
    if "雨" in weather["condition"] and not memory.find("reminder"):
        return ("tool", "send_reminder",
                {"item": f"{weather['city']}{weather['day']}有雨，记得带伞"},
                "观察到下雨，满足“提醒”条件")
    return ("finish", None, {}, "所需信息齐全，可以给用户最终回复")


def act(step: tuple[str, str | None, dict, str]) -> dict:
    """行动：调用工具（或结束）。"""
    kind, tool, args, _ = step
    if kind == "tool" and tool is not None:
        return TOOLS[tool](**args)
    return {"ok": True, "text": "无需外部动作，结束"}


def observe(step: tuple[str, str | None, dict, str], result: dict,
            memory: WorkingMemory) -> str:
    """观察：把行动结果转成结构化事实，写回记忆。"""
    kind, tool, args, _ = step
    if kind == "tool" and tool == "get_weather":
        if result.get("ok"):
            memory.add_fact({"type": "weather", "text": result["text"],
                             "condition": result["condition"],
                             "city": args.get("city"), "day": args.get("day")})
            return f"得到天气事实：{result['text']}"
        memory.add_fact({"type": "weather_error", "text": result["text"]})
        return f"得到失败事实：{result['text']}"
    if kind == "tool" and tool == "send_reminder" and result.get("ok"):
        memory.add_fact({"type": "reminder", "text": result["text"]})
        return f"得到提醒结果：{result['text']}"
    return "没有新的外部事实"


def build_reply(goal: dict, memory: WorkingMemory) -> str:
    """收尾：根据工作记忆里查到的事实拼出最终回复，而不是写死一句。"""
    if goal["goal"] == "chat":
        return "你好！我可以帮你查天气；如果明天会下雨，还能提醒你带伞。"
    weather_facts = memory.find("weather")
    if not weather_facts:
        errors = memory.find("weather_error")
        reason = errors[-1]["text"] if errors else "暂时没有天气数据"
        return f"{reason}。请确认城市或稍后再试。"
    weather = weather_facts[-1]
    if memory.find("reminder"):
        return f"{weather['text']}，已提醒你带伞。"
    return f"{weather['text']}，不需要提醒带伞。"


def run_agent(raw_text: str, max_steps: int = 6) -> tuple[WorkingMemory, list[str], str]:
    print("=" * 68)
    print("认知架构闭环：感知 → 记忆 → 规划 → 行动 → 观察 → 回到记忆")
    print(f"用户输入：{raw_text}")
    print("=" * 68)

    goal = perceive(raw_text)
    memory = WorkingMemory()
    memory.log(f"收到输入：{raw_text}")
    print(f"[感知] 原始输入整形成目标：{goal}")

    action_log: list[str] = []
    for step_no in range(1, max_steps + 1):
        print(f"\n--- 认知循环 {step_no} ---")
        print(f"[记忆] {memory.summary()}")
        step = plan(goal, memory)
        kind, tool, args, reason = step
        print(f"[规划] {reason} -> {kind}:{tool or 'finish'} {args}")
        result = act(step)
        print(f"[行动] {tool or 'finish'} 返回：{result['text']}")
        observation = observe(step, result, memory)
        print(f"[观察] {observation}")
        memory.log(observation)
        action_log.append(tool or "finish")
        if kind == "finish":
            reply = build_reply(goal, memory)
            print(f"\n[最终回复] {reply}")
            return memory, action_log, reply

    raise RuntimeError("超过最大循环步数仍未结束")


def main() -> None:
    if len(sys.argv) > 1:
        # 自定义输入：不套用固定断言，只把流程跑完并打印结果
        raw_text = " ".join(sys.argv[1:])
        run_agent(raw_text)
        print("\nOK：自定义输入运行结束。")
        return

    memory, action_log, reply = run_agent(
        "帮我查北京明天的天气，如果下雨就提醒我带伞。")
    print("\n" + "=" * 68)
    print("校验：")
    print(f"  动作序列 = {action_log}")
    print(f"  记忆中的事实 = {[f['type'] for f in memory.facts]}")
    assert action_log == ["get_weather", "send_reminder", "finish"]
    assert len(memory.find("weather")) == 1
    assert len(memory.find("reminder")) == 1
    assert "中雨" in reply and "提醒" in reply
    print("OK：观察结果回写记忆，下一轮规划依据新事实决定提醒并结束。")


if __name__ == "__main__":
    main()
