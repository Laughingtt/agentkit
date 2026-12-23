# runnable: yes
# depends: 无（Python 3.10+ 标准库：json / pathlib）
# usage: 由主循环、CLI 和测试导入使用
"""JSONL 会话树：只追加、可加载恢复、可分叉切换。

文件里每行是一条 JSON 记录，至少包含：
    {"id": "n0002", "parentId": "n0001", "type": "message", "data": {...}}

每条记录只有一个父指针 parentId，所以整份历史是一棵树而不是一条直线：
- 顺着 parentId 往回走，就能重建某条分支的完整历史（恢复）；
- 同一个父节点下可以挂多个子节点（分叉）；
- 原文始终保留在文件里，不做覆盖。
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

_DEFAULT_PARENT = object()
_ID_PATTERN = re.compile(r"^n(\d+)$")


class Session:
    """会话树。绑定 path 时，每次 append 都会立刻追加一行到 JSONL 文件。"""

    def __init__(self, path: str | Path | None = None, *, entry_id: str | None = None) -> None:
        self.path: Path | None = Path(path) if path is not None else None
        self.nodes: dict[str, dict[str, Any]] = {}
        self.order: list[str] = []
        self.current_id: str | None = None
        self._counter = 0
        self._persisted_ids: set[str] = set()
        if self.path is not None and self.path.exists():
            self._load_file(self.path, entry_id=entry_id)

    # ---- 保存、加载与恢复 ---------------------------------------------

    def _load_file(self, path: Path, *, entry_id: str | None = None) -> None:
        nodes: dict[str, dict[str, Any]] = {}
        order: list[str] = []
        with path.open(encoding="utf-8") as fh:
            for line_no, line in enumerate(fh, 1):
                line = line.strip()
                if not line:
                    continue
                try:
                    record = json.loads(line)
                except json.JSONDecodeError as exc:
                    raise ValueError(f"会话文件第 {line_no} 行不是合法 JSON：{exc}") from exc
                if not isinstance(record, dict):
                    raise ValueError(f"会话文件第 {line_no} 行不是 JSON 对象")
                missing = [
                    key for key in ("id", "parentId", "type", "data")
                    if key not in record
                ]
                if missing:
                    raise ValueError(
                        f"会话文件第 {line_no} 行缺少字段：{', '.join(missing)}"
                    )
                entry_id_loaded = record["id"]
                if not isinstance(entry_id_loaded, str) or not entry_id_loaded:
                    raise ValueError(f"会话文件第 {line_no} 行 id 不合法")
                if entry_id_loaded in nodes:
                    raise ValueError(f"会话文件第 {line_no} 行 id 重复：{entry_id_loaded}")
                parent = record["parentId"]
                if parent is not None and parent not in nodes:
                    raise ValueError(
                        f"会话文件第 {line_no} 行的父节点不存在：{parent}"
                    )
                if not isinstance(record.get("type"), str):
                    raise ValueError(f"会话文件第 {line_no} 行 type 必须是字符串")
                if not isinstance(record.get("data"), dict):
                    raise ValueError(f"会话文件第 {line_no} 行 data 必须是对象")
                nodes[entry_id_loaded] = record
                order.append(entry_id_loaded)

        self.nodes = nodes
        self.order = order
        self._persisted_ids = set(order)
        self._counter = self._max_numeric_id(order)
        if entry_id is not None:
            self._require_entry(entry_id)
            self.current_id = entry_id
        else:
            # 恢复时默认回到文件里最后追加的那条记录。
            self.current_id = order[-1] if order else None

    @staticmethod
    def _max_numeric_id(order: list[str]) -> int:
        best = 0
        for entry_id in order:
            match = _ID_PATTERN.match(entry_id)
            if match:
                best = max(best, int(match.group(1)))
        return max(best, len(order))

    @classmethod
    def load(cls, path: str | Path, *, entry_id: str | None = None) -> "Session":
        """从 JSONL 文件加载一个会话，可指定恢复到哪个节点。"""
        target = Path(path)
        if not target.exists():
            raise FileNotFoundError(f"会话文件不存在：{target}")
        return cls(target, entry_id=entry_id)

    @classmethod
    def open(cls, path: str | Path, *, entry_id: str | None = None) -> "Session":
        """``load`` 的别名，语义更直观。"""
        return cls.load(path, entry_id=entry_id)

    def reload(self, *, entry_id: str | None = None) -> "Session":
        """从当前绑定的文件重新读取，丢弃内存里的修改。"""
        if self.path is None:
            raise ValueError("这个会话还没有绑定文件路径")
        if not self.path.exists():
            raise FileNotFoundError(f"会话文件不存在：{self.path}")
        self._load_file(self.path, entry_id=entry_id)
        return self

    def save(self, path: str | Path | None = None) -> Path:
        """把会话写入 JSONL。绑定文件时 append 已实时落盘，这里通常只是确认。

        如果给了新的路径，或会话原先只在内存里，会把当前全部记录按顺序写成快照。
        """
        target = Path(path) if path is not None else self.path
        if target is None:
            raise ValueError("没有指定保存路径")
        target.parent.mkdir(parents=True, exist_ok=True)
        needs_write = (
            target != self.path
            or not target.exists()
            or any(entry_id not in self._persisted_ids for entry_id in self.order)
        )
        if needs_write:
            with target.open("w", encoding="utf-8") as fh:
                for entry_id in self.order:
                    fh.write(
                        json.dumps(self.nodes[entry_id], ensure_ascii=False) + "\n"
                    )
            self._persisted_ids = set(self.order)
        self.path = target
        return target

    # ---- 追加记录 -----------------------------------------------------

    def _next_id(self) -> str:
        while True:
            self._counter += 1
            candidate = f"n{self._counter:04d}"
            if candidate not in self.nodes:
                return candidate

    def append(
        self,
        entry_type: str,
        data: dict[str, Any] | None = None,
        *,
        parent_id: str | None | object = _DEFAULT_PARENT,
        entry_id: str | None = None,
    ) -> str:
        """追加一个节点。``parent_id`` 不传时接在当前节点后面，传 None 表示根节点。"""
        if not isinstance(entry_type, str) or not entry_type:
            raise ValueError("entry_type 必须是非空字符串")
        payload = {} if data is None else data
        if not isinstance(payload, dict):
            raise ValueError("data 必须是字典")
        if parent_id is _DEFAULT_PARENT:
            parent: str | None = self.current_id
        else:
            parent = parent_id  # type: ignore[assignment]
        if parent is not None:
            if not isinstance(parent, str) or parent not in self.nodes:
                raise KeyError(f"父节点不存在：{parent}")
        if entry_id is None:
            entry_id = self._next_id()
        else:
            if not isinstance(entry_id, str) or not entry_id:
                raise ValueError("entry_id 必须是非空字符串")
            if entry_id in self.nodes:
                raise ValueError(f"节点 id 已存在：{entry_id}")

        record = {
            "id": entry_id,
            "parentId": parent,
            "type": entry_type,
            "data": payload,
        }
        # 先确保能序列化，再改动内存状态，避免半写坏状态。
        encoded = json.dumps(record, ensure_ascii=False)
        self.nodes[entry_id] = record
        self.order.append(entry_id)
        self.current_id = entry_id
        if self.path is not None:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a", encoding="utf-8") as fh:
                fh.write(encoded + "\n")
            self._persisted_ids.add(entry_id)
        return entry_id

    def append_message(
        self,
        role: str,
        content: str,
        *,
        parent_id: str | None | object = _DEFAULT_PARENT,
        **fields: Any,
    ) -> str:
        """追加一条聊天消息，例如 user / assistant / tool。"""
        message: dict[str, Any] = {"role": role, "content": content}
        message.update({key: value for key, value in fields.items() if value is not None})
        return self.append("message", message, parent_id=parent_id)

    def add_message(
        self,
        message: dict[str, Any],
        *,
        parent_id: str | None | object = _DEFAULT_PARENT,
    ) -> str:
        """追加一条已经组装好的消息字典。"""
        if not isinstance(message, dict):
            raise ValueError("message 必须是字典")
        return self.append("message", dict(message), parent_id=parent_id)

    # ---- 恢复与分支 ---------------------------------------------------

    def _require_entry(self, entry_id: str) -> dict[str, Any]:
        if entry_id not in self.nodes:
            raise KeyError(f"节点不存在：{entry_id}")
        return self.nodes[entry_id]

    def path_to(self, entry_id: str | None = None) -> list[dict[str, Any]]:
        """返回从根节点到目标节点的记录列表。"""
        target = self.current_id if entry_id is None else entry_id
        if target is None:
            return []
        self._require_entry(target)
        chain: list[dict[str, Any]] = []
        seen: set[str] = set()
        cursor: str | None = target
        while cursor is not None:
            if cursor in seen:
                raise ValueError("会话记录成环，文件可能已损坏")
            seen.add(cursor)
            record = self.nodes[cursor]
            chain.append(record)
            cursor = record["parentId"]
        chain.reverse()
        return chain

    def messages(self, entry_id: str | None = None) -> list[dict[str, Any]]:
        """按顺序还原某条路径上的聊天消息（忽略 branch/meta 等辅助节点）。"""
        result: list[dict[str, Any]] = []
        for record in self.path_to(entry_id):
            if record["type"] == "message":
                result.append(dict(record["data"]))
        return result

    def resume(self, entry_id: str | None = None) -> list[dict[str, Any]]:
        """切到指定节点（默认当前节点）并返回该路径的消息，模拟恢复会话。"""
        if entry_id is not None:
            self._require_entry(entry_id)
            self.current_id = entry_id
        return self.messages()

    def children(self, entry_id: str | None | object = _DEFAULT_PARENT) -> list[str]:
        """返回某个节点的直接子节点；省略参数用当前节点，显式传 None 表示根节点。"""
        parent = self.current_id if entry_id is _DEFAULT_PARENT else entry_id
        if parent is not None:
            self._require_entry(parent)  # type: ignore[arg-type]
        return [
            node_id for node_id in self.order
            if self.nodes[node_id]["parentId"] == parent
        ]

    def leaf_of(self, entry_id: str) -> str:
        """从一个节点向下走到最新追加的叶子节点；切换分支时用来找到续写位置。"""
        self._require_entry(entry_id)
        cursor = entry_id
        seen: set[str] = set()
        while True:
            if cursor in seen:
                raise ValueError("会话记录成环")
            seen.add(cursor)
            kids = self.children(cursor)
            if not kids:
                return cursor
            cursor = kids[-1]

    def fork(self, name: str | None = None, *, from_id: str | None = None) -> str:
        """从某个节点开一个新分支节点，返回分支节点 id。"""
        parent = self.current_id if from_id is None else from_id
        if parent is not None:
            self._require_entry(parent)
        elif self.nodes:
            raise ValueError("会话已有节点时，from_id 不能为空")
        data = {"name": name} if name else {}
        return self.append("branch", data, parent_id=parent)

    def branches(self) -> dict[str, str]:
        """返回 ``分支名 -> 分支节点 id`` 的映射；重名时后建的生效。"""
        found: dict[str, str] = {}
        for node_id in self.order:
            record = self.nodes[node_id]
            if record["type"] == "branch":
                name = record["data"].get("name")
                if isinstance(name, str) and name:
                    found[name] = node_id
        return found

    def switch_to(self, entry_id: str) -> list[dict[str, Any]]:
        """把当前指针切到指定节点（不修改历史），返回该路径上的消息。"""
        self._require_entry(entry_id)
        self.current_id = entry_id
        return self.messages()

    def switch_branch(self, name_or_id: str) -> str:
        """切换分支：支持分支名，也支持分支节点 id；会落到该分支最新的叶子。"""
        branches = self.branches()
        if name_or_id in branches:
            marker = branches[name_or_id]
        elif name_or_id in self.nodes:
            marker = name_or_id
        else:
            raise KeyError(f"没有这个分支或节点：{name_or_id}")
        leaf = self.leaf_of(marker)
        self.current_id = leaf
        return leaf

    def tree_lines(self) -> list[str]:
        """生成便于肉眼查看分叉结构的文本树。"""
        lines: list[str] = []

        def walk(node_id: str, prefix: str, is_last: bool) -> None:
            record = self.nodes[node_id]
            label = record["type"]
            if record["type"] == "message":
                role = record["data"].get("role", "?")
                content = str(record["data"].get("content", ""))
                preview = " ".join(content.split())[:32]
                label = f"message {role}: {preview}"
            elif record["type"] == "branch" and record["data"].get("name"):
                label = f"branch {record['data']['name']}"
            connector = "└─ " if is_last else "├─ "
            lines.append(f"{prefix}{connector}{node_id} [{label}]")
            children = self.children(node_id)
            next_prefix = prefix + ("   " if is_last else "│  ")
            for index, child in enumerate(children):
                walk(child, next_prefix, index == len(children) - 1)

        roots = self.children(None)
        for index, root in enumerate(roots):
            walk(root, "", index == len(roots) - 1)
        return lines

    def render_tree(self) -> str:
        return "\n".join(self.tree_lines())

    def __len__(self) -> int:
        return len(self.nodes)


# 与“会话树”这个叫法对应的别名，方便教学时直接引用。
SessionTree = Session