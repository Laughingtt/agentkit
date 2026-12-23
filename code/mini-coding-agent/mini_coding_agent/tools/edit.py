# runnable: yes
# depends: 无（Python 3.10+ 标准库）
# usage: 通过工具注册表调用，或直接调用 run({"path": "a.py", "old_text": "...", "new_text": "..."}, sandbox)
"""edit 工具：精确文本替换。

为了避免“模型记错位置，把文件改花”，默认要求 old_text 在文件里恰好出现一次；
确实要替换多处时显式传 replace_all=true。
"""

from __future__ import annotations

from typing import Any

from ._common import ToolError, ToolSpec, bool_param, object_schema, string_param
from ..sandbox import Sandbox

NAME = "edit"
DESCRIPTION = "在文件中做精确文本替换。old_text 默认必须恰好出现一次，否则报错；replace_all 可替换全部。"
PARAMETERS = object_schema(
    {
        "path": string_param("要修改的工作区内文件路径"),
        "old_text": string_param("要查找的原文，必须逐字匹配（包含空格和缩进）"),
        "new_text": string_param("用于替换的新文本"),
        "replace_all": bool_param("可选，默认 false；为 true 时替换全部匹配"),
    },
    required=["path", "old_text", "new_text"],
)


def run(args: dict[str, Any], sandbox: Sandbox) -> dict[str, Any]:
    path = args.get("path")
    old_text = args.get("old_text")
    new_text = args.get("new_text")
    replace_all = args.get("replace_all", False)

    if not isinstance(path, str) or not path:
        raise ToolError("edit 需要字符串参数 path")
    if not isinstance(old_text, str) or not old_text:
        raise ToolError("edit 需要非空字符串参数 old_text")
    if not isinstance(new_text, str):
        raise ToolError("edit 需要字符串参数 new_text")
    if not isinstance(replace_all, bool):
        raise ToolError("replace_all 必须是布尔值 true / false")
    if old_text == new_text:
        raise ToolError("old_text 与 new_text 相同，不需要替换")

    content = sandbox.read_text(path)
    count = content.count(old_text)
    if count == 0:
        raise ToolError(f"在 {path} 中没有找到要替换的文本；请先 read 确认内容")
    if count > 1 and not replace_all:
        raise ToolError(
            f"old_text 在 {path} 中出现了 {count} 次；请补充更多上下文，或设置 replace_all=true"
        )

    replacements = count if replace_all else 1
    updated = content.replace(old_text, new_text) if replace_all else content.replace(old_text, new_text, 1)
    sandbox.write_text(path, updated)
    return {
        "ok": True,
        "path": sandbox.relative(sandbox.resolve(path)),
        "replacements": replacements,
        "old_chars": len(old_text),
        "new_chars": len(new_text),
        "written_bytes": len(updated.encode("utf-8")),
    }


SPEC = ToolSpec(
    name=NAME,
    description=DESCRIPTION,
    parameters=PARAMETERS,
    handler=run,
    verb="write",
    mutating=True,
)

edit_file = run
edit = run