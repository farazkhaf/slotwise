"""A receipt is durable only if its booking/calendar effects succeed."""
from unittest.mock import AsyncMock, patch
import pytest
from sqlalchemy import func, select
from app.models.booking import Booking, BookingState
from app.models.calendar_event import CalendarEventSyncLog
from app.models.payment import Payment
from app.models.webhook import WebhookReceipt


async def seed_checkout(client):
    from datetime import datetime, timedelta, timezone
    consultant = (await client.post("/consultants/", json={
        "email": "consultant@example.com", "name": "Consultant",
    })).json()
    start = datetime.now(timezone.utc) + timedelta(days=2)
    slot = (await client.post(f"/consultants/{consultant['id']}/slots", json={
        "start_time": start.isoformat(), "end_time": (start + timedelta(hours=1)).isoformat(),
    })).json()
    response = await client.post("/bookings/", json={
        "slot_id": slot["id"], "client_email": "client@example.com", "client_name": "Client",
    })
    assert response.status_code == 201, response.text
    return consultant, slot, response.json()


async def test_failed_calendar_delivery_rolls_back_receipt_and_payment(client, session_factory):
    _, _, booking = await seed_checkout(client)
    checkout = booking["checkout_url"]
    with patch("app.services.calendar_service.calendar_provider.create_event",
               new=AsyncMock(side_effect=RuntimeError("temporary calendar outage"))):
        with pytest.raises(RuntimeError, match="temporary calendar outage"):
            await client.post(checkout + "/complete")
    async with session_factory() as db:
        assert await db.scalar(select(func.count()).select_from(WebhookReceipt)) == 0
        assert await db.scalar(select(Payment.status)) == "unpaid"
        assert await db.scalar(select(Booking.state)) == BookingState.REQUESTED
    assert (await client.post(checkout + "/complete")).json() == {"status": "ok"}
    assert (await client.post(checkout + "/complete")).json() == {"status": "already_processed"}
    async with session_factory() as db:
        assert await db.scalar(select(func.count()).select_from(WebhookReceipt)) == 1
        assert await db.scalar(select(func.count()).select_from(CalendarEventSyncLog)) == 1
        assert await db.scalar(select(Booking.state)) == BookingState.CONFIRMED
