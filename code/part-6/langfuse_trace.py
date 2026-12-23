# runnable: yes
# depends: 无（仅 Python 3.10+ 标准库）；可选 langfuse>=4（配置密钥后才会走真实服务）
# usage: python code/part-6/langfuse_trace.py

"""把一次 Agent 请求的嵌套结构记录成一条可查询的 trace。

本文件不调用真实模型：`fake_llm` 是一个桩，代替各家模型 SDK 的调用。
这样读者可以把注意力放在"在哪一层开 observation、记哪些字段"这件事上，
而不被 API 的样板代码淹没。

默认完全离线：内置一个轻量记录器 `LocalTraceClient`，保留
`start_as_current_observation` / `update` / `flush` 这组接口，把嵌套的
span / generation / tool 节点打印成文本树（加 `--json` 可输出 JSON 行）。
字段名对齐 Ch29 讲的教学重点：根 span 带 metadata，generation 记
model / model_parameters / usage_details（input、output、cache_read_input_tokens
三类 token），工具失败在 tool 层记 level=ERROR 与 status_message。

可选真实路径：如果本机装了 `langfuse`，并且设置了环境变量
`LANGFUSE_PUBLIC_KEY` 与 `LANGFUSE_SECRET_KEY`，`get_client()` 会返回真实
Langfuse 客户端，同一份埋点原样上报到服务端（自托管再加 `LANGFUSE_BASE_URL`）。
没装依赖或没配密钥时自动回退本地记录器，默认离线跑通。
"""

import json
import os
import sys


# --- 本地记录器：接口对齐 Langfuse，字段对齐教学重点 -------------------------
class LocalObservation:
    """本地记录的一个节点。type 只有 span / generation / tool 三种。"""

    def __init__(self, client, as_type, name, input=None, metadata=None,
                 model=None, model_parameters=None):
        self.client = client
        self.as_type = as_type
        self.name = name
        self.input = input
        self.metadata = metadata
        self.model = model
        self.model_parameters = model_parameters
        self.output = None
        self.usage_details = None
        self.level = "DEFAULT"
        self.status_message = None
        self.children = []

    def update(self, output=None, usage_details=None, level=None,
               status_message=None):
        """退出 with 块之前也能随时补字段。"""
        if output is not None:
            self.output = output
        if usage_details is not None:
            self.usage_details = usage_details
        if level is not None:
            self.level = level
        if status_message is not None:
            self.status_message = status_message

    def __enter__(self):
        # 父子关系由代码的嵌套关系自然形成：当前栈顶就是父节点
        parent = self.client._stack[-1] if self.client._stack else None
        if parent is None:
            self.client.traces.append(self)
        else:
            parent.children.append(self)
        self.client._stack.append(self)
        return self

    def __exit__(self, exc_type, exc, tb):
        self.client._stack.pop()
        if exc_type is not None:
            # 异常穿过某一层时，这一层也标成 ERROR；子节点自己 update 过的
            # level / status_message 保持不变。
            if self.level == "DEFAULT":
                self.level = "ERROR"
            if self.status_message is None:
                self.status_message = str(exc)
        # 不吞异常：工具超时要继续往上抛，由调用方决定怎么处理
        return False

    def to_dict(self) -> dict:
        data = {"type": self.as_type, "name": self.name}
        for key in ("model", "model_parameters", "input", "metadata", "output",
                    "usage_details", "level", "status_message"):
            value = getattr(self, key)
            if value is not None:
                data[key] = value
        if self.children:
            data["children"] = [child.to_dict() for child in self.children]
        return data


class LocalTraceClient:
    """离线记录器：把 trace 树打印出来，不联网、不需要密钥。"""

    is_local = True

    def __init__(self, json_output: bool = False):
        self.json_output = json_output
        self.traces: list[LocalObservation] = []
        self._stack: list[LocalObservation] = []
        self._flushed_upto = 0

    def start_as_current_observation(self, *, as_type="span", name="",
                                     input=None, metadata=None, model=None,
                                     model_parameters=None):
        return LocalObservation(
            self, as_type, name, input=input, metadata=metadata,
            model=model, model_parameters=model_parameters,
        )

    def flush(self):
        """把还没输出过的 trace 倒出来，模拟短命进程退出前的 flush。"""
        pending = self.traces[self._flushed_upto:]
        if not pending:
            return
        if self.json_output:
            for trace in pending:
                print(json.dumps(trace.to_dict(), ensure_ascii=False))
        else:
            for index, trace in enumerate(pending, start=self._flushed_upto + 1):
                print(f"\n--- 本地 trace #{index} ---")
                for line in _render_node(trace, "", True):
                    print(line)
        self._flushed_upto = len(self.traces)


def _format_value(value) -> str:
    return json.dumps(value, ensure_ascii=False)


def _render_node(node: LocalObservation, prefix: str, is_last: bool) -> list[str]:
    branch = "└─ " if is_last else "├─ "
    level = f" [{node.level}]" if node.level != "DEFAULT" else ""
    lines = [f"{prefix}{branch}{node.as_type} {node.name}{level}"]
    next_prefix = prefix + ("   " if is_last else "│  ")
    fields = []
    if node.model is not None:
        fields.append(("model", node.model))
    if node.model_parameters is not None:
        fields.append(("model_parameters", node.model_parameters))
    if node.input is not None:
        fields.append(("input", node.input))
    if node.metadata is not None:
        fields.append(("metadata", node.metadata))
    if node.output is not None:
        fields.append(("output", node.output))
    if node.usage_details is not None:
        fields.append(("usage_details", node.usage_details))
    if node.status_message is not None:
        fields.append(("status_message", node.status_message))
    for key, value in fields:
        lines.append(f"{next_prefix}   {key}={_format_value(value)}")
    for position, child in enumerate(node.children):
        lines.extend(_render_node(child, next_prefix,
                                  position == len(node.children) - 1))
    return lines


def get_client():
    """有密钥且装了 langfuse 时走真实服务端，否则返回本地离线记录器。"""
    if os.environ.get("LANGFUSE_PUBLIC_KEY") and os.environ.get("LANGFUSE_SECRET_KEY"):
        try:
            from langfuse import get_client as langfuse_get_client
        except ImportError:
            pass
        else:
            return langfuse_get_client()
    return LocalTraceClient(json_output="--json" in sys.argv)


# --- 桩：假装调了一次模型 -----------------------------------------------------
def fake_llm(prompt: str) -> tuple[str, dict]:
    """返回 (模型回答, usage_details)。

    三个键对应三类用量：input、output 是基础量，cache_read_input_tokens 是命中
    缓存的那部分（通常按更低的价计费）。漏记这一档，成本就算不准——见 29.8。
    """
    return "已收到：" + prompt, {
        "input": 1200,
        "output": 180,
        "cache_read_input_tokens": 640,
    }


def search_docs(query: str) -> list[str]:
    """假检索。特定查询下故意超时，好演示一层失败时 trace 长什么样。"""
    if "收费" in query:
        # 真实项目里这里是 HTTP 调用、超时、重试、退避；这里只保留结构
        raise TimeoutError("检索服务 3 秒内没返回")
    return ["doc-pricing-01", "doc-billing-02"]


# --- 主链路：with 块嵌套几层，trace 树就长几层 -------------------------------
def handle_user_request(client, question: str) -> str:
    """一次用户请求 = 一条 trace。层级关系由代码的嵌套关系自然形成。"""
    # 最外层：一层 span 覆盖用户的一次完整请求，是整条 trace 的根
    with client.start_as_current_observation(
        as_type="span",
        name="handle_user_request",
        input={"question": question},
        metadata={"release": "2026-10-13", "channel": "cli"},
    ) as root:
        # 第 1 段：规划。让模型决定这活儿要怎么干
        with client.start_as_current_observation(
            as_type="generation",
            name="plan",
            model="demo-model-small",
            input={"messages": [{"role": "user", "content": question}]},
            model_parameters={"temperature": 0.0, "max_tokens": 512},
        ) as plan:
            plan_text, plan_usage = fake_llm(question)
            # 用 update 而不是等退出代码块：出问题时这段也留在 trace 里
            plan.update(output=plan_text, usage_details=plan_usage)

        # 第 2 段：工具。工具失败不往上抛到根，只记在自己这一层
        with client.start_as_current_observation(
            as_type="tool",
            name="search_docs",
            input={"query": question},
        ) as tool:
            try:
                docs = search_docs(question)
                tool.update(output={"docs": docs})
            except TimeoutError as exc:
                # level 决定它算不算进错误率；status_message 保留原始原因
                tool.update(output={"error": str(exc)}, level="ERROR",
                            status_message=str(exc))
                raise

        # 第 3 段：拿检索结果去写最终答案
        with client.start_as_current_observation(
            as_type="generation",
            name="compose_answer",
            model="demo-model-large",
            input={"question": question, "retrieved": docs},
            model_parameters={"temperature": 0.2, "max_tokens": 800},
        ) as compose:
            answer, compose_usage = fake_llm(question)
            compose.update(output=answer, usage_details=compose_usage)

        root.update(output={"answer": answer})
        return answer


def main() -> int:
    client = get_client()
    json_mode = bool(getattr(client, "json_output", False))
    status_stream = sys.stderr if json_mode else sys.stdout

    if getattr(client, "is_local", False):
        print("=== 本地离线 trace 记录器（未连接 Langfuse 服务）===",
              file=status_stream)

    # 问题里带"收费"两个字，会让下面的检索超时，用来演示失败路径
    for question in ("介绍 Agent 的计费方式", "帮我查一下 Agent 怎么收费"):
        try:
            answer = handle_user_request(client, question)
        except TimeoutError as exc:
            print(f"[失败] {exc}", file=status_stream)
            print("       看 trace 里 search_docs 这一层：它被标成 ERROR，"
                  "status_message 保留了原始原因", file=status_stream)
        else:
            print(f"[成功] {answer}", file=status_stream)
        finally:
            # 短命进程必须在退出前把缓冲区倒空，否则这段 trace 会丢
            client.flush()

    if getattr(client, "is_local", False) and not json_mode:
        print("\n结论：")
        print("1) with 的嵌套关系就是 trace 树的父子关系："
              "root span 下平级挂着 plan / search_docs / compose_answer。")
        print("2) generation 要记全 model、model_parameters 与 usage_details 三类 token"
              "（input / output / cache_read_input_tokens），少记一档成本就偏。")
        print("3) 工具失败只在 search_docs 层记 level=ERROR 与 status_message 并上抛，"
              "根节点也带 ERROR；flush() 保证进程退出前不丢 trace。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())