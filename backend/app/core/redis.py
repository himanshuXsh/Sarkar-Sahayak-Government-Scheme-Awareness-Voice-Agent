import redis.asyncio as redis

from app.core.config import get_settings

_redis = None


async def get_redis():
    global _redis
    if _redis is None:
        settings = get_settings()
        _redis = redis.from_url(settings.REDIS_URL, decode_responses=True)
    return _redis


async def close_redis():
    global _redis
    if _redis is not None:
        await _redis.close()
        _redis = None
