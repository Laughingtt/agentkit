# runnable: yes
# depends: numpy（Python 3.10+ 标准库 + numpy）；无需 API key
# usage: python code/part-5/agentic_rag.py
#
# Ch23 23.11 的 Agentic RAG——离线玩具模型版。
# 核心只有一句话：把"检索"从一条固定的流水线，降级成一个普通工具，
# 交给模型自己决定调几次。
#
# 原版用 chromadb + openai；这里复用 naive_rag.py 里的本地 TF-IDF 向量器
# 与内存向量库（索引这一步和 Naive RAG 完全一样），再用一个确定性的
# ToyChatClient 模拟模型自主决定检索轮次：
#   - 制度类问题：第 1 轮查住宿费、第 2 轮查报销期限、第 3 轮信息够了收工
#   - 闲聊问题：0 轮检索，直接回答
# 对照 naive_rag.py 看差异：那边 retrieve() 被写死在 main 里；
# 这边 search_handbook 变成了 TOOLS 里的一项，模型不点头就根本不发生。

import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

try:
    from naive_rag import LocalEmbedder, LocalVectorStore
except ModuleNotFoundError:  # 从别的目录用 importlib 加载本文件时也能找到同目录依赖
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from naive_rag import LocalEmbedder, LocalVectorStore

MODEL = "toy-local-chat"
EMBED_MODEL = "local-tfidf-char-ngram"
MAX_ROUNDS = 6

DOCS = [
    "年假制度：入职满一年享有 5 天年假，满三年每年加 1 天，上限 15 天。",
    "报销制度：单笔超过 200 元的差旅需在出差结束后 30 天内提交发票。",
    "报销制度：住宿费一线城市每晚上限 500 元，二线 400 元。",
    "加班制度：工作日加班按 1.5 倍计加班费，休息日按 2 倍计。",
    "试用期制度：试用期 3 个月，期间不享受年假，考核通过转正后按入职日折算年假。",
]

_embedder = LocalEmbedder()


def embed(texts: list) -> list:
    """本地确定性 embedding；真机上换成 OpenAI embeddings 调用即可。"""
    return _embedder(texts)


# ---- 第 1 段：索引（这一步和 Naive RAG 完全一样，是"基建"）------

def build_index() -> LocalVectorStore:
    chunks = [c for d in DOCS for c in
              [d[i:i + 60] for i in range(0, len(d), 45)]]
    _embedder.fit(chunks)
    col = LocalVectorStore("handbook")
    col.add(ids=[str(i) for i in range(len(chunks))],
            documents=chunks, embeddings=embed(chunks))
    return col


# ---- 第 2 段：检索工具的说明书（关键在 description，它就是给模型的"使用说明"）----

RETRIEVE_TOOL = {
    "type": "function",
    "function": {
        "name": "search_handbook",
        "description": (
            "检索公司员工手册。只有当问题涉及具体制度、金额、天数时才调用它。"
            "一次只问一个子问题；查完一轮如果信息还不够，换个说法再调一次。"
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "一个具体、制度导向的问题"},
                "top_k": {"type": "integer", "description": "返回几段，默认 3"},
            },
            "required": ["query"],
        },
    },
}


# ---- 第 3 段：工具实现 —— 注意它就是 naive_rag 里的 retrieve，掉了个马甲 ----

def search_handbook(col, query: str, top_k: int = 3) -> str:
    qv = embed([query])[0]
    hits = col.query(query_embeddings=[qv], n_results=top_k)["documents"][0]
    return json.dumps(hits, ensure_ascii=False)


# ---- 本地确定性对话模型：模拟 OpenAI chat.completions.create 返回 ----

@dataclass
class FunctionCall:
    name: str
    arguments: str


@dataclass
class ToolCall:
    id: str
    function: FunctionCall


@dataclass
class ChatMessage:
    content: Optional[str] = None
    tool_calls: Optional[list] = None
    role: str = "assistant"

    def model_dump(self, exclude_none: bool = True) -> dict:
        data = {"role": self.role, "content": self.content,
                "tool_calls": self.tool_calls}
        if exclude_none:
            data = {k: v for k, v in data.items() if v is not None}
        return data


@dataclass
class Choice:
    message: ChatMessage


@dataclass
class ChatResponse:
    choices: list


class _ToyCompletions:
    def __init__(self, owner):
        self.owner = owner

    def create(self, model, messages, tools):
        return self.owner._create(messages, tools)


class _ToyChat:
    def __init__(self, owner):
        self.completions = _ToyCompletions(owner)


def _needs_handbook(question: str) -> bool:
    keys = ("制度", "规定", "报销", "住宿", "年假", "加班", "试用期", "怎么", "多少")
    return any(k in question for k in keys)


def _collect_tool_hits(messages: list) -> list:
    hits = []
    for msg in messages:
        content = msg.get("content")
        if isinstance(content, list):
            for item in content:
                if isinstance(item, dict) and item.get("role") == "tool":
                    try:
                        data = json.loads(item.get("content", "[]"))
                    except json.JSONDecodeError:
                        continue
                    if isinstance(data, list):
                        hits.extend(x for x in data if x not in hits)
    return hits


class ToyChatClient:
    """不联网的聊天模型：按问题类型决定查几轮、每轮查什么。"""

    def __init__(self, question: str):
        self.question = question
        self.turn = 0
        self.chat = _ToyChat(self)

    def _create(self, messages, tools):
        self.turn += 1
        if not _needs_handbook(self.question):
            return ChatResponse([Choice(ChatMessage(
                content="你好！今天天气不错，出门走走挺好。有公司制度相关的问题再问我。"))])

        if self.turn == 1:
            call = ToolCall("call_1", FunctionCall(
                "search_handbook",
                json.dumps({"query": "住宿费 上限", "top_k": 2}, ensure_ascii=False)))
            return ChatResponse([Choice(ChatMessage(
                content="先查住宿费标准。", tool_calls=[call]))])

        if self.turn == 2:
            call = ToolCall("call_2", FunctionCall(
                "search_handbook",
                json.dumps({"query": "差旅 报销 发票 期限", "top_k": 2},
                           ensure_ascii=False)))
            return ChatResponse([Choice(ChatMessage(
                content="再查报销发票期限。", tool_calls=[call]))])

        hits = _collect_tool_hits(messages)
        picked = [h for h in hits if ("住宿费" in h or "发票" in h)]
        answer = ("根据员工手册：" + " ".join(picked)) if picked else "手册里没有找到相关规定。"
        return ChatResponse([Choice(ChatMessage(content=answer))])


# ---- 第 4 段：循环。和 tool_calling.py 是同一圈循环，区别只在工具是什么 ----

def run(col, question: str) -> str:
    client = ToyChatClient(question)  # 真机上：openai.OpenAI(...)
    messages = [{"role": "user", "content": question}]
    for round_no in range(MAX_ROUNDS):
        resp = client.chat.completions.create(
            model=MODEL, messages=messages, tools=[RETRIEVE_TOOL]
        )
        msg = resp.choices[0].message
        messages.append(msg.model_dump(exclude_none=True))

        if not msg.tool_calls:
            print(f"  [第 {round_no + 1} 轮] 模型不再点名工具 → 收工")
            return msg.content  # 收工

        results = []
        for call in msg.tool_calls:
            args = json.loads(call.function.arguments)
            print(f"  [第 {round_no + 1} 轮] 模型决定检索：query={args['query']!r}, "
                  f"top_k={args.get('top_k', 3)}")
            content = search_handbook(col, **args)
            hits = json.loads(content)
            print(f"    ← 第 {round_no + 1} 轮检索返回 {len(hits)} 段：")
            for h in hits:
                print(f"       · {h}")
            results.append({
                "role": "tool", "tool_call_id": call.id,
                "content": content,
            })
        messages.append({"role": "user", "content": results})
    return messages[-1]["content"]


def main():
    col = build_index()
    print("===== 问题 1：需要制度信息（模型自主决定检索两轮） =====")
    q1 = "我下个月出差，住宿和报销分别怎么规定？"
    print("用户：", q1)
    print("回答：", run(col, q1))

    print("\n===== 问题 2：不需要制度信息（模型决定 0 轮检索） =====")
    q2 = "你好，今天天气不错"
    print("用户：", q2)
    print("回答：", run(col, q2))


if __name__ == "__main__":
    main()