# runnable: yes
# depends: 无（Python 3.10+ 标准库：ast / json / time / dataclasses）
# usage: python code/part-5/code_exec_e2b.py
#
# Ch26 的离线安全演示：把「执行代码」做成一个工具。
#
# 默认环境没有装 e2b-code-interpreter，也没有 E2B_API_KEY；这里用纯标准库
# 实现一个 AST 白名单迷你解释器，保留与官方 SDK 相同的对外契约：
#   - ExecResult(ok, stdout, stderr, artifacts) / to_json()
#   - run_python(code, timeout) -> ExecResult（每次调用一个干净环境）
#   - Session：会话内复用一个环境，run() 之间共享变量，close() 释放
#   - _clip：超长 stdout / stderr 截断并留下说明
#
# 与官方 E2B API 的对应关系：
#   Sandbox.create(timeout=..., allow_internet_access=False)  ≈ 新建 SafeEvaluator
#   sandbox.run_code(code, timeout=timeout)                    ≈ evaluator.run(code, timeout)
#   sandbox.kill()                                             ≈ 丢弃 / 清空 evaluator
#
# ⚠️ 这是一份契约与隔离边界演示，不是真正的沙箱：它只解释白名单 AST 节点，
#    没有网络、文件系统、子进程与内核隔离；不能运行有副作用的真实 Python 程序，
#    也不能替代 E2B / 容器 / 微型虚拟机 / 远程沙箱服务（见 26.4、26.10）。
#    全文没有任何一处使用 exec()/eval()，也不把模型输出交给本机子进程执行。
#    真正的沙箱才有独立的操作系统边界；这个解释器只适合展示"输入输出契约"。

import ast
import json
import time
from dataclasses import asdict, dataclass, field
from typing import Any

# 一份执行契约的全部硬边界。集中放在这里，是为了让"上限是什么"在第一屏就有答案。
MAX_STDOUT_CHARS = 8000        # 标准输出最多回传多少字符
MAX_STDERR_CHARS = 4000        # 标准错误留的窗口小些——它多半是给人看的诊断
SANDBOX_TIMEOUT_SECONDS = 300  # 一个沙箱连续运行多久之后自动挂起
CODE_TIMEOUT_SECONDS = 60      # 单次执行的墙钟超时
MAX_AST_NODES = 200            # 玩具解释器一次最多接受的 AST 节点数
MAX_EXPONENT = 100             # 幂运算的指数上限，挡住 10**100000 这类资源炸弹
MAX_SEQUENCE_LEN = 10000       # 列表/字符串长度上限
MAX_RANGE_LEN = 1000           # range() 的长度上限


@dataclass
class ExecResult:
    """run_python 的返回值。

    四个字段一个都不缺：成功靠 ok=True 表示，失败靠 ok=False 加一段
    stderr 表示，而不是换成另一种返回结构。所以模型不必先猜"这次会返回什么"
    再决定怎么读。固定形状比省几个字段重要。
    """

    ok: bool
    stdout: str
    stderr: str
    artifacts: list[dict[str, Any]] = field(default_factory=list)

    def to_json(self) -> str:
        # 用 JSON 而不是 repr：模型见过的训练数据里 JSON 远多于 Python 对象的打印形式。
        return json.dumps(asdict(self), ensure_ascii=False)


def _clip(text: str, limit: int) -> str:
    """截断一段输出，并在断口留一句说明。

    留这句说明是因为：模型看到戛然而止的 stdout，会以为"程序就是这样算完的"，
    然后拿着半张报表继续往下推理——这是 code execution 里最常见的一种幻觉。
    """
    if len(text) <= limit:
        return text
    return text[:limit] + f"\n...（已截断，这段原本共 {len(text)} 字符）"


@dataclass
class _Logs:
    stdout: list[str] = field(default_factory=list)
    stderr: list[str] = field(default_factory=list)


@dataclass
class ToyExecution:
    """与 E2B 执行结果同形的玩具对象：_collect 只读 error 与 logs。"""

    error: str | None = None
    logs: _Logs = field(default_factory=_Logs)


def _collect(execution: Any) -> ExecResult:
    """把执行结果压成契约里那一个固定形状：合并、截断、判定成败。

    成败只看 error 字段——它不为空才叫跑砸了；stdout 里印了什么不算数。
    """
    # artifacts 收的是"存到文件里的东西"：图、CSV、报表。
    # 这个离线演示没有文件系统，只把契约里的这一栏占住并写清它该装什么。
    return ExecResult(
        ok=execution.error is None,
        stdout=_clip("\n".join(execution.logs.stdout), MAX_STDOUT_CHARS),
        stderr=_clip("\n".join(execution.logs.stderr), MAX_STDERR_CHARS),
        artifacts=[],
    )


# ---- 离线安全演示的替身：AST 白名单迷你解释器 -----------------------------

class UnsafeCodeError(Exception):
    """代码用到了白名单之外的语法或调用。"""


class ToyTimeout(Exception):
    """超过单次执行的墙钟上限。"""


class SafeEvaluator:
    """只解释少量安全 AST 节点的玩具解释器：没有 import/open/属性访问/循环。"""

    SAFE_FUNCS = {
        "print", "len", "sum", "min", "max", "abs", "round",
        "range", "list", "tuple", "str", "int", "float",
    }

    def __init__(self):
        self.namespace: dict[str, Any] = {}
        self._stdout: list[str] = []
        self._deadline = 0.0
        self._steps = 0

    def close(self):
        """清空环境（对应 sandbox.kill()：会话结束必须显式释放）。"""
        self.namespace.clear()
        self._stdout = []

    # ---- 入口 ----

    def run(self, code: str, timeout: float = CODE_TIMEOUT_SECONDS) -> ToyExecution:
        self._stdout = []
        self._steps = 0
        self._deadline = time.monotonic() + max(0.001, timeout)
        try:
            tree = ast.parse(code, mode="exec")
            node_count = sum(1 for _ in ast.walk(tree))
            if node_count > MAX_AST_NODES:
                raise UnsafeCodeError(
                    f"代码包含 {node_count} 个 AST 节点，超过上限 {MAX_AST_NODES}")
            for stmt in tree.body:
                self._exec_stmt(stmt)
            return ToyExecution(logs=_Logs(stdout=list(self._stdout)))
        except Exception as exc:  # 执行跑砸了，仍返回同样的形状
            msg = f"{type(exc).__name__}: {exc}"
            return ToyExecution(error=msg, logs=_Logs(
                stdout=list(self._stdout), stderr=[msg]))
        finally:
            self._stdout = []

    # ---- 资源与安全辅助 ----

    def _tick(self):
        self._steps += 1
        if time.monotonic() > self._deadline:
            raise ToyTimeout("执行超过墙钟超时")
        if self._steps > MAX_AST_NODES * 4:
            raise UnsafeCodeError("执行步数超过上限")

    @staticmethod
    def _check_size(value):
        if isinstance(value, (str, list, tuple)) and len(value) > MAX_SEQUENCE_LEN:
            raise UnsafeCodeError(
                f"结果长度 {len(value)} 超过上限 {MAX_SEQUENCE_LEN}")
        return value

    # ---- 语句 ----

    def _exec_stmt(self, stmt):
        self._tick()
        if isinstance(stmt, ast.Assign):
            if len(stmt.targets) != 1 or not isinstance(stmt.targets[0], ast.Name):
                raise UnsafeCodeError("只允许给普通变量名赋值（如 total = 1）")
            value = self._eval(stmt.value)
            self.namespace[stmt.targets[0].id] = value
            return
        if isinstance(stmt, ast.AugAssign):
            if not isinstance(stmt.target, ast.Name):
                raise UnsafeCodeError("增强赋值只允许给普通变量名")
            name = stmt.target.id
            if name not in self.namespace:
                raise UnsafeCodeError(f"变量 {name!r} 未定义")
            old = self.namespace[name]
            value = self._eval(stmt.value)
            self.namespace[name] = self._binop(stmt.op, old, value)
            return
        if isinstance(stmt, ast.Expr):
            self._eval(stmt.value)          # 通常是 print(...)
            return
        raise UnsafeCodeError(f"不允许的语句：{type(stmt).__name__}")

    # ---- 表达式 ----

    def _eval(self, node):
        self._tick()
        if isinstance(node, ast.Constant):
            if isinstance(node.value, (int, float, str, bool, type(None))):
                return self._check_size(node.value)
            raise UnsafeCodeError(f"不允许的常量类型：{type(node.value).__name__}")
        if isinstance(node, ast.Name):
            if node.id.startswith("__"):
                raise UnsafeCodeError("不允许访问双下划线名字")
            if node.id not in self.namespace:
                raise UnsafeCodeError(f"变量 {node.id!r} 未定义")
            return self.namespace[node.id]
        if isinstance(node, ast.BinOp):
            return self._binop(node.op, self._eval(node.left), self._eval(node.right))
        if isinstance(node, ast.UnaryOp):
            val = self._eval(node.operand)
            if isinstance(node.op, ast.USub):
                return -val
            if isinstance(node.op, ast.UAdd):
                return +val
            if isinstance(node.op, ast.Not):
                return not val
            raise UnsafeCodeError(f"不允许的一元运算：{type(node.op).__name__}")
        if isinstance(node, ast.BoolOp):
            values = [self._eval(v) for v in node.values]
            if isinstance(node.op, ast.And):
                return all(values)
            return any(values)
        if isinstance(node, ast.Compare):
            left = self._eval(node.left)
            for op, comparator in zip(node.ops, node.comparators):
                right = self._eval(comparator)
                ok = {
                    ast.Eq: lambda a, b: a == b,
                    ast.NotEq: lambda a, b: a != b,
                    ast.Lt: lambda a, b: a < b,
                    ast.LtE: lambda a, b: a <= b,
                    ast.Gt: lambda a, b: a > b,
                    ast.GtE: lambda a, b: a >= b,
                    ast.In: lambda a, b: a in b,
                    ast.NotIn: lambda a, b: a not in b,
                }.get(type(op), lambda a, b: (_ for _ in ()).throw(
                    UnsafeCodeError(f"不允许的比较运算：{type(op).__name__}")))(left, right)
                if not ok:
                    return False
                left = right
            return True
        if isinstance(node, (ast.List, ast.Tuple)):
            items = [self._eval(elt) for elt in node.elts]
            return self._check_size(items if isinstance(node, ast.List) else tuple(items))
        if isinstance(node, ast.Subscript):
            value = self._eval(node.value)
            index = self._eval(node.slice)
            return value[index]
        if isinstance(node, ast.Call):
            if not isinstance(node.func, ast.Name):
                raise UnsafeCodeError("不允许调用属性/下标上的函数")
            name = node.func.id
            if name not in self.SAFE_FUNCS:
                raise UnsafeCodeError(f"不允许调用 {name}")
            args = [self._eval(a) for a in node.args]
            if node.keywords:
                raise UnsafeCodeError("不允许关键字参数")
            return self._safe_call(name, args)
        if isinstance(node, ast.Attribute):
            raise UnsafeCodeError("不允许访问属性/方法（如 __class__、open().read()）")
        raise UnsafeCodeError(f"不允许的表达式：{type(node).__name__}")

    def _binop(self, op, left, right):
        if isinstance(op, ast.Pow):
            if isinstance(right, (int, float)) and abs(right) > MAX_EXPONENT:
                raise UnsafeCodeError(
                    f"指数 {right} 超过上限 {MAX_EXPONENT}（资源保护）")
        if isinstance(op, ast.Add):
            return self._check_size(left + right)
        if isinstance(op, ast.Sub):
            return left - right
        if isinstance(op, ast.Mult):
            result = left * right
            return self._check_size(result)
        if isinstance(op, ast.Div):
            return left / right
        if isinstance(op, ast.FloorDiv):
            return left // right
        if isinstance(op, ast.Mod):
            return left % right
        if isinstance(op, ast.Pow):
            result = left ** right
            return self._check_size(result)
        raise UnsafeCodeError(f"不允许的运算符：{type(op).__name__}")

    def _safe_call(self, name, args):
        if name == "print":
            text = " ".join(str(a) for a in args)
            if len(self._stdout) >= MAX_SEQUENCE_LEN:
                raise UnsafeCodeError("print 输出行数超过上限")
            self._stdout.append(text)
            return None
        if name == "range":
            r = range(*args)
            if len(r) > MAX_RANGE_LEN:
                raise UnsafeCodeError(f"range 长度 {len(r)} 超过上限 {MAX_RANGE_LEN}")
            return r
        funcs = {
            "len": len, "sum": sum, "min": min, "max": max,
            "abs": abs, "round": round, "list": list, "tuple": tuple,
            "str": str, "int": int, "float": float,
        }
        return self._check_size(funcs[name](*args))


def run_python(code: str, timeout: int = CODE_TIMEOUT_SECONDS) -> ExecResult:
    """在一个新建的"沙箱"里跑一段代码：建 → 跑 → 收 → 拆。

    每次调用一个干净环境，代价是每次都付启动开销。26.7 讲另一种写法——
    会话内复用同一个沙箱——以及它的两种代价。
    """
    # 对应官方 SDK：Sandbox.create(timeout=SANDBOX_TIMEOUT_SECONDS,
    #                              allow_internet_access=False)
    # 这个离线替身既没有网络也没有文件系统，天然只解释白名单语法。
    evaluator = SafeEvaluator()
    try:
        return _collect(evaluator.run(code, timeout=timeout))
    finally:
        # 本文件里最要紧的一行：忘了拆，资源就一直活着。
        # 官方 E2B 里这里对应 sandbox.kill()。
        evaluator.close()


class Session:
    """会话内复用一个沙箱（26.7 的另一种写法）。

    沙箱建一次，之后每次执行都在同一个环境里——上一次定义的变量还在。
    （真实沙箱里，上一次装好的包、写下的文件也还在。）
    """

    def __init__(self, timeout: int = SANDBOX_TIMEOUT_SECONDS):
        self._evaluator = SafeEvaluator()   # 对应 Sandbox.create(...)
        self._closed = False

    def run(self, code: str, timeout: int = CODE_TIMEOUT_SECONDS) -> ExecResult:
        if self._closed:
            return ExecResult(ok=False, stdout="", stderr="会话已关闭")
        return _collect(self._evaluator.run(code, timeout=timeout))

    def close(self) -> None:
        """会话结束时必须调它。

        与 run_python 里的 finally 是同一个道理，区别只是这次要靠调用方记得，
        所以被做成显式的一步，而不是藏在对象被回收时。
        """
        if not self._closed:
            self._evaluator.close()
            self._closed = True


# 错误示范（26.10.1 的完整分析在这里）：
#     import subprocess
#     subprocess.run(["python3", "-c", model_output], check=True)
#
# 第一条错：model_output 是一段还没被执行过的字符串，而第一步执行的就是"交给解释器"。
# 第二条错：它跑在你的进程旁边而不是墙里，写文件、读密钥、占内存都是默认而非可能。
# 第三条错：它根本没有上限可绕，因为根本没有人设过上限。


if __name__ == "__main__":
    print("===== 离线安全执行演示：AST 白名单解释器（不执行任意 Python）=====")
    print("\n[1] 最小调用：交一段代码，拿回固定形状结果")
    print(run_python("print(1 + 1)").to_json())
    print(run_python("prices = [12, 18, 30]\nprint(sum(prices) / len(prices))").to_json())

    print("\n[2] 白名单之外的危险语法被拒绝（不会真的执行）")
    for label, snippet in [
        ("import os", "import os\nprint(os.listdir())"),
        ("open()", "open('/etc/passwd')"),
        ("__import__", "__import__('os')"),
        ("属性访问", "print(''.__class__)"),
        ("资源炸弹 10**100000", "print(10 ** 100000)"),
    ]:
        res = run_python(snippet)
        print(f"  {label:22} -> ok={res.ok}｜stderr={res.stderr}")

    print("\n[3] 输出截断：断口必须留说明，别让模型以为算完了")
    big = run_python('print("A" * 9000)')
    print(f"  ok={big.ok}｜stdout 长度={len(big.stdout)}｜结尾：{big.stdout[-42:]!r}")

    print("\n[4] 会话内复用：两段代码共享一个环境")
    session = Session()
    try:
        session.run("total = 6 * 7")
        print("  第二段 print(total) ->", session.run("print(total)").to_json())
        print("  新 run_python 看不到会话变量 ->",
              run_python("print(total)").to_json())
    finally:
        session.close()
    print("  close() 之后再 run ->", session.run("print(total)").to_json())