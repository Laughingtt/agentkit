# runnable: yes
# depends: 无（Python 3.10+ 标准库）；官方 SDK 对应 mcp>=2.0，本文件为等价最小实现
# usage: python code/part-5/mcp_server.py
#        或：python code/part-5/mcp_server.py --http --port 3001
#        一键完整演示（客户端自动拉起 server）：python code/part-5/mcp_client.py
#
# Ch27 27.3 的最小 MCP 服务端：一次写齐三种活跃原语（tools / resources / prompts）。
#
# ⚠️ 默认运行环境没有安装官方 Python SDK 2.x（mcp>=2.0），因此本文件用纯标准库
#    实现了 MCP-like JSON-RPC 最小等价 demo。它保留官方 SDK 2.x 的写法与概念：
#      from mcp.server import MCPServer          -> 本文件内的 MCPServer
#      @mcp.tool / @mcp.resource / @mcp.prompt   -> 同名装饰器
#      ToolAnnotations / UserMessage / AssistantMessage / Message
#    装饰器下面的函数体与官方 SDK 版本逐字一致；差别只在底层传输与 JSON-RPC 分派：
#    这里手写 stdio 与简化的 Streamable HTTP（POST /mcp，无会话头，符合 2026-07-28）。
#    装好官方 SDK 后换成 `from mcp.server import MCPServer` 等导入即可。
#
# 最小服务端只做：工具（模型决定调）、资源（应用决定读）、提示模板（人决定用）。

from __future__ import annotations

import inspect
import json
import re
import sys
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any, Callable

PROTOCOL_VERSION = "2026-07-28"


# ---- 与官方 SDK 2.x 同名的轻量类型与装饰器外壳 -----------------------------

@dataclass
class ToolAnnotations:
    read_only_hint: bool | None = None
    open_world_hint: bool | None = None
    idempotent_hint: bool | None = None


@dataclass
class TextContent:
    type: str
    text: str

    def __repr__(self) -> str:
        return self.text


class Message:
    def __init__(self, role: str, text: str):
        self.role = role
        self.content = TextContent("text", text)


class UserMessage(Message):
    def __init__(self, text: str):
        super().__init__("user", text)


class AssistantMessage(Message):
    def __init__(self, text: str):
        super().__init__("assistant", text)


def _json_type(annotation: Any) -> str:
    if annotation in (int, "int"):
        return "integer"
    if annotation in (float, "float"):
        return "number"
    if annotation in (bool, "bool"):
        return "boolean"
    return "string"


def _schema_from_func(fn: Callable) -> dict:
    """从类型注解推出一份最小的 JSON Schema（官方 SDK 自动做的那件事）。"""
    props, required = {}, []
    for name, param in inspect.signature(fn).parameters.items():
        prop = {"type": _json_type(param.annotation)}
        if param.default is not inspect.Parameter.empty:
            prop["default"] = param.default
        else:
            required.append(name)
        props[name] = prop
    return {"type": "object", "properties": props, "required": required}


class MCPServer:
    """极简 MCPServer：登记三种原语，处理 JSON-RPC，再通过 stdio / HTTP 暴露。"""

    def __init__(self, name: str, version: str = "0.1.0",
                 instructions: str = ""):
        self.name = name
        self.version = version
        self.instructions = instructions
        self._tools: dict[str, dict] = {}
        self._resources: dict[str, dict] = {}
        self._resource_templates: list[tuple[str, re.Pattern, dict]] = []
        self._prompts: dict[str, dict] = {}

    # ---- 三个装饰器 ----

    def tool(self, name: str | None = None, title: str | None = None,
             annotations: ToolAnnotations | None = None):
        def decorator(fn):
            tool_name = name or fn.__name__
            self._tools[tool_name] = {
                "name": tool_name,
                "title": title or tool_name,
                "description": inspect.getdoc(fn) or "",
                "inputSchema": _schema_from_func(fn),
                "annotations": annotations,
                "fn": fn,
            }
            return fn
        return decorator

    def resource(self, uri: str, mime_type: str | None = None):
        def decorator(fn):
            placeholders = re.findall(r"\{([^}]+)\}", uri)
            params = list(inspect.signature(fn).parameters)
            if set(placeholders) != set(params):
                raise ValueError(
                    f"资源 URI {uri!r} 的占位符 {placeholders} 与函数参数 {params} 不同名")
            info = {
                "uri": uri,
                "name": fn.__name__,
                "description": inspect.getdoc(fn) or "",
                "mime_type": mime_type,
                "fn": fn,
            }
            if placeholders:
                parts = re.split(r"(\{[^}]+\})", uri)
                pattern = "^" + "".join(
                    f"(?P<{p[1:-1]}>[^/]+)" if p.startswith("{") else re.escape(p)
                    for p in parts
                ) + "$"
                self._resource_templates.append((uri, re.compile(pattern), info))
            else:
                self._resources[uri] = info
            return fn
        return decorator

    def prompt(self, name: str | None = None, title: str | None = None):
        def decorator(fn):
            prompt_name = name or fn.__name__
            params = list(inspect.signature(fn).parameters)
            self._prompts[prompt_name] = {
                "name": prompt_name,
                "title": title or prompt_name,
                "description": inspect.getdoc(fn) or "",
                "arguments": [{"name": p, "required": True} for p in params],
                "fn": fn,
            }
            return fn
        return decorator

    # ---- JSON-RPC 分派 ----

    @staticmethod
    def _ok(rid, result):
        return {"jsonrpc": "2.0", "id": rid, "result": result}

    @staticmethod
    def _err(rid, code, message):
        return {"jsonrpc": "2.0", "id": rid,
                "error": {"code": code, "message": message}}

    def handle(self, req: dict) -> dict:
        method = req.get("method", "")
        params = req.get("params", {}) or {}
        rid = req.get("id")

        if method == "server/discover":
            return self._ok(rid, {
                "resultType": "complete",
                "supportedVersions": [PROTOCOL_VERSION],
                "capabilities": {"tools": {}, "resources": {}, "prompts": {}},
                "_meta": {"io.modelcontextprotocol/serverInfo":
                          {"name": self.name, "version": self.version}},
                "instructions": self.instructions,
            })

        if method == "tools/list":
            tools = []
            for t in self._tools.values():
                item = {"name": t["name"], "title": t["title"],
                        "description": t["description"],
                        "inputSchema": t["inputSchema"]}
                if t["annotations"] is not None:
                    a = t["annotations"]
                    item["annotations"] = {
                        "readOnlyHint": a.read_only_hint,
                        "openWorldHint": a.open_world_hint,
                        "idempotentHint": a.idempotent_hint,
                    }
                tools.append(item)
            return self._ok(rid, {"resultType": "complete", "tools": tools})

        if method == "tools/call":
            name = params.get("name", "")
            arguments = params.get("arguments", {}) or {}
            tool = self._tools.get(name)
            if tool is None:
                return self._err(rid, -32601, f"没有这个工具：{name}")
            try:
                raw = tool["fn"](**arguments)
            except Exception as exc:
                # 工具内部报错：先判 is_error 再碰 structured_content（27.4.2）
                return self._ok(rid, {
                    "content": [{"type": "text",
                                 "text": f"{type(exc).__name__}: {exc}"}],
                    "structuredContent": None,
                    "isError": True,
                })
            if isinstance(raw, dict):
                text = json.dumps(raw, ensure_ascii=False)
                structured = raw
            elif isinstance(raw, list):
                text = json.dumps(raw, ensure_ascii=False)
                structured = {"result": raw}
            else:
                text = str(raw)
                structured = {"result": raw}
            return self._ok(rid, {
                "content": [{"type": "text", "text": text}],
                "structuredContent": structured,
                "isError": False,
            })

        if method == "resources/list":
            resources = [{ "uri": uri, "name": info["name"],
                          "description": info["description"],
                          "mimeType": info["mime_type"] or "text/plain"}
                         for uri, info in self._resources.items()]
            return self._ok(rid, {"resultType": "complete", "resources": resources})

        if method == "resources/templates/list":
            templates = [{
                "uriTemplate": uri,
                "name": info["name"],
                "description": info["description"],
                "mimeType": info["mime_type"] or "text/plain",
            } for uri, _pattern, info in self._resource_templates]
            return self._ok(rid, {"resultType": "complete",
                                  "resourceTemplates": templates})

        if method == "resources/read":
            uri = params.get("uri", "")
            info = self._resources.get(uri)
            captured = {}
            if info is None:
                for _template, pattern, tinfo in self._resource_templates:
                    m = pattern.match(uri)
                    if m:
                        info, captured = tinfo, m.groupdict()
                        break
            if info is None:
                return self._err(rid, -32001, f"没有这个资源：{uri}")
            try:
                raw = info["fn"](**captured)
            except Exception as exc:
                return self._err(rid, -32001, f"读取资源失败：{exc}")
            mime = info["mime_type"]
            if isinstance(raw, (dict, list)):
                text = json.dumps(raw, ensure_ascii=False)
                mime = mime or "application/json"
            else:
                text = str(raw)
                mime = mime or "text/plain"
            return self._ok(rid, {"contents": [
                {"uri": uri, "mimeType": mime, "text": text}]})

        if method == "prompts/list":
            prompts = [{
                "name": p["name"], "title": p["title"],
                "description": p["description"], "arguments": p["arguments"],
            } for p in self._prompts.values()]
            return self._ok(rid, {"resultType": "complete", "prompts": prompts})

        if method == "prompts/get":
            name = params.get("name", "")
            arguments = params.get("arguments", {}) or {}
            prompt = self._prompts.get(name)
            if prompt is None:
                return self._err(rid, -32601, f"没有这个提示模板：{name}")
            try:
                raw = prompt["fn"](**arguments)
            except Exception as exc:
                return self._err(rid, -32601, f"渲染提示模板失败：{exc}")
            if isinstance(raw, str):
                raw = [Message("user", raw)]
            messages = [{"role": m.role,
                         "content": {"type": "text", "text": m.content.text}}
                        for m in raw]
            return self._ok(rid, {"description": prompt["description"],
                                  "messages": messages})

        return self._err(rid, -32601, f"未实现的方法：{method}")

    # ---- 传输：stdio 或简化的 Streamable HTTP ----

    def run(self, transport: str = "stdio", host: str = "127.0.0.1",
            port: int = 3001, streamable_http_path: str = "/mcp",
            **kwargs) -> None:
        if transport == "stdio":
            if sys.stdin.isatty():
                print("这是 MCP stdio server；通常由 mcp_client.py 作为子进程拉起。",
                      file=sys.stderr)
                return
            processed = 0
            for line in sys.stdin:
                line = line.strip()
                if not line:
                    continue
                try:
                    req = json.loads(line)
                except json.JSONDecodeError:
                    resp = {"jsonrpc": "2.0", "id": None,
                            "error": {"code": -32700, "message": "不是合法的 JSON"}}
                else:
                    processed += 1
                    resp = self.handle(req)
                sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
                sys.stdout.flush()
            if processed == 0:
                demo = self.handle({"jsonrpc": "2.0", "id": "demo-1",
                                    "method": "tools/list", "params": {}})
                print("[直接运行] 未收到 stdin 请求；下面是一次内置 tools/list 的响应：")
                print(json.dumps(demo, ensure_ascii=False, indent=2))
            return

        if transport in ("streamable-http", "http"):
            server = self

            class Handler(BaseHTTPRequestHandler):
                def log_message(self, fmt, *args):
                    pass  # 不污染客户端输出

                def _send(self, code: int, body: dict):
                    raw = json.dumps(body, ensure_ascii=False).encode("utf-8")
                    self.send_response(code)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(raw)))
                    self.end_headers()
                    self.wfile.write(raw)

                def do_POST(self):
                    if self.path.split("?")[0] != streamable_http_path:
                        self._send(404, {"error": "no such path"})
                        return
                    length = int(self.headers.get("Content-Length", "0"))
                    try:
                        req = json.loads(self.rfile.read(length) or b"{}")
                    except json.JSONDecodeError:
                        self._send(400, {"error": "invalid json"})
                        return
                    self._send(200, server.handle(req))

                def do_GET(self):
                    self._send(405, {"error": "use POST /mcp"})

            print(f"MCP-like 服务端（Streamable HTTP 简版）："
                  f"http://{host}:{port}{streamable_http_path}", flush=True)
            HTTPServer((host, port), Handler).serve_forever()
            return

        raise ValueError(f"未知传输：{transport}")


# ============================================================
# 以下是 27.3 的服务端正文：与原文件保持一致，只换了底层 SDK 外壳
# ============================================================

# 构造函数只回答"我是什么"：名字、版本、给客户端看的一句话说明。
# 端口、路径这些"怎么被访问"的东西属于 run()，写在这里会直接 TypeError。
mcp = MCPServer(
    "读书笔记库",
    version="1.0.0",
    instructions="一个演示用的笔记库。改动写操作前请先问人。",
)

# ---- 记忆体。真实系统该落库，这里用模块级字典凑一个最小可读版本 ----
NOTES: dict[str, dict[str, str]] = {}


def _next_id() -> str:
    return f"n{len(NOTES) + 1:03d}"


# ============================================================
# 原语一：tools —— 模型决定要不要调
# 名字取自函数名，描述取自 docstring，入参 schema 由类型注解推出。
# annotations 是给客户端的"行为提示"，不是安全保证：
# 提示可以被无视，权限判定发生在宿主侧（见 Part 4 Ch21）。
# ============================================================


@mcp.tool(
    title="检索笔记",
    annotations=ToolAnnotations(read_only_hint=True, open_world_hint=False),
)
def search_notes(keyword: str, limit: int = 5) -> str:
    """在笔记里按关键词检索，返回最多 limit 条的标题与 id。"""
    hits = [
        f"{nid}\t{note['title']}"
        for nid, note in NOTES.items()
        if keyword in note["title"] or keyword in note["body"]
    ]
    return "\n".join(hits[:limit]) or "没有命中"


@mcp.tool(
    title="新建笔记",
    annotations=ToolAnnotations(read_only_hint=False, idempotent_hint=False),
)
def create_note(title: str, body: str) -> str:
    """新建一条笔记，返回它的 id。"""
    note_id = _next_id()
    NOTES[note_id] = {"title": title, "body": body}
    return note_id


@mcp.tool()
def delete_note(note_id: str) -> str:
    """按 id 删除一条笔记，返回 deleted 或 not found。"""
    return "deleted" if NOTES.pop(note_id, None) else "not found"


# ============================================================
# 原语二：resources —— 应用决定端哪一份上来
# URI 是地址，返回值是内容，docstring 是简介。
# 关键一条：列表阶段不会执行你的函数，只有真的去读那个 URI 才执行。
# 所以你可以登记一千条资源，只有被人打开过的那几条会付出代价。
# ============================================================


@mcp.resource("notes://index")
def note_index() -> str:
    """当前所有笔记的清单，一行一条：id + 标题。"""
    return "\n".join(f"{nid}\t{note['title']}" for nid, note in NOTES.items()) or "（空）"


@mcp.resource("notes://{note_id}/body")
def note_body(note_id: str) -> str:
    """一条笔记的正文。URI 里的 {note_id} 必须和函数参数同名，否则导入即报错。"""
    note = NOTES.get(note_id)
    if note is None:
        raise ValueError(f"没有这条笔记：{note_id}")
    return note["body"]


@mcp.resource("notes://stats", mime_type="application/json")
def note_stats() -> dict[str, int]:
    """笔记条数。返回 dict 时序列化成 JSON 文本，mime_type 要自己声明。"""
    return {"count": len(NOTES)}


# ============================================================
# 原语三：prompts —— 人决定用不用
# 返回 str 就变成一条 user message；返回消息列表可以铺一段多轮对话的开头。
# get_prompt 的参数永远是 str -> str，所以这里的设计成"选哪个 id"。
# ============================================================


@mcp.prompt(title="两分钟读完一篇笔记")
def summarize(note_id: str) -> list[Message]:
    """生成一段"请把这篇笔记讲给我听"的多轮对话。"""
    note = NOTES.get(note_id, {"title": "（未命名）", "body": ""})
    return [
        UserMessage(f"先通读这篇《{note['title']}》，然后准备一段口头讲解。\n\n{note['body']}"),
        AssistantMessage("读完了，我准备好了。"),
        UserMessage("请讲一遍，控制在 120 字以内，不要罗列原文。"),
    ]


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Ch27 最小 MCP-like 服务端")
    parser.add_argument("--http", action="store_true",
                        help="用简化 Streamable HTTP 启动（默认 stdio）")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=3001)
    args = parser.parse_args()
    # 不写参数就是 stdio：宿主把这个文件当子进程拉起，stdin/stdout 就是线路。
    # 想上端口就换成：
    #     mcp.run(transport="streamable-http", port=3001)
    # 客户端随后连 http://127.0.0.1:3001/mcp（默认路径就是 /mcp）。
    if args.http:
        mcp.run(transport="streamable-http", host=args.host, port=args.port)
    else:
        mcp.run()