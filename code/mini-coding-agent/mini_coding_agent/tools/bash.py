# runnable: yes
# depends: 无（Python 3.10+ 标准库，内部调用 sandbox.run_command）
# usage: 通过工具注册表调用，或直接调用 run({"command": "python3 test.py"}, sandbox)
"""bash 工具：在工作区里执行一条受限命令（白名单、无 shell、超时、输出上限）。"""

from __future__ import annotations

from typing import Any

from ._common import ToolError, ToolSpec, object_schema, string_param
from ..sandbox import Sandbox

NAME = "bash"
DESCRIPTION = (
    "在工作区根目录执行一条受限命令，例如 python3 测试脚本.py 或 python3 -m unittest。"
    "不支持管道、重定向、分号等 shell 语法；有超时和输出上限。"
)
PARAMETERS = object_schema(
    {
        "command": string_param("要执行的单条命令"),
        "timeout": {
            "type": "number",
            "description": "可选，超时秒数；不填使用沙箱默认值",
        },
    },
    required=["command"],
)


def run(args: dict[str, Any], sandbox: Sandbox) -> dict[str, Any]:
    command = args.get("command")
    if not isinstance(command, str) or not command.strip():
        raise ToolError("bash 需要非空字符串参数 command")
    timeout = args.get("timeout")
    if timeout is not None and (isinstance(timeout, bool) or not isinstance(timeout, (int, float))):
        raise ToolError("timeout 必须是数字")
    result = sandbox.run_command(command, timeout=timeout)
    return result.to_dict()


SPEC = ToolSpec(
    name=NAME,
    description=DESCRIPTION,
    parameters=PARAMETERS,
    handler=run,
    verb="exec",
    mutating=True,
)

run_bash = run
bash = run