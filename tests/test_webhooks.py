"""
Test Stripe and Google Calendar webhook endpoints.
We mock downstream services and test signature validation, idempotency, and response codes.
"""
import json
import pytest
from unittest.mock import patch, AsyncMock

from app.core.config import settings


class TestStripeWebhook:
    @pytest.mark.asyncio
    async def test_missing_signature(self, client):
        resp = await client.post("/webhooks/stripe", json={"id": "evt_1"})
        assert resp.status_code == 400

    @pytest.mark.asyncio
    async def test_duplicate_event(self, client, mock_redis):
        # Mock idempotency to return duplicate
        mock_redis.set.return_value = None  # duplicate
        headers = {"stripe-signature": "fake_sig"}
        payload = {"id": "evt_dup", "type": "checkout.session.completed"}
        resp = await client.post("/webhooks/stripe", json=payload, headers=headers)
        assert resp.status_code == 200
        assert resp.json()["status"] == "already_processed"

    @pytest.mark.asyncio
    async def test_new_event_processing(self, client, mock_redis):
        # Not duplicate
        mock_redis.set.return_value = True
        headers = {"stripe-signature": "fake_sig"}
        payload = {"id": "evt_new", "type": "checkout.session.completed"}
        # We'll also patch the processing function to avoid real Stripe calls
        with patch("app.routers.webhooks.json.loads", return_value=payload):
            resp = await client.post("/webhooks/stripe", json=payload, headers=headers)
        assert resp.status_code == 200
        assert resp.json()["status"] == "ok"


class TestGoogleWebhook:
    @pytest.mark.asyncio
    async def test_invalid_channel_token(self, client):
        headers = {"X-Goog-Channel-Token": "wrong", "X-Goog-Resource-Id": "res"}
        resp = await client.post("/webhooks/google-calendar", json={}, headers=headers)
        assert resp.status_code == 401

    @pytest.mark.asyncio
    async def test_duplicate_message(self, client, mock_redis):
        mock_redis.set.return_value = None  # duplicate
        headers = {
            "X-Goog-Channel-Token": settings.GOOGLE_WEBHOOK_SECRET,
            "X-Goog-Resource-Id": "res_1",
            "X-Goog-Message-Number": "42",
        }
        resp = await client.post("/webhooks/google-calendar", json={}, headers=headers)
        assert resp.status_code == 200
        assert resp.json()["status"] == "already_processed"

    @pytest.mark.asyncio
    async def test_new_notification(self, client, mock_redis):
        mock_redis.set.return_value = True  # new
        headers = {
            "X-Goog-Channel-Token": settings.GOOGLE_WEBHOOK_SECRET,
            "X-Goog-Resource-Id": "res_2",
            "X-Goog-Message-Number": "43",
        }
        resp = await client.post("/webhooks/google-calendar", json={}, headers=headers)
        assert resp.status_code == 200
        assert resp.json()["status"] == "ok"