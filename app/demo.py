"""Run the HTTP booking lifecycle locally without a server or provider accounts."""
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import json
import time
from uuid import uuid4
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from app.core.config import settings
from app.main import app


def run_demo():
    command.upgrade(Config("alembic.ini"), "head")
    with TestClient(app) as client:
        owner_response = client.post("/consultants/", json={
            "email": f"demo-{uuid4().hex[:12]}@example.com", "name": "Demo Consultant",
        })
        assert owner_response.status_code == 201, owner_response.text
        owner = owner_response.json()
        start = (datetime.now(timezone.utc) + timedelta(days=1)).replace(microsecond=0)
        slot_response = client.post(f"/consultants/{owner['id']}/slots", json={
            "start_time": start.isoformat(), "end_time": (start + timedelta(hours=1)).isoformat(),
        })
        assert slot_response.status_code == 201, slot_response.text
        slot = slot_response.json()

        def reserve():
            response = client.post("/bookings/", json={
                "slot_id": slot["id"], "client_email": "client@example.com", "client_name": "Demo Client",
            })
            assert response.status_code == 201, response.text
            return response.json()

        booking = reserve()
        event = client.get(booking["checkout_url"] + "/event").json()
        payload = json.dumps(event).encode()
        timestamp = int(time.time())
        digest = hmac.new(settings.STRIPE_WEBHOOK_SECRET.encode(),
                          f"{timestamp}.".encode() + payload, hashlib.sha256).hexdigest()
        headers = {"stripe-signature": f"t={timestamp},v1={digest}"}
        delivered = client.post("/webhooks/stripe", content=payload, headers=headers)
        assert delivered.status_code == 200, delivered.text
        confirmed = client.get(f"/bookings/{booking['id']}").json()
        assert confirmed["state"] == "confirmed"
        duplicate = client.post("/webhooks/stripe", content=payload, headers=headers).json()
        assert duplicate["status"] == "already_processed"
        cancelled = client.post(f"/bookings/{booking['id']}/cancel").json()
        assert cancelled["state"] == "cancelled"
        replacement = reserve()
        completed = client.post(replacement["checkout_url"] + "/complete")
        assert completed.status_code == 200, completed.text
        final = client.get(f"/bookings/{replacement['id']}").json()
        assert final["state"] == "confirmed"
        print(json.dumps({
            "mode": "demo", "consultant_id": owner["id"], "slot_id": slot["id"],
            "booking_id": booking["id"],
            "lifecycle": [booking["state"], confirmed["state"], cancelled["state"]],
            "webhook_replay": duplicate["status"],
            "calendar_log": client.get(f"/bookings/{booking['id']}/calendar-events").json(),
            "replacement_booking_id": final["id"], "replacement_state": final["state"],
        }, indent=2))


if __name__ == "__main__":
    run_demo()
