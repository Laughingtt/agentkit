# runnable: yes
# depends: numpy
# usage: python code/part-1/alignment_demo.py
# 说明：Ch5 配套演示——用一个“三选一回答”的玩具偏好数据，
#       走通两条对齐路线：
#         1) RLHF 思路：先学奖励分数，再在 KL 约束下抬高好回答的概率
#         2) DPO 思路：不显式学奖励模型，直接用偏好对更新策略
#       全程离线、确定性；真实系统中的 PPO / DPO 处理的是 token 级概率。

import numpy as np


ANSWERS = [
    ("A", "先系统学语法，再写小项目，每天复盘", "有用且具体"),
    ("B", "直接复制代码，不用理解", "偷懒，不建议"),
    ("C", "多喝热水", "答非所问"),
]
# 偏好对 (更受偏好, 较差)：用下标表示 A=0, B=1, C=2
PAIRS = [(0, 1), (0, 2), (1, 2)]


def sigmoid(x: float) -> float:
    if x >= 0:
        return 1.0 / (1.0 + np.exp(-x))
    ex = np.exp(x)
    return ex / (1.0 + ex)


def softmax(logits: np.ndarray) -> np.ndarray:
    z = logits - logits.max()
    p = np.exp(z)
    return p / p.sum()


def kl(p: np.ndarray, q: np.ndarray) -> float:
    return float(np.sum(p * np.log(p / q)))


def train_reward_model(pairs: list[tuple[int, int]],
                       steps: int = 1000, lr: float = 0.5,
                       l2: float = 0.01) -> tuple[np.ndarray, float, float]:
    """Bradley-Terry 奖励模型：让 r[w] > r[l] 的概率尽量大。

    损失：-log σ(r_w - r_l)，加一点 L2 防止分数无限膨胀。
    """
    r = np.zeros(3)

    def loss_of(score: np.ndarray) -> float:
        total = 0.0
        for w, l in pairs:
            total += np.logaddexp(0.0, -(score[w] - score[l]))
        return total / len(pairs) + 0.5 * l2 * float(score @ score)

    initial_loss = loss_of(r)
    for _ in range(steps):
        grad = l2 * r.copy()
        for w, l in pairs:
            d = r[w] - r[l]
            # dL/d(r_w) = -sigmoid(-d)，dL/d(r_l) = +sigmoid(-d)
            g = sigmoid(-d)
            grad[w] -= g / len(pairs)
            grad[l] += g / len(pairs)
        r -= lr * grad

    return r, initial_loss, loss_of(r)


def rlhf_style_update(reward: np.ndarray, p_ref: np.ndarray,
                      beta: float = 0.5, lr: float = 0.3,
                      steps: int = 300) -> tuple[np.ndarray, float]:
    """KL 正则化的策略更新：最大化 E_p[r] - beta * KL(p || p_ref)。

    每次迭代用精确梯度（相当于对 3 个候选做期望，而不是采样轨迹）。
    """
    z_ref = np.log(p_ref)
    z = z_ref.copy()
    for _ in range(steps):
        p = softmax(z)
        expected_r = float(p @ reward)
        div = kl(p, p_ref)
        # 目标对 logits 的梯度（见 Ch5 的 DPO 对照）
        grad = p * (reward - expected_r) - beta * p * (np.log(p / p_ref) - div)
        z += lr * grad
    p = softmax(z)
    return p, kl(p, p_ref)


def dpo_update(p_ref: np.ndarray, pairs: list[tuple[int, int]],
               beta: float = 2.0, lr: float = 0.3,
               steps: int = 300) -> tuple[np.ndarray, float, float]:
    """DPO：直接用偏好对优化策略，初始策略等于参考策略。

    L = -log σ(beta * [(log π_w - log π_l) - (log π_ref_w - log π_ref_l)])
    """
    z_ref = np.log(p_ref)
    z = z_ref.copy()

    def loss_and_grad(logits: np.ndarray) -> tuple[float, np.ndarray]:
        loss = 0.0
        grad = np.zeros(3)
        for w, l in pairs:
            s = beta * ((logits[w] - logits[l]) - (z_ref[w] - z_ref[l]))
            loss += np.logaddexp(0.0, -s)
            g = (sigmoid(s) - 1.0) * beta   # d(-log σ(s))/ds * ds/dz
            grad[w] += g
            grad[l] -= g
        return loss / len(pairs), grad / len(pairs)

    initial_loss, _ = loss_and_grad(z)
    for _ in range(steps):
        _, grad = loss_and_grad(z)
        z -= lr * grad

    final_loss, _ = loss_and_grad(z)
    return softmax(z), initial_loss, final_loss


def show_probs(title: str, probs: np.ndarray) -> None:
    parts = [f"{name}={probs[i]:.3f}" for i, (name, _, _) in enumerate(ANSWERS)]
    print(f"{title:<24}" + "  ".join(parts))


def main() -> None:
    print("=" * 66)
    print("玩具偏好数据：用户更喜欢 A，其次 B，最不喜欢 C")
    print("=" * 66)
    for name, text, note in ANSWERS:
        print(f"  {name}: {text}  （{note}）")
    print("  偏好对: A > B, A > C, B > C")

    # ---------- 第一步：奖励模型 ----------
    reward, init_loss, final_loss = train_reward_model(PAIRS)
    print("\n" + "=" * 66)
    print("1) RLHF 第一步：从偏好对学奖励分数（Bradley-Terry）")
    print("=" * 66)
    print(f"  损失: {init_loss:.4f} -> {final_loss:.4f}")
    for i, (name, _, _) in enumerate(ANSWERS):
        print(f"  r[{name}] = {reward[i]:+.3f}")
    order = np.argsort(-reward)
    print("  学到的偏好排序:", " > ".join(ANSWERS[i][0] for i in order))
    assert order.tolist() == [0, 1, 2], "奖励模型应学出 A > B > C"

    # ---------- 第二步：RLHF 策略优化 ----------
    p_ref = np.array([0.2, 0.5, 0.3])   # 假设 SFT 后初始策略偏爱 B
    p_rlhf, kl_div = rlhf_style_update(reward, p_ref)
    print("\n" + "=" * 66)
    print("2) RLHF 第二步：奖励 + KL 约束下更新策略")
    print("=" * 66)
    print("  初始策略 π_ref 像一个偏爱 B 的未对齐模型：")
    show_probs("  更新前", p_ref)
    show_probs("  更新后", p_rlhf)
    print(f"  与参考策略的 KL = {kl_div:.3f}（惩罚项防止跑太远）")

    # ---------- 第三步：DPO 直接偏好优化 ----------
    p_dpo, dpo_init_loss, dpo_final_loss = dpo_update(p_ref, PAIRS)
    print("\n" + "=" * 66)
    print("3) DPO：不学显式奖励，直接用偏好对更新")
    print("=" * 66)
    print(f"  DPO 损失: {dpo_init_loss:.4f} -> {dpo_final_loss:.4f}")
    show_probs("  更新前", p_ref)
    show_probs("  更新后", p_dpo)

    # ---------- 结论与验证 ----------
    assert p_rlhf[0] > p_ref[0] and p_rlhf[0] == p_rlhf.max(), \
        "RLHF 更新后更受偏好的 A 概率应上升并成为最高"
    assert p_dpo[0] > p_ref[0] and p_dpo[0] == p_dpo.max(), \
        "DPO 更新后更受偏好的 A 概率应上升并成为最高"
    assert p_dpo[0] > p_dpo[1] > p_dpo[2], "DPO 应保持 A > B > C 的排序"

    print("\n结论：两条路线都让更受偏好的回答概率上升、较差的回答下降。")
    print("      RLHF 先学奖励模型再优化策略；DPO 省掉奖励模型，")
    print("      把偏好信号直接写进损失函数。这里为便于手算，")
    print("      把候选答案当成 3 个离散动作；真实 LLM 是对 token 序列算概率。")


if __name__ == "__main__":
    main()