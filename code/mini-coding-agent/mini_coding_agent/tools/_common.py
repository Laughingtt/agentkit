# runnable: yes
# depends: 无（Python 3.10+ 标准库）
# usage: 工具模块和工具注册表内部使用
"""工具层的公共小零件：统一错误类型和工具说明书格式。"""

from __future__ import annotations

import fnmatch
from dataclasses import dataclass
from typing import Any, Callable

from ..sandbox import Sandbox

ToolHandler = Callable[[dict[str, Any], Sandbox], dict[str, Any]]


class ToolError(Exception):
    """工具执行中的“可预期错误”，例如没找到文件、替换文本不唯一。"""


@dataclass(frozen=True)
class ToolSpec:
    """一个工具的完整契约：名字、说明、参数结构、处理函数和动作类别。"""

    name: str
    description: str
    parameters: dict[str, Any]
    handler: ToolHandler
    verb: str = "read"          # read / write / exec，权限层用它辅助分类
    mutating: bool = False      # 是否会改动工作区

    def model_schema(self) -> dict[str, Any]:
        """交给模型看的工具说明（不暴露内部处理函数）。"""
        return {
            "name": self.name,
            "description": self.description,
            "parameters": self.parameters,
        }


def object_schema(
    properties: dict[str, Any],
    required: list[str] | None = None,
) -> dict[str, Any]:
    """生成一个简单的 JSON Schema 对象描述。"""
    return {
        "type": "object",
        "properties": properties,
        "required": list(required or []),
        "additionalProperties": False,
    }


def string_param(description: str) -> dict[str, str]:
    return {"type": "string", "description": description}


def int_param(description: str) -> dict[str, str]:
    return {"type": "integer", "description": description}


def bool_param(description: str) -> dict[str, str]:
    return {"type": "boolean", "description": description}


def match_glob(relative_path: str, pattern: str) -> bool:
    """用通配符匹配路径；不写斜杠时按文件名匹配，``**/`` 也能匹配根目录文件。"""
    name = relative_path.rsplit("/", 1)[-1]
    if "/" not in pattern:
        return fnmatch.fnmatchcase(name, pattern)
    if fnmatch.fnmatchcase(relative_path, pattern):
        return True
    if pattern.startswith("**/") and fnmatch.fnmatchcase(relative_path, pattern[3:]):
        return True
    return False