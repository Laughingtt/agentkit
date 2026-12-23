# runnable: yes
# depends: 无（Python 3.10+ 标准库：dataclasses / fnmatch / json）
# usage: 由主循环、CLI 和测试导入使用
"""权限规则：把每个工具调用判成 allow（放行）/ ask（问人）/ deny（拒绝）。

权限层管“这件事该不该做”，沙箱层管“做的时候能被关住多少”。两层分开，
即使权限规则写漏了，沙箱仍然是一道独立的边界（虽然只是教学级边界）。
"""

from __future__ import annotations

import fnmatch
import json
from dataclasses import dataclass, field
from typing import Any, Callable

ALLOW = "allow"
ASK = "ask"
DENY = "deny"
VALID_VERDICTS = (ALLOW, ASK, DENY)

# 路径类工具从参数里的 path 取目标；其他工具（主要是 bash）取 command。
_PATH_TOOLS = frozenset({"read", "write", "edit", "grep", "find"})


@dataclass(frozen=True)
class Rule:
    """一条权限规则：工具名（或 ``*``）+ 目标通配符 -> 三档之一。"""

    tool: str
    pattern: str
    verdict: str
    reason: str = ""

    def __post_init__(self) -> None:
        if self.verdict not in VALID_VERDICTS:
            raise ValueError(f"未知权限判定：{self.verdict}")

    @property
    def specificity(self) -> tuple[int, int]:
        """规则越具体，优先级越高：先看非通配字符数，再看总长度。"""
        literal_chars = sum(1 for ch in self.pattern if ch not in "*?[]")
        return (literal_chars, len(self.pattern))


@dataclass(frozen=True)
class ApprovalRequest:
    """需要人类（或模拟审批回调）点头时递过去的信息。"""

    tool: str
    arguments: dict[str, Any]
    target: str
    reason: str


@dataclass(frozen=True)
class PermissionDecision:
    """只根据规则得出的判定，还没到“问人”这一步。"""

    verdict: str
    target: str
    reason: str
    matched_rule: Rule | None = None


@dataclass(frozen=True)
class Authorization:
    """最终授权结果：包含是否真的放行，以及有没有问过人。"""

    verdict: str
    allowed: bool
    target: str
    reason: str
    asked: bool = False
    approved: bool | None = None
    decision: PermissionDecision | None = field(default=None, repr=False)


def normalize_target(tool: str, arguments: dict[str, Any]) -> str:
    """从工具参数里取出权限规则要比对的目标字符串。"""
    args = arguments if isinstance(arguments, dict) else {}
    if tool in _PATH_TOOLS:
        raw = args.get("path", ".")
        target = str(raw if raw not in (None, "") else ".")
        while target.startswith("./"):
            target = target[2:]
        return target or "."
    if tool == "bash":
        return str(args.get("command", ""))
    return json.dumps(args, ensure_ascii=False, sort_keys=True)


def default_rules() -> list[Rule]:
    """教学项目的默认规则：只读自动放行，改动和命令要问人，危险目标直接拒绝。"""
    return [
        # 版本库内部和常见密钥文件不让模型碰。
        Rule("*", ".git", DENY, "禁止访问版本库内部"),
        Rule("*", ".git/*", DENY, "禁止访问版本库内部"),
        Rule("*", "*/.git/*", DENY, "禁止访问版本库内部"),
        Rule("read", ".env", DENY, "禁止读取 .env 密钥文件"),
        Rule("read", ".env.*", DENY, "禁止读取 .env 密钥文件"),
        Rule("read", "*/.env", DENY, "禁止读取 .env 密钥文件"),
        # 只读工具默认放行。
        Rule("read", "*", ALLOW, "只读操作，自动放行"),
        Rule("grep", "*", ALLOW, "只读搜索，自动放行"),
        Rule("find", "*", ALLOW, "只读搜索，自动放行"),
        # 改文件和跑命令默认要人确认。
        Rule("write", "*", ASK, "写入文件会改动工作区，需要确认"),
        Rule("edit", "*", ASK, "修改文件会改动工作区，需要确认"),
        Rule("bash", "*", ASK, "执行命令需要确认"),
        # 常见高风险命令直接拒绝（沙箱白名单还会再拦一次）。
        Rule("bash", "rm", DENY, "禁止删除命令"),
        Rule("bash", "rm *", DENY, "禁止删除命令"),
        Rule("bash", "sudo *", DENY, "禁止提权命令"),
        Rule("bash", "curl *", DENY, "禁止网络下载命令"),
        Rule("bash", "wget *", DENY, "禁止网络下载命令"),
        Rule("bash", "chmod *", DENY, "禁止修改权限"),
        Rule("bash", "chown *", DENY, "禁止修改所有者"),
        Rule("bash", "sh *", DENY, "禁止嵌套 shell"),
        Rule("bash", "bash *", DENY, "禁止嵌套 shell"),
        Rule("bash", "python*-c*", DENY, "禁止直接执行内联代码"),
    ]


def _matches(rule: Rule, tool: str, target: str) -> bool:
    if rule.tool not in ("*", tool):
        return False
    return fnmatch.fnmatchcase(target, rule.pattern)


def _best(rules: list[Rule], verdict: str) -> Rule | None:
    pool = [rule for rule in rules if rule.verdict == verdict]
    return max(pool, key=lambda rule: rule.specificity) if pool else None


class PermissionPolicy:
    """三档权限策略。书写顺序不影响结果：deny 优先，同级看谁更具体。"""

    def __init__(self, rules: list[Rule] | None = None, *, default: str = ASK) -> None:
        if default not in VALID_VERDICTS:
            raise ValueError(f"未知默认判定：{default}")
        self.rules = list(default_rules() if rules is None else rules)
        self.default = default

    def decide(self, tool: str, arguments: dict[str, Any]) -> PermissionDecision:
        """只做规则匹配，不调用审批回调。"""
        target = normalize_target(tool, arguments)
        hits = [rule for rule in self.rules if _matches(rule, tool, target)]
        if not hits:
            return PermissionDecision(self.default, target, "没有规则命中，使用默认档")

        denied = _best(hits, DENY)
        if denied is not None:
            detail = f"命中拒绝规则 {denied.tool}:{denied.pattern}"
            return PermissionDecision(DENY, target, _join_reason(denied.reason, detail), denied)

        asked = _best(hits, ASK)
        allowed = _best(hits, ALLOW)
        if asked is not None and (allowed is None or asked.specificity >= allowed.specificity):
            detail = f"命中询问规则 {asked.tool}:{asked.pattern}"
            return PermissionDecision(ASK, target, _join_reason(asked.reason, detail), asked)
        if allowed is not None:
            detail = f"命中放行规则 {allowed.tool}:{allowed.pattern}"
            return PermissionDecision(ALLOW, target, _join_reason(allowed.reason, detail), allowed)
        return PermissionDecision(self.default, target, "没有可比规则，使用默认档")

    def authorize(
        self,
        tool: str,
        arguments: dict[str, Any],
        approver: Callable[[ApprovalRequest], bool | str] | None = None,
    ) -> Authorization:
        """做完整授权：规则判定 + 对 ask 档调用审批回调。"""
        decision = self.decide(tool, arguments)
        if decision.verdict == ALLOW:
            return Authorization(
                verdict=ALLOW,
                allowed=True,
                target=decision.target,
                reason=decision.reason,
                decision=decision,
            )
        if decision.verdict == DENY:
            return Authorization(
                verdict=DENY,
                allowed=False,
                target=decision.target,
                reason=decision.reason,
                decision=decision,
            )

        # ASK：默认拒绝比默认放行安全。没有回调就当作没人批准。
        if approver is None:
            return Authorization(
                verdict=ASK,
                allowed=False,
                target=decision.target,
                reason=f"{decision.reason}；需要审批，但没有审批回调",
                asked=True,
                approved=False,
                decision=decision,
            )
        request = ApprovalRequest(
            tool=tool,
            arguments=dict(arguments) if isinstance(arguments, dict) else {},
            target=decision.target,
            reason=decision.reason,
        )
        try:
            reply = approver(request)
        except Exception as exc:  # 审批程序自己出错，安全起见拒绝
            return Authorization(
                verdict=ASK,
                allowed=False,
                target=decision.target,
                reason=f"审批回调出错，按拒绝处理：{type(exc).__name__}: {exc}",
                asked=True,
                approved=False,
                decision=decision,
            )
        approved = _interpret_approval(reply)
        return Authorization(
            verdict=ASK,
            allowed=approved,
            target=decision.target,
            reason=decision.reason + ("；审批通过" if approved else "；审批被拒绝"),
            asked=True,
            approved=approved,
            decision=decision,
        )


def _join_reason(reason: str, detail: str) -> str:
    return f"{reason}（{detail}）" if reason else detail


def _interpret_approval(reply: bool | str) -> bool:
    if isinstance(reply, bool):
        return reply
    if isinstance(reply, str):
        return reply.strip().lower() in {"y", "yes", "allow", "approve", "approved", "ok", "同意", "通过"}
    return bool(reply)


def auto_approve(request: ApprovalRequest) -> bool:
    """离线演示/测试用的审批回调：总是同意（不弹窗、不阻塞）。"""
    return True


def auto_deny(request: ApprovalRequest) -> bool:
    """离线用的审批回调：总是拒绝。"""
    return False


def interactive_approver(
    input_fn: Callable[[str], str] = input,
    output_fn: Callable[[str], None] = print,
) -> Callable[[ApprovalRequest], bool]:
    """构造一个终端里问 y/N 的审批回调；真正阻塞，只给手工 CLI 使用。"""

    def ask(request: ApprovalRequest) -> bool:
        output_fn(f"\n[需要审批] 工具 {request.tool} 想操作：{request.target}")
        output_fn(f"原因：{request.reason}")
        try:
            answer = input_fn("同意吗？输入 y 同意，其他任意键拒绝：")
        except (EOFError, KeyboardInterrupt):
            output_fn("\n没有读到输入，按拒绝处理。")
            return False
        return _interpret_approval(answer)

    return ask