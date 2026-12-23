#!/usr/bin/env python3
# runnable: yes
# depends: 无（Python 3.10+ 标准库；项目内模块全部离线）
# usage: python3 code/mini-coding-agent/run_demo.py
"""一键离线演示入口：在临时工作区里跑完整的读→搜→改→测→trace→恢复。

它只读取 examples/workspace 并复制到临时目录操作，不会修改仓库里的任何文件。
"""

from __future__ import annotations

import sys
from pathlib import Path

# 直接运行脚本时，把项目目录放进 import 路径，保证从仓库根目录也能找到包。
PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
# 演示不往仓库里写 __pycache__，保证“只读演示、不污染仓库”。
sys.dont_write_bytecode = True

from mini_coding_agent.cli import run_demo  # noqa: E402


def main() -> int:
    try:
        report = run_demo()
    except Exception as exc:  # 演示入口给出简洁错误，不打印长 traceback
        print(f"演示异常中止：{type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    return 0 if report.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())