# runnable: yes
# depends: 无（Python 3.10+ 标准库）
# usage: python code/part-4/compaction_demo.py
#
# Ch20 20.4 的可运行版：四种压缩策略的差别只在“被丢掉的那部分怎么办”这一步。
# 文件用同一个玩具 Context 对象和同一批条目，分别跑 滑窗 / 摘要 / 淘汰 / 外置，
# 把压缩前后的窗口内容并排打印出来。

from typing import Callable

THRESHOLD = 0.8          # 用到窗口的这个比例就开始收拾，留出缓冲给模型自己的输出
STRATEGY = "滑窗"        # 当前演示的策略名，compact() 靠它选分支


# ---- 玩具 Context 对象：窗口里的条目 + 预算 + 四种策略会调用的接口 --------

class Context:
    """一个极小的上下文窗口。条目是 dict：id / text / constraint / needed。"""

    def __init__(self, entries=None):
        self.entries = list(entries or [])

    def total(self) -> int:
        """按字符数估算窗口占用，方便肉眼看出压缩效果。"""
        return sum(len(e["text"]) for e in self.entries)

    def tail(self, n: int) -> list[dict]:
        return self.entries[-n:]

    def dropped(self) -> list[dict]:
        """超出"保留最近 2 条"那部分。四种策略拿到的这个输入完全一样。"""
        return self.entries[:-2]

    def keep(self, last_n: list[dict]):
        self.entries = list(last_n)

    def keep_by(self, score):
        """按"还要不要用"重新挑一遍，不按新旧。"""
        self.entries = [e for e in self.entries if score(e)]

    def insert(self, index: int, entry: dict):
        self.entries.insert(index, entry)

    def summary_view(self) -> str:
        return "、".join(e["id"] for e in self.entries) or "（空）"


# ---- 四支策略共用的工具：摘要、限定条件、外置仓库、取回工具 ---------------

def constraints_of(entries: list[dict]) -> list[str]:
    """把限定条件从被丢掉的条目里拎出来，原样保留（20.5 规则一）。"""
    return [e["constraint"] for e in entries if e.get("constraint")]


def summarize(entries: list[dict], must_keep: list[str] | None = None) -> dict:
    """确定性的玩具摘要：保留失败记录 + 原样保留限定条件。

    真实系统里这一步是一次模型调用；这里用纯代码写死，便于观察输入输出。
    """
    must_keep = must_keep or []
    failed = [e["text"].rstrip("。") for e in entries
              if "此路不通" in e["text"] or "回滚" in e["text"]]
    parts = [f"【摘要】前 {len(entries)} 条已压缩"]
    if failed:
        parts.append("失败记录：" + "；".join(failed))
    if must_keep:
        parts.append("限定条件（原样保留）：" + "；".join(must_keep))
    return {"id": "摘要", "text": "。".join(parts) + "。", "needed": True}


def still_needed(entry: dict) -> bool:
    """淘汰策略的判据：只看这条以后还用不用得上。"""
    return bool(entry.get("needed"))


class Stash:
    """外置仓库：把整段原文搬出窗口，窗口外仍可按批次取回。"""

    def __init__(self):
        self.batches: list[list[dict]] = []

    def put(self, entries: list[dict]) -> int:
        self.batches.append(list(entries))
        return len(self.batches) - 1

    def get(self, k: int) -> list[dict]:
        return self.batches[k] if 0 <= k < len(self.batches) else []


TOOLS: dict[str, Callable] = {}


def register_tool(name, fn):
    """外置策略往工具清单里多挂一个"按地址取回"的把手。"""
    TOOLS[name] = fn


stash = Stash()


def compact(ctx, budget):
    """装配已经完成了，模型还没被叫。超预算就在这里收拾。"""
    if ctx.total() <= budget * THRESHOLD:
        return ctx                      # 没到线，什么都不做——压缩只发生在“要用”的那一刻

    dropped = ctx.dropped()             # 超出预算的这部分，四种策略拿到的输入完全一样

    if STRATEGY == "滑窗":
        ctx.keep(last_n=ctx.tail(2))    # 丢掉的部分：不要了
        return ctx

    if STRATEGY == "摘要":
        ctx.keep(last_n=ctx.tail(2))
        ctx.insert(0, summarize(dropped,
                                must_keep=constraints_of(dropped)))
        return ctx                      # 丢掉的部分：换一段交接说明顶替

    if STRATEGY == "淘汰":
        ctx.keep_by(score=still_needed) # 不看新旧，只看还要不要用
        return ctx                      # 丢掉的部分：也不另存——淘汰只决定扔谁，不决定放哪

    if STRATEGY == "外置":
        ctx.keep(last_n=ctx.tail(2))
        stash.put(dropped)              # 整段搬出窗口
        register_tool("取回第 k 轮", lambda k: stash.get(k))
        return ctx                      # 窗口里只多一个地址，正文一个字都没留


# ---- 演示 ---------------------------------------------------------------

def make_context() -> Context:
    """同一批经营条目：有任务原点、限定条件、失败尝试和当前进展。"""
    return Context([
        {"id": "轮1", "text": "用户：排查订单导出超时，目标是修好导出服务，不能停机。",
         "constraint": "不能停机", "needed": True},
        {"id": "轮2", "text": "观察：导出日志显示 SQL 查询耗时 42 秒，连接池被占满。",
         "needed": False},
        {"id": "轮3", "text": "用户：限定条件补充——不要改 /etc 下的配置。",
         "constraint": "不要改 /etc 下的配置", "needed": True},
        {"id": "轮4", "text": "尝试：给查询加缓存，命中率很低，问题还在。",
         "needed": False},
        {"id": "轮5", "text": "尝试：加重试导致下游并发过高，已回滚（此路不通）。",
         "needed": False},
        {"id": "轮6", "text": "观察：慢查询集中在 orders 表的全表扫描。",
         "needed": True},
        {"id": "轮7", "text": "下一步：给 orders.created_at 加索引，只改工作区代码。",
         "needed": True},
    ])


def run_strategy(name: str, budget: int):
    global STRATEGY
    STRATEGY = name
    ctx = make_context()
    before = ctx.total()
    entries_before = [e["id"] for e in ctx.entries]

    compact(ctx, budget)

    print(f"\n===== 策略：{name} =====")
    print(f"压缩前：总长 {before} / 预算 {budget}（阈值 {int(budget * THRESHOLD)}），"
          f"条目={entries_before}")
    print(f"压缩后：总长 {ctx.total()}，条目={ctx.summary_view()}，"
          f"条目数={len(ctx.entries)}")
    for e in ctx.entries:
        limit = 200 if e["id"] == "摘要" else 58
        text = e["text"] if len(e["text"]) <= limit else e["text"][:limit] + "…"
        print(f"  - {e['id']}：{text}")
    if name == "摘要":
        print("  → 限定条件被单独拎出来原样保留，没有交给摘要改写。")
    if name == "外置":
        print("  → 已注册的取回工具：", list(TOOLS))
        if "取回第 k 轮" in TOOLS:
            got = TOOLS["取回第 k 轮"](0)
            print(f"  → 调用 取回第 k 轮(0)，取回 {len(got)} 条："
                  f"{[e['id'] for e in got]}")
    if name == "淘汰":
        print("  → 淘汰分支没有使用 dropped，而是按 still_needed 在整格里重挑。")


def main():
    budget = 180
    print("玩具上下文：同一份 7 条记录，分别交给四种压缩策略处理。")
    for name in ("滑窗", "摘要", "淘汰", "外置"):
        run_strategy(name, budget)

    # 再演示一次"没到线不压缩"：窗口本来没用到 80% 就原样返回
    global STRATEGY
    STRATEGY = "滑窗"
    small = Context([{"id": "轮1", "text": "你好", "needed": True}])
    before = small.total()
    compact(small, budget)
    print(f"\n未到阈值（{before} <= {int(budget * THRESHOLD)}）：原样返回，条目={small.summary_view()}")


if __name__ == "__main__":
    main()