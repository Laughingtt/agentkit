# runnable: yes
# depends: 无（Python 3.10+ 标准库：json / urllib / subprocess / pathlib）
# usage: python code/part-4/a2a_client_min.py
#        若 127.0.0.1:9000 没有服务，会自动拉起同目录的 a2a_server_min.py，
#        流程结束后自动清理子进程；已有服务则直接复用。
#
# 最小 A2A 客户端：读自述页 → 派一个任务 → 顺着状态走到终态。
# 协议依据：A2A v1.0。教学示意，未做鉴权与证书校验。

import json
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

BASE, VERSION = "http://127.0.0.1:9000", "1.0"
MEDIA = "application/a2a+json"
SERVER_SCRIPT = Path(__file__).with_name("a2a_server_min.py")

# 本章的核心：任务要么停在"还要你补一句"，要么已经落地了。
INTERRUPTED = {"TASK_STATE_INPUT_REQUIRED", "TASK_STATE_AUTH_REQUIRED"}
TERMINAL = {"TASK_STATE_COMPLETED", "TASK_STATE_FAILED",
            "TASK_STATE_CANCELED", "TASK_STATE_REJECTED"}


def request(method, path, body=None):
    """一次协议请求。真实实现还要加超时、重试与鉴权头。"""
    data = json.dumps(body, ensure_ascii=False).encode("utf-8") if body else None
    req = urllib.request.Request(BASE + path, data=data, method=method)
    req.add_header("Content-Type", MEDIA)
    # A2A-Version 从 v1.0 起必填：对方升级之后，两端才知道在讲哪一版
    req.add_header("A2A-Version", VERSION)
    with urllib.request.urlopen(req, timeout=10) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _server_alive() -> bool:
    try:
        req = urllib.request.Request(BASE + "/.well-known/agent-card.json")
        with urllib.request.urlopen(req, timeout=0.5):
            return True
    except Exception:
        return False


def ensure_server():
    """9000 端口没有服务就自动起一个子进程；返回需要清理的进程（或 None）。"""
    if _server_alive():
        return None
    print("[客户端] 9000 端口没有服务，自动拉起 a2a_server_min.py 子进程")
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
            raise RuntimeError("自动拉起的 a2a_server_min.py 提前退出")
        time.sleep(0.05)
    proc.terminate()
    raise RuntimeError("等待 a2a_server_min.py 启动超时")


def discover():
    """第 1 步：先读自述页，看它会什么，别急着派。"""
    card = request("GET", "/.well-known/agent-card.json")
    print("找到 Agent：{}（{}）".format(card["name"], card["version"]))
    for skill in card["skills"]:
        print("  技能：{} — {}".format(skill["name"], skill["description"]))


def send(text, task_id=None):
    """带 task_id 就是"接着那件事说"，不带就是"新开一件事"。"""
    msg = {"role": "ROLE_USER", "parts": [{"text": text}]}
    if task_id:
        msg["taskId"] = task_id
    return request("POST", "/message:send", {"message": msg})["task"]


def run_flow():
    discover()
    print("\n派活：查一份 2023 年的项目验收档案")
    task = send("帮我查一份 2023 年的项目验收档案")
    task_id = task["id"]

    # 整个客户端的主循环就是这个 while：追着任务状态走，
    # 遇到"停下来问人"就补一句再送回去，遇到终态就收工。
    while True:
        state = task["status"]["state"]
        print("  状态：{}".format(state))
        if state in TERMINAL:
            break
        if state in INTERRUPTED:
            print("  它反问：{}".format(task["status"]["message"]["parts"][0]["text"]))
            task = send("限定 2023 年 1 月到 6 月", task_id)
            continue
        # 协议给了三种等结果的办法，这里用最简单的轮询。
        task = request("GET", "/tasks/{}".format(task_id))["task"]

    for art in task.get("artifacts", []):
        print("交付物[{}]：{}".format(art["name"], art["parts"][0]["text"]))


def main():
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