# runnable: yes
# depends: numpy
# usage: python3 code/part-2/modern_variants_demo.py
# 说明：Ch7 配套演示——用 numpy 实现现代 LLM 的四个常见组件：
#       RMSNorm、RoPE（旋转位置编码）、SwiGLU、GQA（分组查询注意力），
#       并逐项验证形状与关键数值性质（归一化、相对位置、门控、KV 头共享）。

import numpy as np


# ====================== 1) RMSNorm ======================
def rms_norm(x: np.ndarray, weight: np.ndarray, eps: float = 1e-6) -> np.ndarray:
    """只用均方根做缩放，不减均值；比 LayerNorm 少一次求均值。"""
    rms = np.sqrt(np.mean(x * x, axis=-1, keepdims=True) + eps)
    return x / rms * weight


def demo_rmsnorm() -> None:
    print("=" * 68)
    print("1) RMSNorm：x / sqrt(mean(x^2)) * weight")
    print("=" * 68)
    x = np.array([[1.0, -2.0, 3.0, -4.0],
                  [0.5, 0.5, -1.5, 2.5]])
    weight = np.array([1.0, 1.2, 0.8, 0.9])
    y = rms_norm(x, weight)
    print(f"输入形状: {x.shape}，输出形状: {y.shape}")
    print("输入:\n", x)
    print("输出（保留 3 位小数）:\n", np.round(y, 3))

    # 去掉 weight 后，每一行的均方根应回到 1
    normalized = y / weight
    rms_rows = np.sqrt(np.mean(normalized ** 2, axis=-1))
    assert np.allclose(rms_rows, 1.0, atol=1e-5), f"归一化后 RMS 应为 1，实际 {rms_rows}"
    # RMSNorm 对整体缩放不敏感：输入放大 3 倍，输出几乎不变
    assert np.allclose(rms_norm(3 * x, weight), y, atol=1e-5)
    print(f"归一化后各行 RMS: {np.round(rms_rows, 6)}  -> 均为 1")
    print("缩放检查: rms_norm(3x) ≈ rms_norm(x) ✓（自动抵消整体缩放）")
    print("结论：不做减均值，只除均方根；实现简单、计算更省。")


# ====================== 2) RoPE ======================
def rope(x: np.ndarray, positions: np.ndarray, base: float = 10000.0) -> np.ndarray:
    """旋转位置编码：对每一对相邻维度 (2i, 2i+1) 按位置旋转一个角度。

    x: shape (seq_len, head_dim)，head_dim 必须为偶数。
    positions: shape (seq_len,)，每个位置的整数索引。
    """
    d = x.shape[-1]
    assert d % 2 == 0, "head_dim 必须为偶数"
    inv_freq = base ** (-np.arange(0, d, 2) / d)      # 不同维度对频率不同
    angles = positions[:, None] * inv_freq[None, :]    # (seq_len, d/2)
    cos, sin = np.cos(angles), np.sin(angles)
    x_even, x_odd = x[:, 0::2], x[:, 1::2]
    out = np.empty_like(x)
    out[:, 0::2] = x_even * cos - x_odd * sin
    out[:, 1::2] = x_even * sin + x_odd * cos
    return out


def _rope_one(vec: np.ndarray, pos: int) -> np.ndarray:
    return rope(vec[None, :], np.array([pos]))[0]


def demo_rope() -> None:
    print("\n" + "=" * 68)
    print("2) RoPE：把位置变成旋转角度，让点积只依赖相对距离")
    print("=" * 68)
    d = 8
    rng = np.random.default_rng(1)
    q0 = rng.normal(size=d)
    k0 = rng.normal(size=d)

    q_rot = _rope_one(q0, 7)
    assert np.allclose(np.linalg.norm(q_rot), np.linalg.norm(q0), atol=1e-6)
    print(f"向量长度保持不变: ||q||={np.linalg.norm(q0):.4f}, "
          f"||RoPE(q,7)||={np.linalg.norm(q_rot):.4f}")

    # 相对位置性质：固定 q、k，当位置差 n-m 相同时，注意力打分相同
    scores = []
    for m, n in [(0, 1), (5, 6), (20, 21)]:
        score = float(np.dot(_rope_one(q0, m), _rope_one(k0, n)))
        scores.append(score)
        print(f"  q 在位置 {m:2d}、k 在位置 {n:2d}（距离 1）-> 点积 = {score:+.6f}")
    assert np.allclose(scores, scores[0], atol=1e-5), \
        f"相同相对距离应得到相同点积，实际 {scores}"

    far_score = float(np.dot(_rope_one(q0, 0), _rope_one(k0, 4)))
    print(f"  q 在位置  0、k 在位置  4（距离 4）-> 点积 = {far_score:+.6f}")
    assert abs(far_score - scores[0]) > 1e-4, "距离变化时点积应改变"
    print("结论：旋转后保留向量长度；打分随相对位置差变化，而不是绝对位置。")


# ====================== 3) SwiGLU ======================
def silu(z: np.ndarray) -> np.ndarray:
    return z / (1.0 + np.exp(-z))


def swiglu(x: np.ndarray, W_gate: np.ndarray,
           W_up: np.ndarray, W_down: np.ndarray) -> np.ndarray:
    """SwiGLU 前馈层：SiLU(x W_gate) ⊙ (x W_up)，再投影回原维度。"""
    gate = silu(x @ W_gate)
    up = x @ W_up
    return (gate * up) @ W_down


def demo_swiglu() -> None:
    print("\n" + "=" * 68)
    print("3) SwiGLU：用 SiLU 门控筛选信息的前馈层")
    print("=" * 68)
    rng = np.random.default_rng(7)
    x = rng.normal(size=(2, 4))
    hidden = 6
    W_gate = rng.normal(0, 0.5, size=(4, hidden))
    W_up = rng.normal(0, 0.5, size=(4, hidden))
    W_down = rng.normal(0, 0.5, size=(hidden, 4))

    out = swiglu(x, W_gate, W_up, W_down)
    print(f"输入: {x.shape}  -> 门控/上投影: {x.shape}→{x.shape[0]}x{hidden}  "
          f"-> 输出: {out.shape}")
    print(f"输出前 2 个值: {np.round(out[0, :2], 4)}")
    assert out.shape == x.shape, f"输出形状错误：{out.shape}"

    # 门控全为 0 时，SiLU(0)=0，整个输出严格为 0：说明门控确实在筛选信息
    zero_gate = swiglu(x, np.zeros_like(W_gate), W_up, W_down)
    assert np.allclose(zero_gate, 0.0), "门控为 0 时输出应为 0"
    print("把 W_gate 置零 -> 输出全为 0 ✓（门控关闭则会切断信息流）")
    print("结论：两条投影一条算“门”，一条算“值”，逐元素相乘后再降维；")
    print("      比普通两层 FFN 多一个门控矩阵，表达力更强。")


# ====================== 4) GQA ======================
def softmax_last(x: np.ndarray) -> np.ndarray:
    z = x - x.max(axis=-1, keepdims=True)
    e = np.exp(z)
    return e / e.sum(axis=-1, keepdims=True)


def gqa_attention(Q: np.ndarray, K: np.ndarray, V: np.ndarray,
                  n_rep: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """分组查询注意力：K/V 只有少量头，复制 n_rep 份给一组 Q 头共用。

    Q: (seq, n_heads, d)，K/V: (seq, n_kv_heads, d)。
    """
    K_rep = np.repeat(K, n_rep, axis=1)   # 每组 query 共享同一份 K
    V_rep = np.repeat(V, n_rep, axis=1)
    scores = np.einsum("qhd,khd->hqk", Q, K_rep) / np.sqrt(Q.shape[-1])
    attn = softmax_last(scores)
    out = np.einsum("hqk,khd->qhd", attn, V_rep)
    return out, attn, K_rep


def demo_gqa() -> None:
    print("\n" + "=" * 68)
    print("4) GQA：多个 Query 头共享一组 Key/Value 头")
    print("=" * 68)
    rng = np.random.default_rng(2)
    seq_len, n_heads, n_kv_heads, d = 3, 8, 2, 4
    n_rep = n_heads // n_kv_heads
    Q = rng.normal(size=(seq_len, n_heads, d))
    K = rng.normal(size=(seq_len, n_kv_heads, d))
    V = rng.normal(size=(seq_len, n_kv_heads, d))

    out, attn, K_rep = gqa_attention(Q, K, V, n_rep)
    print(f"Q 形状 (seq, heads, d) = {Q.shape}")
    print(f"K/V 形状 (seq, kv_heads, d) = {K.shape}，每组 {n_rep} 个 Q 头共享 1 组 KV")
    print(f"注意力权重形状 (heads, seq_q, seq_k) = {attn.shape}")
    print(f"输出形状 (seq, heads, d) = {out.shape}")
    assert out.shape == (seq_len, n_heads, d), f"输出形状错误：{out.shape}"
    assert np.allclose(attn.sum(axis=-1), 1.0, atol=1e-5), "注意力权重行和应为 1"
    # 前 4 个 query 头共享第 0 组 K，后 4 个共享第 1 组 K
    assert np.allclose(K_rep[:, :4], K[:, 0:1]) and np.allclose(K_rep[:, 4:], K[:, 1:2])
    print("校验：8 个头中每 4 个共享同一份 K；attn 权重行和为 1 ✓")

    mha_kv = 2 * n_heads * d      # K + V，每个 token
    gqa_kv = 2 * n_kv_heads * d
    print(f"每 token 的 KV 缓存元素数：MHA={mha_kv}，GQA={gqa_kv}，"
          f"降到 {gqa_kv / mha_kv:.0%}")
    print("结论：减少 KV 头数就能显著省显存/带宽，同时保留多头查询的表达力。")


def main() -> None:
    demo_rmsnorm()
    demo_rope()
    demo_swiglu()
    demo_gqa()
    print("\n" + "=" * 68)
    print("全部通过：四个现代 LLM 组件形状正确、关键数值性质成立。")
    print("=" * 68)


if __name__ == "__main__":
    main()