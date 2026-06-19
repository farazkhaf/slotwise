"""
Test the idempotency utility with mocked Redis.
"""
import pytest
from unittest.mock import AsyncMock
from app.utils.idempotency import check_and_set_idempotency


class TestIdempotency:
    @pytest.mark.asyncio
    async def test_first_call_not_duplicate(self, mock_redis):
        # First call: SET returns True (key was set) → not duplicate
        mock_redis.set.return_value = True
        result = await check_and_set_idempotency("evt_123")
        assert result is False  # False means not duplicate

    @pytest.mark.asyncio
    async def test_second_call_duplicate(self, mock_redis):
        # Second call: SET returns None (key already existed) → duplicate
        mock_redis.set.return_value = None
        result = await check_and_set_idempotency("evt_123")
        assert result is True  # True means duplicate

    @pytest.mark.asyncio
    async def test_ttl_passed_correctly(self, mock_redis):
        await check_and_set_idempotency("evt_abc", ttl=3600)
        mock_redis.set.assert_called_with("evt_abc", "processed", nx=True, ex=3600)