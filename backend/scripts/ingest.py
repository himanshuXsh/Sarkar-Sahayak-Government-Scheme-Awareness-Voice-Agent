import argparse, asyncio, os
os.environ.setdefault("DATABASE_URL", os.getenv("DATABASE_URL", "postgresql+asyncpg://postgres:postgres@localhost:5432/sarkar_sahayak"))
os.environ.setdefault("REDIS_URL", os.getenv("REDIS_URL", "redis://localhost:6379/0"))
os.environ.setdefault("JWT_SECRET", os.getenv("JWT_SECRET", "test-secret-at-least-32-chars-long-xxxx"))

import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy import select, delete
from app.core.config import get_settings
from app.core.db import Base
from app.models.scheme import Scheme, SchemeChunk
from app.services.chunker import chunk_scheme
from app.services.embedder import embed


async def main(source, reset):
    settings = get_settings()
    engine = create_async_engine(settings.DATABASE_URL)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as db:
        if reset:
            await db.execute(delete(SchemeChunk))
            await db.commit()
        schemes = (await db.execute(select(Scheme))).scalars().all()
        total = 0
        for s in schemes:
            await db.execute(delete(SchemeChunk).where(SchemeChunk.scheme_id == s.id))
            chunks = chunk_scheme(s)
            texts = [c["content"] for c in chunks]
            vecs = embed(texts) if texts else []
            for c, v in zip(chunks, vecs):
                db.add(SchemeChunk(scheme_id=s.id, chunk_index=c["chunk_index"], content=c["content"], embedding=v, metadata_=c["metadata"]))
            await db.commit()
            total += len(chunks)
            print(f"Ingested {s.slug}: {len(chunks)} chunks")
        print(f"Total chunks: {total}")
    await engine.dispose()


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--source", default="db", choices=["db", "dir"])
    p.add_argument("--reset", action="store_true")
    args = p.parse_args()
    asyncio.run(main(args.source, args.reset))
