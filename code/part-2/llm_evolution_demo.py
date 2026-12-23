# runnable: yes
# depends: stdlib
# usage: python3 code/part-2/llm_evolution_demo.py
# 说明：Ch6 配套演示——用极小的计数/对齐“玩具模型”模拟 LLM 家族的三条架构路线：
#   1) Encoder-only（只编码路线）：双向看上下文，做“完形填空”
#   2) Decoder-only（只解码路线）：只看左边，从左到右续写
#   3) Encoder-Decoder（先编码再解码路线）：编码器读完整输入，解码器逐步生成输出
# 这里不训练真实 Transformer，重点看三种架构的信息流向与擅长任务。

from collections import Counter, defaultdict


CORPUS = [
    ["小猫", "吃", "鱼", "。"],
    ["小猫", "吃", "鱼", "。"],
    ["小猫", "吃", "老鼠", "。"],
    ["小狗", "吃", "骨头", "。"],
    ["小猫", "喜欢", "鱼", "。"],
]
VOCAB = sorted({tok for sent in CORPUS for tok in sent} - {"。"})


def _bigram_counts():
    """统计语料中的相邻词频：counts[左词][右词]。"""
    counts: defaultdict[str, Counter[str]] = defaultdict(Counter)
    totals: Counter[str] = Counter()
    for sent in CORPUS:
        for left, right in zip(sent, sent[1:]):
            counts[left][right] += 1
            totals[left] += 1
    return counts, totals


# ====================== 1) Encoder-only：双向完形填空 ======================
def encoder_only_masked_predict(context_left: str, context_right: str) -> list[tuple[str, ...]]:
    """像 Encoder-only 路线的 [MASK] 预测：候选词同时看左邻和右邻（双向上下文）。

    真实的 Encoder-only 模型用双向 Transformer 学这些概率；这里用加一平滑的 bigram 计数代替。
    """
    counts, totals = _bigram_counts()
    vocab_size = len(VOCAB) + 1  # +1 把句号 "。" 算进候选空间
    ranked: list[tuple[str, float, float, float]] = []
    for cand in VOCAB:
        # 左：P(候选 | 左邻)     右：P(右邻 | 候选)
        p_left = (counts[context_left][cand] + 1) / (totals[context_left] + vocab_size)
        p_right = (counts[cand][context_right] + 1) / (totals[cand] + vocab_size)
        ranked.append((cand, p_left, p_right, p_left * p_right))
    ranked.sort(key=lambda item: (-item[3], item[0]))
    return ranked


# ====================== 2) Decoder-only：因果续写 ======================
def decoder_only_generate(prompt: list[str], max_new: int = 4) -> list[tuple[str, float]]:
    """像 Decoder-only 路线的续写：只看左侧上下文，一步步贪心选下一个 token。

    真实的 Decoder-only 模型用因果掩码 Transformer 算下一个 token 分布；这里用 bigram 条件概率。
    """
    counts, totals = _bigram_counts()
    tokens = list(prompt)
    trace: list[tuple[str, float]] = []
    for _ in range(max_new):
        last = tokens[-1]
        if totals[last] == 0:
            break
        candidates = counts[last]
        # 按 (概率降序, 词字典序) 选，保证结果确定
        nxt = min(candidates, key=lambda tok: (-candidates[tok] / totals[last], tok))
        prob = candidates[nxt] / totals[last]
        trace.append((nxt, prob))
        tokens.append(nxt)
        if nxt == "。":
            break
    return trace


# ====================== 3) Encoder-Decoder：序列到序列 ======================
def encoder_decoder_reverse(source: list[str]) -> tuple[list[str], list[dict[str, float]]]:
    """像 Encoder-Decoder 路线的编码器-解码器：读完整输入序列，再逐步生成目标序列。

    玩具任务 = 逆序输出。这里用查表模拟“已经学好的对齐”：
    解码第 t 步把全部注意力放到源序列倒数第 t 个位置。
    真实模型通过交叉注意力（cross-attention）学出这些权重。
    """
    encoder_states = list(source)          # 编码器读完整个源序列
    output: list[str] = []
    attention_trace: list[dict[str, float]] = []
    for step in range(len(source)):
        target_pos = len(source) - 1 - step
        weights = {
            tok: (1.0 if pos == target_pos else 0.0)
            for pos, tok in enumerate(encoder_states)
        }
        attention_trace.append(weights)
        # 按注意力权重挑出权重最大的源 token
        output.append(max(weights, key=lambda tok: weights[tok]))
    return output, attention_trace


def main() -> None:
    print("=" * 68)
    print("Ch6 主线：三条架构路线看同一个迷你语料")
    print("语料示例:", ["".join(s) for s in CORPUS[:3]], "...")
    print("=" * 68)

    # ---------- Encoder-only ----------
    print("\n[1] Encoder-only（只编码路线）：双向看上下文，适合理解 / 完形填空")
    left, right = "小猫", "鱼"
    ranked = encoder_only_masked_predict(left, right)
    print(f"    输入: {left} [MASK] {right} 。")
    print(f"    {'候选':<6}{'P(候选|左)':>12}{'P(右|候选)':>12}{'联合分':>10}")
    for cand, p_left, p_right, joint in ranked[:3]:
        mark = "  <- 选中" if cand == ranked[0][0] else ""
        print(f"    {cand:<6}{p_left:>12.3f}{p_right:>12.3f}{joint:>10.3f}{mark}")
    assert ranked[0][0] == "吃", f"完形填空应预测出“吃”，实际 {ranked[0][0]}"
    print("    信息流：左右两侧都参与打分 → 输出被遮住的词。")

    # ---------- Decoder-only ----------
    print("\n[2] Decoder-only（只解码路线）：因果掩码，只看左边，逐词生成")
    prompt = ["小猫"]
    trace = decoder_only_generate(prompt)
    seq = prompt + [tok for tok, _ in trace]
    print("    提示:", " ".join(prompt))
    for i, (tok, prob) in enumerate(trace, 1):
        prev = seq[i - 1]
        print(f"    第 {i} 步: {prev} -> {tok}   P({tok} | {prev}) = {prob:.3f}")
    print("    生成结果:", " ".join(seq))
    assert "".join(seq) == "小猫吃鱼。", f"续写结果异常：{seq}"
    print("    信息流：当前位置只能看见左边的词 → 天然适合“预测下一个 token”。")

    # ---------- Encoder-Decoder ----------
    print("\n[3] Encoder-Decoder（先编码再解码路线）：编码器读全句，解码器交叉注意源序列")
    source = ["甲", "乙", "丙"]
    output, attn_trace = encoder_decoder_reverse(source)
    print("    源序列:", source, " 玩具任务：逆序输出")
    print("    编码器状态:", source)
    for step, (tok, weights) in enumerate(zip(output, attn_trace), 1):
        w_str = " ".join(f"{k}:{v:.0f}" for k, v in weights.items())
        print(f"    解码步 {step}: 注意力权重 {{{w_str}}} -> 输出 {tok!r}")
    print("    输出序列:", output)
    assert output == list(reversed(source)), f"逆序结果错误：{output}"
    print("    信息流：编码器吃完整输入，解码器用自己的输入 + 源序列注意力产出目标。")

    print("\n" + "=" * 68)
    print("演进小结")
    print("=" * 68)
    print("  Encoder-only ：双向理解，擅长分类、抽取、完形填空")
    print("  Decoder-only ：单向生成，“预测下一个 token”一个目标通吃")
    print("  Encoder-Decoder：输入→输出序列转换，擅长翻译/摘要")
    print("  2020 年后的主线：Decoder-only 因目标统一、易于堆规模，成为通用 LLM 主力。")
    print("  （注：本 demo 用计数/对齐模拟信息流；真实模型用注意力与海量参数学习概率。）")


if __name__ == "__main__":
    main()