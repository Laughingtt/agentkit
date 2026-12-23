# runnable: yes
# depends: stdlib
# usage: python code/part-3/cascade_router.py
# 说明：Ch15 配套示例——级联路由：规则层 → 小模型（这里用规则模拟）→ 中心大模型。
#       注意：本文件里没有真的模型调用。rule_check 代表确定性规则层；
#       small_model_stub 只是“小模型”的替身，用“短句且无问号”模拟它“有把握”；
#       central_llm 是“中心大模型”的替身，直接回显输入。
#       真实系统里 small_model_stub / central_llm 会换成真正的模型调用。


def rule_check(text):
    """规则层：只处理事先写死的白名单指令（确定性、无模型）。
    返回 (handled, result)，handled 为 True 表示规则层就地处理。"""
    simple_commands = {
        "打开客厅灯": "已打开客厅灯",
        "关闭客厅灯": "已关闭客厅灯",
    }
    if text in simple_commands:
        return True, simple_commands[text]
    return False, None


def small_model_stub(text):
    """小模型的替身（不是真模型）：模拟“小模型判断自己有没有把握”。
    本 demo 用确定性规则模拟：短句且不含问号 -> 有把握；否则 -> 升级。
    返回 (handled, result, reason)。"""
    if "?" in text or "？" in text:
        return False, None, "问句，可能需要理解意图/创作，小模型没把握"
    if len(text) < 30:
        return True, f"已记录：{text}", "短句，模拟小模型有把握（置信度达标）"
    return False, None, "句子较长，模拟小模型置信度不足"


def central_llm(text):
    """中心大模型的替身：真实系统里这里是一次中心大模型调用。"""
    return f"（大模型处理）{text}"


def route(text):
    """级联主函数：规则层 → 小模型（模拟）→ 中心大模型。"""
    handled, result = rule_check(text)
    if handled:
        return "规则层", result
    handled, result, _reason = small_model_stub(text)
    if handled:
        return "小模型（模拟）", result
    return "中心LLM", central_llm(text)


def main() -> None:
    samples = [
        ("规则命中", "打开客厅灯"),
        ("短指令（模拟小模型）", "记一下：周五开周会"),
        ("问句", "帮我写一首关于春天的诗？"),
        ("长指令", "把下面这段话翻译成英文，并且保持正式语气和原有格式，不要漏掉任何细节。"),
    ]
    print("=" * 60)
    print("级联路由演示：规则层 → 小模型（规则模拟）→ 中心大模型")
    print("=" * 60)
    for label, text in samples:
        handler, result = route(text)
        print(f"[{label}] 路由到: {handler}")
        print(f"  输入: {text}")
        print(f"  输出: {result}")

    assert route("打开客厅灯")[0] == "规则层"
    assert route("记一下：周五开周会")[0] == "小模型（模拟）"
    assert route("帮我写一首关于春天的诗？")[0] == "中心LLM"
    assert route(samples[3][1])[0] == "中心LLM"
    print("\nOK：白名单指令留给规则层；短句由“小模型替身”就地处理；问句和长复杂请求升级给中心大模型。")


if __name__ == "__main__":
    main()
