# runnable: yes
# depends: 无（Python 3.10+ 标准库）
# usage: python code/part-7/structured_output_demo.py
"""Ch38 结构化输出演示：工具调用 JSON → 校验 → 把错误交回模型 → 修复重试。

离线运行：用确定性的 ToyModel 代替真实模型（示例模型名为 deepseek-flash）。
真实接入时，只需把 ToyModel.complete() 换成一次模型 API 调用；
JSON 解析、Schema 校验、错误回传和重试上限这些工程代码一行都不用改。
只依赖标准库，输出可复现。
"""

from __future__ import annotations

import json

MODEL = "deepseek-flash"
PROMPT_VERSION = "ticket-extract-v1"
MAX_ATTEMPTS = 2  # 修复重试上限：宁可报错让人接手，也不要无限循环烧钱

SYSTEM_PROMPT = (
    "你是客服工单助手。根据用户消息，从工具清单里选一个工具，"
    "并只输出一个 JSON 对象：{\"tool\": 工具名, \"arguments\": {...}}。"
    "不要输出解释、不要加 Markdown 代码块。信息不足时不要编造。"
)

# ---------- 1. 工具说明书：名字 + 描述（何时用 / 何时不用）+ 参数表 ----------

TOOLS = {
    "create_ticket": {
        "description": (
            "从用户消息中抽取售后诉求并创建工单。"
            "当用户明确表达退款、换货或咨询订单问题时使用；"
            "只是闲聊或与订单无关的问题不要使用。"
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "intent": {
                    "type": "string",
                    "enum": ["refund", "exchange", "question"],
                    "description": "诉求类型：refund=退款，exchange=换货，question=咨询",
                },
                "order_id": {
                    "type": "string",
                    "description": "订单号，例如 A123",
                },
                "amount": {
                    "type": "number",
                    "description": "涉及金额（元）；用户没提就不要填",
                },
                "rush": {
                    "type": "boolean",
                    "description": "用户是否明确要求加急；默认 false",
                },
                "summary": {
                    "type": "string",
                    "description": "一句话概括用户诉求",
                },
            },
            "required": ["intent", "order_id", "summary"],
            "additionalProperties": False,
        },
    }
}

# ---------- 2. 最小 Schema 校验器：不认识库也能看懂它在查什么 ----------


def validate(value, schema: dict, path: str = "$") -> list[str]:
    """按一份很小的 JSON Schema 校验值，返回中文错误清单（空列表 = 通过）。

    只实现本章讲到的规则：type / enum / required / properties /
    additionalProperties / 数组 items。真实项目可用现成校验库。
    """
    errors: list[str] = []
    expected = schema.get("type")

    if expected == "object":
        if not isinstance(value, dict):
            return [f"{path}: 应该是对象（花括号），收到的是 {type(value).__name__}"]
        for key in schema.get("required", []):
            if key not in value:
                errors.append(f"{path}: 缺少必填字段 {key}")
        props = schema.get("properties", {})
        if schema.get("additionalProperties") is False:
            for key in value:
                if key not in props:
                    errors.append(f"{path}: 多出了不认识的字段 {key}")
        for key, sub_schema in props.items():
            if key in value:
                errors.extend(validate(value[key], sub_schema, f"{path}.{key}"))
        return errors

    if expected == "string":
        if not isinstance(value, str):
            errors.append(f"{path}: 应该是字符串，收到的是 {json.dumps(value, ensure_ascii=False)}")
        elif "enum" in schema and value not in schema["enum"]:
            allowed = " / ".join(schema["enum"])
            errors.append(f"{path}: {value!r} 不在允许值里（只能是 {allowed}）")
        return errors

    if expected == "number":
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            errors.append(
                f"{path}: 应该是数字，收到的是字符串 {value!r}"
                if isinstance(value, str)
                else f"{path}: 应该是数字，收到的是 {type(value).__name__}"
            )
        return errors

    if expected == "boolean":
        if not isinstance(value, bool):
            errors.append(f"{path}: 应该是 true 或 false，收到的是 {value!r}")
        return errors

    if expected == "array":
        if not isinstance(value, list):
            errors.append(f"{path}: 应该是数组（方括号），收到的是 {type(value).__name__}")
        elif "items" in schema:
            for i, item in enumerate(value):
                errors.extend(validate(item, schema["items"], f"{path}[{i}]"))
        return errors

    return errors


def validate_tool_call(obj) -> list[str]:
    """校验模型输出的一整张“工具调用卡”：{tool, arguments}。"""
    if not isinstance(obj, dict):
        return ["$: 最外层应该是一个 JSON 对象（用花括号包起来）"]
    errors: list[str] = []
    tool = obj.get("tool")
    if tool not in TOOLS:
        errors.append(f"$.tool: 未知工具 {tool!r}（可用：{' / '.join(TOOLS)}）")
    args = obj.get("arguments")
    if not isinstance(args, dict):
        errors.append("$.arguments: 应该是对象（花括号）")
        return errors
    if tool in TOOLS:
        errors.extend(validate(args, TOOLS[tool]["input_schema"], "$.arguments"))
    return errors


def parse_model_json(raw: str):
    """解析模型原始文本。先去掉可能的代码块围栏，再交给 json.loads。"""
    text = raw.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].startswith("```"):
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    try:
        return json.loads(text), None
    except json.JSONDecodeError as exc:
        return None, f"JSON 语法错误：{exc.msg}（第 {exc.lineno} 行第 {exc.colno} 列）"


# ---------- 3. 工具实现：校验通过之后，外壳才真的动手 ----------


def create_ticket(arguments: dict, ticket_no: int) -> dict:
    return {
        "ticket_id": f"T-{1000 + ticket_no}",
        "status": "created",
        "intent": arguments["intent"],
        "order_id": arguments["order_id"],
        "rush": arguments.get("rush", False),
    }


# ---------- 4. ToyModel：按脚本吐固定文本，模拟“第一次不合格、修复后合格” ----------


class ToyModel:
    """确定性替身：每次 complete() 按顺序返回一条预设输出。

    responses 是事先写好的“模型原始输出”；真实模型会按输入现场生成，
    但对上层来说形状完全一样：收到一段文本。
    """

    def __init__(self, responses: list[str]):
        self.responses = list(responses)
        self.calls = 0

    def complete(self, messages: list[dict]) -> str:
        self.calls += 1
        return self.responses.pop(0) if self.responses else "{}"


# ---------- 5. 校验 + 修复的主流程 ----------


def run_with_repair(model: ToyModel, user_request: str, ticket_no: int) -> dict | None:
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_request},
    ]

    for attempt in range(1, MAX_ATTEMPTS + 1):
        raw = model.complete(messages)
        print(f"  第 {attempt} 次模型输出（原始文本）：")
        print(f"    {raw.strip().replace(chr(10), ' ⏎ ')}")

        parsed, parse_error = parse_model_json(raw)
        errors = [parse_error] if parse_error else validate_tool_call(parsed)

        if not errors:
            print("  校验通过")
            call = parsed
            result = create_ticket(call["arguments"], ticket_no)
            print(f"  执行工具：{call['tool']}({json.dumps(call['arguments'], ensure_ascii=False)})")
            print(f"  工具返回：{json.dumps(result, ensure_ascii=False)}")
            return result

        print(f"  校验失败（{len(errors)} 处）：")
        for err in errors:
            print(f"    - {err}")
        if attempt == MAX_ATTEMPTS:
            print(f"  已达到重试上限 {MAX_ATTEMPTS} 次，停止修复，转人工处理")
            return None

        # 关键一步：把“错在哪”原样交回模型，而不是只说“重来”
        repair = (
            "上一次输出没有通过校验。请只返回一个合法 JSON 对象，不要加解释。\n"
            "错误清单：\n" + "\n".join(f"- {e}" for e in errors)
        )
        messages.append({"role": "assistant", "content": raw})
        messages.append({"role": "user", "content": repair})
        print("  把错误清单交回模型，请它修复后重试……")

    return None


def main() -> None:
    print("=== Ch38 结构化输出演示：工具调用 JSON → 校验 → 修复重试 ===")
    print(f"示例模型：{MODEL}（本地 ToyModel 替身，不联网）｜提示词版本：{PROMPT_VERSION}\n")

    print("[准备] 模型看到的系统提示（节选）：")
    print(f"  {SYSTEM_PROMPT}")
    print("[准备] 工具说明书：")
    for name, spec in TOOLS.items():
        required = spec["input_schema"]["required"]
        print(f"  - {name}：{spec['description']}")
        print(f"    必填参数：{', '.join(required)}；可选参数：amount, rush")
    print()

    print("[场景一] JSON 语法正确，但字段不合规")
    print("用户：订单 A123 我要退款 199 元，很急")
    bad_but_parsable = (
        '{"tool": "create_ticket", "arguments": {'
        '"intent": "退款", "order_id": "A123", "amount": "199", "rush": true}}'
    )
    fixed = (
        '{"tool": "create_ticket", "arguments": {'
        '"intent": "refund", "order_id": "A123", "amount": 199, '
        '"rush": true, "summary": "订单 A123 申请退款 199 元，用户要求加急"}}'
    )
    run_with_repair(ToyModel([bad_but_parsable, fixed]), "订单 A123 我要退款 199 元，很急", 1)
    print()

    print("[场景二] 连 JSON 本身都不完整（少了一个右花括号）")
    print("用户：订单 B456 想换成大一码")
    broken_json = (
        '```json\n{"tool": "create_ticket", "arguments": {'
        '"intent": "exchange", "order_id": "B456", "summary": "订单 B456 申请换货"}\n```'
    )
    fixed2 = (
        '{"tool": "create_ticket", "arguments": {'
        '"intent": "exchange", "order_id": "B456", '
        '"summary": "订单 B456 申请换货", "rush": false}}'
    )
    run_with_repair(ToyModel([broken_json, fixed2]), "订单 B456 想换成大一码", 2)
    print()

    print("[场景三] 模型一直漏填必填字段：重试有上限，超限就交给人工")
    print("用户：订单 C789 咨询什么时候发货")
    always_bad = (
        '{"tool": "create_ticket", "arguments": {'
        '"intent": "question", "order_id": "C789"}}'
    )
    run_with_repair(ToyModel([always_bad, always_bad]), "订单 C789 咨询什么时候发货", 3)
    print()

    print("=== 结尾提醒 ===")
    print("1. 模型输出只是“候选答案”，校验通过之前绝不能拿去执行有副作用的动作。")
    print("2. 修复提示要带上具体错误清单；只说“请重试”通常只会再错一次。")
    print("3. 重试必须有上限和兜底出口（转人工 / 返回错误），不能无限循环。")


if __name__ == "__main__":
    main()