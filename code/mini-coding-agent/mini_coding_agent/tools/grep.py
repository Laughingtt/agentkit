# runnable: yes
# depends: 无（Python 3.10+ 标准库：re / fnmatch）
# usage: 通过工具注册表调用，或直接调用 run({"pattern": "def add", "include": "*.py"}, sandbox)
"""grep 工具：在工作区文件里按行搜索文本（默认按正则表达式）。"""

from __future__ import annotations

import re
from typing import Any

from ._common import (
    ToolError,
    ToolSpec,
    bool_param,
    int_param,
    match_glob,
    object_schema,
    string_param,
)
from ..sandbox import Sandbox

NAME = "grep"
DESCRIPTION = "在工作区文件里按行搜索。默认使用正则表达式；可用 include 限定文件（如 *.py），最多返回 max_matches 条。"
PARAMETERS = object_schema(
    {
        "pattern": string_param("要搜索的文本或正则表达式"),
        "path": string_param("可选，搜索的目录或文件，默认工作区根目录 ."),
        "include": string_param("可选，只搜索匹配这个通配符的文件名，例如 *.py"),
        "regex": bool_param("可选，默认 true 按正则匹配；false 则按普通文本查找"),
        "ignore_case": bool_param("可选，默认 false；true 忽略大小写"),
        "max_matches": int_param("可选，最多返回多少条匹配，默认 100"),
    },
    required=["pattern"],
)

_MAX_LINE_CHARS = 300


def run(args: dict[str, Any], sandbox: Sandbox) -> dict[str, Any]:
    pattern = args.get("pattern")
    if not isinstance(pattern, str) or pattern == "":
        raise ToolError("grep 需要非空字符串参数 pattern")

    base = args.get("path", ".")
    if not isinstance(base, str) or not base:
        raise ToolError("path 必须是工作区内路径字符串")
    include = args.get("include")
    if include is not None and (not isinstance(include, str) or not include):
        raise ToolError("include 必须是非空通配符字符串")
    use_regex = args.get("regex", True)
    ignore_case = args.get("ignore_case", False)
    if not isinstance(use_regex, bool) or not isinstance(ignore_case, bool):
        raise ToolError("regex 和 ignore_case 必须是布尔值")
    max_matches = args.get("max_matches", 100)
    if isinstance(max_matches, bool) or not isinstance(max_matches, int) or max_matches <= 0:
        raise ToolError("max_matches 必须是正整数")

    flags = re.IGNORECASE if ignore_case else 0
    try:
        compiled = re.compile(pattern if use_regex else re.escape(pattern), flags)
    except re.error as exc:
        raise ToolError(f"正则表达式写错了：{exc}") from exc

    files = sandbox.iter_files(base)
    matches: list[dict[str, Any]] = []
    truncated = False

    for rel_path in files:
        if include is not None and not match_glob(rel_path, include):
            continue
        try:
            text = sandbox.read_text(rel_path)
        except Exception:
            # 单文件读不了（例如权限/非文本）就跳过，不中断整个搜索。
            continue
        for line_no, line in enumerate(text.splitlines(), 1):
            if compiled.search(line) is None:
                continue
            if len(matches) >= max_matches:
                truncated = True
                break
            shown = line if len(line) <= _MAX_LINE_CHARS else line[:_MAX_LINE_CHARS] + "…"
            matches.append({"path": rel_path, "line": line_no, "text": shown})
        if truncated:
            break

    return {
        "ok": True,
        "pattern": pattern,
        "path": sandbox.relative(sandbox.resolve(base)),
        "matches": matches,
        "count": len(matches),
        "truncated": truncated,
    }


SPEC = ToolSpec(
    name=NAME,
    description=DESCRIPTION,
    parameters=PARAMETERS,
    handler=run,
    verb="read",
    mutating=False,
)

grep_text = run
grep = run