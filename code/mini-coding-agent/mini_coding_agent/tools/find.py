# runnable: yes
# depends: 无（Python 3.10+ 标准库：fnmatch）
# usage: 通过工具注册表调用，或直接调用 run({"pattern": "*.py"}, sandbox)
"""find 工具：按通配符列出工作区里的文件，返回排序后的相对路径。"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ._common import (
    ToolError,
    ToolSpec,
    int_param,
    match_glob,
    object_schema,
    string_param,
)
from ..sandbox import Sandbox

NAME = "find"
DESCRIPTION = "按文件名通配符查找工作区文件，例如 *.py 或 src/**/*.py；结果按路径排序。"
PARAMETERS = object_schema(
    {
        "pattern": string_param("可选，文件名或路径通配符，默认 *"),
        "path": string_param("可选，限定在工作区内的起始目录，默认 ."),
        "max_depth": int_param("可选，最大目录深度；0 表示只看起始目录中的文件"),
        "max_results": int_param("可选，最多返回多少条，默认 200"),
    },
    required=[],
)


def run(args: dict[str, Any], sandbox: Sandbox) -> dict[str, Any]:
    pattern = args.get("pattern", "*")
    if not isinstance(pattern, str) or not pattern:
        raise ToolError("pattern 必须是非空字符串")
    base = args.get("path", ".")
    if not isinstance(base, str) or not base:
        raise ToolError("path 必须是工作区内路径字符串")
    max_depth = args.get("max_depth")
    if max_depth is not None:
        if isinstance(max_depth, bool) or not isinstance(max_depth, int) or max_depth < 0:
            raise ToolError("max_depth 必须是非负整数")
    max_results = args.get("max_results", 200)
    if isinstance(max_results, bool) or not isinstance(max_results, int) or max_results <= 0:
        raise ToolError("max_results 必须是正整数")

    base_path = sandbox.resolve(base)
    base_rel = sandbox.relative(base_path)
    files = sandbox.iter_files(base)

    matched: list[str] = []
    for rel_path in files:
        if not match_glob(rel_path, pattern):
            continue
        if max_depth is not None and base_path.is_dir():
            if base_rel == ".":
                inside = Path(rel_path)
            else:
                try:
                    inside = Path(rel_path).relative_to(Path(base_rel))
                except ValueError:
                    continue
            depth = max(0, len(inside.parts) - 1)
            if depth > max_depth:
                continue
        matched.append(rel_path)

    matched.sort()
    truncated = len(matched) > max_results
    shown = matched[:max_results]
    return {
        "ok": True,
        "root": base_rel,
        "pattern": pattern,
        "files": shown,
        "count": len(shown),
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

find_files = run
find = run