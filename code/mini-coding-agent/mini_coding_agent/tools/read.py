# runnable: yes
# depends: 无（Python 3.10+ 标准库）
# usage: 通过工具注册表调用，或直接调用 run({"path": "README.md"}, sandbox)
"""read 工具：读取工作区里的一个 UTF-8 文本文件（可选行范围）。"""

from __future__ import annotations

from typing import Any

from ._common import ToolError, ToolSpec, int_param, object_schema, string_param
from ..sandbox import Sandbox

NAME = "read"
DESCRIPTION = "读取工作区内的文本文件。可指定 start_line / end_line 只看一部分。"
PARAMETERS = object_schema(
    {
        "path": string_param("相对于工作区的文件路径，例如 src/app.py"),
        "start_line": int_param("可选，从第几行开始（从 1 开始计数）"),
        "end_line": int_param("可选，到第几行结束（包含这一行）"),
    },
    required=["path"],
)


def run(args: dict[str, Any], sandbox: Sandbox) -> dict[str, Any]:
    path = args.get("path")
    if not isinstance(path, str) or not path:
        raise ToolError("read 需要字符串参数 path")
    text = sandbox.read_text(path)
    lines = text.splitlines()
    total_lines = len(lines)

    start_raw = args.get("start_line")
    end_raw = args.get("end_line")
    if start_raw is not None and (not isinstance(start_raw, int) or isinstance(start_raw, bool)):
        raise ToolError("start_line 必须是整数")
    if end_raw is not None and (not isinstance(end_raw, int) or isinstance(end_raw, bool)):
        raise ToolError("end_line 必须是整数")
    start = 1 if start_raw is None else start_raw
    end = total_lines if end_raw is None else end_raw
    if start < 1:
        raise ToolError("start_line 必须大于等于 1")
    if end < start:
        raise ToolError("end_line 必须大于等于 start_line")
    end = min(end, total_lines)

    if start_raw is None and end_raw is None:
        content = text
    else:
        content = "\n".join(lines[start - 1:end])
        if selected_has_trailing_newline(text, start, end, total_lines):
            content += "\n"

    truncated = False
    limit = sandbox.max_output_chars
    if limit > 0 and len(content) > limit:
        content = content[:limit] + f"\n…（内容过长已截断，原长度 {len(content)} 字符）"
        truncated = True

    resolved = sandbox.relative(sandbox.resolve(path))
    return {
        "ok": True,
        "path": resolved,
        "content": content,
        "start_line": start,
        "end_line": end,
        "total_lines": total_lines,
        "truncated": truncated,
    }


def selected_has_trailing_newline(text: str, start: int, end: int, total_lines: int) -> bool:
    """按行截取时，如果原文件有结尾换行且截到了最后一行，就补回换行。"""
    return bool(text.endswith("\n") and total_lines > 0 and end == total_lines and start <= end)


SPEC = ToolSpec(
    name=NAME,
    description=DESCRIPTION,
    parameters=PARAMETERS,
    handler=run,
    verb="read",
    mutating=False,
)

# 语义化别名，方便单独阅读和调用。
read_file = run
read = run