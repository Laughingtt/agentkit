# runnable: yes
# depends: 无（Python 3.10+ 标准库）
# usage: python code/part-4/hooks_register.py
#
# Ch21 21.5 的可运行版：钩子 = 一张时刻表 + 挂在时刻上的确定性程序。
# 下面保留 Hooks 类与三个回调，文件末尾的 demo() 会在四个时刻逐个触发它们。
#
# 这份文件里故意没有一类回调：「判断这次动作危不危险」。
# 那是权限的活（21.5.3）。钩子只在事实层面工作——
# 唯一能变成"拦下"的，是"问了也没用"的那条底线（见下面那个回调）。

PASS = "pass"        # 放行：什么都不做，继续往下走
BLOCK = "block"      # 拦下：这次动作不执行 / 结果作废
PATCH = "patch"      # 改写：往事件里补一条信息，让后面的步骤和留痕都看得到

# 时刻表由外壳定死，不由模型定。名字可以增，语义不要改。
MOMENTS = ("会话开始前", "工具执行前", "工具执行后", "会话结束时")


class Hooks:
    """一张时刻表。每个时刻挂几个回调，到点按注册顺序跑。"""

    def __init__(self):
        self._table = {m: [] for m in MOMENTS}
        self.fired = []          # 留痕用：谁在什么时刻被叫过（职责六的黑匣子）

    def on(self, moment, fn=None):
        """挂一个回调。时刻名写错在这里就炸，不留到运行时才炸。

        既支持 hooks.on(moment, fn)，也支持 @hooks.on(moment) 装饰器写法：
        不传 fn 时返回一个注册函数，由 Python 的装饰器语法把回调交回来。
        """
        if moment not in self._table:
            raise ValueError(f"没有这个时刻：{moment}；可用的是 {MOMENTS}")

        def register(callback):
            self._table[moment].append(callback)
            return callback      # 返回自己，可以直接当装饰器用

        return register if fn is None else register(fn)

    def fire(self, moment, event):
        """到点就跑。返回值决定这一层能不能拦住这次动作。

        注意 fire 的调用点在外壳的流程里，不在模型够得着的地方——
        「触发权在流程手里，不在模型手里」就落在这一行。
        """
        if moment not in self._table:
            raise ValueError(f"没有这个时刻：{moment}")
        for fn in self._table[moment]:
            result = fn(event)
            if result is None:
                result = (PASS, None)      # 回调不返回东西就当放行
            verdict, patch = result if isinstance(result, tuple) else (result, None)
            self.fired.append((moment, getattr(fn, "__name__", "?"), verdict))
            if patch:
                event.update(patch)        # 补进去的信息，后面的回调也看得见
            if verdict == BLOCK:
                return BLOCK, fn           # 拦下之后，不再跑后面的回调
        return PASS, None


hooks = Hooks()


@hooks.on("工具执行后")
def auto_format(event):
    """纯机械的收尾：每次改完文件都跑，不需要理解模型想干什么。

    顺带演示 21.5.4 的「便宜钩子」——条件不满足就立刻返回，代价接近零。
    """
    if event["工具"] != "改文件":
        return None
    return PATCH, {"已格式化": True}


@hooks.on("工具执行前")
def block_git_write(event):
    """拦的是一条"问了也没用"的底线：落点落进了版本库内部。

    路径里出现 .git 这一段就 BLOCK。它不需要配置——没有哪份权限规则
    会写"允许改 .git"，这不是授权问题。它判的不是"允不允许写"（21.5.3）。
    """
    parts = event.get("展开后路径", "").split("/")
    if ".git" in parts:
        return BLOCK
    return None


@hooks.on("工具执行后")
def append_trace(event):
    """职责六要的可回放（见 20.6；「流水账」这个说法见 17.4.6）：每步追加，不覆盖。"""
    return PATCH, {"留痕": f"{event['工具']} → {event['结果摘要']}"}


# ---- 演示：把时刻表上的回调依次触发一遍 --------------------------------

def demo():
    print("可用的时刻表：", MOMENTS)

    print("\n[1] 会话开始前（没有挂回调）")
    event = {"任务": "改一处配置并提交"}
    print("  fire ->", hooks.fire("会话开始前", event))

    print("\n[2] 工具执行前：正常改动 src/app.py（不应被拦）")
    event = {"工具": "改文件", "展开后路径": "src/app.py"}
    verdict = hooks.fire("工具执行前", event)
    print(f"  fire -> {verdict[0]}，事件未被改动：{event}")

    print("\n[3] 工具执行后：改文件成功（两个回调按注册顺序依次跑）")
    event = {"工具": "改文件", "展开后路径": "src/app.py", "结果摘要": "写入 3 行"}
    verdict = hooks.fire("工具执行后", event)
    print(f"  fire -> {verdict[0]}")
    print("  回调执行后的事件：", event)
    print("  说明：自动格式化补了 已格式化=True，留一条痕补了 留痕 字段；"
          "后一个回调看得见前一个的 PATCH。")

    print("\n[4] 工具执行前：落点落在 .git 内部（底线拦下）")
    event = {"工具": "改文件", "展开后路径": ".git/config"}
    verdict = hooks.fire("工具执行前", event)
    print(f"  fire -> {verdict[0]}，拦截者={getattr(verdict[1], '__name__', verdict[1])}")

    print("\n[5] 工具执行前：src/.gitignore 不是 .git 这一段（不应误拦）")
    event = {"工具": "改文件", "展开后路径": "src/.gitignore"}
    verdict = hooks.fire("工具执行前", event)
    print(f"  fire -> {verdict[0]}")

    print("\n[6] 会话结束时（没有挂回调）")
    print("  fire ->", hooks.fire("会话结束时", {"摘要": "完成"}))

    print("\n[7] 时刻名写错：注册时就报错，不留到运行时")
    try:
        hooks.on("不存在的时刻", lambda event: None)
    except ValueError as exc:
        print("  ValueError:", exc)

    print("\n===== hooks.fired 留痕（职责六：黑匣子）=====")
    for moment, name, verdict in hooks.fired:
        print(f"  {moment} | {name} | {verdict}")


if __name__ == "__main__":
    demo()