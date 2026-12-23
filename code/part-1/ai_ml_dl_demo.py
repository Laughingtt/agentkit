# runnable: yes
# depends: numpy
# usage: python code/part-1/ai_ml_dl_demo.py
# 说明：Ch1 配套演示——用同一个二维分类任务，对比三种做法：
#       1) 人工写死规则（规则式 AI）
#       2) 从数据里学参数的线性模型（ML）
#       3) 带隐藏层的小神经网络（DL）
#       输出会展示 AI ⊃ ML ⊃ DL 的关系，以及“为什么要学非线性特征”。

import numpy as np


def make_dataset() -> tuple[np.ndarray, np.ndarray]:
    """生成 5x5 网格的确定性玩具数据。

    默认规则：x + y > 0 为正类（一条斜线边界）；
    再在左上角加一个半径为 0.5 的“非线性小岛”作为例外。
    """
    axis = [-1.0, -0.5, 0.0, 0.5, 1.0]
    xs: list[list[float]] = []
    ys: list[float] = []
    for x in axis:
        for y in axis:
            diagonal = (x + y) > 0
            island = (x + 0.75) ** 2 + (y - 0.75) ** 2 <= 0.5 ** 2
            xs.append([x, y])
            ys.append(1.0 if (diagonal or island) else 0.0)
    return np.array(xs), np.array(ys).reshape(-1, 1)


def sigmoid(z: np.ndarray) -> np.ndarray:
    """数值稳定的 sigmoid，把任意实数压到 (0, 1)。"""
    return np.where(z >= 0, 1.0 / (1.0 + np.exp(-z)),
                    np.exp(z) / (1.0 + np.exp(z)))


def accuracy(prob: np.ndarray, y: np.ndarray) -> float:
    return float(((prob > 0.5) == (y > 0.5)).mean())


def rule_predict(X: np.ndarray) -> np.ndarray:
    """手写规则：只看第一个特征 x 是否大于 0（人拍脑袋写死的简单规则）。"""
    return (X[:, 0:1] > 0).astype(float)


def train_logistic(X: np.ndarray, y: np.ndarray,
                   epochs: int = 2000, lr: float = 0.5) -> tuple[np.ndarray, np.ndarray]:
    """从数据学习线性模型（逻辑回归）：p = sigmoid(w1*x1 + w2*x2 + b)。"""
    X_aug = np.hstack([X, np.ones((len(X), 1))])
    w = np.zeros((3, 1))
    for _ in range(epochs):
        p = sigmoid(X_aug @ w)
        grad = X_aug.T @ (p - y) / len(y)
        w -= lr * grad
    return w, sigmoid(X_aug @ w)


def train_mlp(X: np.ndarray, y: np.ndarray, hidden: int = 8,
              epochs: int = 2500, lr: float = 0.5) -> tuple[np.ndarray, float]:
    """从数据学习一个 1 隐藏层小神经网络（numpy 手写反向传播）。"""
    rng = np.random.default_rng(0)
    W1 = rng.normal(0, 0.5, (2, hidden))
    b1 = np.zeros((1, hidden))
    W2 = rng.normal(0, 0.5, (hidden, 1))
    b2 = np.zeros((1, 1))

    for _ in range(epochs):
        H = np.tanh(X @ W1 + b1)              # 隐藏层：把输入变成非线性特征
        p = sigmoid(H @ W2 + b2)              # 输出层：二分类概率
        d2 = (p - y) / len(y)                 # BCE 损失对输出的梯度
        gW2 = H.T @ d2
        gb2 = d2.sum(axis=0, keepdims=True)
        dH = (d2 @ W2.T) * (1 - H ** 2)       # tanh 导数
        gW1 = X.T @ dH
        gb1 = dH.sum(axis=0, keepdims=True)
        W2 -= lr * gW2
        b2 -= lr * gb2
        W1 -= lr * gW1
        b1 -= lr * gb1

    p = sigmoid(np.tanh(X @ W1 + b1) @ W2 + b2)
    eps = 1e-9
    loss = float((-y * np.log(p + eps) - (1 - y) * np.log(1 - p + eps)).mean())
    return p, loss


def main() -> None:
    X, y = make_dataset()

    print("=" * 60)
    print("AI ⊃ ML ⊃ DL：三个包含关系")
    print("=" * 60)
    print("AI（人工智能）：让机器完成需要智能的任务")
    print(" └─ ML（机器学习）：AI 的子集，不写死规则，从数据里学参数")
    print("     └─ DL（深度学习）：ML 的子集，用多层神经网络学出非线性特征")
    print(f"\n任务：在 5x5 网格共 {len(y)} 个点上做二分类，"
          f"正类 {int(y.sum())} 个（斜线边界 + 一个小岛例外）")

    rule_acc = accuracy(rule_predict(X), y)

    w, lin_prob = train_logistic(X, y)
    lin_acc = accuracy(lin_prob, y)

    mlp_prob, mlp_loss = train_mlp(X, y)
    mlp_acc = accuracy(mlp_prob, y)

    print("\n" + "=" * 60)
    print("同一份数据上的准确率对比")
    print("=" * 60)
    print(f"{'方法':<30}{'所属类别':<12}{'准确率':>8}")
    print("-" * 50)
    print(f"{'手写规则（x > 0 判正类）':<30}{'AI（规则）':<12}{rule_acc:>7.1%}")
    print(f"{'逻辑回归（学 3 个参数）':<30}{'ML（线性）':<12}{lin_acc:>7.1%}")
    print(f"{'小神经网络（1 隐藏层）':<30}{'DL（多层）':<12}{mlp_acc:>7.1%}")

    print(f"\n逻辑回归学到的权重: w1={w[0, 0]:.2f}, w2={w[1, 0]:.2f}, b={w[2, 0]:.2f}")
    print("  → 它自动学出了接近 x+y 的斜线边界，比手写规则准得多。")
    print(f"神经网络最终损失: {mlp_loss:.4f}")
    print("  → 隐藏层能弯折决策边界，把左上角的小岛也包进来，达到 100%。")

    assert rule_acc < lin_acc < mlp_acc, (
        f"预期准确率递增，实际 rule={rule_acc}, linear={lin_acc}, mlp={mlp_acc}")
    assert mlp_acc == 1.0, f"小神经网络应完全拟合玩具数据，实际 {mlp_acc}"

    print("\n结论：三者都属于 AI；ML 靠数据学参数；DL 用多层网络学非线性特征。")
    print("      现实里的大模型就是 DL 的放大版：更多层、更多数据、更多参数。")


if __name__ == "__main__":
    main()