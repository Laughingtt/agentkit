# runnable: yes
# depends: 无（Python 3.10+ 标准库）
# usage: python code/part-7/debug_lab_demo.py
"""Part 7 Ch37 配套 demo：Debug Lab——从 trace 到最小复现，再到修复与回归。

这里有一个故意写坏的"玩具 Agent"，它要做两件事：
- 任务 A：数出 notes.txt 里有几行 TODO，写入 report_a.txt（应为 2 行）
- 任务 B：数出 notes2.txt 里有几行 TODO，写入 report_b.txt（应为 1 行）

坏 Agent 里藏着 3 个典型 bug：
- BUG-1 循环不推进：循环读错了工具返回的字段名，一直重复读同一个文件；
- BUG-2 错误被吞：写文件失败（参数名写错）时循环没检查 ok=False，反而宣称成功；
- BUG-3 状态污染：读文件缓存只用了一个固定键，任务 B 读到了任务 A 的内容。

脚本会在 4 轮里依次打开修复开关：
第 1 轮全坏；第 2 轮修循环；第 3 轮再修错误处理；第 4 轮再修缓存。
每一轮都先打印 trace，再由一个简单的诊断函数指出"trace 里哪一步暴露了哪个 bug"，
最后用回归检查确认两件事都做对。全程离线、确定性、纯标准库。
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field


INITIAL_WORKSPACE = {
    "notes.txt": "买牛奶\nTODO 写周报\nTODO 交电费\n散步\n",
    "notes2.txt": "TODO 回邮件\n浇花\n",
}

TASKS = [
    {
        "id": "A",
        "task": "数出 notes.txt 中有几行 TODO，并写入 report_a.txt",
        "source": "notes.txt",
        "target": "report_a.txt",
        "expected": "TODO 行数：2",
    },
    {
        "id": "B",
        "task": "数出 notes2.txt 中有几行 TODO，并写入 report_b.txt",
        "source": "notes2.txt",
        "target": "report_b.txt",
        "expected": "TODO 行数：1",
    },
]

# 故意留着一个"全局共享"的缓存：只要不按路径区分键，就会在任务之间串味。
_GLOBAL_READ_CACHE: dict[str, str] = {}


# ---------------------------------------------------------------------------
# 工具层：只碰内存工作区，方便离线复现
# ---------------------------------------------------------------------------

def tool_read_file(workspace: dict[str, str], args: dict, use_shared_cache: bool) -> dict:
    path = args.get("path", "")
    if use_shared_cache:
        # BUG-3 现场：不管读哪个文件都塞进同一个键 "shared"，后读的会拿到先读的
        cache_key = "shared"
        cache = _GLOBAL_READ_CACHE
        if cache_key not in cache:
            cache[cache_key] = workspace.get(path, "")
        return {"ok": True, "content": cache[cache_key]}
    # 修复版：不再跨任务共用一格缓存；真实系统里缓存键必须包含租户/用户/完整路径
    return {"ok": True, "content": workspace.get(path, "")}


def tool_write_file(workspace: dict[str, str], args: dict) -> dict:
    path = args.get("path", "")
    if "content" not in args:
        return {"ok": False, "error": f"缺少必填参数 content（收到参数：{sorted(args)}）"}
    if not path:
        return {"ok": False, "error": "缺少必填参数 path"}
    workspace[path] = args["content"]
    return {"ok": True, "written": path}


# ---------------------------------------------------------------------------
# 模型桩与 Agent 主循环
# ---------------------------------------------------------------------------

@dataclass
class ToyAgent:
    workspace: dict[str, str]
    fixes: set[str] = field(default_factory=set)
    max_steps: int = 4
    trace: list[dict] = field(default_factory=list)
    tokens: int = 0
    ms: int = 0

    def _record(self, **event) -> None:
        self.trace.append(event)

    def _model_decide(self, task: dict, state: dict, last_error: str | None) -> dict:
        """确定性的假模型：只按当前阶段返回下一步工具调用。"""
        if state["phase"] == "read":
            action = {"tool": "read_file", "args": {"path": task["source"]}}
            tokens = 40 + len(task["source"])
        else:
            content = f"TODO 行数：{state['count']}"
            # 第一次写文件时，模型把参数名写成了 text（故意模拟常见的参数名幻觉）
            if last_error and "content" in last_error:
                args = {"path": task["target"], "content": content}
            else:
                args = {"path": task["target"], "text": content}
            action = {"tool": "write_file", "args": args}
            tokens = 55 + len(content)
        return {"action": action, "tokens": tokens, "ms": 120 + tokens % 50}

    def _run_tool(self, action: dict) -> dict:
        name = action["tool"]
        args = action["args"]
        if name == "read_file":
            return tool_read_file(self.workspace, args, use_shared_cache="state" not in self.fixes)
        if name == "write_file":
            return tool_write_file(self.workspace, args)
        return {"ok": False, "error": f"未知工具：{name}"}

    def run(self, task: dict) -> dict:
        self.tokens = 0
        self.ms = 0
        state = {"phase": "read", "count": None, "last_error": None}
        status = "max_steps"
        claimed_success = False

        for step in range(1, self.max_steps + 1):
            decision = self._model_decide(task, state, state["last_error"])
            action = decision["action"]
            self._record(
                task=task["id"], step=step, kind="model_decision",
                tool=action["tool"], args=action["args"],
                tokens=decision["tokens"], ms=decision["ms"],
            )
            self.tokens += decision["tokens"]
            self.ms += decision["ms"]

            result = self._run_tool(action)
            tool_tokens, tool_ms = 60, 80
            self.tokens += tool_tokens
            self.ms += tool_ms
            self._record(
                task=task["id"], step=step, kind="tool_result",
                tool=action["tool"], ok=result.get("ok"), result=result,
                tokens=tool_tokens, ms=tool_ms,
            )

            if action["tool"] == "read_file":
                if "loop" in self.fixes:
                    # 修复后的循环：读对返回字段，计数并推进到 write 阶段
                    state["count"] = result["content"].count("TODO")
                    state["phase"] = "write"
                else:
                    # BUG-1：循环以为工具返回的字段叫 text，实际叫 content，
                    # 所以 state["count"] 永远是 None，阶段也永远停在 read
                    state["count"] = result.get("text")
                    if state["count"] is not None:
                        state["phase"] = "write"
                continue

            # action["tool"] == "write_file"
            if "errors" in self.fixes:
                if not result.get("ok"):
                    # 修复后的循环：把工具错误原样喂回模型，让它修正参数重试
                    state["last_error"] = result.get("error", "")
                    continue
                status = "finished"
                claimed_success = True
                break
            else:
                # BUG-2：不看 ok=False，直接当成功收工
                status = "finished"
                claimed_success = True
                break

        self._record(
            task=task["id"], step=step, kind="finish",
            status=status, claimed_success=claimed_success,
            written=self.workspace.get(task["target"]), expected=task["expected"],
            tokens=0, ms=0,
        )
        return {
            "status": status,
            "claimed_success": claimed_success,
            "written": self.workspace.get(task["target"]),
        }


# ---------------------------------------------------------------------------
# trace 打印与诊断
# ---------------------------------------------------------------------------

def _short(text: str, limit: int = 18) -> str:
    return text.replace("\n", "⏎")[:limit] + ("…" if len(text) > limit else "")


def print_trace(trace: list[dict]) -> None:
    for e in trace:
        if e["kind"] == "model_decision":
            print(f"  [任务{e['task']} 第{e['step']}步] 决定调用 {e['tool']} "
                  f"{json.dumps(e['args'], ensure_ascii=False)} "
                  f"(tokens={e['tokens']}, {e['ms']}ms)")
        elif e["kind"] == "tool_result":
            r = e["result"]
            if e["tool"] == "read_file":
                detail = f"content={_short(r.get('content', ''))!r}"
            else:
                detail = f"written={r.get('written')!r} error={r.get('error')!r}"
            print(f"  [任务{e['task']} 第{e['step']}步] 工具返回 ok={e['ok']} "
                  f"{detail} (tokens={e['tokens']}, {e['ms']}ms)")
        else:
            print(f"  [任务{e['task']} 结束] status={e['status']} "
                  f"声称成功={e['claimed_success']} "
                  f"实际写入={e['written']!r} 期望={e['expected']!r}")


def print_summary(traces: dict[str, list[dict]]) -> None:
    for tid in ("A", "B"):
        events = traces[tid]
        total_tokens = sum(e["tokens"] for e in events)
        total_ms = sum(e["ms"] for e in events)
        finish = [e for e in events if e["kind"] == "finish"][-1]
        print(f"  任务{tid} 小结：步数={finish['step']} tokens={total_tokens} "
              f"用时={total_ms}ms 状态={finish['status']} "
              f"写入={finish['written']!r}")


def diagnose(traces: dict[str, list[dict]]) -> list[tuple[str, str]]:
    """只靠 trace 找线索：返回 [(bug 编号, 证据描述)]，不碰任何内部变量。"""
    findings: list[tuple[str, str]] = []
    for tid in ("A", "B"):
        events = traces[tid]
        calls = [e for e in events if e["kind"] == "model_decision"]
        # 线索 1：同一步工具+参数完全重复出现 >=3 次 → 循环没推进
        signatures: dict[str, list[int]] = {}
        for e in calls:
            sig = e["tool"] + " " + json.dumps(e["args"], ensure_ascii=False, sort_keys=True)
            signatures.setdefault(sig, []).append(e["step"])
        for sig, steps in signatures.items():
            if len(steps) >= 3:
                findings.append((
                    "BUG-1 循环不推进",
                    f"任务{tid} 第{steps}步重复调用同一动作 {sig}，"
                    "说明工具结果回来之后状态没有前进",
                ))
        # 线索 2：工具返回 ok=False，之后没有成功的修正重试，最后却以 success 收工 → 错误被吞
        tool_errors = [e for e in events if e["kind"] == "tool_result" and not e["ok"]]
        finish = [e for e in events if e["kind"] == "finish"][-1]
        if tool_errors and finish["claimed_success"]:
            es = tool_errors[-1]
            recovered = any(
                e["kind"] == "tool_result" and e["tool"] == es["tool"] and e["ok"]
                and e["step"] > es["step"]
                for e in events
            )
            if not recovered:
                findings.append((
                    "BUG-2 错误被吞",
                    f"任务{tid} 第{es['step']}步 {es['tool']} 返回 ok=False "
                    f"（{es['result'].get('error')}），循环没重试也没报错，直接宣称成功",
                ))
        # 线索 3：报告确实写出了内容、也声称成功，但内容不符；回看 trace 的读文件结果找证据
        if (finish["claimed_success"] and finish["written"] is not None
                and finish["written"] != finish["expected"]):
            read_events = [e for e in events
                           if e["kind"] == "tool_result" and e["tool"] == "read_file"]
            evidence = ""
            if read_events:
                last_read = read_events[0]
                expected_src = [t for t in TASKS if t["id"] == tid][0]["source"]
                got = last_read["result"].get("content", "")
                if got != INITIAL_WORKSPACE[expected_src]:
                    evidence = (
                        f"；第{last_read['step']}步读 {expected_src} 却拿到 {_short(got)!r}，"
                        "这是另一个文件的内容（缓存键没带路径）"
                    )
            findings.append((
                "BUG-3 状态污染",
                f"任务{tid} 写入={finish['written']!r}，应为 {finish['expected']!r}{evidence}",
            ))
    return findings


# ---------------------------------------------------------------------------
# 场景运行与收尾回归
# ---------------------------------------------------------------------------

def run_scenario(fixes: set[str]) -> tuple[dict[str, str], dict[str, list[dict]], dict[str, dict]]:
    _GLOBAL_READ_CACHE.clear()  # 模拟进程重启：全局缓存是空的，但一次运行内跨任务共享
    workspace = dict(INITIAL_WORKSPACE)
    traces: dict[str, list[dict]] = {}
    results: dict[str, dict] = {}
    for task in TASKS:
        agent = ToyAgent(workspace=workspace, fixes=fixes)
        results[task["id"]] = agent.run(task)
        traces[task["id"]] = agent.trace
    return workspace, traces, results


def regression_checks(workspace: dict[str, str], traces: dict[str, list[dict]]) -> list[tuple[str, bool]]:
    """把这次修复固化成回归用例：以后再改代码，这些检查必须仍然通过。"""
    checks: list[tuple[str, bool]] = []
    checks.append(("任务 A 写出正确的 2 行", workspace.get("report_a.txt") == "TODO 行数：2"))
    checks.append(("任务 B 写出正确的 1 行", workspace.get("report_b.txt") == "TODO 行数：1"))
    all_finished = all(
        traces[tid][-1]["kind"] == "finish" and traces[tid][-1]["status"] == "finished"
        for tid in ("A", "B")
    )
    checks.append(("两个任务都正常 finished，没有撞 max_steps", all_finished))
    # trace 不变量 1：不允许连续 3 次一模一样的工具调用
    no_loop = True
    for tid in ("A", "B"):
        sigs = []
        for e in traces[tid]:
            if e["kind"] == "model_decision":
                sigs.append(e["tool"] + json.dumps(e["args"], ensure_ascii=False, sort_keys=True))
        if any(sigs.count(s) >= 3 for s in sigs):
            no_loop = False
    checks.append(("trace 不变量：没有重复 3 次的同参工具调用", no_loop))
    # trace 不变量 2：工具错误必须被后续成功动作接住，而不是被吞掉
    errors_handled = True
    for tid in ("A", "B"):
        events = traces[tid]
        had_error = any(e["kind"] == "tool_result" and not e["ok"] for e in events)
        if had_error:
            # 出错后应出现一次成功的 write_file，且最终 finished
            ok_after = any(
                e["kind"] == "tool_result" and e["tool"] == "write_file" and e["ok"]
                for e in events
            )
            if not ok_after or events[-1]["status"] != "finished":
                errors_handled = False
    checks.append(("trace 不变量：工具报错后都有一次成功的修正重试", errors_handled))
    return checks


ROUNDS = [
    ("第 1 轮：三个 bug 都在", set()),
    ("第 2 轮：修复 BUG-1 循环推进", {"loop"}),
    ("第 3 轮：再修复 BUG-2 检查工具错误并重试", {"loop", "errors"}),
    ("第 4 轮：再修复 BUG-3 缓存按路径隔离", {"loop", "errors", "state"}),
]


def main() -> int:
    print("=== Part 7 Ch37 Debug Lab：看 trace → 找 bug → 修复 → 回归 ===")
    print("任务 A：notes.txt 中 TODO 行数写入 report_a.txt（期望 2）")
    print("任务 B：notes2.txt 中 TODO 行数写入 report_b.txt（期望 1）\n")

    for title, fixes in ROUNDS:
        print("─" * 68)
        print(f"【{title}】")
        workspace, traces, _results = run_scenario(fixes)
        print("  — trace —")
        print_trace(traces["A"])
        print_trace(traces["B"])
        print_summary(traces)
        findings = diagnose(traces)
        if findings:
            print("  — 诊断（只看 trace）—")
            for bug, detail in findings:
                print(f"  ✗ {bug}：{detail}")
        else:
            print("  — 诊断：没有发现异常 —")
        print()

    print("─" * 68)
    print("【最终验收：第 4 轮的回归检查】")
    workspace, traces, _results = run_scenario({"loop", "errors", "state"})
    checks = regression_checks(workspace, traces)
    for name, ok in checks:
        print(f"  {'✓' if ok else '✗'} {name}")
    passed = sum(1 for _, ok in checks if ok)
    print(f"  结果：{passed}/{len(checks)} 项通过")
    print("\n=== 方法总结 ===")
    print("1) 先看 trace 再猜：重复调用、错误结果、最终状态，三眼就能定位大半问题。")
    print("2) 一次只打开一个修复开关：修好一个，下一个 bug 才会露出来。")
    print("3) 修完不算完：把现象写成回归检查，以后每次改动都重跑一遍。")
    return 0 if passed == len(checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
