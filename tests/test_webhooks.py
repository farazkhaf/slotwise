import hashlib
import hmac
import json
import time
from uuid import uuid4
import pytest
from app.core.config import settings
from test_idempotency import seed_checkout


def sign(payload, timestamp=None):
    timestamp = int(time.time()) if timestamp is None else timestamp
    digest = hmac.new(settings.STRIPE_WEBHOOK_SECRET.encode(),
                      f"{timestamp}.".encode() + payload, hashlib.sha256).hexdigest()
    return f"t={timestamp},v1={digest}"


async def deliver(client, event, signature=None):
    payload = json.dumps(event).encode()
    return await client.post("/webhooks/stripe", content=payload, headers={
        "stripe-signature": signature or sign(payload), "content-type": "application/json",
    })


async def test_signature_is_verified_before_receipt(client):
    assert (await client.post("/webhooks/stripe", json={"id": "x"})).status_code == 400
    assert (await deliver(client, {"id": "x"}, signature="invalid")).status_code == 400
    payload = b'{"id":"old"}'
    assert (await client.post("/webhooks/stripe", content=payload,
        headers={"stripe-signature": sign(payload, int(time.time()) - 600)})).status_code == 400


async def test_signed_delivery_and_semantic_duplicates(client):
    _, _, booking = await seed_checkout(client)
    event = (await client.get(booking["checkout_url"] + "/event")).json()
    assert (await deliver(client, event)).json() == {"status": "ok"}
    assert (await deliver(client, event)).json() == {"status": "already_processed"}
    event["id"] = "evt_another_notification"
    assert (await deliver(client, event)).json() == {"status": "ok"}
    logs = (await client.get(f"/bookings/{booking['id']}/calendar-events")).json()
    assert len(logs) == 1


@pytest.mark.parametrize("mutation", ["amount", "currency", "metadata", "unpaid"])
async def test_bad_payment_does_not_consume_event_id(client, mutation):
    _, _, booking = await seed_checkout(client)
    event = (await client.get(booking["checkout_url"] + "/event")).json()
    good = json.loads(json.dumps(event))
    data = event["data"]["object"]
    if mutation == "amount":
        data["amount_total"] = 1
    elif mutation == "currency":
        data["currency"] = "eur"
    elif mutation == "metadata":
        data["metadata"]["booking_id"] = str(uuid4())
    else:
        data["payment_status"] = "unpaid"
    assert (await deliver(client, event)).status_code in (404, 409)
    assert (await deliver(client, good)).json() == {"status": "ok"}


@pytest.mark.parametrize("event", [
    None, [], "invalid", {}, {"id": "evt", "type": "checkout.session.completed"},
    {"id": "evt", "type": "checkout.session.completed", "data": None},
    {"id": "evt", "type": "checkout.session.completed", "data": {"object": {"id": "x", "metadata": {"booking_id": 123}}}},
])
async def test_malformed_signed_events(client, event):
    assert (await deliver(client, event)).status_code == 400


async def test_irrelevant_event_is_ignored(client):
    assert (await deliver(client, {"id": "evt_other", "type": "customer.created"})).json() == {"status": "ignored"}
