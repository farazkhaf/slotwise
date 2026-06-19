"""
Idempotency utility – wrapper around Redis for webhook deduplication.

Uses the SET NX command with a TTL to record processed event IDs.
If the key already exists, the event has been handled and should be ignored.
"""
from app.core.redis import redis_client


async def check_and_set_idempotency(event_id: str, ttl: int = 86400) -> bool:
    """
    Returns True if the event ID already exists (duplicate), else sets it and returns False.
    """
    was_set = await redis_client.set(event_id, "processed", nx=True, ex=ttl)
    return was_set is None  # None means key existed → duplicate