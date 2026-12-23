# runnable: yes
# depends: numpy（Python 3.10+ 标准库 + numpy）；无需 API key
# usage: python code/part-5/naive_rag.py
#
# Ch23 23.9 的 Naive RAG 端到端——离线本地版。
# 原版用 chromadb + openai；这里用 stdlib + numpy 实现两个等价的小零件：
#   - LocalEmbedder：按字符 unigram + bigram 建 TF-IDF 向量（确定性、离线）
#   - LocalVectorStore：内存里按余弦相似度找最近的 k 块
# 流程与正文完全一致：切块 → 建索引 → 检索 → 拼提示词 → 回答。
# 真实系统里，把 LocalEmbedder 换成 embedding API、把 LocalVectorStore 换成
# 向量库，接口不变。

import math

import numpy as np

COLLECTION = "handbook"
MODEL = "local-extractive-answerer"
EMBED_MODEL = "local-tfidf-char-ngram"

# 一小段假装的手册原文。真实场景里这可以是几十份 PDF，
# 但流程一模一样：切块 → 向量化 → 检索。
DOCS = [
    "年假制度：入职满一年享有 5 天年假，满三年每年加 1 天，上限 15 天。",
    "报销制度：单笔超过 200 元的差旅需在出差结束后 30 天内提交发票。",
    "报销制度：餐费每人每天上限 100 元，需附带餐厅小票。",
    "加班制度：工作日加班按 1.5 倍计加班费，休息日按 2 倍计。",
]


# ---- 本地 embedding：字符 unigram + bigram 的 TF-IDF 向量 -------------------

class LocalEmbedder:
    """确定性的本地向量器：中文按字符与二元组切词，避免依赖外部分词库。"""

    def __init__(self):
        self.vocab: dict[str, int] = {}
        self.idf: dict[str, float] = {}

    @staticmethod
    def _tokens(text: str) -> list[str]:
        clean = "".join(ch.lower() for ch in text if not ch.isspace())
        unigrams = list(clean)
        bigrams = [clean[i:i + 2] for i in range(len(clean) - 1)]
        return unigrams + bigrams

    def fit(self, texts: list) -> "LocalEmbedder":
        """在语料上统计词表与 IDF；真实系统里这一步由 embedding 模型隐式完成。"""
        df: dict[str, int] = {}
        for text in texts:
            for tok in set(self._tokens(text)):
                df[tok] = df.get(tok, 0) + 1
        self.vocab = {tok: i for i, tok in enumerate(sorted(df))}
        n = len(texts)
        self.idf = {tok: math.log((n + 1) / (cnt + 1)) + 1 for tok, cnt in df.items()}
        return self

    def __call__(self, texts: list) -> list:
        vectors = []
        for text in texts:
            vec = np.zeros(len(self.vocab), dtype=np.float32)
            for tok in self._tokens(text):
                if tok in self.vocab:
                    vec[self.vocab[tok]] += self.idf[tok]
            norm = float(np.linalg.norm(vec))
            if norm:
                vec /= norm
            vectors.append(vec)
        return vectors


class LocalVectorStore:
    """极简内存向量库，模仿 chroma 的 add / query 接口。"""

    def __init__(self, name: str):
        self.name = name
        self.ids: list[str] = []
        self.documents: list[str] = []
        self.embeddings: list = []

    def add(self, ids: list, documents: list, embeddings: list):
        self.ids.extend(ids)
        self.documents.extend(documents)
        self.embeddings.extend(embeddings)

    def query(self, query_embeddings: list, n_results: int = 2) -> dict:
        q = np.asarray(query_embeddings[0], dtype=np.float32)
        scores = [float(q @ np.asarray(e, dtype=np.float32)) for e in self.embeddings]
        order = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)
        top = order[:n_results]
        return {
            "documents": [[self.documents[i] for i in top]],
            "distances": [[1.0 - scores[i] for i in top]],
        }


# ---- 第 1 段：切块（chunker）------

def split_text(text: str, size: int = 60, overlap: int = 15) -> list:
    """按字符数切块，相邻两块故意重叠一部分。

    重叠是为了防"一句话被切断"：切点两侧的半句话，
    因为重叠而至少有一块里是完整的。
    """
    chunks, start = [], 0
    while start < len(text):
        chunks.append(text[start:start + size])
        start += size - overlap
    return chunks


def build_index(chunks: list, embed_fn) -> LocalVectorStore:
    """把每一块向量化后存进向量库。向量库对外只暴露一个接口：按向量找最近的 k 块。"""
    if hasattr(embed_fn, "fit"):
        embed_fn.fit(chunks)
    client = LocalVectorStore(COLLECTION)
    col = client
    vectors = embed_fn(chunks)
    col.add(ids=[str(i) for i in range(len(chunks))],
            documents=chunks, embeddings=vectors)
    return col


# ---- 第 2 段：检索（retriever）------

def retrieve(col, query: str, embed_fn, top_k: int = 2) -> list:
    """把问题也向量化一次，然后要回最相似的几块。"""
    qv = embed_fn([query])[0]
    return col.query(query_embeddings=[qv], n_results=top_k)["documents"][0]


# ---- 第 3 段：把检索结果塞进提示词，然后交给模型作答 ----

PROMPT = """你是公司的行政助手。只根据下面这几段原文回答，
原文里没有的信息一律回答"这个我不确定，去问 HR"。

原文：
{context}

问题：{question}
"""


def answer(context_chunks: list, question: str) -> str:
    """离线玩具"模型"：只从命中的原文里挑与问题重合最多的一句。

    真实项目里这里会调 LLM；本 demo 保持同一个函数契约（context + question -> str），
    演示"原文里没有就别编"的提示词约束。
    """
    if not context_chunks:
        return "这个我不确定，去问 HR"
    ignore = set("？?，。；：、 \n的怎么呢吗和与")
    qchars = set(question) - ignore
    best = max(context_chunks, key=lambda c: len(qchars & set(c)))
    if len(qchars & set(best)) < 2:
        return "这个我不确定，去问 HR"
    return f"根据原文：{best}"


# ---- 第 4 段：入口 ----

def main():
    embed_fn = LocalEmbedder()  # 真机上换成能吐出向量的 embedding API 调用
    chunks = [c for d in DOCS for c in split_text(d)]
    print(f"[切块] {len(DOCS)} 篇文档 → {len(chunks)} 块：")
    for i, c in enumerate(chunks):
        print(f"  #{i}（{len(c)} 字）：{c}")

    col = build_index(chunks, embed_fn)
    question = "出差住宿费怎么报？"
    hit = retrieve(col, question, embed_fn)
    print(f"\n[检索] 问题：{question}")
    print(f"  向量维度={len(embed_fn.vocab)}（字符 unigram + bigram）")
    for i, c in enumerate(hit, 1):
        print(f"  top-{i}：{c}")

    prompt = PROMPT.format(
        context="\n".join(f"- {c}" for c in hit), question=question)
    print("\n[拼提示词] 送给模型的上下文：")
    for line in prompt.splitlines():
        if line.strip():
            print("  " + line)

    print("\n[回答]")
    print(" ", answer(hit, question))
    print("\n注意：命中块讲的是“出差发票期限”，不是“住宿费标准”——"
          "这正是把 Naive RAG 的局限露出来的地方（见 23.9 与 23.11）。")


if __name__ == "__main__":
    main()