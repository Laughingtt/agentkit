# runnable: yes
# depends: 无（仅 Python 3.10+ 标准库）
# usage: python code/part-7/computer_use_demo.py
"""Ch41 配套 demo：离线模拟一个浏览器 Computer-use Agent（不联网、不开浏览器）。

用一个「假网页状态机」代替真实浏览器：页面有控件树（每个控件带坐标框），
Agent 每一轮按「看 → 想 → 做 → 验」四步走：
  看：读取当前页面的控件树（含输入框内容、错误提示）；
  想：根据页面内容决定下一个动作（不是背死的步骤表）；
  做：点击控件中心坐标，或往输入框里打字；
  验：动作后重新「看」页面，检查是否达到预期，没达到就进入纠错。

两个场景：
  1. 报名免费公开课 —— 第一遍邮箱少写了 ".com" 被页面打回，Agent 从报错里
     看到原因、改正、重试，最后拿到报名号。
  2. 点击「立即支付 99 元」—— 支付属于高影响动作，被安全闸门拦下，等人工
     确认；默认模拟「无人值守」的策略是拒绝，动作不执行、页面不变。
     加 --approve 可以模拟人工批准后继续。

纯标准库、确定性输出，退出码 0。模型思考过程用固定的玩具策略代替，目的是
让「循环、观测、动作、验证、安全闸门」这五件事的形状一眼看得见。
"""

from __future__ import annotations

import argparse
import copy
from dataclasses import dataclass
from typing import Callable

# ---------- 1. 一个极小的「网页」：页面 + 控件 + 状态机 ----------

COURSE_KEYWORD = "Agent"
COURSE_TITLE = "Agent 原理公开课"
USER_NAME = "小明"
# 用户给的邮箱少写了 .com（模拟手滑）。真实 Agent 遇到不确定的信息应回头问人；
# 这里为了演示「验证 → 发现报错 → 修正」的闭环，用一条固定纠错规则代替。
TYPO_EMAIL = "xiaoming@example"
FIXED_EMAIL = "xiaoming@example.com"

# 高影响动作登记表：键是控件 id，值是给人类看的风险说明。
# 真实系统还应覆盖转账、删除、发送消息、提交个人信息、修改密码等。
SENSITIVE_ACTIONS = {
    "pay_button": "支付会扣款，属于高影响动作，必须人工确认",
}

PAGES = {
    "home": {"url": "https://shop.example/", "title": "首页"},
    "results": {"url": "https://shop.example/search", "title": "搜索结果"},
    "detail": {"url": "https://shop.example/course/agent", "title": "课程详情"},
    "done": {"url": "https://shop.example/done", "title": "操作完成"},
}


@dataclass(frozen=True)
class Control:
    """页面上的一个可见控件。bbox = (x, y, 宽, 高)，单位是模拟的「像素」。"""

    cid: str
    role: str  # textbox（输入框）/ button（按钮）/ link（链接）/ text（纯文字）
    label: str
    bbox: tuple[int, int, int, int]
    value: str = ""

    @property
    def center(self) -> tuple[int, int]:
        x, y, w, h = self.bbox
        return (x + w // 2, y + h // 2)


def _valid_email(text: str) -> bool:
    if text.count("@") != 1:
        return False
    local, domain = text.split("@")
    return bool(local) and "." in domain and not domain.startswith(".") and not domain.endswith(".")


class MockSite:
    """离线假网站。所有「浏览」都发生在这个类里，不碰网络、不碰浏览器。"""

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.page = "home"
        self.search_value = ""
        self.results: list[str] = []
        self.form = {"name": "", "email": ""}
        self.error = ""
        self.confirm_text = ""

    # ---- 快照 / 回滚：动作前先存一份，出事能退回去 ----

    def snapshot(self) -> dict:
        return copy.deepcopy(
            {
                "page": self.page,
                "search_value": self.search_value,
                "results": self.results,
                "form": self.form,
                "error": self.error,
                "confirm_text": self.confirm_text,
            }
        )

    def restore(self, snap: dict) -> None:
        for key, value in snap.items():
            setattr(self, key, value)

    # ---- 观测：返回当前页面的「控件树」 ----

    def _controls(self) -> list[Control]:
        controls: list[Control] = []
        if self.error:
            controls.append(Control("error_banner", "text", f"错误提示：{self.error}", (4, 20, 52, 3)))
        if self.page == "home":
            controls += [
                Control("brand", "text", "示例课程商店", (4, 1, 30, 2)),
                Control("search_input", "textbox", "搜索课程", (4, 5, 26, 3), self.search_value),
                Control("search_button", "button", "搜索", (33, 5, 10, 3)),
            ]
        elif self.page == "results":
            controls.append(Control("results_title", "text", f"搜索结果：{self.search_value}（{len(self.results)} 门）", (4, 2, 40, 2)))
            if self.results:
                controls.append(Control("result_agent", "link", self.results[0], (4, 6, 26, 3)))
            else:
                controls.append(Control("empty_text", "text", "没有找到相关课程", (4, 6, 26, 3)))
            controls.append(Control("home_link", "link", "返回首页", (4, 12, 14, 3)))
        elif self.page == "detail":
            controls += [
                Control("course_title", "text", COURSE_TITLE, (4, 1, 30, 2)),
                Control("name_input", "textbox", "你的姓名", (4, 6, 26, 3), self.form["name"]),
                Control("email_input", "textbox", "邮箱", (4, 10, 26, 3), self.form["email"]),
                Control("subscribe_button", "button", "免费报名", (4, 14, 14, 3)),
                Control("pay_button", "button", "立即支付 99 元", (20, 14, 18, 3)),
                Control("back_link", "link", "返回搜索结果", (4, 18, 16, 3)),
            ]
        elif self.page == "done":
            controls += [
                Control("done_title", "text", "操作完成", (4, 2, 30, 2)),
                Control("done_text", "text", self.confirm_text, (4, 6, 44, 3)),
                Control("home_link", "link", "返回首页", (4, 12, 14, 3)),
            ]
        return controls

    def observe(self) -> dict:
        """「看」：返回页面地址、标题和控件树。真实浏览器里这对应 DOM 快照或截图。"""
        return {
            "page": self.page,
            "url": PAGES[self.page]["url"],
            "title": PAGES[self.page]["title"],
            "controls": self._controls(),
            "error": self.error,
        }

    # ---- 动作：点击坐标 / 输入文字 ----

    def find(self, cid: str) -> Control | None:
        for control in self._controls():
            if control.cid == cid:
                return control
        return None

    def click_at(self, x: int, y: int) -> str:
        """坐标点击：找到坐标落在哪个控件的方框里，再触发它（模仿真实鼠标点击）。"""
        for control in self._controls():
            bx, by, bw, bh = control.bbox
            if bx <= x < bx + bw and by <= y < by + bh:
                return self._activate(control, (x, y))
        return f"坐标 ({x}, {y}) 处没有控件，什么也没发生"

    def _activate(self, control: Control, point: tuple[int, int]) -> str:
        if control.role not in ("button", "link"):
            return f"点击了「{control.label}」，但它不是可点击控件，页面没变化"
        if control.cid == "search_button":
            query = self.search_value.strip()
            if not query:
                self.error = "请输入搜索关键词"
                return "校验失败：搜索词为空"
            self.error = ""
            self.results = [COURSE_TITLE] if "agent" in query.lower() else []
            self.page = "results"
            return f"搜索「{query}」，进入搜索结果页"
        if control.cid == "result_agent":
            self.error = ""
            self.page = "detail"
            return f"点开「{COURSE_TITLE}」，进入详情页"
        if control.cid == "home_link":
            self.error = ""
            self.page = "home"
            return "回到首页"
        if control.cid == "back_link":
            self.error = ""
            self.page = "results"
            return "回到搜索结果页"
        if control.cid == "subscribe_button":
            name = self.form["name"].strip()
            email = self.form["email"].strip()
            if not name:
                self.error = "请填写姓名"
                return "校验失败：请填写姓名"
            if not _valid_email(email):
                self.error = "邮箱格式不正确，请检查（例如 name@example.com）"
                return "校验失败：邮箱格式不正确"
            self.error = ""
            self.page = "done"
            self.confirm_text = f"报名成功！报名号 A-1001（{name}，{email}）"
            return "报名成功，页面显示报名号"
        if control.cid == "pay_button":
            self.error = ""
            self.page = "done"
            self.confirm_text = "支付成功！订单号 P-2001（99 元）"
            return "支付完成，页面显示订单号"
        return f"点击了「{control.label}」，但没有绑定任何动作"

    def type_text(self, cid: str, text: str) -> str:
        """键盘输入：先把文字写进对应输入框。真实系统通常先点击输入框获得焦点。"""
        control = self.find(cid)
        if control is None or control.role != "textbox":
            return f"找不到输入框 {cid}，输入失败"
        if cid == "search_input":
            self.search_value = text
        elif cid == "name_input":
            self.form["name"] = text
        elif cid == "email_input":
            self.form["email"] = text
        # 用户一改内容，旧的错误提示就收起（真实网页也差不多）
        self.error = ""
        return f"在「{control.label}」里输入了 {text!r}"


# ---------- 2. Agent 的动作与一步计划 ----------

@dataclass
class Action:
    kind: str  # "click" 或 "type"
    cid: str
    text: str = ""


@dataclass
class Step:
    """Agent「想」出来的一步：要么做一个动作，要么停下。"""

    kind: str  # "act" / "stop"
    why: str
    action: Action | None = None
    expect: str = ""
    check: Callable[[dict], bool] | None = None


def get_value(obs: dict, cid: str) -> str:
    for control in obs["controls"]:
        if control.cid == cid and control.role == "textbox":
            return control.value
    return ""


def format_observation(obs: dict) -> str:
    parts = []
    for control in obs["controls"]:
        if control.role == "text":
            parts.append(f'文字「{control.label}」')
        elif control.role == "textbox":
            shown = f'值="{control.value}"' if control.value else "空"
            parts.append(f"{control.cid}[输入框 {control.label}, {shown}]")
        else:
            parts.append(f'{control.cid}[{control.role}「{control.label}」]')
    return f'页面={obs["page"]}（{obs["title"]}） | 可见：' + "；".join(parts)


# ---------- 3. 玩具策略：真的从当前观测里决定下一步，而不是背步骤 ----------

def _search_and_open(obs: dict) -> Step | None:
    """首页搜索并点开目标课程。两个场景共用这一段。"""
    page = obs["page"]
    if page == "home":
        if get_value(obs, "search_input") != COURSE_KEYWORD:
            return Step(
                "act",
                f'搜索框还没填 → 先在「搜索课程」里输入 "{COURSE_KEYWORD}"',
                Action("type", "search_input", COURSE_KEYWORD),
                f'搜索框内容变成 "{COURSE_KEYWORD}"',
                lambda o: get_value(o, "search_input") == COURSE_KEYWORD,
            )
        return Step(
            "act",
            "关键词填好了 → 点「搜索」",
            Action("click", "search_button"),
            "页面从首页进入搜索结果页",
            lambda o: o["page"] == "results",
        )
    if page == "results":
        links = [c for c in obs["controls"] if c.role == "link" and COURSE_TITLE in c.label]
        if not links:
            return Step("stop", "搜索结果里没有目标课程，停下来不瞎点")
        return Step(
            "act",
            f'结果里有「{COURSE_TITLE}」→ 点开它',
            Action("click", links[0].cid),
            "页面进入课程详情页",
            lambda o: o["page"] == "detail",
        )
    return None


def enrollment_policy(obs: dict) -> Step:
    """场景 1：填表报名免费课。"""
    step = _search_and_open(obs)
    if step is not None:
        return step
    if obs["page"] != "detail":
        return Step("stop", f'没见过的页面 {obs["page"]}，停下来交给人')

    name = get_value(obs, "name_input")
    email = get_value(obs, "email_input")

    # 先看页面有没有报错：有错就先处理错误，而不是盲目再点一次提交。
    if obs["error"]:
        if "邮箱" in obs["error"]:
            return Step(
                "act",
                f'页面报错「{obs["error"]}」→ 给邮箱补上 ".com" 再试',
                Action("type", "email_input", FIXED_EMAIL),
                f'邮箱框改成 "{FIXED_EMAIL}"',
                lambda o: get_value(o, "email_input") == FIXED_EMAIL,
            )
        return Step("stop", f'遇到没见过的错误「{obs["error"]}」，停下来交给人')

    if name != USER_NAME:
        return Step(
            "act",
            f'姓名还没填 → 在「你的姓名」输入 "{USER_NAME}"',
            Action("type", "name_input", USER_NAME),
            f'姓名框变成 "{USER_NAME}"',
            lambda o: get_value(o, "name_input") == USER_NAME,
        )
    if email == "":
        return Step(
            "act",
            f'邮箱还没填 → 先按用户给的地址输入 "{TYPO_EMAIL}"，让页面帮我们检查',
            Action("type", "email_input", TYPO_EMAIL),
            f'邮箱框变成 "{TYPO_EMAIL}"',
            lambda o: get_value(o, "email_input") == TYPO_EMAIL,
        )
    if email in (TYPO_EMAIL, FIXED_EMAIL):
        return Step(
            "act",
            "表单填完了 → 点「免费报名」提交",
            Action("click", "subscribe_button"),
            "页面变成完成页并显示报名号（若邮箱不对，这一步会验证失败）",
            lambda o: o["page"] == "done",
        )
    return Step(
        "act",
        "邮箱内容不是预期值 → 改回正确邮箱",
        Action("type", "email_input", FIXED_EMAIL),
        f'邮箱框改成 "{FIXED_EMAIL}"',
        lambda o: get_value(o, "email_input") == FIXED_EMAIL,
    )


def purchase_policy(obs: dict) -> Step:
    """场景 2：进入课程页后直接点付费按钮（用来演示安全闸门）。"""
    step = _search_and_open(obs)
    if step is not None:
        return step
    if obs["page"] == "detail":
        return Step(
            "act",
            "已进入课程详情页 → 点「立即支付 99 元」",
            Action("click", "pay_button"),
            "页面变成支付完成页并显示订单号",
            lambda o: o["page"] == "done",
        )
    return Step("stop", f'没见过的页面 {obs["page"]}，停下来交给人')


def _success_check(obs: dict) -> bool:
    """任务级验收：只有完成页上出现约定文字，才算真的成功。"""
    if obs["page"] != "done":
        return False
    text = " ".join(c.label for c in obs["controls"] if c.role == "text")
    return "报名成功" in text or "支付成功" in text


def _success_summary(obs: dict) -> str:
    for control in obs["controls"]:
        if control.cid == "done_text":
            return control.label
    return "完成页"


# ---------- 4. 循环控制器：看 → 想 → 做 → 验 ----------

Approval = Callable[[str], tuple[bool, str]]


def deny_in_unattended_mode(prompt: str) -> tuple[bool, str]:
    return False, "无人值守：高风险动作默认拒绝（可用 --approve 模拟人工同意）"


def approve_for_demo(prompt: str) -> tuple[bool, str]:
    return True, "模拟人工确认：同意执行（来自 --approve）"


class ToyAgent:
    """一个只有几十行的 Agent 壳：负责循环、安全检查、动作后验证和步数上限。"""

    def __init__(
        self,
        site: MockSite,
        policy: Callable[[dict], Step],
        approval: Approval,
        max_steps: int = 14,
    ) -> None:
        self.site = site
        self.policy = policy
        self.approval = approval
        self.max_steps = max_steps
        self.steps = 0
        self.actions = 0
        self.verifies_ok = 0
        self.verifies_fail = 0
        self.last_result = ""

    @staticmethod
    def _log(tag: str, message: str) -> None:
        print(f"[{tag}] {message}")

    def _finish(self, status: str, note: str) -> dict:
        final_obs = self.site.observe()
        return {
            "status": status,
            "note": note,
            "steps": self.steps,
            "actions": self.actions,
            "verifies_ok": self.verifies_ok,
            "verifies_fail": self.verifies_fail,
            "final_page": final_obs["page"],
        }

    def run(self) -> dict:
        for _ in range(self.max_steps):
            # ① 看：每一轮都重新观测，不拿上一轮的页面当现在。
            obs = self.site.observe()
            self.steps += 1
            self._log("看", f"第{self.steps}步 | {format_observation(obs)}")

            # ② 先做任务级验收：页面真的显示成功，才收工。
            if _success_check(obs):
                self._log("完", f"目标达成：{_success_summary(obs)}")
                return self._finish("done", _success_summary(obs))

            # ③ 想：根据当前观测决定下一步。
            step = self.policy(obs)
            self._log("想", step.why)
            if step.kind == "stop":
                self._log("停", f"策略主动停止：{step.why}")
                return self._finish("stopped", step.why)
            assert step.action is not None
            action = step.action

            control = self.site.find(action.cid)
            if control is None:
                self._log("停", f"观测里找不到控件 {action.cid}，停止以免瞎点")
                return self._finish("stopped", f"控件不存在：{action.cid}")
            cx, cy = control.center

            # 动作前先存快照：真出问题时可以退回来（可撤销的基础）。
            snap = self.site.snapshot()

            # ④ 安全闸门：高影响动作先问人，没批准就绝不执行。
            if action.kind == "click" and action.cid in SENSITIVE_ACTIONS:
                self._log("闸门", f"点击 {action.cid}「{control.label}」@({cx}, {cy}) 命中规则：{SENSITIVE_ACTIONS[action.cid]}")
                approved, note = self.approval(f"确认点击「{control.label}」？")
                self._log("人", note)
                if not approved:
                    # 拒绝后回到动作前的样子，页面保持原状（这里本来就没执行，仍显式回滚一次）。
                    self.site.restore(snap)
                    self._log("停", "人工未批准：动作没有执行，页面保持原样，交回人工。")
                    return self._finish("blocked", "高风险动作被人工拒绝")

            # ⑤ 做：点击（传坐标）或输入文字。
            if action.kind == "click":
                self._log("做", f"点击 {action.cid}「{control.label}」@({cx}, {cy})")
                self.last_result = self.site.click_at(cx, cy)
            else:
                self._log("做", f"在 {action.cid}「{control.label}」输入 {action.text!r} @({cx}, {cy})")
                self.last_result = self.site.type_text(action.cid, action.text)
            self.actions += 1
            self._log("结", f"网页回应：{self.last_result}")

            # ⑥ 验：重新观测，拿结果和预期比。不一致不崩，记下来下一轮纠错。
            after = self.site.observe()
            check = step.check or (lambda _o: True)
            if check(after):
                self.verifies_ok += 1
                self._log("验", f"{step.expect} → 通过")
            else:
                self.verifies_fail += 1
                self._log("验", f"{step.expect} → 未通过（下一轮重新看页面，决定怎么修）")
                if self.verifies_fail >= 3:
                    self._log("停", "连续 3 次验证失败，停止并交回人工")
                    return self._finish("stopped", "连续验证失败")

        self._log("停", f"达到最大步数 {self.max_steps} 仍未完成，停止（防死循环）")
        return self._finish("stopped", "超出最大步数")


# ---------- 5. 运行两个场景并打印清晰摘要 ----------

STATUS_CN = {
    "done": "成功",
    "blocked": "已停下：等待人工确认（动作未执行）",
    "stopped": "已停止",
}


def run_scenario(
    title: str,
    task: str,
    policy: Callable[[dict], Step],
    approval: Approval,
) -> dict:
    print(f"\n--- {title} ---")
    print(f"任务：{task}")
    site = MockSite()
    agent = ToyAgent(site, policy, approval)
    result = agent.run()
    print(
        "结果：{} | 步骤 {}（动作 {} 次；验证通过 {} 次，失败 {} 次） | 结束页面={}".format(
            STATUS_CN[result["status"]],
            result["steps"],
            result["actions"],
            result["verifies_ok"],
            result["verifies_fail"],
            result["final_page"],
        )
    )
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Ch41 离线 Computer-use Agent 模拟 demo")
    parser.add_argument(
        "--approve",
        action="store_true",
        help="模拟人工批准高风险动作（默认不批准，用来演示安全闸门）",
    )
    args = parser.parse_args()

    print("=== Ch41 离线模拟：Computer-use Agent（不联网、不开浏览器、确定性输出） ===")
    print("观测方式：控件树（真实系统也可用截图 / DOM / 辅助功能树；动作按控件中心坐标点击）")

    approval = approve_for_demo if args.approve else deny_in_unattended_mode

    r1 = run_scenario(
        "场景 1：报名免费公开课",
        "搜索 Agent 课程 → 打开详情 → 填写姓名和邮箱 → 免费报名",
        enrollment_policy,
        approval,
    )
    r2 = run_scenario(
        "场景 2：点击付费按钮",
        "搜索 Agent 课程 → 打开详情 → 点「立即支付 99 元」",
        purchase_policy,
        approval,
    )

    print("\n=== 汇总 ===")
    print(f"场景 1（免费报名）：{STATUS_CN[r1['status']]}，共 {r1['steps']} 步")
    print(f"场景 2（支付操作）：{STATUS_CN[r2['status']]}，共 {r2['steps']} 步，结束页面={r2['final_page']}")
    if not args.approve:
        print("提示：场景 2 被安全闸门拦下。加 --approve 可模拟人工批准后继续支付。")

    print("\n=== 只需看三处 ===")
    print("1. 每一步都有 [看]/[想]/[做]/[验]：动作之后重新观测并验证，不盲目连点。")
    print("2. 场景 1 第一次提交被页面打回（邮箱少写了 .com），Agent 从报错里看出原因并重试成功。")
    if args.approve:
        print("3. 场景 2 的支付动作先过 [闸门] 问人；人工批准后才执行，最后显示订单号。")
    else:
        print("3. 场景 2 的支付动作被 [闸门] 拦下；未获批准时页面停在 detail、没有扣款。")


if __name__ == "__main__":
    main()
