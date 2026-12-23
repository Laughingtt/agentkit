# runnable: yes
# depends: stdlib
# usage: python3 code/part-2/protocol_roles_demo.py
# 说明：Ch9 配套演示——纯本地打印协议角色与消息流，不联网：
#   1) MCP：Host 内的 Client ↔ Server，JSON-RPC 信封，initialize → tools/list → tools/call
#   2) A2A：Client Agent ↔ Remote Agent，Agent Card 发现 + Task 生命周期
#      submitted → working → input-required → working → completed；另有 canceled 分支
# 传输层用本地函数调用代替；为便于教学，MCP 用旧版 initialize 握手，
# A2A 用旧的 JSON-RPC 方法名（tasks/send、tasks/get）。现行规范已变化：
# MCP 2026-07-28 版移除 initialize、改用 server/discover；A2A v1.0 改走 HTTP。
# 实际实现请以 Part 4 Ch18 / Ch19 和当前协议规范为准。
import json
from copy import deepcopy

def show(title: str, obj: dict) -> None:
    print(f"\n--- {title} ---\n" + json.dumps(obj, ensure_ascii=False, indent=2))

# ============================ 一、MCP ============================
TOOLS = [
    {"name": "add", "description": "计算两个整数之和",
     "inputSchema": {"type": "object",
                     "properties": {"a": {"type": "integer"}, "b": {"type": "integer"}},
                     "required": ["a", "b"]}},
    {"name": "weather", "description": "查询城市天气（本地假数据）",
     "inputSchema": {"type": "object", "properties": {"city": {"type": "string"}},
                     "required": ["city"]}},
]
WEATHER = {"北京": "晴，12℃", "上海": "多云，15℃"}

def execute_tool(name: str, args: dict) -> tuple[dict | None, str | None]:
    if name == "add":
        a, b = args.get("a"), args.get("b")
        if not isinstance(a, int) or not isinstance(b, int): return None, "参数 a / b 必须是整数"
        return {"content": [{"type": "text", "text": f"{a} + {b} = {a + b}"}],
                "structuredContent": {"sum": a + b}, "isError": False}, None
    if name == "weather":
        city = args.get("city", "")
        if city not in WEATHER:
            return {"content": [{"type": "text", "text": f"没有 {city} 的数据"}], "isError": True}, None
        return {"content": [{"type": "text", "text": f"{city}：{WEATHER[city]}"}], "isError": False}, None
    return None, f"未知工具: {name}"

class ToyMCPServer:
    def handle(self, req: dict) -> dict:
        method, rid = req.get("method"), req.get("id")
        if method == "initialize":
            return {"jsonrpc": "2.0", "id": rid, "result": {
                "protocolVersion": "2025-06-18",
                "capabilities": {"tools": {"listChanged": False},
                                 "resources": {"subscribe": False},
                                 "prompts": {"listChanged": False}},
                "serverInfo": {"name": "agentkit-toy-mcp", "version": "0.1.0"}}}
        if method == "tools/list":
            return {"jsonrpc": "2.0", "id": rid, "result": {"tools": TOOLS}}
        if method == "tools/call":
            p = req.get("params", {})
            result, error = execute_tool(p.get("name", ""), p.get("arguments", {}))
            if error:
                return {"jsonrpc": "2.0", "id": rid,
                        "error": {"code": -32602, "message": error}}
            return {"jsonrpc": "2.0", "id": rid, "result": result}
        if method == "notifications/initialized":
            return {}  # 通知无 id，不需要响应
        return {"jsonrpc": "2.0", "id": rid,
                "error": {"code": -32601, "message": f"Method not found: {method}"}}

def run_mcp() -> None:
    print("=" * 70 + "\n一、MCP：Agent ↔ 工具/资源/提示词（纵向集成）\n"
          "角色：Host（宿主应用，内含 MCP Client） <--JSON-RPC--> MCP Server\n"
          "三大原语：tools / resources / prompts；本 demo 重点走 tools")
    print("=" * 70)
    server = ToyMCPServer()
    init_req = {"jsonrpc": "2.0", "id": 1, "method": "initialize",
                "params": {"protocolVersion": "2025-06-18", "capabilities": {},
                           "clientInfo": {"name": "toy-host", "version": "0.1"}}}
    show("1. Client -> Server: initialize 请求", init_req)
    init_resp = server.handle(init_req)
    show("   Server -> Client: initialize 响应", init_resp)
    assert "tools" in init_resp["result"]["capabilities"]
    note = {"jsonrpc": "2.0", "method": "notifications/initialized"}
    show("2. Client -> Server: initialized 通知（无 id，不期待响应）", note)
    list_req = {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}}
    show("3. Client -> Server: tools/list", list_req)
    list_resp = server.handle(list_req)
    show("   Server -> Client: 工具清单", list_resp)
    call_req = {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
                "params": {"name": "add", "arguments": {"a": 2, "b": 3}}}
    show("4. Client -> Server: tools/call（模型决定调用 add）", call_req)
    call_resp = server.handle(call_req)
    show("   Server -> Client: 工具结果", call_resp)
    assert call_resp["result"]["structuredContent"]["sum"] == 5
    bad_req = {"jsonrpc": "2.0", "id": 4, "method": "tools/call",
               "params": {"name": "teleport", "arguments": {}}}
    show("5. 错误分支：调用不存在的工具", bad_req)
    bad_resp = server.handle(bad_req)
    show("   Server -> Client: JSON-RPC error", bad_resp)
    assert "error" in bad_resp
    print("\nMCP 要点：请求带 id/method/params，响应按同一 id 返回 result 或 error；"
          "\n          stdio / Streamable HTTP 只是传输方式，信封格式不变。")

# ============================ 二、A2A ============================
AGENT_CARD = {
    "name": "旅行规划 Agent", "description": "根据目的地与天数生成逐日行程",
    "version": "1.0.0", "url": "local://trip-agent",
    "capabilities": {"streaming": True, "pushNotifications": False},
    "defaultInputModes": ["text/plain"], "defaultOutputModes": ["text/plain"],
    "skills": [{"id": "plan-trip", "name": "行程规划",
                "description": "输入目的地和天数，输出逐日行程安排"}],
}
ALLOWED_TRANSITIONS = {
    "submitted": {"working", "canceled", "failed"},
    "working": {"input-required", "completed", "canceled", "failed"},
    "input-required": {"working", "canceled", "failed"},
    "completed": set(), "failed": set(), "canceled": set(),
}

def transition(task: dict, new_state: str, message: dict | None = None) -> None:
    old_state = task["status"]["state"]
    if new_state not in ALLOWED_TRANSITIONS[old_state]:
        raise ValueError(f"非法状态迁移: {old_state} -> {new_state}")
    task["status"] = {"state": new_state}
    if message is not None: task["status"]["message"] = message
    text = message["parts"][0]["text"] if message else ""
    print(f"    [Task {task['id']}] {old_state:<14} -> {new_state}"
          + (f" | {text}" if text else ""))

class ToyA2AServer:
    """玩具 A2A 远程 Agent：管理 Task 状态与产物。"""
    def __init__(self) -> None: self.tasks: dict[str, dict] = {}
    def send(self, request: dict) -> dict:
        params = request.get("params", {})
        task_id = params.get("taskId")
        message, req_id = params.get("message", {}), request.get("id")
        if task_id not in self.tasks:
            task = {"id": task_id, "contextId": "ctx-1", "status": {"state": "submitted"},
                    "history": [message], "artifacts": []}
            self.tasks[task_id] = task
            print(f"    [Task {task_id}] 创建任务，状态 submitted")
            transition(task, "working",
                       {"role": "agent", "parts": [{"type": "text", "text": "正在分析目的地与天数…"}]})
            transition(task, "input-required",
                       {"role": "agent", "parts": [{"type": "text", "text": "请问几个人出行？"}]})
            return {"jsonrpc": "2.0", "id": req_id, "result": deepcopy(task)}
        task = self.tasks[task_id]
        task["history"].append(message)
        transition(task, "working",
                   {"role": "agent", "parts": [{"type": "text", "text": "收到补充信息，开始生成行程…"}]})
        task["artifacts"].append({
            "artifactId": "artifact-001", "name": "北京两日游行程",
            "parts": [{"type": "text",
                       "text": "Day1 故宫—天安门；Day2 颐和园—返程（2 人版）"}]})
        transition(task, "completed",
                   {"role": "agent", "parts": [{"type": "text", "text": "行程已生成。"}]})
        return {"jsonrpc": "2.0", "id": req_id, "result": deepcopy(task)}
    def get(self, request: dict) -> dict:
        task = self.tasks.get(request.get("params", {}).get("taskId"))
        if task is None:
            return {"jsonrpc": "2.0", "id": request.get("id"), "error": {"code": -32001, "message": "Task not found"}}
        return {"jsonrpc": "2.0", "id": request.get("id"), "result": deepcopy(task)}
    def cancel(self, request: dict) -> dict:
        task = self.tasks.get(request.get("params", {}).get("taskId"))
        if task is None:
            return {"jsonrpc": "2.0", "id": request.get("id"), "error": {"code": -32001, "message": "Task not found"}}
        transition(task, "canceled",
                   {"role": "agent", "parts": [{"type": "text", "text": "已按请求取消任务"}]})
        return {"jsonrpc": "2.0", "id": request.get("id"), "result": deepcopy(task)}

def run_a2a() -> None:
    print("\n" + "=" * 70 + "\n二、A2A：Agent ↔ Agent（横向协作）\n"
          "角色：Client Agent（发起任务） <--JSON-RPC--> Remote Agent（执行任务）\n"
          "先发现 Agent Card，再围绕 Task（状态 + 消息 + 产物）协作")
    print("=" * 70)
    show("1. 发现：远端 Agent 发布 Agent Card（技能/能力清单）", AGENT_CARD)
    server = ToyA2AServer()
    send_req = {"jsonrpc": "2.0", "id": "a2a-1", "method": "tasks/send",
                "params": {"taskId": "task-001",
                           "message": {"role": "user", "messageId": "msg-1",
                                       "parts": [{"type": "text", "text": "帮我规划北京两日游"}]}}}
    show("2. Client -> Server: tasks/send（第一次）", send_req)
    print("  服务端状态迁移：")
    resp1 = server.send(send_req)
    show("   Server -> Client: 任务停在 input-required，等待补充", resp1)
    assert resp1["result"]["status"]["state"] == "input-required"
    reply_req = {"jsonrpc": "2.0", "id": "a2a-2", "method": "tasks/send",
                 "params": {"taskId": "task-001",
                            "message": {"role": "user", "messageId": "msg-2",
                                        "parts": [{"type": "text", "text": "2 个人，预算 1500 元"}]}}}
    show("3. Client -> Server: 同一 taskId 补充信息，继续任务", reply_req)
    print("  服务端状态迁移：")
    resp2 = server.send(reply_req)
    show("   Server -> Client: completed + Artifact", resp2)
    assert resp2["result"]["status"]["state"] == "completed"
    assert resp2["result"]["artifacts"][0]["artifactId"] == "artifact-001"
    get_req = {"jsonrpc": "2.0", "id": "a2a-3", "method": "tasks/get",
               "params": {"taskId": "task-001"}}
    show("4. Client -> Server: tasks/get 拉取任务结果", get_req)
    show("   Server -> Client: 完整 Task", server.get(get_req))
    server.tasks["task-002"] = {"id": "task-002", "contextId": "ctx-2",
                                "status": {"state": "working"}, "history": [], "artifacts": []}
    print("\n5. 取消分支：另一个任务正在 working，客户端发 tasks/cancel")
    cancel_resp = server.cancel({"jsonrpc": "2.0", "id": "a2a-4", "method": "tasks/cancel",
                                 "params": {"taskId": "task-002"}})
    show("   Server -> Client: canceled", cancel_resp)
    assert cancel_resp["result"]["status"]["state"] == "canceled"
    print("\nA2A Task 状态机：submitted -> working -> (input-required -> working) -> completed")
    print("                  进行中可转 failed / canceled；终态不再变化。")
    print("\n对比总结：MCP 是“Agent 向下连工具/数据”，A2A 是“Agent 之间横向分工”；"
          "\n          两者都用 JSON-RPC 信封，远程 Agent 内部可以继续用 MCP 调工具。")

def main() -> None:
    print("说明：本 demo 纯本地打印消息流，不启动网络端口；为教学方便，MCP 用旧版 initialize 握手，A2A 用旧的 JSON-RPC 方法名（现行规范见 Part 4 Ch18/Ch19）。")
    run_mcp()
    run_a2a()
if __name__ == "__main__":
    main()
