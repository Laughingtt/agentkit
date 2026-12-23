# runnable: yes
# depends: 无（Python 3.10+ 标准库）
# usage: python code/part-5/tool_calling.py
#
# Ch23 23.4 的最小工具调用闭环——离线玩具模型版。
# 原版调用 Anthropic API；这里用一个确定性的本地 ToyClient 模拟
# client.messages.create(Model, max_tokens, tools, messages) 的返回形状，
# 把 声明工具 → 模型选工具 → 外壳执行 → 结果回填 → 最终答案 完整跑通。
# 换回真实 API 时，只需把 main() 里的 ToyClient 换成 anthropic.Anthropic(...)，
# 下面 TOOLS / dispatch / run_loop 的形状保持不变。
#
# 另外 23.5 讲并行调用时，关闭并行得写
#   tool_choice={"type": "auto", "disable_parallel_tool_use": True}
# （它是 tool_choice 对象里的一个布尔字段，不在请求体顶层；
#   OpenAI 那一路是顶层一个 parallel_tool_calls=False。23.3.2 那张对照表的最后一行就是这件事。）

import json
from dataclasses import dataclass

MODEL = "toy-local-model"
MAX_ROUNDS = 8  # 循环的刹车：模型有可能一直调工具不收口

# ---- 第 1 段：工具说明书（这段是 23.2 的可视化，抄的就是"模型看到的那个数组"）----

TOOLS = [
    {
        "name": "get_weather",
        "description": "查询某个城市今天的天气。温度单位是摄氏度。",
        "input_schema": {
            "type": "object",
            "properties": {
                "city": {"type": "string", "description": "城市名，例如 北京"},
                "unit": {"type": "string", "enum": ["celsius", "fahrenheit"]},
            },
            "required": ["city"],
        },
    },
    {
        "name": "search_docs",
        "description": "在公司内部文档里检索，返回最相关的若干段原文。",
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "检索用的自然语言问题"},
                "top_k": {"type": "integer", "description": "要返回几段，默认 3"},
            },
            "required": ["query"],
        },
    },
]


# ---- 第 2 段：工具的实现（这段是外壳的活，模型看不见也管不着）----

class ToolExecutionError(RuntimeError):
    """工具自身报错：模型能看懂、能改参数重试，所以要变成 tool_result 喂回去。

    外壳/网络/鉴权这类模型改不动的故障不走这里，应让监控去报警（见 23.6）。
    """


def get_weather(city: str, unit: str = "celsius") -> dict:
    """这里本该去调气象 API。为了让文件能跑，返回一个固定字典。"""
    if unit not in ("celsius", "fahrenheit"):
        raise ToolExecutionError(f"unit 只能是 celsius 或 fahrenheit，收到 {unit!r}")
    temp = 26 if unit == "celsius" else 79
    return {"city": city, "temp": temp, "unit": unit, "condition": "晴"}


_DOCS = [
    {"title": "差旅报销标准", "snippet": "单笔超过 200 元的差旅需在出差结束后 30 天内提交发票。"},
    {"title": "报销标准补充", "snippet": "住宿费一线城市每晚上限 500 元，二线 400 元。"},
    {"title": "考勤制度", "snippet": "工作日 9:30 前打卡，迟到超过 30 分钟按半天事假。"},
]


def search_docs(query: str, top_k: int = 3) -> list:
    """这里本该去查向量库。用小语料做一次简单的关键词命中，形状和真的一样。"""
    keywords = [ch for ch in query if not ch.isspace()]
    hits = [d for d in _DOCS
            if any(ch in d["title"] + d["snippet"] for ch in keywords)]
    return (hits or _DOCS)[:top_k]


def dispatch(name: str, args: dict):
    """模型报上来的工具名和参数，在这里落地成一次真实的调用。"""
    if not isinstance(args, dict):
        raise ToolExecutionError(f"工具参数必须是对象，收到 {type(args).__name__}")
    if name == "get_weather":
        try:
            return get_weather(**args)
        except TypeError as exc:
            raise ToolExecutionError(f"get_weather 参数不合法：{exc}") from exc
    if name == "search_docs":
        try:
            return search_docs(**args)
        except TypeError as exc:
            raise ToolExecutionError(f"search_docs 参数不合法：{exc}") from exc
    raise ToolExecutionError(f"没有叫 {name} 的工具")


# ---- 第 3 段：那一圈循环（23.4 的主图就是这段代码画出来的）----

def run_loop(client, messages: list) -> list:
    for _ in range(MAX_ROUNDS):
        resp = client.messages.create(
            model=MODEL,
            max_tokens=1024,
            tools=TOOLS,
            messages=messages,
        )
        # 模型这一轮可能说话，也可能点名要调工具。两样都要原样塞回对话里，
        # 因为下一轮它只能看见"已经发生过的事"。
        messages.append({"role": "assistant", "content": resp.content})

        calls = [b for b in resp.content if b.type == "tool_use"]
        if not calls:
            return messages  # 没有工具调用 = 模型收工了

        results = []
        for call in calls:
            try:
                out = dispatch(call.name, call.input)
                results.append(
                    {"type": "tool_result", "tool_use_id": call.id,
                     "content": json.dumps(out, ensure_ascii=False)}
                )
            except ToolExecutionError as exc:  # 见 23.6：只有工具自己的错才喂回去；
                # 网络/鉴权这类外壳故障让监控去报
                results.append(
                    {"type": "tool_result", "tool_use_id": call.id,
                     "content": f"调用失败：{exc}", "is_error": True}
                )
        messages.append({"role": "user", "content": results})
    return messages


# ---- 本地确定性玩具模型：模拟 Anthropic Messages 返回的 content 块 ----

@dataclass
class TextBlock:
    text: str
    type: str = "text"


@dataclass
class ToolUseBlock:
    id: str
    name: str
    input: dict
    type: str = "tool_use"


@dataclass
class ToyResponse:
    content: list


class _ToyMessages:
    def __init__(self, owner):
        self.owner = owner

    def create(self, model, max_tokens, tools, messages):
        return self.owner._create(tools, messages)


class ToyClient:
    """按脚本回应的玩具模型：第 1 轮调两个工具，第 2 轮触发一次工具报错，第 3 轮收工。"""

    def __init__(self):
        self.turn = 0
        self.messages = _ToyMessages(self)

    @staticmethod
    def _count_tool_results(messages):
        count = 0
        for msg in messages:
            content = msg.get("content")
            if isinstance(content, list):
                count += sum(1 for b in content
                             if isinstance(b, dict) and b.get("type") == "tool_result")
        return count

    def _create(self, tools, messages):
        self.turn += 1
        seen = self._count_tool_results(messages)
        if self.turn == 1:
            return ToyResponse([
                TextBlock("我先同时查北京天气和报销标准。"),
                ToolUseBlock("call_1", "get_weather", {"city": "北京"}),
                ToolUseBlock("call_2", "search_docs", {"query": "报销标准"}),
            ])
        if self.turn == 2:
            # 故意漏掉必填参数 city：看工具错误怎么作为观察回填给模型
            return ToyResponse([
                TextBlock("信息拿到了；再调用一次天气工具，这次参数故意少填 city。"),
                ToolUseBlock("call_3", "get_weather", {"unit": "fahrenheit"}),
            ])
        return ToyResponse([
            TextBlock(
                "最终答案：北京今天晴，26°C；报销标准相关文档：《差旅报销标准》说单笔超过 "
                "200 元的差旅需在出差结束后 30 天内提交发票。刚才一次天气调用因缺少 city "
                "参数失败，已按错误提示跳过。"
            )
        ])


# ---- 第 4 段：入口 ----

def _print_trace(messages):
    print(f"已声明 {len(TOOLS)} 个工具：{[t['name'] for t in TOOLS]}")
    for msg in messages:
        role = msg["role"]
        content = msg["content"]
        if isinstance(content, str):
            print(f"[{role}] {content}")
            continue
        for block in content:
            if isinstance(block, dict) and block.get("type") == "tool_result":
                mark = "错误" if block.get("is_error") else "结果"
                print(f"[工具→模型 {mark}] {block['content']}")
            elif getattr(block, "type", None) == "tool_use":
                print(f"[模型→工具] {block.name}({block.input})")
            elif getattr(block, "type", None) == "text":
                print(f"[{role}] {block.text}")


def main():
    client = ToyClient()  # 真机上：anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
    messages = [{"role": "user", "content": "北京今天多少度？顺便查一下报销标准。"}]
    run_loop(client, messages)
    print("===== 工具调用闭环 trace =====")
    _print_trace(messages)
    final = messages[-1]["content"]
    print("\n最终回答：",
          "".join(b.text for b in final if getattr(b, "type", None) == "text"))


if __name__ == "__main__":
    main()