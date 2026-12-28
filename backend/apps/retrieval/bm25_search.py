import re
from rank_bm25 import BM25Okapi

TOKEN_RE = re.compile(r"[a-zA-Z0-9_₹]+")

STOPWORDS = {
    "the", "is", "are", "was", "were", "in", "on", "at", "of", "to", "for", "and", "or", "a", "an",
    "what", "which", "who", "how", "much", "many", "did", "does", "do", "its", "their", "this", "that",
    "with", "from", "by", "as", "be", "been", "has", "have", "had",
}


def tokenize(text: str) -> list[str]:
    tokens = [t.lower() for t in TOKEN_RE.findall(text or "")]
    return [t for t in tokens if len(t) > 1 and t not in STOPWORDS]


def bm25_rank(query: str, chunks: list, top_k: int = 12) -> list[tuple[str, float]]:
    if not chunks:
        return []
    query_tokens = tokenize(query)
    if not query_tokens:
        return []

    corpus = [tokenize(c.content) for c in chunks]
    if not any(corpus):
        return []

    bm25 = BM25Okapi(corpus)
    scores = bm25.get_scores(query_tokens)
    ranked = sorted(
        [(str(chunks[i].id), float(scores[i])) for i in range(len(chunks))],
        key=lambda item: item[1],
        reverse=True,
    )
    return [(cid, sc) for cid, sc in ranked[:top_k] if sc > 0]
