# runnable: yes
# depends: 无（Python 3.10+ 标准库：json / datetime / pathlib）
# usage: 由主循环、验收脚本和测试导入使用
"""运行留痕（trace）：把 Agent 每一步写成一行 JSON，方便回放和查错。

trace 不参与“做决定”，它只负责忠实记录：发生了什么事件、花了多久、
大概用了多少 token、有没有出错。诊断 Agent 时，先看 trace 再猜原因。
"""

from __future__ import annotations

import json
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Iterable


def estimate_tokens(text: str) -> int:
    """粗略估算一段文本的 token 数，只用于教学和预算，不是精确分词。

    经验规则：
    - 中文/全角字符大约 1 个字符 = 1 个 token；
    - 英文/数字/符号大约 4 个字符 = 1 个 token。
    """
    if not text:
        return 0
    ascii_count = sum(1 for ch in text if ord(ch) < 128)
    other_count = len(text) - ascii_count
    return other_count + math.ceil(ascii_count / 4)


def estimate_messages_tokens(messages: Iterable[dict]) -> int:
    """估算一组聊天消息的 token 数（每条消息额外加一点角色和分隔开销）。"""
    total = 0
    for message in messages:
        content = message.get("content", "")
        if not isinstance(content, str):
            content = json.dumps(content, ensure_ascii=False)
        total += estimate_tokens(content) + 4
        # 把工具调用也粗略算进去，避免遗漏模型需要看到的结构。
        for call in message.get("tool_calls") or []:
            total += estimate_tokens(json.dumps(call, ensure_ascii=False))
    return total


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


class TraceWriter:
    """JSONL trace 写入器：每条记录一行，带递增序号和 UTC 时间。"""

    def __init__(
        self,
        path: str | Path | None = None,
        *,
        run_id: str | None = None,
        clock: Callable[[], str] | None = None,
    ) -> None:
        self.path = Path(path) if path is not None else None
        self.run_id = run_id
        self._clock = clock or _utc_now
        self.records: list[dict] = []
        if self.path is not None:
            self.path.parent.mkdir(parents=True, exist_ok=True)

    def emit(
        self,
        event: str,
        *,
        duration_ms: float | None = None,
        tokens: dict[str, int] | None = None,
        error: str | None = None,
        **fields: Any,
    ) -> dict:
        """追加一条事件记录，并返回写入的记录内容。"""
        record: dict[str, Any] = {
            "seq": len(self.records) + 1,
            "time": self._clock(),
            "event": event,
            "duration_ms": round(float(duration_ms), 2) if duration_ms is not None else None,
            "tokens": tokens,
            "error": error,
        }
        if self.run_id is not None:
            record["run_id"] = self.run_id
        record.update(fields)
        self.records.append(record)
        if self.path is not None:
            with self.path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")
        return record

    @staticmethod
    def read(path: str | Path) -> list[dict]:
        """读回 JSONL trace；空行忽略，格式不对会报出具体行号。"""
        trace_path = Path(path)
        records: list[dict] = []
        if not trace_path.exists():
            return records
        with trace_path.open(encoding="utf-8") as fh:
            for line_no, line in enumerate(fh, 1):
                line = line.strip()
                if not line:
                    continue
                try:
                    record = json.loads(line)
                except json.JSONDecodeError as exc:
                    raise ValueError(f"trace 第 {line_no} 行不是合法 JSON：{exc}") from exc
                records.append(record)
        return records


# 简单别名：有的读者会直接把它叫“trace 记录器”。
Trace = TraceWriter