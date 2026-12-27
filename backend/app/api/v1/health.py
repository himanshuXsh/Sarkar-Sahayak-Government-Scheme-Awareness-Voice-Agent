from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_db
from app.core.redis import get_redis

router = APIRouter(tags=["health"])


@router.get("/health")
async def health(db: AsyncSession = Depends(get_db), redis_client=Depends(get_redis)):
    db_ok = False
    redis_ok = False
    try:
        await db.execute(text("SELECT 1"))
        db_ok = True
    except Exception:
        db_ok = False
    try:
        await redis_client.ping()
        redis_ok = True
    except Exception:
        redis_ok = False
    if not (db_ok and redis_ok):
        raise HTTPException(status_code=503, detail={"status": "degraded", "db": db_ok, "redis": redis_ok})
    return {"status": "ok", "db": db_ok, "redis": redis_ok}
