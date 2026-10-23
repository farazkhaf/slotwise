"""Situational regressions for booking boundaries and delayed provider messages."""
from datetime import datetime, timedelta, timezone
from unittest.mock import patch
from uuid import UUID

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.models.booking import Booking, BookingState
from app.models.payment import Payment
from app.models.webhook import WebhookReceipt
from test_idempotency import seed_checkout
from test_webhooks import deliver


@pytest.mark.parametrize("elapsed_minutes", [0, 30])
async def test_slot_at_or_after_start_is_neither_listed_nor_reservable(
    client, session_factory, elapsed_minutes,
):
    owner, slot, booking = await seed_checkout(client)
    assert (await client.post(f"/bookings/{booking['id']}/cancel")).status_code == 200
    start = datetime.fromisoformat(slot["start_time"])
    now = start + timedelta(minutes=elapsed_minutes)

    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return now.astimezone(tz) if tz else now.replace(tzinfo=None)

    with patch("app.services.availability.datetime", Clock), patch(
        "app.services.booking_service.datetime", Clock,
    ):
        available = await client.get(f"/bookings/availability/{owner['id']}")
        assert available.json() == []
        response = await client.post("/bookings/", json={
            "slot_id": slot["id"], "client_email": "late@example.com", "client_name": "Late",
        })
        assert response.status_code == 409

    async with session_factory() as db:
        assert await db.scalar(select(func.count()).select_from(Booking)) == 1
        assert await db.scalar(select(func.count()).select_from(Payment)) == 1


async def test_offsets_are_normalized_and_adjacent_intervals_remain_bookable(client):
    owner_response = await client.post("/consultants/", json={
        "email": "timezone@example.com", "name": "Timezone",
    })
    assert owner_response.status_code == 201
    owner = owner_response.json()
    endpoint = f"/consultants/{owner['id']}/slots"
    start = datetime.now(timezone.utc) + timedelta(days=2)
    end = start + timedelta(hours=1)
    plus_five = timezone(timedelta(hours=5))
    minus_four = timezone(timedelta(hours=-4))
    first = await client.post(endpoint, json={
        "start_time": start.astimezone(plus_five).isoformat(),
        "end_time": end.astimezone(plus_five).isoformat(),
    })
    assert first.status_code == 201, first.text
    overlap = await client.post(endpoint, json={
        "start_time": (start + timedelta(minutes=30)).isoformat(),
        "end_time": (end + timedelta(minutes=30)).isoformat(),
    })
    assert overlap.status_code == 409
    adjacent = await client.post(endpoint, json={
        "start_time": end.astimezone(minus_four).isoformat(),
        "end_time": (end + timedelta(hours=1)).astimezone(minus_four).isoformat(),
    })
    assert adjacent.status_code == 201, adjacent.text
    available = (await client.get(f"/bookings/availability/{owner['id']}")).json()
    assert [datetime.fromisoformat(s["start_time"]) for s in available] == [start, end]
    assert all(s["start_time"].endswith("Z") for s in available)
    assert all(not s["is_booked"] for s in available)


async def test_expiry_after_payment_cannot_cancel_a_confirmed_booking(client, session_factory):
    owner, _, booking = await seed_checkout(client)
    assert (await client.post(booking["checkout_url"] + "/complete")).status_code == 200
    expiry = await client.post(booking["checkout_url"] + "/expire")
    assert expiry.json() == {"status": "ok"}
    replay = await client.post(booking["checkout_url"] + "/expire")
    assert replay.json() == {"status": "already_processed"}
    assert (await client.get(f"/bookings/{booking['id']}")).json()["state"] == "confirmed"
    assert (await client.get(f"/bookings/availability/{owner['id']}")).json() == []
    logs = (await client.get(f"/bookings/{booking['id']}/calendar-events")).json()
    assert [log["action"] for log in logs] == ["created"]
    async with session_factory() as db:
        assert await db.scalar(select(Payment.status)) == "paid"


async def test_checkout_cannot_pay_for_another_existing_booking(client, session_factory):
    _, slot, first = await seed_checkout(client)
    other_owner = await client.post("/consultants/", json={
        "email": "other@example.com", "name": "Other Consultant",
    })
    assert other_owner.status_code == 201
    other_slot = await client.post(f"/consultants/{other_owner.json()['id']}/slots", json={
        "start_time": slot["start_time"], "end_time": slot["end_time"],
    })
    assert other_slot.status_code == 201
    other_response = await client.post("/bookings/", json={
        "slot_id": other_slot.json()["id"],
        "client_email": "other-client@example.com", "client_name": "Other Client",
    })
    assert other_response.status_code == 201
    other = other_response.json()
    event = (await client.get(first["checkout_url"] + "/event")).json()
    event["data"]["object"]["metadata"]["booking_id"] = other["id"]
    assert (await deliver(client, event)).status_code == 404
    for booking in [first, other]:
        assert (await client.get(f"/bookings/{booking['id']}")).json()["state"] == "requested"
        assert (await client.get(f"/bookings/{booking['id']}/calendar-events")).json() == []
    async with session_factory() as db:
        assert (await db.scalars(select(Payment.status))).all() == ["unpaid", "unpaid"]
        assert await db.scalar(select(func.count()).select_from(WebhookReceipt)) == 0
    # Correcting the association can reuse the rejected event's ID.
    event["data"]["object"]["metadata"]["booking_id"] = first["id"]
    assert (await deliver(client, event)).json() == {"status": "ok"}
    assert (await client.get(f"/bookings/{first['id']}")).json()["state"] == "confirmed"
    assert (await client.get(f"/bookings/{other['id']}")).json()["state"] == "requested"


@pytest.mark.parametrize("state", [
    BookingState.REQUESTED, BookingState.PAID, BookingState.CONFIRMED,
])
async def test_database_rejects_a_second_active_booking_independently_of_api(
    client, session_factory, state,
):
    owner, slot, _ = await seed_checkout(client)
    async with session_factory() as db:
        async with db.begin():
            db.add(Booking(
                consultant_id=UUID(owner["id"]), slot_id=UUID(slot["id"]),
                client_email="bypass@example.com", client_name="Bypass", state=state,
            ))
            with pytest.raises(IntegrityError):
                await db.flush()
            await db.rollback()
    async with session_factory() as db:
        assert await db.scalar(select(func.count()).select_from(Booking)) == 1
