# runnable: yes
# depends: stdlib
# usage: python3 code/part-2/agent_history_demo.py
# 说明：Ch8 配套演示——用同一个“拿钥匙→开锁→送包裹”任务，对比 Agent 演进：
#       Symbolic（规则+搜索）、Reactive（无记忆反应）、
#       Hybrid（规则+卡住升级规划器）、BDI（信念-愿望-意图）。
#       全程本地、确定性，观察它们在多步依赖任务上的差异。
from collections import deque

ADJ = {"起点": ["走廊"], "走廊": ["起点", "钥匙房", "门"],
       "钥匙房": ["走廊"], "门": ["走廊", "目标"], "目标": ["门"]}
ACT_NAMES = {"pick_package": "拿包裹", "pick_key": "拿钥匙",
             "unlock": "开锁", "deliver": "放包裹"}


def initial_state() -> dict:
    return {"loc": "起点", "has_pkg": False, "has_key": False,
            "unlocked": False, "delivered": False}
def apply(state: dict, action) -> tuple[dict, str]:
    """小环境：执行动作并返回新状态 + 观察；动作不可行时状态不变。"""
    s, loc = dict(state), state["loc"]
    if isinstance(action, tuple) and action[0] == "move":
        dest = action[1]
        if dest not in ADJ[loc]:
            return s, f"不能从{loc}去{dest}"
        if loc == "门" and dest == "目标" and not s["unlocked"]:
            return s, "门锁着，过不去"
        s["loc"] = dest; return s, f"到了{dest}"
    if action == "pick_package" and loc == "起点" and not s["has_pkg"]:
        s["has_pkg"] = True; return s, "拿到包裹"
    if action == "pick_key" and loc == "钥匙房" and not s["has_key"]:
        s["has_key"] = True; return s, "拿到钥匙"
    if action == "unlock" and loc == "门":
        if s["unlocked"]:
            return s, "门已经开了"
        if s["has_key"]:
            s["unlocked"] = True; return s, "门锁打开了"
        return s, "没有钥匙，开锁失败"
    if action == "deliver" and loc == "目标" and s["has_pkg"] and not s["delivered"]:
        s["delivered"] = True; return s, "包裹已送达目标"
    return s, f"动作当前不可行: {action}"
def fmt(action) -> str:
    if isinstance(action, tuple) and action[0] == "move":
        return f"移动->{action[1]}"
    return ACT_NAMES.get(action, str(action))
def plan_from(state: dict) -> list:
    """符号规划器：在状态空间做 BFS，按动作前提/效果搜出最短计划。"""
    def key(s):
        return (s["loc"], s["has_pkg"], s["has_key"], s["unlocked"], s["delivered"])
    queue, seen = deque([(state, [])]), {key(state)}
    while queue:
        cur, plan = queue.popleft()
        if cur["delivered"]:
            return plan
        acts = []
        if cur["loc"] == "起点" and not cur["has_pkg"]:
            acts.append("pick_package")
        if cur["loc"] == "钥匙房" and not cur["has_key"]:
            acts.append("pick_key")
        if cur["loc"] == "门" and cur["has_key"] and not cur["unlocked"]:
            acts.append("unlock")
        if cur["loc"] == "目标" and cur["has_pkg"] and not cur["delivered"]:
            acts.append("deliver")
        for dest in ADJ[cur["loc"]]:
            if cur["loc"] == "门" and dest == "目标" and not cur["unlocked"]:
                continue
            acts.append(("move", dest))
        for act in acts:
            nxt, _ = apply(cur, act)
            if key(nxt) not in seen:
                seen.add(key(nxt)); queue.append((nxt, plan + [act]))
    raise RuntimeError("找不到送达路径")


def run_symbolic() -> None:
    print("\n[1] Symbolic Agent（符号规则 + 逻辑搜索）")
    state = initial_state()
    plan = plan_from(state)
    print("  先离线规划，得到计划:", " → ".join(fmt(a) for a in plan))
    for i, act in enumerate(plan, 1):
        state, obs = apply(state, act)
        print(f"  步{i}: {fmt(act):<8} 观察：{obs}")
    assert state["delivered"]
    print("  结果：成功。计划清晰可解释；但环境一变就要改模型/规则。")


def reactive_policy(state: dict):
    """无记忆条件-动作规则：只看当前位置与当前状态。"""
    if state["delivered"]:
        return None
    loc = state["loc"]
    if loc == "起点":
        return "pick_package" if not state["has_pkg"] else ("move", "走廊")
    if loc == "走廊":
        return ("move", "门")
    if loc == "门":
        return "unlock" if not state["unlocked"] else ("move", "目标")
    return "deliver" if loc == "目标" else None


def run_reactive() -> None:
    print("\n[2] Reactive Agent（无记忆条件-动作规则）")
    state = initial_state()
    for i in range(1, 7):
        act = reactive_policy(state)
        state, obs = apply(state, act)
        print(f"  步{i}: {fmt(act):<8} 观察：{obs}")
    assert not state["delivered"]
    print("  结果：失败——卡在门口反复开锁，不会维护“先拿钥匙”的多步意图。")


def run_hybrid() -> None:
    print("\n[3] Hybrid Agent（便宜规则先走，卡住升级规划器）")
    state, pending = initial_state(), []
    for step in range(1, 20):
        if state["delivered"]:
            break
        if pending:
            act = pending.pop(0)
        else:
            act = reactive_policy(state)
            if act == "unlock" and not state["has_key"]:
                pending = plan_from(state)
                print(f"  步{step}: 门口缺钥匙，升级给规划器")
                print("        剩余计划:", " → ".join(fmt(a) for a in pending))
                act = pending.pop(0)
        state, obs = apply(state, act)
        print(f"  步{step}: {fmt(act):<8} 观察：{obs}")
    assert state["delivered"]
    print("  结果：成功。常规动作用廉价规则，少数难题才调用昂贵规划器。")


def observe(state: dict) -> dict:
    obs = {"位置": state["loc"], "有包裹": state["has_pkg"], "有钥匙": state["has_key"],
           "门已开": state["unlocked"], "已送达": state["delivered"]}
    if state["loc"] == "走廊":
        obs["告示"] = "钥匙在钥匙房"
    return obs


def shortest_next(loc: str, target: str):
    """已知地图上，从 loc 去 target 的下一个落脚点。"""
    if loc == target:
        return None
    queue, prev = deque([loc]), {loc: None}
    while queue:
        cur = queue.popleft()
        for nxt in ADJ[cur]:
            if nxt in prev:
                continue
            prev[nxt] = cur
            if nxt == target:
                node = nxt
                while prev[node] != loc and prev[node] is not None:
                    node = prev[node]
                return node
            queue.append(nxt)
    return None


def run_bdi() -> None:
    print("\n[4] Cognitive Agent（BDI：信念 Belief / 愿望 Desire / 意图 Intention）")
    state = initial_state()
    beliefs = {"需要钥匙": False, "钥匙位置": "未知"}
    for step in range(1, 20):
        obs = observe(state)                       # 感知
        if "告示" in obs:                          # 观察更新信念
            beliefs["钥匙位置"] = "钥匙房"
        if obs["已送达"]:
            print(f"  步{step}: 愿望达成 ✓（送达包裹）"); break
        if not obs["有包裹"]:
            intention, act = "拿包裹", "pick_package"
        elif beliefs["需要钥匙"] and not obs["有钥匙"]:
            if obs["位置"] != beliefs["钥匙位置"]:
                nxt = shortest_next(obs["位置"], beliefs["钥匙位置"])
                intention, act = f"去{beliefs['钥匙位置']}取钥匙", ("move", nxt)
            else:
                intention, act = "拿钥匙", "pick_key"
        elif obs["位置"] != "门" and not obs["有钥匙"] and not obs["门已开"]:
            nxt = shortest_next(obs["位置"], "门")
            intention, act = "去门口", ("move", nxt)
        elif obs["位置"] == "门" and not obs["门已开"]:
            intention = "开锁" if obs["有钥匙"] else "试试开锁"; act = "unlock"
        elif not obs["门已开"]:
            nxt = shortest_next(obs["位置"], "门")
            intention, act = "回门口", ("move", nxt)
        elif obs["位置"] != "目标":
            nxt = shortest_next(obs["位置"], "目标")
            intention, act = "去目标", ("move", nxt)
        else:
            intention, act = "放下包裹", "deliver"
        print(f"  步{step}: 信念={beliefs} 意图={intention} 动作={fmt(act)}")
        new_state, result = apply(state, act)      # 行动
        if act == "unlock" and new_state == state:
            beliefs["需要钥匙"] = True             # 失败观察写入信念
            print(f"        观察：{result} -> 信念更新: 需要钥匙=True")
        else:
            print(f"        观察：{result}")
        state = new_state
    assert state["delivered"]
    print("  结果：成功。感知→更新信念→重规划意图，而不是死守一份初始计划。")


def main() -> None:
    print("=" * 70 + "\n同一个任务：起点拿包裹 -> 走廊 -> 上锁的门 -> 目标\n"
          "地图: 起点—走廊—门—目标；钥匙在钥匙房（走廊旁）；门锁着需要钥匙\n"
          + "=" * 70)
    run_symbolic(); run_reactive(); run_hybrid(); run_bdi()
    print("\n" + "=" * 70 + "\n演进对比\n"
          "  Symbolic : 完整知识 + 搜索 -> 计划清晰、可解释；换环境要重写规则\n"
          "  Reactive : 无记忆刺激-反应 -> 快，但多步依赖任务卡死\n"
          "  Hybrid   : 常规便宜规则 + 卡住升级规划器 -> 成本与能力折中\n"
          "  BDI      : 感知/信念/愿望/意图闭环 -> 遇挫更新信念并重规划\n"
          "  LLM-based（Ch8.7/Ch10）：由 LLM 根据自然语言观察生成动作，"
          "策略不再全部手写。\n" + "=" * 70)


if __name__ == "__main__":
    main()