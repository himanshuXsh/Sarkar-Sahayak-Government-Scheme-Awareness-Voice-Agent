"""Embedding helper using sentence-transformers (lazy import)."""
import hashlib

_model = None


def get_model():
    global _model
    if _model is None:
        from sentence_transformers import SentenceTransformer
        _model = SentenceTransformer("all-MiniLM-L6-v2")
    return _model


def embed(texts):
    m = get_model()
    vecs = m.encode(texts, normalize_embeddings=True)
    return [list(v) for v in vecs]


def embed_one(text):
    return embed([text])[0]


def query_hash(q: str) -> str:
    return hashlib.sha256(q.strip().lower().encode()).hexdigest()
