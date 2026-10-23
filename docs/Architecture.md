# Architecture

Slotwise is a local integration demo, with PostgreSQL available through Compose.
FastAPI routes own transactions; services flush changes but never commit them.
Read endpoints return ORM objects through explicit Pydantic response schemas.

## Data and booking lifecycle

```mermaid
erDiagram
    direction TB
    CONSULTANT ||--o{ AVAILABILITY_SLOT : publishes
    CONSULTANT ||--o{ BOOKING : receives
    AVAILABILITY_SLOT ||--o{ BOOKING : retains
    BOOKING ||--o| PAYMENT : has
    BOOKING o|--o{ CALENDAR_EVENT_LOG : records

    CONSULTANT {
        uuid id PK
    }
    AVAILABILITY_SLOT {
        uuid id PK
        uuid consultant_id FK
    }
    BOOKING {
        uuid id PK
        uuid consultant_id FK
        uuid slot_id FK
        string state
    }
    PAYMENT {
        uuid id PK
        uuid booking_id FK,UK
        string status
    }
    CALENDAR_EVENT_LOG {
        uuid id PK
        uuid booking_id FK
        string action
    }
```

A slot can retain multiple historical bookings; the partial unique index limits
non-cancelled bookings to one. Webhook receipts have no foreign key to a booking:
their event IDs and business effects are tied together by the transaction.

A consultant owns non-overlapping availability intervals. A `slot` can be reserved;
a `block` cannot. Only future slots are bookable. Creation serializes on the
consultant profile with a no-op UPDATE before checking for overlap, including when
the consultant has no existing slots.

A reservation atomically changes an unbooked slot to booked, creates a `requested`
booking, and creates its local checkout record. Checkout creation failure rolls back
all three changes. A partial unique index permits at most one non-cancelled booking
per slot while retaining any number of cancelled bookings.

Successful checkout processing moves the booking through `requested -> paid ->
confirmed`. Simulated calendar creation happens inside that transaction. The
`paid` intermediate state is not committed separately. Cancellation moves any active
state to `cancelled`, deletes the simulated event, marks a paid ledger entry
`refunded`, and releases the slot. Repeated cancellation returns the existing state.

A checkout-expired event cancels only a pending booking. A late completion for a
cancelled booking records a simulated refund and never touches the slot. That slot
may already belong to another client.

## Provider boundary

`app/services/providers.py` contains explicit async demo adapters.
Checkout URLs point to a local simulation page. Calendar event IDs are deterministic
per booking and their creation/deletion is recorded in `calendar_event_sync_logs`.

These adapters perform no network calls. In this setting all persistent effects are
inside the database transaction. Real payment and calendar adapters would need an
outbox or other durable job mechanism, external idempotency keys, and reconciliation;
the transaction guarantee here does not extend to remote APIs.

The old Google configuration columns and `google_event_id` names are retained to
avoid unnecessary schema churn. There is no Google notification endpoint or live
sync claim.

## Webhook transactions

The signed route uses the Stripe SDK's signature and timestamp verification.
The local simulation routes generate equivalent checkout events and call the same
processing service.

For a supported event:

1. Insert its namespaced event ID into `webhook_receipts` using INSERT ON CONFLICT.
2. Acquire a booking write lock, then validate the checkout/session association,
   amount, currency, and current state.
3. Apply payment, booking, and simulated calendar effects.
4. Commit the receipt and effects before returning success.

A concurrent delivery of the same event waits for the first insert to commit or roll
back. A failed transaction leaves no receipt, so a retry can run. Different event
IDs for the same checkout serialize on the booking and inspect its persisted ledger
status before performing any effects.

Ignored event types have no effects and do not create receipts. Malformed events
return 400; missing records return 404; conflicts return 409. Unexpected failures
return 500 and roll back. There is no Redis dependency or expiry window that can
discard retry state.

## Database and time handling

PostgreSQL uses asyncpg; local SQLite uses aiosqlite. SQLite enables foreign keys
and a ten-second busy timeout. Tests issue competing requests through independent
database sessions. Conditional writes and write locks provide serialization on both
databases; a partial unique index is an additional consistency check.

Enums persist their lowercase values, matching the original migration.
A UTC datetime type normalizes values read from SQLite, which otherwise loses
timezone information. The API rejects naive timestamps and invalid intervals.

## Migrations

Use `python -m alembic upgrade head` before serving. Startup does not create tables
implicitly. The demo command applies migrations itself.

Migration 001 keeps its PostgreSQL schema and uses SQLAlchemy's portable UUID type
so it can also run on SQLite. Migration 002 removes the lifetime unique constraint
on `bookings.slot_id`, adds the active-booking index, interval constraint, and webhook
receipts, and aligns nullable fields with the models. Existing data is preserved.

Downgrading 002 is refused before changes if a slot has multiple historical bookings:
the original lifetime-unique schema cannot represent that history. Back up an
existing database before migrating it.
