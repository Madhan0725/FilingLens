from dataclasses import dataclass
from typing import Optional
from apps.documents.models import DocumentChunk
from apps.retrieval.bm25_search import bm25_rank
from apps.retrieval.vector_store import semantic_search


@dataclass
class RetrievedChunk:
    chunk: DocumentChunk
    hybrid_score: float
    bm25_rank: Optional[int]
    semantic_rank: Optional[int]
    semantic_backend: str


def hybrid_retrieve(
    query: str,
    document_ids: Optional[list[str]] = None,
    top_k: int = 8,
    rrf_k: int = 60,
) -> list[RetrievedChunk]:
    qs = DocumentChunk.objects.select_related("document").filter(document__status="completed")
    if document_ids:
        qs = qs.filter(document_id__in=document_ids)

    chunks = list(qs)
    if not chunks:
        return []

    chunk_map = {str(c.id): c for c in chunks}
    bm25_results = bm25_rank(query, chunks, top_k=max(top_k * 2, 16))
    sem_results, sem_backend = semantic_search(
        query, chunks, document_ids=document_ids, top_k=max(top_k * 2, 16)
    )

    scores: dict[str, float] = {}
    bm25_ranks: dict[str, int] = {}
    sem_ranks: dict[str, int] = {}

    for rank, (cid, _) in enumerate(bm25_results, start=1):
        if cid in chunk_map:
            bm25_ranks[cid] = rank
            scores[cid] = scores.get(cid, 0.0) + 1.0 / (rrf_k + rank)

    for rank, (cid, _) in enumerate(sem_results, start=1):
        if cid in chunk_map:
            sem_ranks[cid] = rank
            scores[cid] = scores.get(cid, 0.0) + 1.0 / (rrf_k + rank)

    ordered = sorted(scores.items(), key=lambda item: item[1], reverse=True)[:top_k]
    return [
        RetrievedChunk(
            chunk=chunk_map[cid],
            hybrid_score=round(score, 6),
            bm25_rank=bm25_ranks.get(cid),
            semantic_rank=sem_ranks.get(cid),
            semantic_backend=sem_backend,
        )
        for cid, score in ordered
    ]
