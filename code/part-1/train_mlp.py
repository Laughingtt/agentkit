# runnable: yes
# depends: torch
# usage: python code/part-1/train_mlp.py
# 说明：Ch2 配套示例——用一个最小 MLP（2 层隐藏层）拟合 y = sin(x)，
#       演示“前向传播 → 算损失 → 反向传播 → 更新参数”的 PyTorch 训练基本流程。

import torch
import torch.nn as nn
import torch.optim as optim


class MLP(nn.Module):
    """最小 MLP：输入 1 → 隐藏 32 → 隐藏 32 → 输出 1"""

    def __init__(self) -> None:
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(1, 32),
            nn.ReLU(),
            nn.Linear(32, 32),
            nn.ReLU(),
            nn.Linear(32, 1),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.net(x)


def main() -> None:
    torch.manual_seed(0)
    x = torch.linspace(-2 * torch.pi, 2 * torch.pi, 200).reshape(-1, 1)
    y = torch.sin(x)

    model = MLP()
    optimizer = optim.Adam(model.parameters(), lr=1e-2)
    loss_fn = nn.MSELoss()

    for step in range(1000):
        pred = model(x)
        loss = loss_fn(pred, y)
        optimizer.zero_grad()      # 清空上一步累积的梯度
        loss.backward()            # 反向传播计算梯度
        optimizer.step()           # 用梯度更新网络参数
        if step % 200 == 0:
            print(f"step {step:4d}  loss={loss.item():.4f}")

    with torch.no_grad():
        pred = model(x)
        final_loss = loss_fn(pred, y).item()
        max_err = (pred - y).abs().max().item()

    print(f"final loss = {final_loss:.4f}")
    print(f"最大绝对误差 = {max_err:.4f}")
    print("\n抽样对比（学到的拟合值 vs sin 真值）:")
    for idx in (0, 50, 100, 150, 199):
        print(f"  x={x[idx, 0].item():+.2f}  pred={pred[idx, 0].item():+.4f}  "
              f"sin={y[idx, 0].item():+.4f}")

    assert final_loss < 0.01, f"训练未收敛：final loss = {final_loss}"
    assert max_err < 0.1, f"拟合误差过大：max_err = {max_err}"
    print("\nOK：MLP 已学会拟合 sin(x)")


if __name__ == "__main__":
    main()