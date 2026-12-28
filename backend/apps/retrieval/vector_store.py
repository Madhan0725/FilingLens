import logging
import math
import threading
from collections import Counter
from typing import Optional
import numpy as np
from django.conf import settings
from apps.retrieval.bm25_search import tokenize

logger = logging.getLogger(__name__)

_COLLECTION_NAME = "filinglens_chunks"
_lock = threading.Lock()
_chroma_client = None
_chroma_collection = None
_embedder = None
_embedder_kind: str = "none"
_chroma_available: Optional[bool] = None
_embedder_initialized = False


def _try_init_chroma():
    global _chroma_client, _chroma_collection, _chroma_available
    if not settings.ENABLE_CHROMADB:
        return None
    if _chroma_available is not None:
        return _chroma_collection
    with _lock:
        if _chroma_available is not None:
            return _chroma_collection
        try:
            import chromadb

            _chroma_client = chromadb.PersistentClient(path=str(settings.CHROMA_PERSIST_DIR))
            _chroma_collection = _chroma_client.get_or_create_collection(
                name=_COLLECTION_NAME,
                metadata={"hnsw:space": "cosine"},
            )
            _chroma_available = True
            logger.info("Initialized ChromaDB persistent store at %s", settings.CHROMA_PERSIST_DIR)
        except Exception as exc:
            logger.warning("ChromaDB unavailable (%s); using NumPy TF-IDF semantic fallback.", exc)
            _chroma_available = False
            _chroma_collection = None
    return _chroma_collection


def _try_init_embedder():
    global _embedder, _embedder_kind, _embedder_initialized
    if _embedder_initialized:
        return _embedder, _embedder_kind
    with _lock:
        if _embedder_initialized:
            return _embedder, _embedder_kind
        try:
            from sentence_transformers import SentenceTransformer

            _embedder = SentenceTransformer(settings.EMBEDDING_MODEL)
            _embedder_kind = "sentence_transformers"
            logger.info("Loaded SentenceTransformer model '%s'", settings.EMBEDDING_MODEL)
        except Exception:
            try:
                from chromadb.utils.embedding_functions import DefaultEmbeddingFunction

                _embedder = DefaultEmbeddingFunction()
                _embedder_kind = "chroma_onnx_minilm"
                logger.info("Using ChromaDB ONNX MiniLM-L6-v2 embedding function.")
            except Exception as exc:
                logger.warning("Dense embeddings unavailable (%s); using TF-IDF fallback.", exc)
                _embedder = None
                _embedder_kind = "tfidf_cosine"
        _embedder_initialized = True
    return _embedder, _embedder_kind


def _encode_texts(texts: list[str]) -> Optional[list[list[float]]]:
    embedder, kind = _try_init_embedder()
    if embedder is None:
        return None
    if kind == "sentence_transformers":
        return embedder.encode(texts, normalize_embeddings=True).tolist()
    if kind == "chroma_onnx_minilm":
        raw = embedder(texts)
        return [list(map(float, vec)) for vec in raw]
    return None


def get_retrieval_backend_info() -> dict:
    chroma = _try_init_chroma() is not None
    _, emb_kind = _try_init_embedder()
    return {
        "vector_store": "chromadb" if chroma else "sqlite_tfidf_numpy",
        "embeddings": settings.EMBEDDING_MODEL if emb_kind == "sentence_transformers" else emb_kind,
        "hybrid_keyword": "bm25_okapi",
    }


def index_document_chunks(document_id: str, chunk_objects: list) -> None:
    if not chunk_objects:
        return
    collection = _try_init_chroma()
    if collection is None:
        return

    try:
        delete_document_chunks(document_id)
        ids = [str(c.id) for c in chunk_objects]
        texts = [c.content for c in chunk_objects]
        metadatas = [
            {
                "document_id": str(document_id),
                "page_number": int(c.page_number) if c.page_number is not None else -1,
                "sheet_name": c.sheet_name or "",
                "cell_range": c.cell_range or "",
                "source_type": c.source_type or "page_text",
            }
            for c in chunk_objects
        ]
        embeddings = _encode_texts(texts)
        if embeddings is None:
            return
        batch_size = 100
        for i in range(0, len(ids), batch_size):
            collection.add(
                ids=ids[i : i + batch_size],
                documents=texts[i : i + batch_size],
                metadatas=metadatas[i : i + batch_size],
                embeddings=embeddings[i : i + batch_size],
            )
    except Exception as exc:
        logger.warning("Failed to index document %s into ChromaDB: %s", document_id, exc)


def delete_document_chunks(document_id: str) -> None:
    collection = _try_init_chroma()
    if collection is None:
        return
    try:
        collection.delete(where={"document_id": str(document_id)})
    except Exception as exc:
        logger.warning("Failed to delete ChromaDB entries for %s: %s", document_id, exc)


def _tfidf_cosine_rank(query: str, chunks: list, top_k: int) -> list[tuple[str, float]]:
    if not chunks:
        return []
    q_tokens = tokenize(query)
    if not q_tokens:
        return []

    doc_tokens = [tokenize(c.content) for c in chunks]
    vocab: dict[str, int] = {}
    df: Counter[str] = Counter()
    for tokens in doc_tokens:
        for t in set(tokens):
            df[t] += 1
            if t not in vocab:
                vocab[t] = len(vocab)
    for t in set(q_tokens):
        if t not in vocab:
            vocab[t] = len(vocab)

    n_docs = len(chunks)
    dim = len(vocab)
    if dim == 0:
        return []

    idf = np.zeros(dim, dtype=np.float32)
    for term, idx in vocab.items():
        idf[idx] = math.log((1 + n_docs) / (1 + df.get(term, 0))) + 1.0

    q_vec = np.zeros(dim, dtype=np.float32)
    for t, cnt in Counter(q_tokens).items():
        q_vec[vocab[t]] = (1.0 + math.log(cnt)) * idf[vocab[t]]
    q_norm = float(np.linalg.norm(q_vec))
    if q_norm == 0:
        return []
    q_vec /= q_norm

    scores: list[tuple[str, float]] = []
    for chunk, tokens in zip(chunks, doc_tokens):
        if not tokens:
            continue
        d_vec = np.zeros(dim, dtype=np.float32)
        for t, cnt in Counter(tokens).items():
            d_vec[vocab[t]] = (1.0 + math.log(cnt)) * idf[vocab[t]]
        d_norm = float(np.linalg.norm(d_vec))
        if d_norm == 0:
            continue
        sim = float(np.dot(q_vec, d_vec / d_norm))
        if sim > 0:
            scores.append((str(chunk.id), sim))

    scores.sort(key=lambda item: item[1], reverse=True)
    return scores[:top_k]


def semantic_search(
    query: str,
    chunks: list,
    document_ids: Optional[list[str]] = None,
    top_k: int = 12,
) -> tuple[list[tuple[str, float]], str]:
    if not chunks:
        return [], "none"

    collection = _try_init_chroma()
    if collection is not None:
        try:
            q_emb = _encode_texts([query])
            if q_emb is not None:
                where = None
                if document_ids:
                    if len(document_ids) == 1:
                        where = {"document_id": str(document_ids[0])}
                    else:
                        where = {"document_id": {"$in": [str(d) for d in document_ids]}}
                n_results = min(top_k, len(chunks))
                res = collection.query(
                    query_embeddings=q_emb,
                    n_results=n_results,
                    where=where,
                )
                ids = res.get("ids", [[]])[0]
                distances = res.get("distances", [[]])[0]
                results = []
                for cid, dist in zip(ids, distances):
                    sim = max(0.0, 1.0 - float(dist))
                    results.append((cid, sim))
                if results:
                    return results, "chromadb"
        except Exception as exc:
            logger.warning("ChromaDB query failed (%s); falling back to TF-IDF cosine.", exc)

    return _tfidf_cosine_rank(query, chunks, top_k), "tfidf_cosine"
