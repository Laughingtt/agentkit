# runnable: yes
# depends: 无（Python 3.10+ 标准库：json / tempfile / pathlib）
# usage: python code/part-4/session_tree_demo.py
#
# Ch20 20.6 的可运行版：会话与状态——可回放、可恢复、可分叉。
#
# 参考 Pi 的 session tree 思想：落盘是一份 append-only 的 JSONL，
# 每条记录带 id / parent / summary / raw。历史不是一条直线而是一棵树：
#   - 每一步只追加一行，原文逐字保留（可回放）
#   - 从任意节点顺着 parent 链就能重建历史（可恢复）
#   - 在同一个 parent 下再开一条新记录就是一条新分支（可分叉）
# 摘要和原文并排存在，是两样东西：摘要给机器读得快，原文给真相兜底。

from __future__ import annotations

import json
import tempfile
from pathlib import Path


class SessionTree:
    """一棵只有 parent 指针的会话树，落盘格式是每行一条 JSON（JSONL）。"""

    def __init__(self, path: Path):
        self.path = Path(path)
        self.nodes: dict[str, dict] = {}
        self.order: list[str] = []
        if self.path.exists():
            self.load()

    def load(self) -> None:
        """从 JSONL 逐行读回：每一行都是一条独立记录，不覆盖前面的行。"""
        self.nodes.clear()
        self.order.clear()
        with self.path.open(encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                rec = json.loads(line)
                self.nodes[rec["id"]] = rec
                self.order.append(rec["id"])

    def append(self, parent: str | None, step: str, summary: str,
               raw: str, node_id: str | None = None) -> str:
        """追加一个节点。parent 指向父节点；同一 parent 可以挂多个子节点（分叉）。"""
        if parent is not None and parent not in self.nodes:
            raise KeyError(f"父节点不存在：{parent}")
        if node_id is None:
            node_id = f"n{len(self.nodes) + 1:03d}"
        if node_id in self.nodes:
            raise ValueError(f"节点 id 已存在：{node_id}")
        rec = {
            "id": node_id,
            "parent": parent,
            "step": step,
            "summary": summary,
            "raw": raw,          # 逐字保存的原文：摘要只是它的降级版本
        }
        # 只追加、不重写：写进去的字节永不修改
        with self.path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
        self.nodes[node_id] = rec
        self.order.append(node_id)
        return node_id

    def children(self, node_id: str | None) -> list[str]:
        return [nid for nid in self.order if self.nodes[nid]["parent"] == node_id]

    def path_to(self, node_id: str) -> list[dict]:
        """恢复：从目标节点顺着 parent 一路往回走，再反过来得到根→节点的历史。"""
        if node_id not in self.nodes:
            raise KeyError(f"节点不存在：{node_id}")
        chain, cur, seen = [], node_id, set()
        while cur is not None:
            if cur in seen:
                raise ValueError("记录成环，JSONL 被写坏了")
            seen.add(cur)
            rec = self.nodes[cur]
            chain.append(rec)
            cur = rec["parent"]
        return list(reversed(chain))

    def recover(self, node_id: str) -> dict:
        """给一个节点，重建它能看到的全部原文 + 摘要（不依赖内存里的旧窗口）。"""
        chain = self.path_to(node_id)
        return {
            "node": node_id,
            "summaries": [r["summary"] for r in chain],
            "raw_history": [r["raw"] for r in chain],
            "raw_text": "\n".join(r["raw"] for r in chain),
        }

    def render_tree(self, node_id: str | None = None,
                    prefix: str = "") -> list[str]:
        """把树画成缩进文本，方便肉眼看见分叉。"""
        roots = self.children(node_id)
        lines = []
        for i, nid in enumerate(roots):
            last = i == len(roots) - 1
            rec = self.nodes[nid]
            branch = "└─ " if last else "├─ "
            lines.append(f"{prefix}{branch}{nid} [{rec['step']}] {rec['summary']}")
            child_prefix = prefix + ("   " if last else "│  ")
            lines.extend(self.render_tree(nid, child_prefix))
        return lines


def demo():
    with tempfile.TemporaryDirectory(prefix="session_tree_") as tmp:
        path = Path(tmp) / "session.jsonl"
        tree = SessionTree(path)

        print("===== 1. 只追加：把前 12 步落成 root 节点 =====")
        root_raw = (
            "第 3 轮 用户原话：修复期间不能停机，不能重启服务。\n"
            "第 7 轮 观察：解析器把合法输入误判为非法，问题出在过严的检查。\n"
            "第 12 轮 打点：改宽松后单测全过；下一步可以试两条思路。"
        )
        root = tree.append(
            None, "1..12",
            "定位到解析器过于严格，单测全过",
            root_raw, node_id="root",
        )
        print(f"追加 root（{root}）：摘要={tree.nodes[root]['summary']!r}，"
              f"原文长度={len(tree.nodes[root]['raw'])}")

        print("\n===== 2. 分支 A：改成宽松 + 跑测试 + 重启服务（然后崩了） =====")
        a1 = tree.append(
            root, "13..15",
            "改成宽松 + 跑测试 + 重启服务",
            "第 13 步 按 A 方案放宽检查。\n第 14 步 单测通过。\n第 15 步 重启服务。",
            node_id="c-001",
        )
        a2 = tree.append(
            a1, "16",
            "重启服务后进程崩溃",
            "第 16 步 重启命令返回错误：服务在重启中失去响应，会话崩溃。",
            node_id="c-001a",
        )
        prefix_bytes = path.read_text(encoding="utf-8")
        lines_before_fork = len(prefix_bytes.splitlines())
        print(f"分支 A 记录：{a1} -> {a2}；JSONL 现有 {lines_before_fork} 行")

        print("\n===== 3. 分叉：回到 root，另开分支 B（不重写历史） =====")
        b1 = tree.append(
            root, "13'..15'",
            "改用显式标志位，不重启",
            "第 13' 步 改用显式标志位，不改检查宽严。\n"
            "第 14' 步 单测通过。\n"
            "第 15' 步 没有重启服务，只重载配置。",
            node_id="c-002",
        )
        after_bytes = path.read_text(encoding="utf-8")
        print(f"分支 B 记录：{b1}（parent={root}）")
        print("历史文件仍是旧内容的完整前缀（append-only）：",
              after_bytes.startswith(prefix_bytes))
        print(f"JSONL 行数：{lines_before_fork} -> {len(after_bytes.splitlines())}")

        print("\n===== 4. 树形结构（parent 这一列就是分叉的全部） =====")
        print(f"└─ {root} [{tree.nodes[root]['step']}] {tree.nodes[root]['summary']}")
        for line in tree.render_tree(root):
            print("   " + line)

        print("\n===== 5. 摘要和原文并排保存：摘要短，原文逐字在 =====")
        print("root 摘要：", tree.nodes[root]["summary"])
        print("root 原文：")
        for line in tree.nodes[root]["raw"].splitlines():
            print("   " + line)

        print("\n===== 6. 恢复：从磁盘重新加载 JSONL，再重建分支 B 的历史 =====")
        reloaded = SessionTree(path)
        recovered = reloaded.recover(b1)
        print("恢复节点：", recovered["node"])
        print("路径上的摘要：", recovered["summaries"])
        print("原文里“不能停机”是否逐字保留：",
              "不能停机" in recovered["raw_text"])
        print("原文里“没有重启服务”是否保留：",
              "没有重启服务" in recovered["raw_text"])
        print("重建出的原文行数：", len(recovered["raw_text"].splitlines()))

        print("\n===== 7. 两条分支互不污染：各自恢复只看自己的祖先 =====")
        rec_a = reloaded.recover(a2)
        print("分支 A 恢复摘要链：", rec_a["summaries"])
        print("分支 B 恢复摘要链：", recovered["summaries"])
        print("分支 A 是否包含 B 的原文（显式标志位）：",
              "显式标志位" in rec_a["raw_text"])
        print("分支 B 是否包含 A 的原文（按 A 方案）：",
              "按 A 方案" in recovered["raw_text"])

        print("\n===== 8. JSONL 逐行可解析（查账：原文追加写、永不覆盖） =====")
        for i, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            rec = json.loads(line)
            print(f"  行{i}: id={rec['id']:6} parent={str(rec['parent']):6} "
                  f"step={rec['step']:8} summary={rec['summary']}")
        print(f"（临时文件位于临时目录，演示结束后自动清理：{path.name}）")


if __name__ == "__main__":
    demo()