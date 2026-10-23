# Slotwise

A runnable consultation booking API demo built with FastAPI and async SQLAlchemy.
Create a consultant, publish availability, reserve a slot, complete a simulated
checkout, and inspect the resulting calendar event. Cancel and book the slot again.

Payments, refunds, and calendar effects are local simulations. No Stripe account,
Google account, provider credentials, Redis, or paid API access is required.
SQLite is the default; Docker Compose runs the same application with PostgreSQL.

## Try it locally

Requires Python 3.11 or 3.12.

```sh
git clone https://github.com/farazkhaf/slotwise.git
cd slotwise
python -m venv .venv
```

Activate the environment:

- Windows PowerShell: `.venv\Scripts\Activate.ps1`
- Linux/macOS: `source .venv/bin/activate`

Then install and run the scripted example:

```sh
python -m pip install -r requirements-dev.txt
python -m app.demo
```

The demo applies migrations, seeds a new consultant and slot, delivers a signed
payment webhook, replays that webhook, cancels the booking, and confirms a replacement.
It prints the booking states and calendar audit trail. Every run adds a new example
to the local `slotwise.db`; it does not overwrite existing records.

Expected output includes:

```json
{
  "mode": "demo",
  "lifecycle": ["requested", "confirmed", "cancelled"],
  "webhook_replay": "already_processed",
  "replacement_state": "confirmed"
}
```

The internal `paid` transition occurs in the same transaction as simulated calendar
creation and confirmation. The API exposes the committed result.

## Explore the API

```sh
python -m alembic upgrade head
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open [interactive API docs](http://localhost:8000/docs). Use the IDs printed by the
demo or create your own consultant and future slot. Opening a booking's
`checkout_url` on this server shows a local page with payment and expiry buttons.

| Request | Purpose |
| --- | --- |
| `POST /consultants/` | Create a profile with `email` and `name` |
| `GET /consultants/` | List active consultants |
| `POST /consultants/{id}/slots` | Add a future `slot` or unavailable `block` |
| `GET /bookings/availability/{consultant_id}` | List future, unreserved bookable slots |
| `POST /bookings/` | Reserve using `slot_id`, `client_email`, and `client_name` |
| `GET /bookings/{id}` | Read the committed booking state |
| `POST /bookings/{id}/cancel` | Cancel, simulate refund if paid, and release the slot |
| `GET /bookings/{id}/calendar-events` | Inspect simulated event creation/deletion |
| `GET /demo/checkouts/{session_id}` | Open the simulated checkout page |
| `POST /demo/checkouts/{session_id}/complete` | Simulate a successful payment |
| `POST /demo/checkouts/{session_id}/expire` | Simulate checkout expiry |
| `GET /demo/checkouts/{session_id}/event` | Get the payment webhook payload |
| `POST /webhooks/stripe` | Deliver a signed Stripe-shaped event |

Use timezone-aware timestamps, for example `2030-01-10T10:00:00+05:00`.
Returned timestamps are normalized to UTC. Slots and blocks may touch at their
boundaries but cannot overlap for the same consultant. The demonstration price is
fixed at 50.00 USD.

## What this example demonstrates

- Reservation and checkout creation commit together; a failed checkout releases the transaction.
- An atomic conditional update and a partial unique index protect against double booking.
- Webhook signatures are checked using the Stripe SDK.
- A webhook receipt and all its database effects commit together. Failed processing
  rolls back the receipt so the provider can retry the same event ID.
- Different event IDs for an already-paid checkout do not create extra calendar events.
- Cancellation is repeatable and preserves booking history. A late payment for a
  cancelled booking records a simulated refund and cannot affect its replacement.
- An unavailable calendar adapter causes the whole simulated payment transaction
  to roll back; retrying it can finish the booking.

## Tests

```sh
python -m pytest -q
```

Tests use isolated temporary SQLite databases. API tests exercise real services and
database transactions; provider failures are injected at the adapter boundary.
Concurrent HTTP requests use independent database sessions.

| Tested situation | Expected behavior |
| --- | --- |
| Booking lifecycle | Reserve, confirm, cancel, and rebook while preserving history and calendar audit records |
| Availability and time | Reject blocks and overlaps, normalize UTC offsets, allow touching intervals, and exclude slots at or after their start time |
| Competing operations | One reservation wins; duplicate payment deliveries create one calendar event; cancellation cannot revive a booking |
| Payment validation | Reject invalid signatures, malformed events, wrong amounts/currencies, and checkout sessions associated with another booking |
| Delayed notifications | Ignore expiry after successful payment; late payment after cancellation records a simulated refund without disturbing a replacement |
| Failure recovery | Checkout or calendar failures roll back; a failed payment event remains retryable with the same event ID |
| Database constraints | Reject a second active booking even when writes bypass the API |
| Migrations | Preserve existing 001 data, check model/schema agreement, round-trip a fresh schema, and refuse a downgrade that would lose rebooking history |

The additional boundary and delayed-delivery scenarios are in
[tests/test_situations.py](tests/test_situations.py); lifecycle, concurrency, and
failure cases are in [tests/test_booking_flow.py](tests/test_booking_flow.py),
[tests/test_webhooks.py](tests/test_webhooks.py), and
[tests/test_idempotency.py](tests/test_idempotency.py). Migration checks are in
[tests/test_migrations.py](tests/test_migrations.py).

To exercise the same API tests on PostgreSQL, set `SLOTWISE_TEST_DATABASE_URL` to a
dedicated disposable test database before running pytest. The fixture creates
and drops the application's tables there. Migration tests still use isolated SQLite
files. GitHub Actions includes SQLite and PostgreSQL jobs.

## Docker Compose

```sh
docker compose up --build
docker compose exec app python -m app.demo
```

Compose starts PostgreSQL 16 and the API, applies migrations before serving, and
publishes the API on localhost:8000. Provider effects remain simulated.
Database data persists in a named volume.

## Configuration and boundaries

Defaults work without an `.env` file. Copy [.env.example](.env.example) if needed.

| Setting | Default |
| --- | --- |
| `DATABASE_URL` | `sqlite+aiosqlite:///./slotwise.db` |
| `APP_ENV` | `development` |
| `STRIPE_WEBHOOK_SECRET` | `whsec_slotwise_local_demo` |

The signing key above is public demo data. Simulation controls are intentionally
unauthenticated; this example is intended for local use. Real Stripe checkout,
refund calls, Google OAuth, Calendar push subscriptions, and bidirectional calendar
sync are not implemented. Historical Google field names remain in the database
for compatibility. The earlier incomplete live integration stubs have been replaced
with explicit local adapters.

There is no automatic hold-expiry worker: use the expiry simulation or cancel a
pending booking to release its slot. Receipts persist without a pruning job.
Real provider calls would require durable jobs, reconciliation, and provider
idempotency because an external API call cannot roll back with a database transaction.

See [architecture](docs/Architecture.md) for transaction and migration details.
