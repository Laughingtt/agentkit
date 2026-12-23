# runnable: yes
# depends: 无（Python 3.10+ 标准库）
# usage: 通过工具注册表调用，或直接调用 run({"path": "notes/a.txt", "content": "hi"}, sandbox)
"""write 工具：把一段文本写入工作区文件（已存在会覆盖，父目录自动创建）。"""

from __future__ import annotations

from typing import Any

from ._common import ToolError, ToolSpec, object_schema, string_param
from ..sandbox import Sandbox

NAME = "write"
DESCRIPTION = "把完整文本写入工作区内的文件。会覆盖原文件；修改已有文件通常优先用 edit。"
PARAMETERS = object_schema(
    {
        "path": string_param("相对于工作区的文件路径"),
        "content": string_param("要写入的完整文本内容"),
    },
    required=["path", "content"],
)


def run(args: dict[str, Any], sandbox: Sandbox) -> dict[str, Any]:
    path = args.get("path")
    content = args.get("content")
    if not isinstance(path, str) or not path:
        raise ToolError("write 需要字符串参数 path")
    if not isinstance(content, str):
        raise ToolError("write 需要字符串参数 content")

    resolved = sandbox.resolve(path)
    existed = resolved.exists()
    sandbox.write_text(path, content)
    return {
        "ok": True,
        "path": sandbox.relative(resolved),
        "created": not existed,
        "written_chars": len(content),
        "written_bytes": len(content.encode("utf-8")),
    }


SPEC = ToolSpec(
    name=NAME,
    description=DESCRIPTION,
    parameters=PARAMETERS,
    handler=run,
    verb="write",
    mutating=True,
)

write_file = run
write = run