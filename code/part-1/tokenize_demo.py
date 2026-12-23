# runnable: yes
# depends: stdlib
# usage: python code/part-1/tokenize_demo.py
# 说明：Ch4 配套示例——离线演示 BPE（Byte Pair Encoding）子词分词：
#       用内置小语料现场学习“相邻符号合并”规则，再对文本编码/解码，不联网、不下载模型。
# 可选：若环境联网且已安装 transformers，可改用任意真实模型的分词器
#       （例如 AutoTokenizer.from_pretrained(...)）对照真实词表。

import re
from collections import Counter


# 内置小语料：重复出现的单词/短语会形成高频相邻字符对，供 BPE 学习合并。
CORPUS = [
    "low", "low", "low", "low", "low",
    "lower", "lower",
    "newest", "newest", "newest", "newest", "newest", "newest",
    "widest", "widest", "widest",
    "大模型", "大模型", "大模型",
    "大模型学习语言模型",
    "智能体使用工具",
    "智能体调用工具",
]


def _merge_pair(seq: list[str], pair: tuple[str, str]) -> list[str]:
    """把序列中所有相邻的 pair 合并成一个新符号（从左到右扫描）。"""
    out: list[str] = []
    i = 0
    while i < len(seq):
        if i + 1 < len(seq) and seq[i] == pair[0] and seq[i + 1] == pair[1]:
            out.append(pair[0] + pair[1])
            i += 2
        else:
            out.append(seq[i])
            i += 1
    return out


def train_bpe(corpus: list[str], num_merges: int = 16) -> list[tuple[tuple[str, str], int]]:
    """从字符序列开始，反复合并出现次数最多的相邻符号对。

    返回 [(合并规则, 合并时的出现次数), ...]，规则按学习顺序排列。
    """
    seqs = [list(word) for word in corpus]
    learned: list[tuple[tuple[str, str], int]] = []

    for _ in range(num_merges):
        pair_counts: Counter[tuple[str, str]] = Counter()
        for seq in seqs:
            for a, b in zip(seq, seq[1:]):
                pair_counts[(a, b)] += 1

        if not pair_counts:
            break
        # 次数相同按字典序选最小，保证每次运行结果完全一致
        best_pair = min(pair_counts, key=lambda p: (-pair_counts[p], p))
        count = pair_counts[best_pair]
        if count < 2:
            break

        learned.append((best_pair, count))
        seqs = [_merge_pair(seq, best_pair) for seq in seqs]

    return learned


def encode_segment(segment: str, merges: list[tuple[str, str]]) -> list[str]:
    """对一段不含空白的文本按学习到的合并规则顺序编码。"""
    units = list(segment)
    for pair in merges:
        units = _merge_pair(units, pair)
    return units


def encode(text: str, merges: list[tuple[str, str]]) -> list[str]:
    """编码整段文本：空白原样保留为独立 token，不参与合并。"""
    tokens: list[str] = []
    for part in re.split(r"(\s+)", text):
        if not part:
            continue
        if part.isspace():
            tokens.append(part)
        else:
            tokens.extend(encode_segment(part, merges))
    return tokens


def decode(tokens: list[str]) -> str:
    """把 token 列表拼回原文（该示例所有 token 都是原文子串）。"""
    return "".join(tokens)


def main() -> None:
    learned = train_bpe(CORPUS, num_merges=16)
    merges = [pair for pair, _ in learned]

    print("=" * 56)
    print("1) 从内置小语料学习 BPE 合并规则")
    print("=" * 56)
    print(f"语料片段: {CORPUS[:6]} ...（共 {len(CORPUS)} 条）")
    print(f"学到 {len(learned)} 条合并规则（只列出前 10 条）:")
    for i, (pair, count) in enumerate(learned[:10], 1):
        print(f"  {i:2d}. {pair[0]!r} + {pair[1]!r} -> {pair[0] + pair[1]!r}"
              f"  (合并时出现 {count} 次)")

    print("\n" + "=" * 56)
    print("2) 用学到的规则编码 / 解码新文本")
    print("=" * 56)
    texts = [
        "大模型使用工具规划任务",
        "lowest newest widest",
        "Transformer 是 LLM 的核心架构。",
        "Hello, world!",
    ]

    for text in texts:
        tokens = encode(text, merges)
        restored = decode(tokens)
        print(f"原文:   {text}")
        print(f"tokens: {tokens}")
        print(f"解码:   {restored}")
        print(f"  字符数={len(text)}  token 数={len(tokens)}")
        assert restored == text, f"解码后与原文不一致：{restored!r} vs {text!r}"

    # 常见片段被合并，unseen 文本至少不会丢字
    assert len(encode("大模型使用工具", merges)) < len("大模型使用工具")
    print("\n结论：BPE 把高频字符对合并成子词；编码/解码可逆，")
    print("      没见过的字仍可退回单字符表示。真实 LLM 的 tokenizer")
    print("      就是这套思路在大规模语料与字节级词表上的工程实现。")


if __name__ == "__main__":
    main()