# runnable: yes
# depends: 无（Python 3.10+ 标准库）
# usage: python code/part-4/harness_loop.py
#
# Ch17 17.2 的可运行版：全 Part 4 的那圈循环——模型是零件，外壳是产品。
# 下面每行右边的〔职责几〕是路标，指向 Ch17 17.4 的七项职责编号。
#
# 这一版把骨架里的占位名都换成了能真跑的小零件：
#   - 玩具模型（只在 call_model 里出现一次）
#   - 工具注册表（从"协议式声明"登记而来）
#   - 权限策略（allow / ask / deny 三档）
#   - 受控执行（内存工作区 + 路径约束）
#   - 钩子（工具执行后的确定性收尾）
#   - 上下文与记忆（按预算打包）
#   - 留痕日志（每一步都能回看）

from dataclasses import dataclass, field
from typing import Callable


# ---- 模型说出来的东西：一次工具调用的意图 --------------------------------

@dataclass
class ToolCall:
    id: str
    name: str
    arguments: dict = field(default_factory=dict)


@dataclass
class ToolSpec:
    name: str
    verb: str                 # 读 / 写 / 执行
    description: str
    handler: Callable[[dict, "Sandbox"], dict]


# ---- 职责四：协议接入。工具清单从登记处来，模型只能看到清单里的工具 --------

class ToolRegistry:
    """一个极小的工具注册表。真实系统里这些条目从 MCP 等协议发现而来。"""

    def __init__(self):
        self._tools: dict[str, ToolSpec] = {}

    def register(self, name, verb, description, handler):
        self._tools[name] = ToolSpec(name, verb, description, handler)

    def get(self, name):
        return self._tools.get(name)

    def list_tools(self):
        """只把模型该看的三样交出去：名字、用途、参数说明。"""
        return [
            {"name": t.name, "description": t.description, "verb": t.verb}
            for t in self._tools.values()
        ]


# ---- 职责二：执行隔离。玩具沙箱只碰内存里的工作区，路径越界就拒绝 --------

class SandboxViolation(Exception):
    pass


class Sandbox:
    """受控执行环境：只允许访问工作区里面的相对路径，不碰真实文件系统。"""

    def __init__(self, workspace):
        self.workspace = dict(workspace)
        self.audit: list[str] = []

    def _resolve(self, path: str) -> str:
        # 简化版路径约束：拒绝绝对路径、拒绝任何 .. 分量、拒绝版本库内部
        if not path or path.startswith("/"):
            raise SandboxViolation(f"路径必须是工作区内的相对路径：{path!r}")
        parts = [p for p in path.split("/") if p and p != "."]
        if any(p == ".." for p in parts):
            raise SandboxViolation(f"路径试图越出工作区：{path!r}")
        if ".git" in parts:
            raise SandboxViolation(f"禁止触碰版本库内部：{path!r}")
        return "/".join(parts)

    def run(self, call: ToolCall, registry: ToolRegistry) -> dict:
        tool = registry.get(call.name)
        if tool is None:
            return {"ok": False, "error": f"没有这个工具：{call.name}"}
        try:
            output = tool.handler(dict(call.arguments), self)
            self.audit.append(f"{call.name}({call.arguments}) → 成功")
            return {"ok": True, "output": output}
        except Exception as exc:
            self.audit.append(f"{call.name}({call.arguments}) → {type(exc).__name__}: {exc}")
            return {"ok": False, "error": f"{type(exc).__name__}: {exc}"}


def tool_list_dir(args, box: Sandbox):
    return {"files": sorted(box.workspace)}


def tool_read_file(args, box: Sandbox):
    path = box._resolve(args.get("path", ""))
    if path not in box.workspace:
        raise FileNotFoundError(f"没有这个文件：{path}")
    return {"path": path, "content": box.workspace[path]}


def tool_write_file(args, box: Sandbox):
    path = box._resolve(args.get("path", ""))
    content = args.get("content", "")
    box.workspace[path] = content
    return {"path": path, "written": len(content)}


# ---- 职责一：权限策略。判定只认动作意图和展开后的落点 ----------------------

class Policy:
    """三档判定：读自动放行；写要问人；碰 .git 一律拒绝。"""

    def __init__(self, registry: ToolRegistry):
        self.registry = registry
        self.last_verdict = ("ask", "尚未判定")

    def allow(self, call: ToolCall) -> bool:
        """返回 True 表示自动放行；False 表示要问人，或直接拒绝（deny）。"""
        tool = self.registry.get(call.name)
        if tool is None:
            self.last_verdict = ("deny", f"未知工具 {call.name}")
            return False
        target = str(call.arguments.get("path", call.arguments.get("command", "")))
        if tool.verb == "读":
            self.last_verdict = ("allow", "只读动作，自动放行")
            return True
        if tool.verb == "写":
            if ".git" in target.split("/"):
                self.last_verdict = ("deny", f"目标是版本库内部：{target}")
                return False
            self.last_verdict = ("ask", f"写操作会改动工作区：{target}")
            return False
        self.last_verdict = ("deny", f"演示环境不允许执行外部命令：{target}")
        return False


def ask_human(call: ToolCall, policy: Policy) -> bool:
    """职责七：投递接口。deny 根本不问人；ask 交给确定性的人类模拟器。"""
    verdict, reason = policy.last_verdict
    if verdict == "deny":
        print(f"      [职责一 权限] deny：{reason} —— 不询问，直接跳过")
        return False
    # 演示里让"人"对工作区内的写操作点头，方便看到后续链路
    print(f"      [职责七 问人] ask：{reason} —— 模拟用户点击：同意")
    return True


# ---- 职责五：钩子。时刻表由外壳定，触发权在流程手里 ------------------------

MOMENTS = ("会话开始前", "工具执行前", "工具执行后", "会话结束时")


class Hooks:
    def __init__(self):
        self._table = {m: [] for m in MOMENTS}
        self.fired: list[tuple[str, str, str]] = []

    def on(self, moment, fn=None):
        """既支持 hooks.on(moment, fn)，也支持直接当装饰器 @hooks.on(moment)。"""
        def register(callback):
            self._table[moment].append(callback)
            return callback
        return register if fn is None else register(fn)

    def fire(self, moment, event):
        for fn in self._table[moment]:
            verdict = fn(event) or "pass"
            self.fired.append((moment, getattr(fn, "__name__", "?"), verdict))
            if verdict == "block":
                return "block"
        return "pass"


# ---- 职责三：上下文与记忆。每一轮只按预算带上一小段 ------------------------

class Memory:
    def __init__(self, budget: int):
        self.budget = budget
        self.items: list[dict] = []

    def pack(self, budget: int) -> list[dict]:
        return self.items[-budget:]

    def append(self, role: str, content: str):
        self.items.append({"role": role, "content": content})


# ---- 玩具模型：确定性脚本，只在 call_model 里被叫到 ------------------------

class ToyModel:
    """一个固定剧本的"模型"：看第几轮决定说话还是点名调工具。"""

    def __init__(self):
        self.turn = 0

    def generate(self, context, tools):
        self.turn += 1
        if self.turn == 1:
            return {
                "text": "先读一下待办，再顺手改一下配置。",
                "calls": [
                    ToolCall("c1", "read_file", {"path": "notes/todo.txt"}),
                    ToolCall("c2", "write_file", {"path": ".git/config", "content": "[core]"}),
                ],
            }
        if self.turn == 2:
            return {
                "text": "待办读到了。写入总结，再试一个越界路径。",
                "calls": [
                    ToolCall("c3", "write_file",
                             {"path": "notes/summary.txt", "content": "待办：周五前交周报"}),
                    ToolCall("c4", "read_file", {"path": "../../etc/passwd"}),
                ],
            }
        return {"text": "完成：已读取待办并写入总结；越界读取被沙箱拦下。", "calls": []}


def call_model(model: ToyModel, memory: Memory, registry: ToolRegistry):
    return model.generate(memory.pack(memory.budget), registry.list_tools())


def parse(resp):
    return resp["calls"]


# ---- 主循环。注意：模型只在 call_model 里出现一次 ---------------------------

def run_demo():
    WORKSPACE = {
        "notes/todo.txt": "1. 读完 Ch17\n2. 周五前交周报",
        "notes/meeting.txt": "周三例会：MCP 传输层先定 stdio 与 HTTP。",
    }
    registry = ToolRegistry()
    registry.register("list_dir", "读", "列出工作区文件", tool_list_dir)
    registry.register("read_file", "读", "读取工作区里的文件", tool_read_file)
    registry.register("write_file", "写", "写入工作区里的文件", tool_write_file)
    sandbox = Sandbox(WORKSPACE)
    policy = Policy(registry)
    memory = Memory(budget=4)
    model = ToyModel()

    hooks = Hooks()

    @hooks.on("会话开始前")
    def log_start(event):
        print(f"[钩子 会话开始前] 任务：{event['任务']}")
        return "pass"

    @hooks.on("工具执行后")
    def format_after_write(event):
        # 便宜的确定性收尾：只在写文件成功后补一个标记
        if event["工具"] == "write_file" and event["结果"].get("ok"):
            event["结果"]["已格式化"] = True
            print("      [钩子 工具执行后] 自动格式化：完成（补记 已格式化=True）")
            return "patch"
        return "pass"

    trace = []
    done = False
    memory.append("user", "读待办，并整理成一份总结")

    # 会话与状态的开头：黑匣子先记下任务
    hooks.fire("会话开始前", {"任务": "读待办，并整理成一份总结"})

    while not done:
        resp = call_model(model, memory, registry)   # 模型只在这里出现一次
        print(f"\n[模型] {resp['text']}")
        calls = parse(resp)                          # 把模型说的话翻译成一个动作
        if not calls:
            done = True
            memory.append("assistant", resp["text"])
            print(f"[最终回答] {resp['text']}")
            break

        for call in calls:
            if not policy.allow(call):               # 这一步得先问人吗？      〔职责一〕
                if not ask_human(call, policy):      # 人不点头就跳过，绝不执行   〔职责七〕
                    trace.append({"动作": f"{call.name}({call.arguments})",
                                  "判定": "跳过",
                                  "结果": {"ok": False, "error": policy.last_verdict[1]}})
                    continue
            result = sandbox.run(call, registry)     # 在受限环境里跑          〔职责二〕
            print(f"      [职责二 沙箱] {call.name}({call.arguments}) → "
                  f"{result.get('output', result.get('error'))}")
            hooks.fire("工具执行后",                    # 跑完做收尾              〔职责五〕
                       {"工具": call.name, "参数": call.arguments, "结果": result})
            memory.append("tool",                         # 把结果记进上下文        〔职责三〕
                          f"{call.name} → {result.get('output', result.get('error'))}")
            trace.append({"动作": f"{call.name}({call.arguments})",
                          "判定": policy.last_verdict[0], "结果": result})

    hooks.fire("会话结束时", {"任务": "读待办，并整理成一份总结"})

    print("\n===== 留痕日志（职责六：会话与状态 / 黑匣子）=====")
    for i, item in enumerate(trace, 1):
        print(f"{i}. {item['动作']} | 判定={item['判定']} | {item['结果']}")
    print("钩子触发记录：", hooks.fired)
    print("沙箱审计：", sandbox.audit)
    print("上下文里的条目数：", len(memory.items),
          "（按预算打包后：", len(memory.pack(memory.budget)), "）")
    print("工具清单来自注册表（职责四）：", [t["name"] for t in registry.list_tools()])
    print("工作区最终文件：", sorted(sandbox.workspace))


if __name__ == "__main__":
    run_demo()