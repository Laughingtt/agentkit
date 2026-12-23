# runnable: yes
# depends: 无（Python 3.10+ 标准库：json / urllib / subprocess / pathlib）
# usage: python code/part-5/a2a_client.py
#        若 127.0.0.1:9100 没有服务，会自动拉起同目录的 a2a_server.py，
#        流程结束后自动清理子进程；已有服务则直接复用。
#
# 最小 A2A 客户端：发现 → 派活 → 轮询 → 取成果。
# 协议依据：A2A v1.0。验证 JSON-RPC SendMessage / GetTask 流程。

import json
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

BASE = "http://127.0.0.1:9100"
CARD_URL = f"{BASE}/.well-known/agent-card.json"
RPC_URL = f"{BASE}/message:send"
SERVER_SCRIPT = Path(__file__).with_name("a2a_server.py")


def _post(payload: dict) -> dict:
    """发一条 JSON-RPC 请求。id 是配对用的，没有它就分不清哪条回复是谁的。"""
    req = urllib.request.Request(
        RPC_URL,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json", "A2A-Version": "1.0"},
    )
    with urllib.request.urlopen(req, timeout=10) as resp:
        return json.loads(resp.read().decode("utf-8"))


def discover() -> dict:
    """第一步：拿域名换一份自述页。地址是规范定死的，所以这一步零配置。"""
    with urllib.request.urlopen(CARD_URL, timeout=10) as resp:
        return json.loads(resp.read().decode("utf-8"))


def pick_skill(card: dict, wanted: str) -> dict:
    """第二步：从自述页里挑一项技能。挑错了对方会当场拒绝，这比调错了再报错省事。"""
    for skill in card.get("skills", []):
        if skill["id"] == wanted:
            return skill
    raise SystemExit(f"对方没有这项技能：{wanted}")


def text_message(text: str, task_id: str | None = None) -> dict:
    """把一句话装成 A2A 的 message。taskId 有没有，决定这是开新单还是接上一单。"""
    msg = {"role": "ROLE_USER", "parts": [{"text": text}], "messageId": str(time.time_ns())}
    if task_id:
        msg["taskId"] = task_id
    return msg


def _server_alive() -> bool:
    try:
        with urllib.request.urlopen(CARD_URL, timeout=0.5):
            return True
    except Exception:
        return False


def ensure_server():
    """9100 端口没有服务就自动起一个子进程；返回需要清理的进程（或 None）。"""
    if _server_alive():
        return None
    print("[客户端] 9100 端口没有服务，自动拉起 a2a_server.py 子进程")
    proc = subprocess.Popen(
        [sys.executable, str(SERVER_SCRIPT)],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    deadline = time.time() + 5
    while time.time() < deadline:
        if _server_alive():
            return proc
        if proc.poll() is not None:
            raise RuntimeError("自动拉起的 a2a_server.py 提前退出")
        time.sleep(0.05)
    proc.terminate()
    raise RuntimeError("等待 a2a_server.py 启动超时")


def run_flow() -> None:
    card = discover()
    print(f"找到 {card['name']}（{card['version']}）：{card['description']}")
    skill = pick_skill(card, "itinerary")
    print(f"选中技能：{skill['name']} —— {skill['description']}")

    # 第三步：派活。不带 taskId = 开新单。
    reply = _post(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "SendMessage",
            "params": {"message": text_message("帮我把下周的行程排一下")},
        }
    )
    if "error" in reply:
        raise RuntimeError(f"SendMessage 失败：{reply['error']}")
    task = reply["result"]["task"]
    task_id = task["id"]
    # task_id 是随机 UUID，协议里用于后续接话；演示输出不打印它，保持确定性
    print(f"任务已创建，当前状态：{task['status']['state']}")

    # 第四步：轮询。A2A 允许任务停在 input-required 上等任意久，
    # 所以客户端的循环体必须能同时处理"还在做"和"要你回话"两种情况。
    for _ in range(3):
        if task["status"]["state"] == "TASK_STATE_INPUT_REQUIRED":
            question = task["status"]["message"]["parts"][0]["text"]
            print(f"对方反问：{question}")
            reply = _post(
                {
                    "jsonrpc": "2.0",
                    "id": 2,
                    "method": "SendMessage",
                    "params": {"message": text_message("下周三", task_id)},
                }
            )
            if "error" in reply:
                raise RuntimeError(f"SendMessage 失败：{reply['error']}")
            task = reply["result"]["task"]
            continue

        # 没停在等你回话上，就真的去问一次进度。这才是"轮询"。
        reply = _post(
            {"jsonrpc": "2.0", "id": 3, "method": "GetTask", "params": {"id": task_id}}
        )
        if "error" in reply:
            raise RuntimeError(f"GetTask 失败：{reply['error']}")
        task = reply["result"]["task"]
        if task["status"]["state"] == "TASK_STATE_COMPLETED":
            break
        time.sleep(1)

    print("最终状态：", task["status"]["state"])
    for artifact in task.get("artifacts", []):
        print(f"成果《{artifact['name']}》：")
        print(artifact["parts"][0]["text"])


def main() -> None:
    proc = ensure_server()
    try:
        run_flow()
    finally:
        if proc is not None:
            proc.terminate()
            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
            print("[客户端] 已清理自动拉起的 server 子进程")


if __name__ == "__main__":
    main()
