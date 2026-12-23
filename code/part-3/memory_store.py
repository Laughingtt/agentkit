# runnable: yes
# depends: stdlib
# usage: python code/part-3/memory_store.py
# 说明：Ch13 配套示例——记忆的“写 / 读 / 忘”三段。
#       每条记忆带内容、重要度、写入时刻；重要度随时间衰减，
#       读的时候按“重要度 ÷ 距今时间”排序取前几条。
# 注：这是为“读完即懂”准备的最小实现，刻意省略来源字段、命中计数、容量上限
#     与定期合并；生产环境实现见 Part 4 Ch20。

import time


def write(store, content, importance=1.0, now=None):
    """写入一条记忆。importance 表示这件事有多值得记。"""
    store.append({
        "内容": content,
        "重要度": importance,
        "写入时刻": now if now is not None else time.time(),
    })
    return store


def score(item, now):
    """打分 = 重要度 ÷ 距今时间。分越高越优先被读出来。"""
    age = max(now - item["写入时刻"], 1.0)   # 防止刚写入就除以 0
    return item["重要度"] / age


def read(store, query, now=None, top_k=3):
    """检索：最小演示版用最简单的子串命中，真实系统用向量检索或知识图谱。"""
    now = now if now is not None else time.time()
    hits = [it for it in store if query in it["内容"]]
    # lambda 是一个临时小函数：给一条记忆，返回它的分数；reverse=True 表示分数高的排前面
    hits.sort(key=lambda it: score(it, now), reverse=True)
    return hits[:top_k]


def forget(store, now, threshold=1e-4):
    """遗忘：清掉打分低于阈值的老记忆，返回清理条数。

    注意：threshold=1e-4 就是 0.0001，只是配 time.time() 秒制时间戳的演示默认值，
    一条重要度 1.0 的记忆大约 2.8 小时后就会过不了线。真实系统要按自己的
    时间单位与容量策略重设它。
    """
    before = len(store)
    # store[:] = [...] 是原地替换列表内容：改的是同一个 store 列表，调用方也能看到变化
    store[:] = [it for it in store if score(it, now) >= threshold]
    return before - len(store)


def main() -> None:
    # 用固定时间戳而不是 time.time()，保证每次运行输出完全一致
    t0 = 1000.0
    store: list[dict] = []
    write(store, "用户偏好：用中文简洁回答", importance=5.0, now=t0)
    write(store, "项目会议：决定采用方案 A", importance=3.0, now=t0)
    write(store, "临时会议：改到周五", importance=1.0, now=t0)
    write(store, "旧会议纪要：上周结论", importance=1.0, now=t0 - 500)

    print("=" * 60)
    print("1) 写入 4 条记忆")
    for item in store:
        print(f"  [{item['重要度']:.1f}] {item['内容']} (写入时刻={item['写入时刻']:.0f})")

    query_time = t0 + 100
    hits = read(store, "会议", now=query_time, top_k=3)
    print(f"\n2) 在时刻 {query_time:.0f} 检索 '会议'（按 重要度 ÷ 距今时间 排序）")
    for item in hits:
        print(f"  分数={score(item, query_time):.5f}  {item['内容']}")
    assert len(hits) == 3
    assert hits[0]["内容"] == "项目会议：决定采用方案 A"

    forget_time = t0 + 20000
    removed = forget(store, now=forget_time, threshold=1e-4)
    print(f"\n3) 在时刻 {forget_time:.0f} 执行遗忘（阈值 1e-4）")
    print(f"  清理了 {removed} 条记忆，剩余 {len(store)} 条：")
    for item in store:
        print(f"  分数={score(item, forget_time):.6f}  {item['内容']}")
    assert removed == 2
    assert len(store) == 2

    print("\n结论：越重要、越新的记忆分数越高；时间拉长后低分记忆会被清理。")


if __name__ == "__main__":
    main()
