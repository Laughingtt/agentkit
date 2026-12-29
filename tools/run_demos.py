#!/usr/bin/env python3
"""运行 code/part-N/ 下的全部可运行 demo，并汇总通过/失败。

用法：
    python3 tools/run_demos.py            # 跑全部
    python3 tools/run_demos.py part-4     # 只跑某个 Part

约定：
- 每个 demo 都是独立可执行文件，在仓库根目录运行、退出码 0 即算通过。
- 需要常驻的 server 文件不直接跑（它们由对应的 client 自动拉起或另开终端运行），
  但会在输出里标为 SKIP。
"""

from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CODE = ROOT / "code"

# 这些文件是“服务端”，直接运行会阻塞等待连接；由对应 client 的 demo 覆盖验证。
SERVER_FILES = {
    "a2a_server_min.py",
    "a2a_server.py",
}

# 单文件最长运行时间（秒）；深度学习 demo 通常也能在几秒内结束。
TIMEOUT = 180


def run_one(path: Path) -> tuple[str, float, str]:
    rel = path.relative_to(ROOT)
    started = time.time()
    try:
        proc = subprocess.run(
            [sys.executable, str(path)],
            cwd=ROOT,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=TIMEOUT,
            env={**dict(__import__("os").environ), "PYTHONIOENCODING": "utf-8"},
        )
    except subprocess.TimeoutExpired:
        return "FAIL", time.time() - started, f"超时（>{TIMEOUT}s）"
    elapsed = time.time() - started
    if proc.returncode != 0:
        tail = (proc.stderr or proc.stdout).strip().splitlines()[-8:]
        return "FAIL", elapsed, "\n".join(tail) or f"退出码 {proc.returncode}"
    out = proc.stdout.strip().splitlines()
    preview = out[-1] if out else "（无输出）"
    return "PASS", elapsed, preview[:120]


def main() -> int:
    only = sys.argv[1] if len(sys.argv) > 1 else None
    files = sorted(CODE.glob("part-*/*.py"))
    if only:
        files = [p for p in files if p.parent.name.startswith(only)]
    if not files:
        print("没有找到 demo 文件")
        return 1

    passed = failed = skipped = 0
    failures: list[tuple[str, str]] = []
    for path in files:
        rel = str(path.relative_to(ROOT))
        if path.name in SERVER_FILES:
            skipped += 1
            print(f"SKIP  {rel}（常驻 server；由 client demo 覆盖）")
            continue
        status, elapsed, detail = run_one(path)
        print(f"{status:4}  {rel}  ({elapsed:.2f}s)  {detail}")
        if status == "PASS":
            passed += 1
        else:
            failed += 1
            failures.append((rel, detail))

    print(f"\n共 {len(files)} 个文件：PASS {passed}，FAIL {failed}，SKIP {skipped}")
    if failures:
        print("\n失败详情：")
        for rel, detail in failures:
            print(f"\n--- {rel} ---\n{detail}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())