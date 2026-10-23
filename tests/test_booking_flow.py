import asyncio
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, patch
from uuid import uuid4
import pytest
from sqlalchemy import func, select
from app.models.booking import Booking
from app.models.payment import Payment
from test_idempotency import seed_checkout
from test_webhooks import deliver


async def test_full_flow_cancellation_rebooking_and_late_notifications(client, session_factory):
    consultant, slot, booking = await seed_checkout(client)
    assert (await client.get("/consultants/")).json()[0]["email"] == consultant["email"]
    assert (await client.get(f"/consultants/{consultant['id']}")).status_code == 200
    assert (await client.get(booking["checkout_url"])).status_code == 200
    assert (await client.get(f"/bookings/availability/{consultant['id']}")).json() == []
    assert (await client.post(booking["checkout_url"] + "/complete")).status_code == 200
    confirmed = (await client.get(f"/bookings/{booking['id']}")).json()
    assert confirmed["state"] == "confirmed"
    assert confirmed["created_at"].endswith("Z")
    assert (await client.post(f"/bookings/{booking['id']}/cancel")).json()["state"] == "cancelled"
    available = (await client.get(f"/bookings/availability/{consultant['id']}")).json()
    assert available[0]["id"] == slot["id"]
    assert available[0]["google_event_id"] is None
    second = await client.post("/bookings/", json={
        "slot_id": slot["id"], "client_email": "next@example.com", "client_name": "Next",
    })
    assert second.status_code == 201, second.text
    # An old cancellation must not release the slot now held by a new booking.
    assert (await client.post(f"/bookings/{booking['id']}/cancel")).status_code == 200
    event = (await client.get(booking["checkout_url"] + "/event")).json()
    event["id"] = "evt_late_duplicate"
    assert (await deliver(client, event)).status_code == 200
    assert (await client.get(f"/bookings/availability/{consultant['id']}")).json() == []
    assert (await client.post(second.json()["checkout_url"] + "/complete")).status_code == 200
    logs = (await client.get(f"/bookings/{booking['id']}/calendar-events")).json()
    assert [log["action"] for log in logs] == ["created", "deleted"]
    async with session_factory() as db:
        assert await db.scalar(select(func.count()).select_from(Booking)) == 2


async def test_expired_checkout_then_late_payment_keeps_new_reservation(client, session_factory):
    consultant, slot, booking = await seed_checkout(client)
    assert (await client.post(booking["checkout_url"] + "/expire")).status_code == 200
    assert (await client.get(f"/bookings/{booking['id']}")).json()["state"] == "cancelled"
    new = await client.post("/bookings/", json={
        "slot_id": slot["id"], "client_email": "next@example.com", "client_name": "Next",
    })
    assert new.status_code == 201
    assert (await client.post(booking["checkout_url"] + "/complete")).status_code == 200
    assert (await client.get(f"/bookings/availability/{consultant['id']}")).json() == []
    assert (await client.get(f"/bookings/{new.json()['id']}")).json()["state"] == "requested"
    async with session_factory() as db:
        statuses = (await db.scalars(select(Payment.status))).all()
        assert sorted(statuses) == ["refunded", "unpaid"]


async def test_checkout_creation_failure_does_not_strand_slot(client, session_factory):
    consultant = (await client.post("/consultants/", json={
        "email": "owner@example.com", "name": "Owner",
    })).json()
    start = datetime.now(timezone.utc) + timedelta(days=1)
    slot = (await client.post(f"/consultants/{consultant['id']}/slots", json={
        "start_time": start.isoformat(), "end_time": (start + timedelta(hours=1)).isoformat(),
    })).json()
    payload = {"slot_id": slot["id"], "client_email": "a@example.com", "client_name": "A"}
    with patch("app.services.payment_service.payment_provider.create_checkout",
               new=AsyncMock(side_effect=RuntimeError("checkout unavailable"))):
        with pytest.raises(RuntimeError):
            await client.post("/bookings/", json=payload)
    assert len((await client.get(f"/bookings/availability/{consultant['id']}")).json()) == 1
    async with session_factory() as db:
        assert await db.scalar(select(func.count()).select_from(Booking)) == 0
    assert (await client.post("/bookings/", json=payload)).status_code == 201


async def test_competing_reservations_use_independent_transactions(client, session_factory):
    consultant, slot, old = await seed_checkout(client)
    await client.post(f"/bookings/{old['id']}/cancel")
    responses = await asyncio.gather(*[
        client.post("/bookings/", json={
            "slot_id": slot["id"], "client_email": f"client{i}@example.com", "client_name": "Client",
        }) for i in range(4)
    ])
    assert sorted(r.status_code for r in responses) == [201, 409, 409, 409]


@pytest.mark.parametrize("same_event_id", [True, False])
async def test_competing_webhooks_create_one_calendar_event(client, same_event_id):
    _, _, booking = await seed_checkout(client)
    event = (await client.get(booking["checkout_url"] + "/event")).json()
    other = dict(event)
    if not same_event_id:
        other["id"] += "_second"
    responses = await asyncio.gather(deliver(client, event), deliver(client, other))
    assert [r.status_code for r in responses] == [200, 200]
    assert len((await client.get(f"/bookings/{booking['id']}/calendar-events")).json()) == 1


async def test_timezone_overlap_blocks_and_validation(client):
    owner = (await client.post("/consultants/", json={"email": "owner@example.com", "name": "Owner"})).json()
    start = datetime.now(timezone.utc) + timedelta(days=1)
    endpoint = f"/consultants/{owner['id']}/slots"
    first = {"start_time": start.isoformat(), "end_time": (start + timedelta(hours=1)).isoformat()}
    assert (await client.post(endpoint, json={**first, "type": "block"})).status_code == 201
    assert (await client.post(endpoint, json=first)).status_code == 409
    assert (await client.get(f"/bookings/availability/{owner['id']}")).json() == []
    block = (await client.post(endpoint, json={
        "start_time": (start + timedelta(hours=1)).isoformat(),
        "end_time": (start + timedelta(hours=2)).isoformat(), "type": "block",
    })).json()
    assert (await client.post("/bookings/", json={
        "slot_id": block["id"], "client_email": "a@example.com", "client_name": "A",
    })).status_code == 409
    for payload in [
        {"start_time": start.replace(tzinfo=None).isoformat(), "end_time": first["end_time"]},
        {"start_time": first["end_time"], "end_time": first["start_time"]},
    ]:
        assert (await client.post(endpoint, json=payload)).status_code == 422
    assert (await client.get("/bookings/not-a-uuid")).status_code == 422
    assert (await client.get(f"/bookings/{uuid4()}")).status_code == 404
    assert (await client.post("/consultants/", json={
        "email": "owner@example.com", "name": "Duplicate",
    })).status_code == 409


async def test_competing_slot_creation_rejects_overlaps(client):
    owner = (await client.post("/consultants/", json={"email": "owner@example.com", "name": "Owner"})).json()
    start = datetime.now(timezone.utc) + timedelta(days=1)
    payload = {"start_time": start.isoformat(), "end_time": (start + timedelta(hours=1)).isoformat()}
    responses = await asyncio.gather(*[
        client.post(f"/consultants/{owner['id']}/slots", json=payload) for _ in range(3)
    ])
    assert sorted(r.status_code for r in responses) == [201, 409, 409]


async def test_payment_and_cancellation_race_never_revives_booking(client, session_factory):
    owner, _, booking = await seed_checkout(client)
    responses = await asyncio.gather(
        client.post(booking["checkout_url"] + "/complete"),
        client.post(f"/bookings/{booking['id']}/cancel"),
    )
    assert [r.status_code for r in responses] == [200, 200]
    assert (await client.get(f"/bookings/{booking['id']}")).json()["state"] == "cancelled"
    assert len((await client.get(f"/bookings/availability/{owner['id']}")).json()) == 1
    async with session_factory() as db:
        assert await db.scalar(select(Payment.status)) == "refunded"


async def test_calendar_deletion_failure_preserves_confirmed_reservation(client):
    owner, _, booking = await seed_checkout(client)
    await client.post(booking["checkout_url"] + "/complete")
    with patch("app.services.calendar_service.calendar_provider.delete_event",
               new=AsyncMock(side_effect=RuntimeError("temporary deletion failure"))):
        with pytest.raises(RuntimeError):
            await client.post(f"/bookings/{booking['id']}/cancel")
    assert (await client.get(f"/bookings/{booking['id']}")).json()["state"] == "confirmed"
    assert (await client.get(f"/bookings/availability/{owner['id']}")).json() == []
    assert len((await client.get(f"/bookings/{booking['id']}/calendar-events")).json()) == 1
    assert (await client.post(f"/bookings/{booking['id']}/cancel")).status_code == 200


async def test_names_cannot_be_empty_after_trimming(client):
    assert (await client.post("/consultants/", json={
        "email": "owner@example.com", "name": "   ",
    })).status_code == 422
    assert (await client.post("/bookings/", json={
        "slot_id": str(uuid4()), "client_email": "a@example.com", "client_name": "   ",
    })).status_code == 422
