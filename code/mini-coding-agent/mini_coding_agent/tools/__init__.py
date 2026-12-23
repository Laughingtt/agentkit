# runnable: yes
# depends: 无（Python 3.10+ 标准库）
# usage: from mini_coding_agent.tools import default_registry
"""工具层：六个真实可执行的工具 + 一个很小的工具注册表。

契约统一为：``spec.handler(args: dict, sandbox: Sandbox) -> dict``。
可预期错误抛 ToolError，越界错误抛 SandboxViolation；成功结果包含 ``"ok": True``。
"""

from __future__ import annotations

from typing import Any

from ._common import ToolError, ToolSpec
from . import bash as bash_tool
from . import edit as edit_tool
from . import find as find_tool
from . import grep as grep_tool
from . import read as read_tool
from . import write as write_tool
from ..sandbox import Sandbox

__all__ = [
    "ToolError",
    "ToolSpec",
    "ToolRegistry",
    "default_registry",
    "bash_tool",
    "edit_tool",
    "find_tool",
    "grep_tool",
    "read_tool",
    "write_tool",
]


class ToolRegistry:
    """登记工具并提供统一调用入口；模型只能看到登记的说明书。"""

    def __init__(self, specs: list[ToolSpec] | None = None) -> None:
        self._tools: dict[str, ToolSpec] = {}
        for spec in specs or []:
            self.register(spec)

    def register(self, spec: ToolSpec) -> None:
        if not isinstance(spec, ToolSpec):
            raise TypeError("只能注册 ToolSpec")
        if spec.name in self._tools:
            raise ValueError(f"工具重复注册：{spec.name}")
        self._tools[spec.name] = spec

    def get(self, name: str) -> ToolSpec | None:
        return self._tools.get(name)

    def names(self) -> list[str]:
        return list(self._tools)

    def list_specs(self) -> list[ToolSpec]:
        return list(self._tools.values())

    def list_tools(self) -> list[dict[str, Any]]:
        """给模型看的工具清单：只有名字、用途和参数说明。"""
        return [spec.model_schema() for spec in self._tools.values()]

    def execute(self, name: str, arguments: dict[str, Any], sandbox: Sandbox) -> dict[str, Any]:
        """执行一个工具。这里不吞异常，由主循环负责把错误变成给模型的反馈。"""
        spec = self.get(name)
        if spec is None:
            raise ToolError(f"没有这个工具：{name}；可用工具：{', '.join(self.names())}")
        if not isinstance(arguments, dict):
            raise ToolError(f"工具 {name} 的参数必须是 JSON 对象")
        result = spec.handler(dict(arguments), sandbox)
        if not isinstance(result, dict):
            result = {"ok": True, "output": result}
        result.setdefault("ok", True)
        return result

    def __contains__(self, name: str) -> bool:
        return name in self._tools

    def __len__(self) -> int:
        return len(self._tools)


def default_registry() -> ToolRegistry:
    """按固定顺序创建包含 read/write/edit/bash/grep/find 的工具注册表。"""
    return ToolRegistry(
        [
            read_tool.SPEC,
            write_tool.SPEC,
            edit_tool.SPEC,
            bash_tool.SPEC,
            grep_tool.SPEC,
            find_tool.SPEC,
        ]
    )