# runnable: yes
# depends: 无（Python 3.10+ 标准库：dataclasses）
# usage: 由主循环、CLI 和测试导入使用
"""生命周期钩子：在固定时刻运行我们自己写的确定性小函数。

模型不能决定什么时候触发钩子——触发点写在外壳（主循环）里。
回调返回 ``"block"`` 可以拦下“工具执行前”等步骤；返回其他值或 None 表示继续。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

PASS = "pass"
BLOCK = "block"

SESSION_START = "session_start"
BEFORE_MODEL = "before_model"
AFTER_MODEL = "after_model"
BEFORE_TOOL = "before_tool"
AFTER_TOOL = "after_tool"
ERROR = "error"
SESSION_END = "session_end"

EVENTS = (
    SESSION_START,
    BEFORE_MODEL,
    AFTER_MODEL,
    BEFORE_TOOL,
    AFTER_TOOL,
    ERROR,
    SESSION_END,
)

HookCallback = Callable[[dict[str, Any]], Any]


@dataclass
class HookOutcome:
    """一次触发的结果：有没有被拦下、原因，以及每个回调的判定。"""

    event: str
    blocked: bool = False
    reason: str | None = None
    fired: list[dict[str, str]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "event": self.event,
            "blocked": self.blocked,
            "reason": self.reason,
            "fired": list(self.fired),
        }


class Hooks:
    """一张“时刻表”：每个事件名上按注册顺序挂回调。"""

    def __init__(self, events: tuple[str, ...] = EVENTS) -> None:
        self._allowed = tuple(events)
        self._table: dict[str, list[HookCallback]] = {name: [] for name in self._allowed}

    def on(self, event: str, fn: HookCallback | None = None):
        """注册回调。支持 ``hooks.on(event, fn)`` 和 ``@hooks.on(event)`` 两种写法。"""
        if event not in self._table:
            raise ValueError(f"未知事件：{event}；可用事件：{', '.join(self._allowed)}")

        def register(callback: HookCallback) -> HookCallback:
            if not callable(callback):
                raise TypeError("钩子回调必须可调用")
            self._table[event].append(callback)
            return callback

        return register if fn is None else register(fn)

    def callbacks(self, event: str) -> list[HookCallback]:
        if event not in self._table:
            raise ValueError(f"未知事件：{event}")
        return list(self._table[event])

    def fire(self, event: str, payload: dict[str, Any] | None = None) -> HookOutcome:
        """触发某个事件。任一回调返回 block 就立刻停下，后面的回调不再运行。"""
        if event not in self._table:
            raise ValueError(f"未知事件：{event}")
        event_payload = payload if payload is not None else {}
        outcome = HookOutcome(event=event)
        for callback in self._table[event]:
            name = getattr(callback, "__name__", callback.__class__.__name__)
            try:
                result = callback(event_payload)
                verdict, reason = _parse_hook_result(result)
            except Exception as exc:
                outcome.blocked = True
                outcome.reason = f"钩子 {name} 执行出错：{type(exc).__name__}: {exc}"
                outcome.fired.append({"hook": name, "decision": "error"})
                return outcome

            outcome.fired.append({"hook": name, "decision": verdict})
            if verdict == BLOCK:
                outcome.blocked = True
                outcome.reason = reason or f"被钩子 {name} 拦截"
                return outcome
        return outcome


def _parse_hook_result(result: Any) -> tuple[str, str | None]:
    """把回调返回值规范成 (pass/block, 原因)。"""
    if result is None or result is True or result == PASS:
        return PASS, None
    if result == BLOCK:
        return BLOCK, None
    if isinstance(result, tuple) and result:
        verdict = str(result[0])
        reason = str(result[1]) if len(result) > 1 and result[1] is not None else None
        if verdict not in (PASS, BLOCK):
            raise ValueError(f"钩子返回值只能是 pass / block，收到：{verdict!r}")
        return verdict, reason
    if isinstance(result, dict):
        verdict = str(result.get("decision", PASS))
        if verdict not in (PASS, BLOCK):
            raise ValueError(f"钩子返回值只能是 pass / block，收到：{verdict!r}")
        reason = result.get("reason")
        return verdict, str(reason) if reason is not None else None
    raise ValueError(f"不认识的钩子返回值：{result!r}")