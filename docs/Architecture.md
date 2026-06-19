# Slotwise Architecture

## Overview

Slotwise is a backend service built with FastAPI that allows consultants to define availability slots, lets clients book them, handles Stripe payments, and synchronizes bookings bidirectionally with Google Calendar via webhooks.

The system is designed for reliability:
- **State machine** for bookings ensures only valid transitions.
- **Idempotency** on all webhooks prevents double-processing of payments or calendar events.
- **Database constraints** guarantee consistency (unique booking per slot, unique external IDs).


## Data Models

### Consultant
- `id` (UUID)
- `email` (unique)
- `name`
- `google_calendar_id` (after OAuth)
- `google_refresh_token` (encrypted in production)

### AvailabilitySlot
- `id`
- `consultant_id` → FK to Consultant
- `start_time`, `end_time`
- `type` (enum: `slot` or `block`)
- `is_booked` (boolean)
- `google_event_id` (synced event)

### Booking
- `id`
- `consultant_id`, `slot_id` (unique)
- `client_email`, `client_name`
- `state` (enum: `requested`, `paid`, `confirmed`, `cancelled`)
- `created_at`, `updated_at`

### Payment
- `id`
- `booking_id` (unique)
- `stripe_session_id` (unique)
- `amount` (cents)
- `currency`, `status`, `paid_at`

### CalendarEventSyncLog
- `id`
- `booking_id` (nullable, for tracking)
- `google_event_id`
- `action` (created, updated, deleted)
- `processed_at`, `payload` (JSON)

## Booking Flow

1. **Check availability**: `GET /bookings/availability/{consultant_id}` returns bookable slots.
2. **Reserve**: `POST /bookings` creates a `Booking` in `requested` state. The slot is marked `is_booked=true`. A Stripe Checkout session URL is returned.
3. **Payment**:
   - Client completes payment in Stripe.
   - Stripe sends a `checkout.session.completed` webhook to `/webhooks/stripe`.
   - Webhook handler verifies signature, checks idempotency, then calls `confirm_payment` to transition to `paid`.
   - A background task syncs the booking to Google Calendar and transitions to `confirmed`.
4. **Cancellation** (client or timeout): `POST /bookings/{id}/cancel` transitions to `cancelled` and frees the slot.


Invalid transitions raise a `ValueError` in the service layer.

## Webhook Processing

All incoming webhooks (Stripe, Google) follow the same pattern:

1. **Signature verification** – Ensure the request is genuinely from the provider.
2. **Idempotency check** – Look up the event ID in Redis (key with 24h TTL). If present, return 200 immediately.
3. **Business logic** – Update database, trigger background tasks.
4. **Respond 200** – Acknowledge receipt; any failure is handled by the provider’s retry mechanism.

Redis keys follow the pattern `stripe:{event_id}` or `google:{resource_id}:{message_number}`.

## External Integrations

### Stripe
- Library: `stripe` Python SDK.
- Webhook secret stored in `STRIPE_WEBHOOK_SECRET`.
- Checkout sessions created with booking metadata.

### Google Calendar
- OAuth2 flow for consultants to grant access.
- Push notifications (webhooks) watched per calendar.
- Channel token verification using `X-Goog-Channel-Token`.
- On notification, we fetch changed events and update `AvailabilitySlot` records.

## Idempotency & Reliability

- **Database**: `UNIQUE` constraints on `stripe_session_id`, `slot_id` in Booking.
- **Redis**: atomic `SET NX` with TTL ensures each event is processed once.
- **Background tasks**: Used for non-blocking calendar sync to avoid delaying webhook responses (Stripe expects < 20s response).

## Testing

- Unit tests for state machine transitions.
- Integration tests for webhook idempotency using mocked Redis.
- End-to-end booking flow test with in-memory SQLite.

## Deployment

- Docker Compose with `app`, `postgres`, `redis` services.
- Environment variables via `.env` or Kubernetes secrets.
- Alembic migrations for DB schema changes.
