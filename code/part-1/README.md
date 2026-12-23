# Part 1 示例代码

本目录的所有脚本都可直接运行：离线、确定性、不需要 API key 或网络服务。
**请从仓库根目录执行**（Python ≥ 3.10，已在 Python 3.12 验证）。

> 第一次阅读的建议：先看正文里每节末尾的“只需看懂三行/三处”，再运行对应脚本；代码暂时不用逐行读，先看输出是否和正文的“期望输出”对得上。

依赖：

- `tokenize_demo.py`：仅标准库（内置小语料演示 BPE，无需下载 tokenizer）
- `ai_ml_dl_demo.py`、`alignment_demo.py`：`numpy`
- `train_mlp.py`、`attention.py`：`torch`

安装第三方依赖：

```bash
pip install numpy torch
```

| 文件 | 对应章节 | 是否可运行 | 依赖 | 运行命令 | 你会看到什么 |
|---|---|---|---|---|---|
| [`ai_ml_dl_demo.py`](ai_ml_dl_demo.py) | Ch1 | 是 | numpy | `python3 code/part-1/ai_ml_dl_demo.py` | 同一 2D 分类任务上，手写规则（64.0%）、线性 ML（96.0%）、小神经网络（100.0%）的对比，以及 AI ⊃ ML ⊃ DL 关系 |
| [`train_mlp.py`](train_mlp.py) | Ch2 | 是 | torch | `python3 code/part-1/train_mlp.py` | MLP 拟合 `sin(x)` 的 step loss（0.9893 → 0.0001）、`final loss = 0.0001`、`最大绝对误差 = 0.0617`、抽样预测值与 sin 真值对比、收敛断言 |
| [`attention.py`](attention.py) | Ch3 | 是 | torch | `python3 code/part-1/attention.py` | 输出/权重形状 `(2, 4, 8)` / `(2, 4, 4)`、一张 4×4 注意力权重表（每行和为 1），以及形状与行和校验 |
| [`tokenize_demo.py`](tokenize_demo.py) | Ch4 | 是 | stdlib | `python3 code/part-1/tokenize_demo.py` | 从内置小语料学到的 16 条 BPE 合并规则、中文/英文文本的 tokens 与解码结果、编码解码可逆校验 |
| [`alignment_demo.py`](alignment_demo.py) | Ch5 | 是 | numpy | `python3 code/part-1/alignment_demo.py` | 玩具偏好数据上 Bradley-Terry 奖励分数、RLHF 式 KL 约束更新（A 概率 0.200 → 0.984）、DPO 直接偏好更新（A 概率 0.200 → 0.808），以及好回答概率上升的结果 |

所有输出都是固定的（脚本里用了固定种子或确定性算法），你运行得到的数字应与正文示例一致。