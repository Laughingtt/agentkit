# runnable: yes
# depends: stdlib
# usage: python code/part-3/reflexion_demo.py
# 说明：Ch12 配套演示——Reflexion 循环：
#       第一次尝试失败 → 评审反馈 → 反思写入“错题本”（情景记忆）
#       → 带着教训重试 → 成功。任务：为 3 人点午餐（预算 90 元，至少一份素食）。
#       真实 Reflexion 用 LLM 生成反思；这里用确定性规则模拟，重点看循环结构。
#       它和 ReAct 不同：反思发生在一次尝试结束之后，可以跨多轮重试，不更新模型权重。

PEOPLE = 3
BUDGET = 90
MENU = {
    "牛肉饭": {"category": "主食", "price": 30, "veg": False},
    "鸡肉饭": {"category": "主食", "price": 25, "veg": False},
    "素菜面": {"category": "主食", "price": 22, "veg": True},
    "奶茶": {"category": "饮料", "price": 12, "veg": False},
    "果汁": {"category": "饮料", "price": 8, "veg": True},
}


def actor(reflections: list[str]) -> tuple[list[str], list[str]]:
    """行动者：根据“错题本”里的文字教训决定怎么点单。

    第一轮没有反思：按默认偏好点主流套餐，不看预算和素食要求。
    后续轮：读取反思文本里的关键词并调整策略；真实系统里这一步由 LLM 理解自然语言教训。
    """
    lessons = " ".join(reflections)
    if not lessons:
        return ["牛肉饭"] * PEOPLE, ["奶茶"] * PEOPLE
    if "预算" in lessons or "便宜" in lessons:
        meals = ["素菜面"] * PEOPLE          # 更便宜的主食
        drinks = ["果汁"] * PEOPLE           # 更便宜的饮料
    elif "素食" in lessons:
        meals = ["素菜面"] + ["牛肉饭"] * (PEOPLE - 1)
        drinks = ["奶茶"] * PEOPLE
    else:
        meals, drinks = ["牛肉饭"] * PEOPLE, ["奶茶"] * PEOPLE
    return meals, drinks


def grader(meals: list[str], drinks: list[str]) -> dict:
    """评审/环境反馈：检查数量、素食要求和预算，返回是否通过及错误清单。"""
    errors: list[str] = []
    items = meals + drinks
    total = sum(MENU[item]["price"] for item in items)
    if len(meals) != PEOPLE or len(drinks) != PEOPLE:
        errors.append("数量不对：每人需要 1 份主食 + 1 份饮料")
    if not any(MENU[item]["category"] == "主食" and MENU[item]["veg"] for item in meals):
        errors.append("缺少素食主食")
    if total > BUDGET:
        errors.append(f"预算超支：总价 {total} 元，超过上限 {BUDGET} 元")
    return {"passed": not errors, "total": total, "items": items, "errors": errors}


def reflector(attempt: int, feedback: dict) -> str:
    """反思器：把失败反馈改写成自然语言教训（真实 Reflexion 中由 LLM 生成）。"""
    lessons: list[str] = []
    if any("预算" in e for e in feedback["errors"]):
        lessons.append("控制预算：优先选更便宜的主食和饮料（素菜面、果汁）")
    if any("素食" in e for e in feedback["errors"]):
        lessons.append("必须包含至少一份素食主食")
    return f"第 {attempt} 次教训：" + "；".join(lessons)


def run_reflexion(max_attempts: int = 3) -> tuple[int, dict, list[str]]:
    print("=" * 68)
    print("任务：为 3 位同事点午餐，每人 1 主食 + 1 饮料；"
          f"总价 ≤ {BUDGET} 元，且至少一份素食。")
    print("=" * 68)
    print("菜单：")
    for name, info in MENU.items():
        veg_tag = "素食" if info["veg"] else "非素食"
        print(f"  {name:<4} {info['category']}  {info['price']:>2} 元  {veg_tag}")

    reflections: list[str] = []   # 情景记忆 / 错题本
    for attempt in range(1, max_attempts + 1):
        print(f"\n--- 第 {attempt} 次尝试 ---")
        print("  错题本：", reflections if reflections else "（空）")
        meals, drinks = actor(reflections)
        feedback = grader(meals, drinks)
        order_text = "，".join(f"{i}×{items.count(i)}"
                               for items in (meals, drinks) for i in dict.fromkeys(items))
        print(f"  行动者点单：{order_text}")
        print(f"  总价：{feedback['total']} 元 / 预算 {BUDGET} 元")

        if feedback["passed"]:
            print("  评审：通过 ✓")
            print("\n最终方案：", order_text)
            print("  反思不再新增；任务结束。")
            return attempt, feedback, reflections

        print("  评审：失败 ✗ ->", "；".join(feedback["errors"]))
        lesson = reflector(attempt, feedback)
        reflections.append(lesson)
        print("  反思器生成教训并写入错题本：", lesson)

    raise AssertionError(f"{max_attempts} 次尝试内仍未通过")


def main() -> None:
    attempts, feedback, reflections = run_reflexion()
    print("\n" + "=" * 68)
    print("校验与说明：")
    print(f"  共尝试 {attempts} 次，第 {attempts} 次通过 ✓")
    print(f"  错题本条数 = {len(reflections)}")
    assert attempts == 2, f"预期第一次失败、第二次成功，实际尝试 {attempts} 次"
    assert feedback["passed"] and feedback["total"] <= BUDGET
    assert len(reflections) == 1
    assert "预算" in reflections[0] and "素食" in reflections[0]

    print("\nReflexion 与 ReAct 的区别：")
    print("  - ReAct：一次任务内交替 Thought → Action → Observation，直接推进。")
    print("  - Reflexion：失败后额外“复盘”，把文字教训存进情景记忆，下一轮带着教训重试。")
    print("  - 它改的是下一轮的提示/策略，不更新模型参数；本题第二次尝试即成功。")
    print("OK：失败 → 反思 → 带教训重试 → 成功。")


if __name__ == "__main__":
    main()