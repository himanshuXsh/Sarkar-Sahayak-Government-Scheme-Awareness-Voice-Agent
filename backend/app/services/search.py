import json
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.redis import get_redis
from app.models.scheme import Scheme, SchemeChunk
from app.services.embedder import embed_one, query_hash


async def search(db: AsyncSession, query: str, top_k: int = 5, category: str | None = None):
    redis = await get_redis()
    key = f"search:{query_hash(query)}:{top_k}:{category or ''}"
    try:
        cached = await redis.get(key)
        if cached:
            return json.loads(cached)
    except Exception:
        pass

    qvec = embed_one(query)
    stmt = (
        select(SchemeChunk, Scheme)
        .join(Scheme, Scheme.id == SchemeChunk.scheme_id)
        .order_by(SchemeChunk.embedding.cosine_distance(qvec))
        .limit(top_k)
    )
    if category:
        stmt = stmt.where(Scheme.category == category)
    res = await db.execute(stmt)
    rows = res.all()
    results = []
    for chunk, scheme in rows:
        results.append({
            "scheme_slug": scheme.slug,
            "scheme_name": scheme.name,
            "chunk": chunk.content,
            "score": None,
            "chunk_index": chunk.chunk_index,
        })
    payload = {"results": results}
    try:
        await redis.set(key, json.dumps(payload), ex=300)
    except Exception:
        pass
    return payload
