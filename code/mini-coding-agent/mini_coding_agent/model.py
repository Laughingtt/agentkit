# runnable: yes
# depends: 无（Python 3.10+ 标准库：json / os / urllib）
# usage: 由主循环、CLI 和测试导入使用
"""模型适配层：默认离线 ToyModel，可选接入真实兼容接口。

默认完全离线，不联网也不读 API key。只有配置了下面这些环境变量才启用真实接口
（或者显式使用 ``build_model(mode="live")``）：

    MINI_AGENT_API_BASE   接口根地址（由使用者自己填写）
    MINI_AGENT_API_KEY    接口密钥（不要写进代码或提交到仓库）
    MINI_AGENT_MODEL      模型名，默认 deepseek-flash
    MINI_AGENT_API_TIMEOUT 可选，超时秒数，默认 60

示例模型名统一使用 ``deepseek-flash``。代码里没有硬编码任何真实服务地址或密钥。
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Any

from .trace import estimate_messages_tokens, estimate_tokens

DEFAULT_MODEL = "deepseek-flash"
ENV_API_BASE = "MINI_AGENT_API_BASE"
ENV_API_KEY = "MINI_AGENT_API_KEY"
ENV_MODEL = "MINI_AGENT_MODEL"
ENV_API_TIMEOUT = "MINI_AGENT_API_TIMEOUT"


class ModelError(Exception):
    """模型调用失败（网络、接口格式或参数解析问题）。"""


@dataclass
class ToolCall:
    """模型提出的一次工具调用意图。"""

    id: str
    name: str
    arguments: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not isinstance(self.arguments, dict):
            raise ValueError("工具调用参数必须是 JSON 对象（字典）")

    def to_dict(self) -> dict[str, Any]:
        return {"id": self.id, "name": self.name, "arguments": dict(self.arguments)}


@dataclass
class ModelResponse:
    """一次模型回复：文本 + 零个或多个工具调用 + 粗略 token 用量。"""

    text: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)
    usage: dict[str, int] = field(default_factory=dict)
    stop_reason: str = "stop"

    def __post_init__(self) -> None:
        if self.tool_calls and self.stop_reason == "stop":
            self.stop_reason = "tool_calls"
        if self.text is None:
            self.text = ""

    @property
    def has_tool_calls(self) -> bool:
        return bool(self.tool_calls)


def _estimated_usage(messages: list[dict[str, Any]], response: "ModelResponse") -> dict[str, int]:
    prompt = estimate_messages_tokens(messages) + 4
    completion_parts = [response.text]
    for call in response.tool_calls:
        completion_parts.append(json.dumps(call.to_dict(), ensure_ascii=False))
    completion = estimate_tokens("\n".join(completion_parts))
    return {
        "prompt_tokens": prompt,
        "completion_tokens": completion,
        "total_tokens": prompt + completion,
    }


def _normalize_response(item: Any, messages: list[dict[str, Any]]) -> ModelResponse:
    """把剧本里的 dict / ModelResponse 统一成 ModelResponse。"""
    if isinstance(item, ModelResponse):
        response = item
    elif isinstance(item, dict):
        raw_calls = item.get("tool_calls") or item.get("calls") or []
        calls: list[ToolCall] = []
        for index, call in enumerate(raw_calls):
            if isinstance(call, ToolCall):
                calls.append(call)
            elif isinstance(call, dict):
                calls.append(
                    ToolCall(
                        id=str(call.get("id") or f"call-{index + 1}"),
                        name=str(call.get("name") or call.get("tool") or ""),
                        arguments=dict(call.get("arguments") or call.get("args") or {}),
                    )
                )
            else:
                raise ModelError(f"剧本里的工具调用格式不对：{call!r}")
        response = ModelResponse(
            text=str(item.get("text", item.get("content", "")) or ""),
            tool_calls=calls,
            usage=dict(item.get("usage") or {}),
            stop_reason=str(item.get("stop_reason") or ("tool_calls" if calls else "stop")),
        )
    else:
        raise ModelError(f"不认识的剧本项：{item!r}")

    usage = dict(response.usage or {})
    estimated = _estimated_usage(messages, response)
    usage.setdefault("prompt_tokens", estimated["prompt_tokens"])
    usage.setdefault("completion_tokens", estimated["completion_tokens"])
    usage.setdefault("total_tokens", usage["prompt_tokens"] + usage["completion_tokens"])
    return ModelResponse(
        text=response.text,
        tool_calls=list(response.tool_calls),
        usage=usage,
        stop_reason=response.stop_reason,
    )


class ToyModel:
    """确定性的离线模型：既可按固定剧本走，也可自动完成 calculator 修复任务。

    它不是真正的大模型——不会理解任意自然语言。这样设计是为了让离线演示
    每次得到完全相同的结果，方便观察主循环、权限、沙箱、trace 和恢复。
    """

    kind = "offline"

    def __init__(
        self,
        *,
        script: list[ModelResponse | dict[str, Any]] | None = None,
        model_name: str = DEFAULT_MODEL,
    ) -> None:
        self.model_name = model_name
        self._script = list(script) if script is not None else None
        self._cursor = 0
        self.calls = 0

    def reset(self) -> None:
        self._cursor = 0
        self.calls = 0

    def generate(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
    ) -> ModelResponse:
        self._cursor_check()
        self.calls += 1
        if self._script is not None:
            if self._cursor >= len(self._script):
                return _normalize_response(
                    ModelResponse(text="（离线剧本已播放完）"), messages
                )
            item = self._script[self._cursor]
            self._cursor += 1
            return _normalize_response(item, messages)

        item = self._default_next(messages, tools or [])
        return _normalize_response(item, messages)

    def _cursor_check(self) -> None:
        # 预留：以后可以在这里检查剧本长度，目前保持简单。
        return None

    def _default_next(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
    ) -> ModelResponse:
        task = _first_task_text(messages)
        if not _is_calculator_task(task):
            return ModelResponse(
                text=(
                    "（离线 ToyModel）我只内置了 examples/workspace 里的计算器修复剧本。"
                    "请运行默认 demo，或配置真实模型接口后再试其它任务。"
                )
            )

        tool_messages = [m for m in messages if m.get("role") == "tool"]
        used_names = {str(m.get("name", "")) for m in tool_messages}

        if not tool_messages:
            return ModelResponse(
                text="先看看工作区里有哪些 Python 文件，并搜索 add 函数的位置。",
                tool_calls=[
                    ToolCall("call-1", "find", {"pattern": "*.py"}),
                    ToolCall(
                        "call-2",
                        "grep",
                        {"pattern": "def add", "include": "*.py", "regex": True},
                    ),
                ],
            )
        if "read" not in used_names:
            return ModelResponse(
                text="找到 calculator.py，先读取内容确认问题。",
                tool_calls=[ToolCall("call-3", "read", {"path": "calculator.py"})],
            )
        if "edit" not in used_names:
            return ModelResponse(
                text="确实把加法写成了减法。把 return a - b 精确替换成 return a + b。",
                tool_calls=[
                    ToolCall(
                        "call-4",
                        "edit",
                        {
                            "path": "calculator.py",
                            "old_text": "return a - b",
                            "new_text": "return a + b",
                        },
                    )
                ],
            )
        if "bash" not in used_names:
            return ModelResponse(
                text="修改完成，运行测试脚本确认一下。",
                tool_calls=[
                    ToolCall("call-5", "bash", {"command": "python3 test_calculator.py"})
                ],
            )

        latest = tool_messages[-1]
        result = _parse_tool_content(latest.get("content", ""))
        if isinstance(result, dict) and result.get("ok") and result.get("returncode") == 0:
            return ModelResponse(
                text=(
                    "修复完成：calculator.py 的 add 函数已改为返回 a + b，"
                    "并运行 python3 test_calculator.py，测试全部通过。"
                )
            )
        return ModelResponse(
            text="已尝试修复并运行测试，但测试没有通过，请查看上一条工具输出。"
        )


def _first_task_text(messages: list[dict[str, Any]]) -> str:
    """找到任务描述；如果早期用户消息被压缩掉了，就退而使用摘要里的任务线索。"""
    summary_fallback = ""
    for message in messages:
        if message.get("role") != "user":
            continue
        content = message.get("content", "")
        if not isinstance(content, str):
            continue
        if content.startswith("【上下文压缩摘要"):
            summary_fallback = content
            continue
        if content.strip():
            return content
    return summary_fallback


def _is_calculator_task(task: str) -> bool:
    lowered = task.lower()
    keywords = ("calculator", "add 函数", "add函数", "加法", "修", "bug", "测试")
    return any(word in lowered for word in keywords)


def _parse_tool_content(content: Any) -> Any:
    if not isinstance(content, str):
        return content
    try:
        return json.loads(content)
    except json.JSONDecodeError:
        return None


# ---- 可选的真实接口分支 -------------------------------------------------


def _messages_for_api(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """把内部消息格式转成兼容 Chat Completions 的 messages 数组。"""
    converted: list[dict[str, Any]] = []
    for message in messages:
        role = message.get("role")
        content = message.get("content", "")
        if not isinstance(content, str):
            content = json.dumps(content, ensure_ascii=False)
        if role == "assistant" and message.get("tool_calls"):
            calls = []
            for index, call in enumerate(message.get("tool_calls") or []):
                name = call.get("name") or (call.get("function") or {}).get("name")
                arguments = call.get("arguments", (call.get("function") or {}).get("arguments", {}))
                if not isinstance(arguments, str):
                    arguments = json.dumps(arguments, ensure_ascii=False)
                calls.append(
                    {
                        "id": str(call.get("id") or f"call-{index + 1}"),
                        "type": "function",
                        "function": {"name": str(name), "arguments": arguments},
                    }
                )
            converted.append({"role": "assistant", "content": content, "tool_calls": calls})
        elif role == "tool":
            converted.append(
                {
                    "role": "tool",
                    "tool_call_id": str(message.get("tool_call_id", "")),
                    "content": content,
                }
            )
        elif role in ("system", "user", "assistant"):
            converted.append({"role": role, "content": content})
        else:
            raise ModelError(f"消息角色不支持：{role!r}")
    return converted


def _tools_for_api(tools: list[dict[str, Any]]) -> list[dict[str, Any]]:
    result = []
    for tool in tools:
        result.append(
            {
                "type": "function",
                "function": {
                    "name": tool["name"],
                    "description": tool.get("description", ""),
                    "parameters": tool.get("parameters", {"type": "object", "properties": {}}),
                },
            }
        )
    return result


class ChatCompletionsModel:
    """可选真实模型适配：通过使用者配置的 HTTP 接口调用 chat/completions。"""

    kind = "api"

    def __init__(
        self,
        api_base: str,
        api_key: str,
        model_name: str = DEFAULT_MODEL,
        *,
        timeout: float = 60.0,
    ) -> None:
        if not api_base or not api_key:
            raise ModelError("真实接口需要同时提供接口根地址和密钥")
        base = api_base.rstrip("/")
        if base.endswith("/chat/completions"):
            self.endpoint = base
        else:
            self.endpoint = base + "/chat/completions"
        self.model_name = model_name or DEFAULT_MODEL
        self._api_key = api_key
        self.timeout = float(timeout)
        self.calls = 0

    def generate(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
    ) -> ModelResponse:
        self.calls += 1
        payload: dict[str, Any] = {
            "model": self.model_name,
            "messages": _messages_for_api(messages),
            "temperature": 0,
        }
        if tools:
            payload["tools"] = _tools_for_api(tools)
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        request = urllib.request.Request(
            self.endpoint,
            data=body,
            method="POST",
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self._api_key}",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                raw = response.read().decode("utf-8", errors="replace")
        except urllib.error.HTTPError as exc:
            detail = ""
            try:
                detail = exc.read().decode("utf-8", errors="replace")[:300]
            except Exception:
                detail = ""
            raise ModelError(
                f"模型接口返回 HTTP {exc.code}" + (f"：{detail}" if detail else "")
            ) from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise ModelError(f"调用模型接口失败：{type(exc).__name__}: {exc}") from exc

        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ModelError("模型接口返回的不是合法 JSON") from exc
        return parse_chat_completion(data, messages)


def parse_chat_completion(
    data: Any,
    messages: list[dict[str, Any]] | None = None,
) -> ModelResponse:
    """解析兼容 Chat Completions 的响应；单独拆出来便于离线测试。"""
    if not isinstance(data, dict):
        raise ModelError("模型接口响应必须是 JSON 对象")
    choices = data.get("choices")
    if not isinstance(choices, list) or not choices:
        raise ModelError("模型接口响应里没有 choices")
    first = choices[0]
    if not isinstance(first, dict):
        raise ModelError("模型接口响应的 choice 格式不对")
    message = first.get("message")
    if not isinstance(message, dict):
        raise ModelError("模型接口响应的 message 格式不对")

    text = message.get("content")
    text = "" if text is None else str(text)
    calls: list[ToolCall] = []
    for index, raw_call in enumerate(message.get("tool_calls") or []):
        if not isinstance(raw_call, dict):
            raise ModelError("模型返回的 tool_call 格式不对")
        function = raw_call.get("function") or {}
        if not isinstance(function, dict):
            raise ModelError("模型返回的 function 格式不对")
        name = function.get("name")
        if not isinstance(name, str) or not name:
            raise ModelError("模型返回的工具调用缺少函数名")
        raw_args = function.get("arguments", "{}")
        if isinstance(raw_args, str):
            if raw_args.strip() == "":
                args: Any = {}
            else:
                try:
                    args = json.loads(raw_args)
                except json.JSONDecodeError as exc:
                    raise ModelError(
                        f"模型给工具 {name} 的参数不是合法 JSON：{raw_args[:120]}"
                    ) from exc
        else:
            args = raw_args
        if not isinstance(args, dict):
            raise ModelError(f"模型给工具 {name} 的参数不是 JSON 对象")
        calls.append(
            ToolCall(
                id=str(raw_call.get("id") or f"call-{index + 1}"),
                name=name,
                arguments=args,
            )
        )

    response = ModelResponse(
        text=text,
        tool_calls=calls,
        stop_reason=str(first.get("finish_reason") or ("tool_calls" if calls else "stop")),
    )
    raw_usage = data.get("usage") if isinstance(data.get("usage"), dict) else {}
    estimated = _estimated_usage(messages or [], response)
    try:
        prompt_tokens = int(raw_usage.get("prompt_tokens", estimated["prompt_tokens"]))
        completion_tokens = int(
            raw_usage.get("completion_tokens", estimated["completion_tokens"])
        )
        total_tokens = int(
            raw_usage.get("total_tokens", prompt_tokens + completion_tokens)
        )
    except (TypeError, ValueError):
        prompt_tokens, completion_tokens, total_tokens = (
            estimated["prompt_tokens"],
            estimated["completion_tokens"],
            estimated["total_tokens"],
        )
    response.usage = {
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "total_tokens": total_tokens,
    }
    return response


def api_config_from_env(env: dict[str, str] | None = None) -> dict[str, Any]:
    """从环境变量读出真实接口配置；缺省模型名是 deepseek-flash。"""
    source = os.environ if env is None else env
    base = str(source.get(ENV_API_BASE, "") or "").strip()
    key = str(source.get(ENV_API_KEY, "") or "").strip()
    model_name = str(source.get(ENV_MODEL, "") or DEFAULT_MODEL).strip() or DEFAULT_MODEL
    raw_timeout = str(source.get(ENV_API_TIMEOUT, "") or "60").strip()
    try:
        timeout = float(raw_timeout)
        if timeout <= 0:
            timeout = 60.0
    except ValueError:
        timeout = 60.0
    return {
        "api_base": base,
        "api_key": key,
        "model_name": model_name,
        "timeout": timeout,
        "configured": bool(base and key),
    }


def build_model(
    mode: str = "auto",
    *,
    model_name: str | None = None,
    script: list[ModelResponse | dict[str, Any]] | None = None,
    env: dict[str, str] | None = None,
) -> ToyModel | ChatCompletionsModel:
    """按模式创建模型：auto（默认）、offline（强制离线）、live（强制真实接口）。"""
    if mode not in ("auto", "offline", "live"):
        raise ValueError("mode 只能是 auto、offline 或 live")
    config = api_config_from_env(env)
    chosen_model = model_name or config["model_name"]

    if mode == "offline":
        return ToyModel(script=script, model_name=chosen_model)
    if mode == "live":
        if not config["configured"]:
            raise ModelError(
                f"启用真实接口需要同时设置 {ENV_API_BASE} 和 {ENV_API_KEY}"
            )
        return ChatCompletionsModel(
            config["api_base"],
            config["api_key"],
            chosen_model,
            timeout=config["timeout"],
        )
    # auto：只有接口地址和密钥都配置好时才启用真实接口，否则默认离线。
    if config["configured"]:
        return ChatCompletionsModel(
            config["api_base"],
            config["api_key"],
            chosen_model,
            timeout=config["timeout"],
        )
    return ToyModel(script=script, model_name=chosen_model)


def model_label(model: Any) -> str:
    """给日志和界面用的简短模型说明。"""
    kind = getattr(model, "kind", "unknown")
    name = getattr(model, "model_name", DEFAULT_MODEL)
    return f"{name}（{'离线 ToyModel' if kind == 'offline' else '真实接口'}）"