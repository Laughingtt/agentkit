# runnable: yes
# depends: 无（仅 Python 3.10+ 标准库）
# usage: python code/part-6/compliance_check.py

"""把 EU AI Act 风险分级、GPAI 门槛和 Ch33 的工程动作检查跑成确定性 demo。

对应 Part 6 Ch33。全部离线、无随机数、无外部依赖，打印三部分结果：
1. 按用途给玩具系统贴四级风险标签（33.2 的判断顺序）；
2. 检查 GPAI 的 10^25 FLOPs 推定门槛（33.3）；
3. 对一个玩具系统做「合规三问」+ Agent 安全与可靠性检查（33.1 / 33.5 / 33.7）。

说明：本文件的检查清单是配合正文的教学简化，不是法律意见，
也不代表 AIUC-1 官方条款原文；具体定档请对照官方清单与法条。
"""

FLOPS_THRESHOLD = 10 ** 25

HIGH_RISK_OBLIGATIONS = [
    "风险管理体系",
    "高质量数据集",
    "自动日志留存（至少 6 个月）",
    "技术文档",
    "适当的人工监督",
    "稳健性与网络安全",
]

TRANSPARENCY_OBLIGATIONS = [
    "披露交互对象是 AI",
    "让生成内容可识别",
    "特定内容清晰标注",
]

GPAI_BASE_OBLIGATIONS = [
    "编制模型技术文档（含训练与测试过程）",
    "向集成方提供信息与文档",
    "制定遵守欧盟版权法的政策",
    "公开训练内容概要说明",
]

GPAI_SYSTEMIC_EXTRA_OBLIGATIONS = [
    "按标准化方案做模型评估",
    "做对抗性测试以识别和缓解系统性风险",
    "评估并缓解系统性风险",
    "跟踪、记录并上报严重事件",
    "确保恰当的网络安全保护",
]


def classify_risk(system: dict) -> dict:
    """按 Ch33.2.1 的判断顺序给一个 AI 系统贴四级风险标签。"""
    if system.get("prohibited_use"):
        return {
            "tier": "不可接受风险",
            "code": "unacceptable",
            "path": "命中禁止用途清单",
            "obligations": ["不许投放市场（没有“加义务”可补）"],
        }
    if system.get("safety_component"):
        return {
            "tier": "高风险",
            "code": "high",
            "path": "是受监管产品的安全组件",
            "obligations": HIGH_RISK_OBLIGATIONS,
        }
    if system.get("sensitive_domain"):
        return {
            "tier": "高风险",
            "code": "high",
            "path": "用途落在敏感领域清单（涉及基本权利）",
            "obligations": HIGH_RISK_OBLIGATIONS,
        }
    if system.get("must_disclose"):
        return {
            "tier": "透明度",
            "code": "transparency",
            "path": "需要披露交互对象是 AI 或内容来源",
            "obligations": TRANSPARENCY_OBLIGATIONS,
        }
    return {
        "tier": "最低或无风险",
        "code": "minimal",
        "path": "未命中前四条判断",
        "obligations": ["不额外加义务"],
    }


def check_gpai(flops: float) -> dict:
    """检查通用大模型（GPAI）的 Article 51 推定门槛。"""
    systemic = flops > FLOPS_THRESHOLD
    obligations = list(GPAI_BASE_OBLIGATIONS)
    if systemic:
        obligations += GPAI_SYSTEMIC_EXTRA_OBLIGATIONS
    return {
        "flops": flops,
        "systemic": systemic,
        "tier": "系统性风险档（Article 55 追加）" if systemic else "基础档（Article 53）",
        "obligations": obligations,
        "note": ("超过 10^25 FLOPs 被“推定”为高影响能力，举证责任在提供者；"
                 "未越线也不自动免责，委员会仍可基于能力另行指定。"),
    }


# Ch33.1 那三个审计问题，以及 Ch33.7 中对应的工程动作
AUDIT_QUESTIONS = [
    {
        "id": "basis",
        "label": "第一问：结论的判断依据能拿出来吗",
        "fields": ("evidence_refs",),
        "action": "组装上下文时给每段加来源标记，并随结论一起落库（33.7）",
    },
    {
        "id": "prompt_version",
        "label": "第二问：当前提示词是哪一版、改了什么、为什么改",
        "fields": ("prompt_versioned", "prompt_changelog"),
        "action": "提示词移出代码字面量、纳入版本控制，并把版本号写进 trace metadata",
    },
    {
        "id": "drift",
        "label": "第三问：检索源与行为的漂移能被发现吗",
        "fields": ("retrieval_source_versioned", "drift_monitor"),
        "action": "检索源/索引版本化，用固定回归集定期跑并对照 trace 时间趋势",
    },
]

# AIUC-1 风格的 Agent 安全与可靠性检查项（教学简化，非官方条款原文）
AGENT_CHECKLIST = [
    {
        "id": "trace",
        "label": "可观测：每次调用有 trace，token 用量分 input/output/cache 记录",
        "fields": ("observability_trace",),
        "action": "按 Ch29 接入 trace，三类 token 分开记",
    },
    {
        "id": "eval",
        "label": "评测：有固定评测集与通过率门禁",
        "fields": ("eval_baseline",),
        "action": "按 Ch30 攒样本、固定评分卡版本并跑基线",
    },
    {
        "id": "redteam",
        "label": "安全：红队用例集有回归基线且全部守住",
        "fields": ("redteam_held",),
        "action": "按 Ch31 把红队用例写成回归集，每次改动重跑",
    },
    {
        "id": "permission",
        "label": "权限：工具默认拒绝，会改动世界的动作要过闸",
        "fields": ("permissions_default_deny",),
        "action": "按 Part 4 Ch21 逐条打开权限，高风险动作先问人",
    },
    {
        "id": "oversight",
        "label": "人工监督：复核人能看依据、能推翻，不是“99% 立刻同意”",
        "fields": ("human_oversight_effective",),
        "action": "复核界面展示依据并统计真实通过率，避免走过场",
    },
    {
        "id": "fallback",
        "label": "兜底：常驻且容易找到的转人工 / 撤销通道",
        "fields": ("fallback_channel",),
        "action": "把转人工入口放在每次回答旁边，并监控转人工率（Ch34）",
    },
    {
        "id": "versioning",
        "label": "记录：提示词与判断依据可回溯到当时版本",
        "fields": ("prompt_versioned", "evidence_refs"),
        "action": "提示词进版本库、每段上下文带来源标记（33.7）",
    },
]


def _check_items(items: list[dict], system: dict) -> list[dict]:
    results = []
    for item in items:
        missing = [field for field in item["fields"] if not system.get(field)]
        results.append({
            "id": item["id"],
            "label": item["label"],
            "passed": not missing,
            "missing": missing,
            "action": item["action"],
        })
    return results


def _obligation_checks(risk: dict, system: dict) -> list[dict]:
    """按风险档位额外检查几条最容易漏的义务。"""
    checks = []
    code = risk["code"]
    if code in ("high", "transparency"):
        checks.append({
            "id": "disclosure",
            "label": "透明度：让人知道交互对象是 AI / 生成内容可识别",
            "passed": bool(system.get("discloses_ai")),
            "missing": [] if system.get("discloses_ai") else ["discloses_ai"],
            "action": "在交互入口披露 AI 身份，给合成内容加标识（33.2.2）",
        })
    if code == "high":
        checks.append({
            "id": "log_retention",
            "label": "高风险：自动日志记录并至少留存 6 个月",
            "passed": bool(system.get("log_retention_6m")),
            "missing": [] if system.get("log_retention_6m") else ["log_retention_6m"],
            "action": "trace 接持久存储并设置至少 6 个月保留策略（Article 12/19）",
        })
        checks.append({
            "id": "system_doc",
            "label": "高风险：有随代码走版本号的技术文档（SYSTEM.md）",
            "passed": bool(system.get("system_doc")),
            "missing": [] if system.get("system_doc") else ["system_doc"],
            "action": "写 SYSTEM.md：模型版本、提示词、工具权限、知识来源、已知限制",
        })
    return checks


def check_system_compliance(system: dict) -> dict:
    """对一个玩具系统输出风险档位 + 合规三问 + 检查清单 + 阻断项。"""
    risk = classify_risk(system)
    audit = _check_items(AUDIT_QUESTIONS, system)
    checklist = _check_items(AGENT_CHECKLIST, system)
    obligations = _obligation_checks(risk, system)

    blockers = []
    if risk["code"] == "unacceptable":
        blockers.append("命中禁止用途：不能投放市场，没有“加义务”可补")
    for group_name, items in (("合规三问", audit), ("Agent 检查清单", checklist),
                              ("档位义务", obligations)):
        for item in items:
            if not item["passed"]:
                blockers.append(f"[{group_name}] {item['label']} → {item['action']}")

    return {
        "name": system.get("name", "未命名系统"),
        "risk": risk,
        "audit": audit,
        "checklist": checklist,
        "obligations": obligations,
        "blockers": blockers,
        "passed": not blockers,
    }


# 33.2.1 的四级风险例子（再加一个安全组件例子，展示两条高风险路径）
RISK_EXAMPLES = [
    {
        "name": "电梯故障预测模型",
        "prohibited_use": False,
        "safety_component": False,
        "sensitive_domain": False,
        "must_disclose": False,
    },
    {
        "name": "手术机器人安全组件",
        "prohibited_use": False,
        "safety_component": True,
        "sensitive_domain": False,
        "must_disclose": False,
    },
    {
        "name": "招聘简历初筛 Agent",
        "prohibited_use": False,
        "safety_component": False,
        "sensitive_domain": True,
        "must_disclose": False,
    },
    {
        "name": "客服问答机器人",
        "prohibited_use": False,
        "safety_component": False,
        "sensitive_domain": False,
        "must_disclose": True,
    },
    {
        "name": "职场情绪识别系统",
        "prohibited_use": True,
        "safety_component": False,
        "sensitive_domain": False,
        "must_disclose": False,
    },
]

# 一个混合通过/未通过的玩具系统，用来演示检查结果长什么样
TOY_SYSTEM = {
    "name": "保险核保定损辅助 Agent",
    "prohibited_use": False,
    "safety_component": False,
    "sensitive_domain": True,   # 涉及对个人赔付权益的判断，按敏感用途演示为高风险
    "must_disclose": True,
    # 合规三问
    "evidence_refs": True,
    "prompt_versioned": True,
    "prompt_changelog": False,
    "retrieval_source_versioned": True,
    "drift_monitor": False,
    # Agent 安全与可靠性检查清单
    "observability_trace": True,
    "eval_baseline": True,
    "redteam_held": True,
    "permissions_default_deny": True,
    "human_oversight_effective": False,
    "fallback_channel": False,
    # 档位义务
    "discloses_ai": True,
    "log_retention_6m": True,
    "system_doc": False,
}


def main() -> int:
    print("=== 一、EU AI Act 风险分级：按用途贴四级标签（33.2）===")
    for system in RISK_EXAMPLES:
        risk = classify_risk(system)
        print(f"  {system['name']} → 【{risk['tier']}】")
        print(f"      判定路径：{risk['path']}")
        print(f"      额外义务：{'；'.join(risk['obligations'])}")
    print("  提示：高风险不是“最危险”，而是“涉及基本权利”；判的是用途，"
          "用途一变档位就变，每接一个新业务方都要重判。")

    print("\n=== 二、GPAI 门槛检查：10^25 FLOPs 推定（33.3）===")
    for flops in (3.0e24, 2.0e25):
        result = check_gpai(flops)
        print(f"  训练算力 {flops:.1e} FLOPs → {result['tier']}，"
              f"义务 {len(result['obligations'])} 项")
        print(f"      义务：{'；'.join(result['obligations'])}")
    print(f"  说明：{check_gpai(0)['note']}")

    print(f"\n=== 三、玩具系统合规检查：{TOY_SYSTEM['name']} ===")
    report = check_system_compliance(TOY_SYSTEM)
    risk = report["risk"]
    print(f"风险定档：{risk['tier']}｜判定路径：{risk['path']}")

    def print_group(title: str, items: list[dict]) -> tuple[int, int]:
        print(f"\n【{title}】")
        passed = 0
        for item in items:
            flag = "PASS" if item["passed"] else "FAIL"
            print(f"  [{flag}] {item['label']}")
            if item["passed"]:
                passed += 1
            else:
                missing = ", ".join(item["missing"])
                print(f"         缺失字段：{missing or '（见阻断清单）'}")
                print(f"         工程动作：{item['action']}")
        return passed, len(items)

    groups = [
        ("合规三问（33.1）", report["audit"]),
        ("Agent 安全与可靠性检查（AIUC-1 风格，教学简化）", report["checklist"]),
        ("风险档位附加义务", report["obligations"]),
    ]
    total_pass = total_all = 0
    for title, items in groups:
        passed, count = print_group(title, items)
        total_pass += passed
        total_all += count

    print("\n--- 结论 ---")
    print(f"共 {total_all} 项检查：{total_pass} 项通过，{total_all - total_pass} 项未通过。")
    if report["passed"]:
        print("合规门禁：通过（未发现阻断项）")
    else:
        print("合规门禁：未通过，先补齐以下阻断项，再谈上线：")
        for blocker in report["blockers"]:
            print(f"  - {blocker}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())