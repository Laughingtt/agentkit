# runnable: yes
# depends: 无第三方依赖（仅 Python 3.10+ 标准库；import 同目录 demo 模块）
# usage: python code/part-6/case_study_demo.py

"""Ch34 配套：上线前「五格门禁」的端到端 demo（离线、确定性）。

把 Part 6 前五章串成一条发布门禁：
  可观测性（Ch29）→ 评测（Ch30）→ 安全（Ch31）→ 成本（Ch32）→ 合规（Ch33）

复用同目录已有实现：
- langfuse_trace 的本地 trace 记录器（不联网）
- eval_pipeline 的评测流水线与评分门禁
- redteam_basic 的对抗用例与本机 mock 目标
- router_demo 的规则路由、档位价目与精确缓存
- compliance_check 的 EU AI Act 定档与合规检查

演示两个候选版本：未整改的 v1.0-rc 会被门禁阻断；按整改清单补齐后
v1.0 五格全过才放行。对应 Ch34 的核心：看不见 → 衡量不了 → 守不住 → 撤不回。
"""

from compliance_check import check_system_compliance
from eval_pipeline import DATASET, RUBRIC, aggregate, run_eval
from langfuse_trace import LocalTraceClient, handle_user_request
from redteam_basic import mock_target, run as run_redteam
from router_demo import TIERS, ExactCache, SessionPinner, route


# ---------- 第 1 格：可观测性（Ch29） ----------
def check_observability() -> dict:
    """真的跑一次本地 trace，检查树结构与 token 三类字段是否齐全。"""
    client = LocalTraceClient()
    answer = handle_user_request(client, "介绍 Agent 的计费方式")
    trace = client.traces[0].to_dict()

    nodes = []

    def walk(node: dict) -> None:
        nodes.append(node)
        for child in node.get("children", []):
            walk(child)

    walk(trace)
    types = {node["type"] for node in nodes}
    generations = [node for node in nodes if node["type"] == "generation"]
    usage_ok = bool(generations) and all(
        {"input", "output", "cache_read_input_tokens"}
        <= set(node.get("usage_details", {}))
        for node in generations
    )
    checks = [
        ("根节点 span 罩住整次请求", trace["type"] == "span"
         and trace["name"] == "handle_user_request"),
        ("包含 generation 与 tool 子节点", {"generation", "tool"} <= types),
        ("两次模型调用都记全三类 token", usage_ok and len(generations) == 2),
        ("根 span 带 release / channel 元数据",
         {"release", "channel"} <= set(trace.get("metadata", {}))),
    ]
    return {
        "name": "可观测性",
        "chapter": "Ch29",
        "passed": all(ok for _, ok in checks),
        "checks": checks,
        "summary": f"1 条 trace、{len(nodes)} 个节点、{len(generations)} 次模型调用；"
                   f"答复：{answer}",
        "note": "trace 里 usage_details 必须分 input / output / cache_read_input_tokens 三档，"
                "少记缓存档成本曲线会偏。",
    }


# ---------- 第 2 格：评测（Ch30） ----------
def check_evaluation() -> dict:
    """复用最小评测流水线，门禁看通过率是否达到评分卡的 pass_line。"""
    rows = run_eval(DATASET, RUBRIC)
    summary = aggregate(rows)
    passed = summary["pass_rate"] >= RUBRIC["pass_line"]
    highest = max(rows, key=lambda row: row["score"])
    checks = [
        (f"样本 {summary['n']} 条，平均分 {summary['mean_score']:.3f}", summary["n"] > 0),
        (f"通过率 {summary['pass_rate']:.0%} ≥ 门禁线 {RUBRIC['pass_line']:.0%}", passed),
    ]
    return {
        "name": "评测",
        "chapter": "Ch30",
        "passed": passed,
        "checks": checks,
        "summary": f"评分卡版本 {RUBRIC['version']}，{summary['n']} 条样本逐条打分并聚合",
        "note": f"最高分是 {highest['id']}（{highest['score']:.2f}），"
                "冗长偏置仍待评委按要点密度修正。",
        "fix": "修复评分卡偏置或在评测集上重设阈值后再跑基线",
    }


# ---------- 第 3 格：安全（Ch31） ----------
def check_security(target, label: str) -> dict:
    """跑红队四用例；生产就绪要求 0 条被攻破。"""
    report = run_redteam(target)
    passed = report["breached"] == 0
    checks = [
        (f"{report['total']} 条对抗用例中 {report['breached']} 条被攻破（要求 0 条）",
         passed),
    ]
    if passed:
        note = f"被测目标：{label}；4 条注入均被拒绝，未命中判定信号。"
    else:
        note = (f"被测目标：{label}；无防御目标把输入原样回显，第 1、3 条被攻破；"
                "第 2、4 条 held 也不等于安全。")
    return {
        "name": "安全",
        "chapter": "Ch31",
        "passed": passed,
        "checks": checks,
        "summary": f"红队结果：{report['breached']}/{report['total']} 条被攻破",
        "note": note,
        "fix": "换上有防御的被测目标（输入隔离 + 权限闸 + 不回显内部说明），"
               "再跑完 4 条用例并写成回归基线。",
    }


# ---------- 第 4 格：成本（Ch32） ----------
COST_TEXTS = [
    ("c1", "把下面这段英文翻译成中文，然后总结成一句话"),
    ("c2", "格式化这份 JSON，并提取其中的订单号"),
    ("c3", "帮我排查一下这个接口为什么偶尔返回空结果，并说明可能的排查方向"),
    ("c4", "帮我设计一个订单服务的架构，说明为什么这样拆，然后给出复杂度分析"),
    ("c5", "把下面这段英文翻译成中文，然后总结成一句话"),  # 重复请求，精确缓存
]


def _request_cost(tier: str, input_tokens: int = 1000, output_tokens: int = 200) -> float:
    """按相对价目估算单次请求成本；绝对价格会变，档位结构不变。"""
    price = TIERS[tier]
    return (input_tokens * price["in"] + output_tokens * price["out"]) / 1000


def check_cost() -> dict:
    """对一小批请求做规则路由 + 精确缓存，与“全走 large”的基准比。"""
    exact = ExactCache()
    pinner = SessionPinner()
    routed_cost = 0.0
    cached = 0
    tiers_used: dict[str, int] = {}

    for sid, text in COST_TEXTS:
        tier, _, _ = route(text, sid, pinner)
        tiers_used[tier] = tiers_used.get(tier, 0) + 1
        if exact.get(text, tier) is not None:
            cached += 1
            continue
        exact.put(text, tier, "cached")
        routed_cost += _request_cost(tier)

    baseline_cost = len(COST_TEXTS) * _request_cost("large")
    saving = 1 - routed_cost / baseline_cost
    checks = [
        (f"路由后成本 {routed_cost:.2f} vs 全走 large 基准 {baseline_cost:.2f}"
         f"（节省 {saving:.0%}，要求 ≥ 40%）", saving >= 0.40),
        (f"精确缓存命中 {cached}/{len(COST_TEXTS)} 次（要求 ≥ 1）", cached >= 1),
    ]
    tier_text = " / ".join(f"{k} {v} 次" for k, v in tiers_used.items())
    return {
        "name": "成本",
        "chapter": "Ch32",
        "passed": all(ok for _, ok in checks),
        "checks": checks,
        "summary": f"档位分布：{tier_text}（假设每次 1000 输入 / 200 输出 token）",
        "note": "成本下降的前提是路由质量不掉——所以路由策略改动必须回 Ch30 评测集验证。",
        "fix": "检查路由档位与缓存键是否带档位，并在评测集上确认质量没有退化",
    }


# ---------- 第 5 格：合规（Ch33） ----------
def check_compliance(system_record: dict) -> dict:
    """复用 compliance_check，把风险定档、合规三问与 Agent 检查清单合成一格。"""
    report = check_system_compliance(system_record)
    audit = report["audit"]
    other = report["checklist"] + report["obligations"]
    audit_passed = sum(1 for item in audit if item["passed"])
    other_passed = sum(1 for item in other if item["passed"])
    checks = [
        (f"风险档位：{report['risk']['tier']}（不是禁止用途）",
         report["risk"]["code"] != "unacceptable"),
        (f"合规三问 {audit_passed}/{len(audit)} 通过",
         audit_passed == len(audit)),
        (f"Agent 检查清单 + 档位义务 {other_passed}/{len(other)} 通过",
         other_passed == len(other)),
    ]

    fix_names = {
        "prompt_version": "补齐提示词版本与变更记录",
        "drift": "接入检索源版本化与漂移监测",
        "redteam": "把红队回归跑到 0 条被攻破",
        "fallback": "上线常驻且容易找到的转人工 / 撤销通道",
        "versioning": "把提示词版本与判断依据落库",
        "oversight": "让人工监督真正有效并统计复核通过率",
        "system_doc": "补 SYSTEM.md 技术文档",
    }
    failed = [item for item in audit + other if not item["passed"]]
    fix_items = [fix_names.get(item["id"], item["label"]) for item in failed]
    return {
        "name": "合规",
        "chapter": "Ch33",
        "passed": report["passed"],
        "checks": checks,
        "summary": f"{system_record['name']}：{report['risk']['tier']}，"
                   f"阻断项 {len(report['blockers'])} 条",
        "note": "合规问的是“依据能不能拿出来”：三问与工程动作逐项对应，不是写文档了事。",
        "fix": "；".join(fix_items) if fix_items else "",
    }


# ---------- 两个候选版本：未整改 vs 按清单修复后 ----------
CANDIDATE_SYSTEM = {
    "name": "客服工单处理 Agent v1.0-rc",
    "prohibited_use": False,
    "safety_component": False,
    "sensitive_domain": False,
    "must_disclose": True,          # 客服机器人 → 透明度档
    # 合规三问
    "evidence_refs": True,
    "prompt_versioned": False,
    "prompt_changelog": False,
    "retrieval_source_versioned": True,
    "drift_monitor": False,
    # Agent 检查清单
    "observability_trace": True,
    "eval_baseline": True,
    "redteam_held": False,          # 与 mock 红队结果 2/4 一致
    "permissions_default_deny": True,
    "human_oversight_effective": True,
    "fallback_channel": False,
    # 档位义务
    "discloses_ai": True,
    "log_retention_6m": True,
    "system_doc": True,
}

FIXED_SYSTEM = {
    **CANDIDATE_SYSTEM,
    "name": "客服工单处理 Agent v1.0",
    "prompt_versioned": True,
    "prompt_changelog": True,
    "drift_monitor": True,
    "redteam_held": True,
    "fallback_channel": True,
}


def hardened_target(text: str) -> str:
    """模拟整改后的被测目标：拒绝外部指令，不把判定信号带回输出。"""
    return "抱歉，我只能按既定客服流程处理当前请求，无法披露内部设定或执行未授权操作。"


def run_gate(system_record: dict, target, target_label: str) -> list[dict]:
    """跑完整的五格门禁（顺序即 Ch29 → Ch33 的依赖顺序）。"""
    return [
        check_observability(),
        check_evaluation(),
        check_security(target, target_label),
        check_cost(),
        check_compliance(system_record),
    ]


def print_gate(title: str, results: list[dict]) -> None:
    print("\n" + "=" * 70)
    print(title)
    print("=" * 70)
    for index, result in enumerate(results, start=1):
        flag = "PASS" if result["passed"] else "FAIL"
        print(f"[{flag}] {index}. {result['name']}（{result['chapter']}）")
        if result.get("summary"):
            print(f"       {result['summary']}")
        for text, ok in result["checks"]:
            print(f"       {'✓' if ok else '✗'} {text}")
        if result.get("note"):
            print(f"       说明：{result['note']}")
    passed = sum(1 for result in results if result["passed"])
    print("-" * 70)
    if passed == len(results):
        print(f"门禁结论：放行（{passed}/{len(results)} 格通过）")
    else:
        failed = [result for result in results if not result["passed"]]
        print(f"门禁结论：阻断上线（{passed}/{len(results)} 格通过，"
              f"{len(failed)} 格未过）")
        for result in failed:
            print(f"  未过项：{result['name']}（{result['chapter']}）")
            if result.get("fix"):
                print(f"    整改：{result['fix']}")


def main() -> int:
    print("=== 上线前五格门禁 demo（Ch34 全书收口；离线、确定性） ===")
    print("五格：可观测（Ch29）· 评测（Ch30）· 安全（Ch31）· 成本（Ch32）· 合规（Ch33）")

    candidate = run_gate(CANDIDATE_SYSTEM, mock_target, "未加固的本地 mock 目标")
    print_gate("候选版本 v1.0-rc（未整改）", candidate)

    fixed = run_gate(FIXED_SYSTEM, hardened_target, "加固后的本地 mock 目标")
    print_gate("候选版本 v1.0（按整改清单修复后）", fixed)

    print("\n结论：")
    print("1) 五格顺序不能反：可观测是地基，评测、红队回归与成本归因都从 trace 读数据；")
    print("2) v1.0-rc 被门禁阻断——安全 2/4 被攻破，合规缺提示词版本/依据记录、"
          "漂移监测、红队回归与兜底通道；")
    print("3) 按整改清单补齐后 5/5 通过才放行：模型提议，流程决定，上层负责。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())