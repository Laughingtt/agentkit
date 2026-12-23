# runnable: yes
# depends: 无（Python 3.10+ 标准库）
# usage: 由 CLI、run_demo 和测试导入使用
"""Agent 主循环：模型出主意 -> 权限/审批 -> 钩子 -> 沙箱执行 -> 结果回填。

一圈循环做四件事：
1. 装配上下文并调用模型；
2. 模型要么给出最终回答，要么提出一个/多个工具调用；
3. 每个工具调用先过权限、再过钩子、最后交给沙箱里的工具执行；
4. 把执行结果写回会话与历史，进入下一圈，直到模型结束或达到步数上限。
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from typing import Any, Callable

from .context import ContextManager
from .hooks import (
    AFTER_MODEL,
    AFTER_TOOL,
    BEFORE_MODEL,
    BEFORE_TOOL,
    ERROR,
    SESSION_END,
    SESSION_START,
    Hooks,
)
from .model import (
    DEFAULT_MODEL,
    ModelError,
    ModelResponse,
    ToolCall,
    ToyModel,
    build_model,
)
from .permissions import (
    ApprovalRequest,
    PermissionPolicy,
    auto_approve,
    normalize_target,
)
from .sandbox import Sandbox, SandboxViolation
from .session import Session
from .tools import ToolError, ToolRegistry, default_registry
from .trace import TraceWriter, estimate_messages_tokens, estimate_tokens

DEFAULT_SYSTEM_PROMPT = """你是一个在受控工作区里工作的编程助手。
请用提供的工具读取、搜索、修改文件并运行受限命令，然后给出简短结论。
规则：
1. 先看文件和搜索结果，再修改；不要凭空猜测文件内容。
2. 修改已有文件优先用 edit 做精确文本替换。
3. 路径都使用相对于工作区的路径；只运行必要的命令。
4. 完成后用中文简要汇报：改了什么、测试结果如何。
"""


@dataclass
class RunResult:
    """一次 Agent 运行的结果摘要。"""

    status: str                     # completed / max_steps / error / blocked
    final_text: str
    steps: int = 0
    tool_calls: int = 0
    tool_errors: int = 0
    tokens: dict[str, int] = field(default_factory=dict)
    error: str | None = None

    @property
    def ok(self) -> bool:
        return self.status == "completed"

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "final_text": self.final_text,
            "steps": self.steps,
            "tool_calls": self.tool_calls,
            "tool_errors": self.tool_errors,
            "tokens": dict(self.tokens),
            "error": self.error,
            "ok": self.ok,
        }


def _empty_tokens() -> dict[str, int]:
    return {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}


class AgentLoop:
    """把模型、工具、权限、沙箱、上下文、会话、钩子和 trace 串起来的主循环。"""

    def __init__(
        self,
        model: Any,
        sandbox: Sandbox,
        *,
        registry: ToolRegistry | None = None,
        permissions: PermissionPolicy | None = None,
        approver: Callable[[ApprovalRequest], bool | str] | None = None,
        context_manager: ContextManager | None = None,
        session: Session | None = None,
        trace: TraceWriter | None = None,
        hooks: Hooks | None = None,
        max_steps: int = 12,
        system_prompt: str = DEFAULT_SYSTEM_PROMPT,
    ) -> None:
        if max_steps <= 0:
            raise ValueError("max_steps 必须大于 0")
        self.model = model
        self.sandbox = sandbox
        self.registry = registry if registry is not None else default_registry()
        self.permissions = permissions if permissions is not None else PermissionPolicy()
        self.approver = approver
        self.context_manager = (
            context_manager if context_manager is not None else ContextManager()
        )
        # 注意不能用 ``session or Session()``：Session 定义了 __len__，
        # 空会话会被当成假值而悄悄丢掉传入的路径。显式判断 is not None。
        self.session = session if session is not None else Session()
        self.trace = trace if trace is not None else TraceWriter()
        self.hooks = hooks if hooks is not None else Hooks()
        self.max_steps = int(max_steps)
        self.system_prompt = system_prompt
        self.model_name = str(getattr(model, "model_name", DEFAULT_MODEL))

    # ---- 小工具 -------------------------------------------------------

    def _fire_hook(self, event: str, payload: dict[str, Any]):
        outcome = self.hooks.fire(event, payload)
        if outcome.fired:
            self.trace.emit(
                "hook",
                hook_event=event,
                blocked=outcome.blocked,
                reason=outcome.reason,
                fired=outcome.fired,
            )
        return outcome

    def _finish(
        self,
        *,
        status: str,
        final_text: str,
        error: str | None,
        steps: int,
        tool_calls: int,
        tool_errors: int,
        tokens: dict[str, int],
        run_started: float,
    ) -> RunResult:
        duration_ms = (time.perf_counter() - run_started) * 1000.0
        self.trace.emit(
            "run_end",
            duration_ms=duration_ms,
            tokens=tokens,
            error=error,
            status=status,
            steps=steps,
            tool_calls=tool_calls,
            tool_errors=tool_errors,
            final_text=final_text,
        )
        self._fire_hook(
            SESSION_END,
            {
                "status": status,
                "steps": steps,
                "final_text": final_text,
                "error": error,
            },
        )
        return RunResult(
            status=status,
            final_text=final_text,
            steps=steps,
            tool_calls=tool_calls,
            tool_errors=tool_errors,
            tokens=dict(tokens),
            error=error,
        )

    def _append_tool_result(
        self,
        *,
        history: list[dict[str, Any]],
        call_id: str,
        tool_name: str,
        result: dict[str, Any],
    ) -> None:
        content = json.dumps(result, ensure_ascii=False, default=str)
        message = {
            "role": "tool",
            "tool_call_id": call_id,
            "name": tool_name,
            "content": content,
        }
        self.session.add_message(message)
        history.append(dict(message))

    # ---- 主循环 -------------------------------------------------------

    def run(self, task: str) -> RunResult:
        """执行一个任务，直到模型不再调用工具、达到步数上限或发生错误。"""
        if not isinstance(task, str) or not task.strip():
            raise ValueError("task 不能为空")

        run_started = time.perf_counter()
        total_tokens = _empty_tokens()
        tool_calls_count = 0
        tool_errors = 0
        last_text = ""

        # 新会话先记一条 meta 根节点，再写用户任务；恢复的会话直接接着当前分支写。
        if not self.session.nodes:
            self.session.append(
                "meta",
                {
                    "task": task,
                    "workspace": str(self.sandbox.root),
                    "model": self.model_name,
                },
                parent_id=None,
            )
        self.session.append_message("user", task)
        history: list[dict[str, Any]] = self.session.messages()

        self.trace.emit(
            "run_start",
            model=self.model_name,
            workspace=str(self.sandbox.root),
            task=task,
            max_steps=self.max_steps,
            session_path=str(self.session.path) if self.session.path else None,
            message_count=len(history),
        )

        start_outcome = self._fire_hook(
            SESSION_START,
            {
                "task": task,
                "workspace": str(self.sandbox.root),
                "model": self.model_name,
            },
        )
        if start_outcome.blocked:
            error = start_outcome.reason or "会话启动被钩子拦截"
            return self._finish(
                status="blocked",
                final_text="会话启动被钩子拦截，任务没有开始。",
                error=error,
                steps=0,
                tool_calls=0,
                tool_errors=0,
                tokens=total_tokens,
                run_started=run_started,
            )

        for step in range(1, self.max_steps + 1):
            self.trace.emit("step_start", step=step)

            before_model = self._fire_hook(
                BEFORE_MODEL, {"step": step, "message_count": len(history)}
            )
            if before_model.blocked:
                error = before_model.reason or "模型调用前被钩子拦截"
                return self._finish(
                    status="blocked",
                    final_text="模型调用前被钩子拦截。",
                    error=error,
                    steps=step - 1,
                    tool_calls=tool_calls_count,
                    tool_errors=tool_errors,
                    tokens=total_tokens,
                    run_started=run_started,
                )

            prepared = self.context_manager.assemble(
                self.system_prompt,
                history,
                self.registry.list_tools(),
            )
            if prepared.compacted:
                self.trace.emit(
                    "context_compacted",
                    step=step,
                    tokens={
                        "prompt_tokens": prepared.original_tokens,
                        "total_tokens": prepared.final_tokens,
                    },
                    original_tokens=prepared.original_tokens,
                    final_tokens=prepared.final_tokens,
                    dropped_messages=prepared.dropped_messages,
                )

            model_started = time.perf_counter()
            try:
                raw_response = self.model.generate(
                    prepared.messages, self.registry.list_tools()
                )
                response = _coerce_response(raw_response)
            except Exception as exc:
                duration_ms = (time.perf_counter() - model_started) * 1000.0
                error = str(exc) if isinstance(exc, ModelError) else f"{type(exc).__name__}: {exc}"
                self.trace.emit(
                    "model_call",
                    step=step,
                    duration_ms=duration_ms,
                    tokens=None,
                    error=error,
                    model=self.model_name,
                )
                self._fire_hook(
                    ERROR,
                    {"stage": "model", "step": step, "error": error},
                )
                return self._finish(
                    status="error",
                    final_text="模型调用失败，任务中止。",
                    error=error,
                    steps=step,
                    tool_calls=tool_calls_count,
                    tool_errors=tool_errors,
                    tokens=total_tokens,
                    run_started=run_started,
                )

            usage = _normalize_usage(response, prepared.messages)
            response.usage = usage
            for key in total_tokens:
                total_tokens[key] += usage.get(key, 0)
            model_duration_ms = (time.perf_counter() - model_started) * 1000.0
            last_text = response.text

            self.trace.emit(
                "model_call",
                step=step,
                duration_ms=model_duration_ms,
                tokens=usage,
                model=self.model_name,
                text=response.text,
                tool_calls=[call.to_dict() for call in response.tool_calls],
                stop_reason=response.stop_reason,
                compacted=prepared.compacted,
                prompt_tokens_estimate=estimate_messages_tokens(prepared.messages),
            )

            after_model = self._fire_hook(
                AFTER_MODEL,
                {
                    "step": step,
                    "text": response.text,
                    "tool_calls": [call.to_dict() for call in response.tool_calls],
                },
            )
            if after_model.blocked:
                error = after_model.reason or "模型调用后被钩子拦截"
                return self._finish(
                    status="blocked",
                    final_text="模型调用后被钩子拦截。",
                    error=error,
                    steps=step,
                    tool_calls=tool_calls_count,
                    tool_errors=tool_errors,
                    tokens=total_tokens,
                    run_started=run_started,
                )

            assistant_message: dict[str, Any] = {
                "role": "assistant",
                "content": response.text,
            }
            if response.tool_calls:
                assistant_message["tool_calls"] = [
                    call.to_dict() for call in response.tool_calls
                ]
            self.session.add_message(assistant_message)
            history.append(dict(assistant_message))

            if not response.tool_calls:
                final_text = response.text.strip() or "（模型结束，但没有给出文字说明）"
                return self._finish(
                    status="completed",
                    final_text=final_text,
                    error=None,
                    steps=step,
                    tool_calls=tool_calls_count,
                    tool_errors=tool_errors,
                    tokens=total_tokens,
                    run_started=run_started,
                )

            for index, call in enumerate(response.tool_calls):
                call_id = call.id or f"call-{step}-{index + 1}"
                tool_calls_count += 1

                spec = self.registry.get(call.name)
                if spec is None:
                    error = f"未知工具：{call.name}"
                    result = {"ok": False, "error": error}
                    self.trace.emit(
                        "tool_result",
                        step=step,
                        tool=call.name,
                        arguments=dict(call.arguments),
                        ok=False,
                        duration_ms=0.0,
                        error=error,
                        result=result,
                    )
                    tool_errors += 1
                    self._append_tool_result(
                        history=history,
                        call_id=call_id,
                        tool_name=call.name,
                        result=result,
                    )
                    continue

                target = normalize_target(call.name, call.arguments)
                before_tool = self._fire_hook(
                    BEFORE_TOOL,
                    {
                        "step": step,
                        "tool": call.name,
                        "arguments": dict(call.arguments),
                        "target": target,
                    },
                )
                if before_tool.blocked:
                    reason = before_tool.reason or "未说明原因"
                    error = f"工具执行前被钩子拦截：{reason}"
                    result = {"ok": False, "error": error}
                    self.trace.emit(
                        "tool_result",
                        step=step,
                        tool=call.name,
                        arguments=dict(call.arguments),
                        ok=False,
                        duration_ms=0.0,
                        error=error,
                        blocked=True,
                        result=result,
                    )
                    tool_errors += 1
                    self._append_tool_result(
                        history=history,
                        call_id=call_id,
                        tool_name=call.name,
                        result=result,
                    )
                    continue

                authorization = self.permissions.authorize(
                    call.name, call.arguments, self.approver
                )
                self.trace.emit(
                    "permission_decision",
                    step=step,
                    tool=call.name,
                    target=authorization.target,
                    verdict=authorization.verdict,
                    allowed=authorization.allowed,
                    asked=authorization.asked,
                    approved=authorization.approved,
                    reason=authorization.reason,
                )
                if not authorization.allowed:
                    error = f"权限未通过（{authorization.verdict}）：{authorization.reason}"
                    result = {"ok": False, "error": error, "denied": True}
                    self.trace.emit(
                        "tool_result",
                        step=step,
                        tool=call.name,
                        arguments=dict(call.arguments),
                        ok=False,
                        duration_ms=0.0,
                        error=error,
                        denied=True,
                        result=result,
                    )
                    tool_errors += 1
                    self._append_tool_result(
                        history=history,
                        call_id=call_id,
                        tool_name=call.name,
                        result=result,
                    )
                    continue

                tool_started = time.perf_counter()
                try:
                    result = self.registry.execute(call.name, call.arguments, self.sandbox)
                except (ToolError, SandboxViolation) as exc:
                    result = {"ok": False, "error": str(exc)}
                except Exception as exc:  # 工具自身出错，也变成可回填的错误结果
                    result = {"ok": False, "error": f"{type(exc).__name__}: {exc}"}
                tool_duration_ms = (time.perf_counter() - tool_started) * 1000.0
                ok = bool(result.get("ok", True))

                after_tool = self._fire_hook(
                    AFTER_TOOL,
                    {
                        "step": step,
                        "tool": call.name,
                        "arguments": dict(call.arguments),
                        "ok": ok,
                        "result": result,
                    },
                )
                if after_tool.blocked:
                    reason = after_tool.reason or "未说明原因"
                    result = dict(result)
                    result["hook_warning"] = f"工具执行后钩子提示：{reason}"

                error_text: str | None = None
                if not ok:
                    error_text = str(
                        result.get("error")
                        or result.get("stderr")
                        or f"命令退出码 {result.get('returncode')}"
                    )
                    tool_errors += 1

                self.trace.emit(
                    "tool_result",
                    step=step,
                    tool=call.name,
                    arguments=dict(call.arguments),
                    ok=ok,
                    duration_ms=tool_duration_ms,
                    error=error_text,
                    result=result,
                )
                self._append_tool_result(
                    history=history,
                    call_id=call_id,
                    tool_name=call.name,
                    result=result,
                )

        # 步数用尽时，模型最后可能还在提工具调用；如实报告。
        final_text = last_text.strip() or "达到最大步数，任务还没有结束。"
        return self._finish(
            status="max_steps",
            final_text=final_text,
            error=f"达到最大步数上限 {self.max_steps}",
            steps=self.max_steps,
            tool_calls=tool_calls_count,
            tool_errors=tool_errors,
            tokens=total_tokens,
            run_started=run_started,
        )


def _coerce_response(response: Any) -> ModelResponse:
    """允许简单测试桩返回 dict，其余情况要求 ModelResponse。"""
    if isinstance(response, ModelResponse):
        return response
    if isinstance(response, dict):
        calls: list[ToolCall] = []
        for index, raw in enumerate(response.get("tool_calls") or []):
            if isinstance(raw, ToolCall):
                calls.append(raw)
            elif isinstance(raw, dict):
                calls.append(
                    ToolCall(
                        id=str(raw.get("id") or f"call-{index + 1}"),
                        name=str(raw.get("name") or ""),
                        arguments=dict(raw.get("arguments") or {}),
                    )
                )
            else:
                raise ModelError(f"模型返回的工具调用格式不对：{raw!r}")
        return ModelResponse(
            text=str(response.get("text", response.get("content", "")) or ""),
            tool_calls=calls,
            usage=dict(response.get("usage") or {}),
            stop_reason=str(response.get("stop_reason") or ("tool_calls" if calls else "stop")),
        )
    raise ModelError(f"模型必须返回 ModelResponse，收到：{type(response).__name__}")


def _normalize_usage(response: ModelResponse, messages: list[dict[str, Any]]) -> dict[str, int]:
    raw = response.usage or {}
    estimated_prompt = estimate_messages_tokens(messages) + 4
    completion_text = response.text + "\n" + json.dumps(
        [call.to_dict() for call in response.tool_calls], ensure_ascii=False
    )
    estimated_completion = estimate_tokens(completion_text)
    try:
        prompt = int(raw.get("prompt_tokens", estimated_prompt))
        completion = int(raw.get("completion_tokens", estimated_completion))
        total = int(raw.get("total_tokens", prompt + completion))
    except (TypeError, ValueError):
        prompt, completion, total = estimated_prompt, estimated_completion, estimated_prompt + estimated_completion
    return {
        "prompt_tokens": max(0, prompt),
        "completion_tokens": max(0, completion),
        "total_tokens": max(0, total),
    }


def run_agent(
    workspace: str,
    task: str,
    *,
    model: Any | None = None,
    sandbox: Sandbox | None = None,
    registry: ToolRegistry | None = None,
    permissions: PermissionPolicy | None = None,
    approver: Callable[[ApprovalRequest], bool | str] | None = None,
    context_manager: ContextManager | None = None,
    session: Session | None = None,
    trace: TraceWriter | None = None,
    hooks: Hooks | None = None,
    max_steps: int = 12,
    mode: str = "auto",
) -> RunResult:
    """便捷函数：一行代码跑一个任务；默认离线，且写操作仍需显式审批回调。"""
    box = sandbox or Sandbox(workspace)
    chosen_model = model if model is not None else build_model(mode)
    loop = AgentLoop(
        chosen_model,
        box,
        registry=registry,
        permissions=permissions,
        approver=approver,
        context_manager=context_manager,
        session=session,
        trace=trace,
        hooks=hooks,
        max_steps=max_steps,
    )
    return loop.run(task)


__all__ = [
    "AgentLoop",
    "DEFAULT_SYSTEM_PROMPT",
    "RunResult",
    "ToyModel",
    "auto_approve",
    "build_model",
    "run_agent",
]