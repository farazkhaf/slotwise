"""
Redis connection and idempotency utilities.

Webhook idempotency strategy:
- Store processed event IDs as Redis keys with a TTL (e.g. 24h).
- Before processing a new webhook, check if the key exists.
- If it does, return a 200 response immediately (the event was already handled).
- This prevents double-charging, duplicate calendar creation, etc.
"""
import redis.asyncio as aioredis
from app.core.config import settings

# Redis connection pool – re-used across the application
redis_client = aioredis.from_url(settings.REDIS_URL, decode_responses=True)


async def is_idempotent(event_id: str, ttl: int = 86400) -> bool:
    """
    Check if an event ID has already been processed.
    - Sets the key with the given TTL if not present.
    - Returns True if the key already existed (duplicate), False otherwise.
    """
    # Use SET with NX option to atomically check and set
    was_set = await redis_client.set(event_id, "processed", nx=True, ex=ttl)
    # If was_set is None, key existed → duplicate
    return was_set is None