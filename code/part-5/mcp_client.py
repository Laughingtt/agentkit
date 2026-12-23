# runnable: yes
# depends: 无（Python 3.10+ 标准库）；官方 SDK 对应 mcp>=2.0，本文件为等价最小实现
# usage: python code/part-5/mcp_client.py
#        若 127.0.0.1:3001 没有服务，会自动拉起同目录的 mcp_server.py --http，
#        流程结束后自动清理子进程；随后还会验证 stdio 与进程内两种连法。
#
# Ch27 27.4 的最小 MCP 客户端：发现 → 调用 → 处理结果。
#
# ⚠️ 默认环境未安装官方 SDK 2.x（mcp>=2.0），所以这里用纯标准库实现了等价的
#    Client / StdioServerParameters 形状：
#      - Client("http://127.0.0.1:3001/mcp")       Streamable HTTP 简版
#      - Client(StdioServerParameters(...))        拉起子进程走 stdio
#      - Client(mcp_server.mcp)                    进程内直连
#    三种连法对应官方 SDK 的 Client 三种参数类型；结果对象保持
#    content / structured_content / is_error 分工（27.4.3）。

import asyncio
import json
import subprocess
import sys
import time
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

SERVER_URL = "http://127.0.0.1:3001/mcp"
SERVER_SCRIPT = Path(__file__).with_name("mcp_server.py")
if str(SERVER_SCRIPT.parent) not in sys.path:
    sys.path.insert(0, str(SERVER_SCRIPT.parent))  # 保证 in_process() 能 import mcp_server


# ---- 与官方 SDK 同形的轻量结果对象 ----------------------------------------

@dataclass
class TextContent:
    type: str = "text"
    text: str = ""

    def __repr__(self) -> str:
        return self.text


@dataclass
class Tool:
    name: str
    description: str
    input_schema: dict = field(default_factory=dict)


@dataclass
class ListToolsResult:
    tools: list


@dataclass
class ToolCallResult:
    content: list
    structured_content: dict | None
    is_error: bool


@dataclass
class Resource:
    uri: str
    name: str = ""
    description: str = ""


@dataclass
class ListResourcesResult:
    resources: list


@dataclass
class ResourceContents:
    uri: str
    mime_type: str
    text: str


@dataclass
class ReadResourceResult:
    contents: list


@dataclass
class ResourceTemplate:
    uri_template: str
    name: str = ""
    description: str = ""


@dataclass
class ListResourceTemplatesResult:
    resource_templates: list


@dataclass
class PromptMessage:
    role: str
    content: TextContent


@dataclass
class GetPromptResult:
    messages: list


@dataclass
class StdioServerParameters:
    command: str
    args: list = field(default_factory=list)
    env: dict | None = None


class Client:
    """三种连法共用同一个异步接口：URL / StdioServerParameters / server 对象。"""

    def __init__(self, target):
        self.target = target
        self._mode = None
        self._proc = None
        self._next_id = 0

    async def __aenter__(self):
        if isinstance(self.target, str) and self.target.startswith("http"):
            self._mode = "http"
        elif isinstance(self.target, StdioServerParameters):
            self._mode = "stdio"
            cmd = [self.target.command, *self.target.args]
            self._proc = subprocess.Popen(
                cmd,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=sys.stderr,
                text=True,
                encoding="utf-8",
                bufsize=1,
            )
        elif hasattr(self.target, "handle"):
            self._mode = "memory"
        else:
            raise TypeError(f"不认识的 Client 目标：{type(self.target).__name__}")
        return self

    async def __aexit__(self, exc_type, exc, tb):
        if self._proc is not None:
            try:
                self._proc.stdin.close()
            except Exception:
                pass
            try:
                self._proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self._proc.terminate()
                try:
                    self._proc.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    self._proc.kill()
                    self._proc.wait()

    # ---- JSON-RPC 传输 ----

    def _new_id(self):
        self._next_id += 1
        return f"req-{self._next_id}"

    def _request(self, method: str, params: dict | None = None) -> dict:
        msg = {"jsonrpc": "2.0", "id": self._new_id(),
               "method": method, "params": params or {}}
        if self._mode == "memory":
            return self.target.handle(msg)
        if self._mode == "http":
            req = urllib.request.Request(
                self.target,
                data=json.dumps(msg, ensure_ascii=False).encode("utf-8"),
                headers={"Content-Type": "application/json",
                         "Accept": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=10) as resp:
                return json.loads(resp.read().decode("utf-8"))
        # stdio
        self._proc.stdin.write(json.dumps(msg, ensure_ascii=False) + "\n")
        self._proc.stdin.flush()
        line = self._proc.stdout.readline()
        if not line:
            raise RuntimeError("MCP 服务端没有回答就退出了")
        return json.loads(line)

    def _call(self, method: str, params: dict | None = None) -> dict:
        resp = self._request(method, params)
        if "error" in resp:
            err = resp["error"]
            raise RuntimeError(f"JSON-RPC error {err.get('code')}: {err.get('message')}")
        return resp.get("result", {})

    # ---- 客户端方法（名字与官方 SDK 一致）----

    async def list_tools(self) -> ListToolsResult:
        data = self._call("tools/list")
        return ListToolsResult(tools=[
            Tool(name=t["name"], description=t.get("description", ""),
                 input_schema=t.get("inputSchema", {}))
            for t in data.get("tools", [])
        ])

    async def call_tool(self, name: str, arguments: dict | None = None) -> ToolCallResult:
        """调用工具。失败不是异常，而是 is_error=True 的结果对象（27.4.2）。"""
        resp = self._request("tools/call",
                             {"name": name, "arguments": arguments or {}})
        if "error" in resp:
            err = resp["error"]
            return ToolCallResult(
                content=[TextContent(text=f"{err.get('code')}: {err.get('message')}")],
                structured_content=None,
                is_error=True,
            )
        result = resp.get("result", {})
        blocks = [TextContent(type=b.get("type", "text"), text=b.get("text", ""))
                  for b in result.get("content", [])]
        return ToolCallResult(
            content=blocks,
            structured_content=result.get("structuredContent"),
            is_error=bool(result.get("isError", False)),
        )

    async def list_resources(self) -> ListResourcesResult:
        data = self._call("resources/list")
        return ListResourcesResult(resources=[
            Resource(uri=r["uri"], name=r.get("name", ""),
                     description=r.get("description", ""))
            for r in data.get("resources", [])
        ])

    async def read_resource(self, uri: str) -> ReadResourceResult:
        data = self._call("resources/read", {"uri": uri})
        return ReadResourceResult(contents=[
            ResourceContents(uri=c.get("uri", uri),
                             mime_type=c.get("mimeType", "text/plain"),
                             text=c.get("text", ""))
            for c in data.get("contents", [])
        ])

    async def list_resource_templates(self) -> ListResourceTemplatesResult:
        data = self._call("resources/templates/list")
        return ListResourceTemplatesResult(resource_templates=[
            ResourceTemplate(uri_template=t["uriTemplate"],
                             name=t.get("name", ""),
                             description=t.get("description", ""))
            for t in data.get("resourceTemplates", [])
        ])

    async def get_prompt(self, name: str, arguments: dict | None = None) -> GetPromptResult:
        data = self._call("prompts/get",
                          {"name": name, "arguments": arguments or {}})
        return GetPromptResult(messages=[
            PromptMessage(
                role=m.get("role", "user"),
                content=TextContent(type=m.get("content", {}).get("type", "text"),
                                    text=m.get("content", {}).get("text", "")),
            )
            for m in data.get("messages", [])
        ])


def show_tool(tool) -> str:
    """把一份工具定义压成一行人能读的摘要——宿主登记工具时干的也是这件事。"""
    return f"{tool.name}：{tool.description or '(无说明)'} 入参={json.dumps(tool.input_schema, ensure_ascii=False)}"


async def run_demo(client) -> None:
    # 第一步：发现。这一步拿回来的每一项，就是宿主要塞进工具清单的东西。
    listed = await client.list_tools()
    for tool in listed.tools:
        print("·", show_tool(tool))

    # 第二步：调用。注意失败不是一个异常，而是一个结果对象——先看 is_error。
    created = await client.call_tool(
        "create_note", {"title": "读后感", "body": "这本书让我重看了三遍目录。"}
    )
    if created.is_error:
        # is_error 为真时 structured_content 可能是 None，务必先判它。
        print("工具内部报错：", created.content)
        return
    note_id = created.structured_content["result"]
    print("建好了：", note_id)

    # structured_content 是给代码读的：它已经是结构化对象，不用再解析字符串。
    # content 是给模型读的。两者都在时是有意重复一次，不是冗余。
    found = await client.call_tool("search_notes", {"keyword": "目录", "limit": 3})
    print("检索结果（给模型的那份）：", found.content)
    print("检索结果（给代码的那份）：", found.structured_content)

    # 调一个不存在的工具，同样不会抛异常，返回的是同形状的结果对象。
    missing = await client.call_tool("no_such_tool", {})
    print("不存在的工具，is_error =", missing.is_error)

    # 第三步：资源。应用主动读，不由模型点名——这是它和工具的真正差别。
    resources = await client.list_resources()
    print("登记的资源：", [str(r.uri) for r in resources.resources])
    body = await client.read_resource(f"notes://{note_id}/body")
    # contents 是一个列表，按类型收窄后再取 .text 或 .blob。
    print("正文第一行：", body.contents[0].text.splitlines()[0])

    # 带占位符的资源不在 list 里，而在模板列表里。
    templates = await client.list_resource_templates()
    print("资源模板：", [t.uri_template for t in templates.resource_templates])

    # 第四步：提示模板。人来挑，参数永远是字符串。
    prompt = await client.get_prompt("summarize", {"note_id": note_id})
    print("渲染出的第一句话：", prompt.messages[0].content.text[:20])


async def main() -> None:
    proc = ensure_server()
    try:
        if proc is not None:
            print("[客户端] 3001 端口没有 MCP 服务，自动拉起 mcp_server.py 子进程")
        # 传一个 URL 字符串，Client 就按 Streamable HTTP 连——这是你部署时用的那种。
        async with Client(SERVER_URL) as client:
            await run_demo(client)
    finally:
        if proc is not None:
            proc.terminate()
            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
            print("[客户端] 已清理自动拉起的 server 子进程")

    print("\n[附加] 另外两种连接方式：")
    await via_stdio()
    await in_process()


async def via_stdio() -> None:
    """本地 server 不必先起端口——直接让 SDK 把它当子进程拉起来，走 stdio。"""
    params = StdioServerParameters(
        command=sys.executable, args=["-u", str(SERVER_SCRIPT)])
    async with Client(params) as client:
        print("stdio 下的工具数：", len((await client.list_tools()).tools))


async def in_process() -> None:
    """测试专用：直接把 server 对象塞给 Client，不开进程、不占端口。"""
    from mcp_server import mcp

    async with Client(mcp) as client:
        print("进程内调用的结果：", (await client.call_tool("search_notes", {"keyword": "目录"})).content)


# ---- 自动拉起服务端（单命令可运行） --------------------------------------

def _http_alive() -> bool:
    try:
        msg = {"jsonrpc": "2.0", "id": "probe", "method": "server/discover",
               "params": {}}
        req = urllib.request.Request(
            SERVER_URL,
            data=json.dumps(msg).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=0.5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return data.get("jsonrpc") == "2.0"
    except Exception:
        return False


def ensure_server():
    if _http_alive():
        return None
    proc = subprocess.Popen(
        [sys.executable, str(SERVER_SCRIPT), "--http", "--port", "3001"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    deadline = time.time() + 5
    while time.time() < deadline:
        if _http_alive():
            return proc
        if proc.poll() is not None:
            raise RuntimeError("自动拉起的 mcp_server.py 提前退出")
        time.sleep(0.05)
    proc.terminate()
    raise RuntimeError("等待 mcp_server.py 启动超时")


if __name__ == "__main__":
    asyncio.run(main())