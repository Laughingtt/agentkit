# runnable: yes
# depends: 无（Python 3.10+ 标准库，内部使用 trace.estimate_messages_tokens）
# usage: 由主循环、CLI 和测试导入使用
"""上下文装配与压缩：在有限预算里装下“系统提示 + 历史 + 最近结果”。

策略很朴素，方便初学者看懂：
1. 预算够就原样带上；
2. 超了就把较早的消息折叠成一段确定性摘要，只保留最近若干条原文；
3. 还超就继续少留几条，必要时截短消息内容。

压缩只影响“这一次发给模型的视图”，会话 JSONL 里仍保存完整原文。
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from .trace import estimate_messages_tokens, estimate_tokens


@dataclass
class PreparedContext:
    """一次装配好的上下文，以及压缩前后的统计信息。"""

    messages: list[dict[str, Any]]
    compacted: bool
    original_tokens: int
    final_tokens: int
    dropped_messages: int = 0
    summary: str | None = None

    def stats(self) -> dict[str, Any]:
        return {
            "compacted": self.compacted,
            "original_tokens": self.original_tokens,
            "final_tokens": self.final_tokens,
            "dropped_messages": self.dropped_messages,
            "summary": self.summary,
        }


class ContextManager:
    """上下文预算管理器：装配消息，并在超预算时做简单压缩。"""

    def __init__(
        self,
        *,
        max_tokens: int = 4000,
        keep_recent: int = 8,
        summary_max_chars: int = 500,
    ) -> None:
        if max_tokens <= 0:
            raise ValueError("max_tokens 必须大于 0")
        if keep_recent <= 0:
            raise ValueError("keep_recent 必须大于 0")
        if summary_max_chars <= 0:
            raise ValueError("summary_max_chars 必须大于 0")
        self.max_tokens = int(max_tokens)
        self.keep_recent = int(keep_recent)
        self.summary_max_chars = int(summary_max_chars)

    def prepare(
        self,
        system_prompt: str,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
    ) -> PreparedContext:
        """生成发给模型的上下文。

        ``tools`` 目前只用于让调用方保持一致接口，工具说明由模型适配层单独传递；
        这里统计的是对话消息的估算 token 数。
        """
        del tools  # 预留参数，避免工具说明重复进入消息预算
        system_msg = {"role": "system", "content": system_prompt}
        history = [dict(message) for message in messages]
        full = [system_msg, *history]
        original_tokens = estimate_messages_tokens(full)
        if original_tokens <= self.max_tokens or not history:
            return PreparedContext(
                messages=full,
                compacted=False,
                original_tokens=original_tokens,
                final_tokens=original_tokens,
            )

        # 先留最近 keep_recent 条，其余折叠进摘要。
        keep = min(self.keep_recent, len(history))
        older = history[:-keep]
        recent = history[-keep:]

        summary_text: str | None = self._summarize(older) if older else None
        packed = self._pack(summary_text, recent)
        candidate = [system_msg, *packed]

        # 仍然超预算：从最近消息里再往前挪，直到只剩最后一条。
        while estimate_messages_tokens(candidate) > self.max_tokens and len(recent) > 1:
            older.append(recent.pop(0))
            summary_text = self._summarize(older)
            packed = self._pack(summary_text, recent)
            candidate = [system_msg, *packed]

        # 只剩最后一条还超：逐步截短内容，保证最终不超出太多。
        candidate = self._shrink_to_fit(candidate)
        final_tokens = estimate_messages_tokens(candidate)
        return PreparedContext(
            messages=candidate,
            compacted=True,
            original_tokens=original_tokens,
            final_tokens=final_tokens,
            dropped_messages=len(older),
            summary=summary_text,
        )

    def _pack(self, summary_text: str | None, recent: list[dict[str, Any]]) -> list[dict[str, Any]]:
        if summary_text is None:
            return [dict(message) for message in recent]
        return self._build_packed(summary_text, recent)

    # ``assemble`` 是更直观的别名，README 和闭环代码都可用它。
    assemble = prepare

    def _build_packed(self, summary_text: str, recent: list[dict[str, Any]]) -> list[dict[str, Any]]:
        summary_msg = {
            "role": "user",
            "content": f"【上下文压缩摘要：较早消息已折叠，原文仍在会话文件中】\n{summary_text}",
        }
        return [summary_msg, *[dict(m) for m in recent]]

    def _summarize(self, messages: list[dict[str, Any]]) -> str:
        """确定性的摘要：保留用户要求、工具概况、错误和助手结论，不调用模型。"""
        if not messages:
            return "（无较早消息）"
        lines: list[str] = [f"较早共 {len(messages)} 条消息已折叠。"]

        user_texts: list[str] = []
        assistant_texts: list[str] = []
        tool_counts: dict[str, int] = {}
        errors: list[str] = []

        for message in messages:
            role = message.get("role")
            content = message.get("content", "")
            if not isinstance(content, str):
                content = json.dumps(content, ensure_ascii=False)
            if role == "user":
                if content.strip():
                    user_texts.append(_one_line(content, 160))
            elif role == "assistant":
                if content.strip():
                    assistant_texts.append(_one_line(content, 140))
            elif role == "tool":
                name = str(message.get("name") or "unknown")
                tool_counts[name] = tool_counts.get(name, 0) + 1
                parsed = _try_json(content)
                if isinstance(parsed, dict):
                    err = parsed.get("error")
                    if err or parsed.get("ok") is False:
                        hint = str(err or parsed.get("stderr") or "返回失败")
                        errors.append(f"{name}: {_one_line(hint, 100)}")

        if user_texts:
            # 第一条通常是原始任务，最值得保留；其余要求合并成一句。
            if len(user_texts) == 1:
                lines.append("用户要求：" + user_texts[0])
            else:
                lines.append("原始要求：" + user_texts[0])
                lines.append("后续要求：" + "；".join(user_texts[1:3]))
        if tool_counts:
            counts = "、".join(f"{name}×{count}" for name, count in sorted(tool_counts.items()))
            lines.append("已执行工具：" + counts)
        if errors:
            lines.append("失败记录：" + "；".join(errors[:3]))
        if assistant_texts:
            lines.append("最近结论：" + assistant_texts[-1])

        text = "\n".join(lines)
        if len(text) > self.summary_max_chars:
            text = text[: self.summary_max_chars - 1] + "…"
        return text

    def _shrink_to_fit(self, messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """预算极小或单条消息过长时，逐步截短最长的消息内容。"""
        result = [dict(m) for m in messages]
        # 最多尝试几十轮，防止极端参数下死循环；每轮至少让一条消息变短。
        for _ in range(40):
            if estimate_messages_tokens(result) <= self.max_tokens:
                break
            candidates = [
                (len(str(m.get("content", ""))), idx)
                for idx, m in enumerate(result)
                if isinstance(m.get("content"), str) and len(m["content"]) > 40
            ]
            if not candidates:
                break
            _, idx = max(candidates)
            content = result[idx]["content"]
            keep_len = max(40, int(len(content) * 0.75))
            if keep_len >= len(content):
                keep_len = len(content) - 1
            result[idx]["content"] = content[:keep_len] + "…（已截短）"
        return result


def _one_line(text: str, limit: int) -> str:
    flattened = " ".join(text.split())
    if len(flattened) <= limit:
        return flattened
    return flattened[: limit - 1] + "…"


def _try_json(text: str) -> Any:
    try:
        return json.loads(text)
    except (json.JSONDecodeError, TypeError):
        return None


def estimate_context_tokens(system_prompt: str, messages: list[dict[str, Any]]) -> int:
    """小工具：估算系统提示 + 消息的 token 数，测试与演示用。"""
    return estimate_tokens(system_prompt) + estimate_messages_tokens(messages) + 4