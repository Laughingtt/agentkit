# runnable: yes
# depends: stdlib
# usage: python code/part-3/multi_agent_min.py
# 说明：Ch14 配套示例——researcher + writer 两个 Agent 的最小消息传递。
#       重点不是代码，是“交接”：上游的产出怎样成为下游的输入。


def researcher(task, search_fn):
    """研究 Agent：把任务拆成若干检索动作，把结果并成一份材料。"""
    findings = [search_fn(sub) for sub in task["拆解"]]
    return {"材料": findings, "交给": task["下游"]}


def writer(handoff, draft_fn):
    """写作 Agent：只做一件事——把上游材料变成一段成稿。"""
    return draft_fn(handoff["材料"])


def run(task, search_fn, draft_fn, send_fn):
    """主编排：上游产出交给下游，下游产出再回到调用方手里。"""
    handoff = researcher(task, search_fn)
    assert handoff["交给"] == "writer"     # 上游必须说清交给谁
    send_fn(handoff)                        # 这就是"发消息"这一步
    return writer(handoff, draft_fn)


def main() -> None:
    knowledge = {
        "LLM": "LLM 通过预测下一个 token 学习语言规律",
        "Agent": "Agent 在感知、记忆、规划、行动的循环里完成任务",
    }

    def search_fn(topic: str) -> str:
        return knowledge.get(topic, f"没有找到 {topic} 的资料")

    def draft_fn(findings: list[str]) -> str:
        return "结合材料写成短文：" + "；".join(findings) + "。"

    sent_messages: list[dict] = []
    task = {"拆解": ["LLM", "Agent"], "下游": "writer"}

    print("=" * 60)
    print("主编排：researcher -> 消息交接 -> writer")
    print("=" * 60)
    draft = run(task, search_fn, draft_fn, lambda handoff: sent_messages.append(handoff))

    print(f"交接消息: 交给={sent_messages[0]['交给']}, 材料={sent_messages[0]['材料']}")
    print(f"writer 成稿: {draft}")
    assert len(sent_messages) == 1
    assert sent_messages[0]["交给"] == "writer"
    assert "Agent" in draft and "LLM" in draft
    print("OK：上游的材料通过显式 handoff 交给下游，下游只依赖这份输入。")


if __name__ == "__main__":
    main()
