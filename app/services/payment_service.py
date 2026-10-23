"""Consume Stripe-shaped events for locally simulated checkout sessions."""
from datetime import datetime, timezone
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.availability import AvailabilitySlot
from app.models.booking import BookingState
from app.models.payment import Payment
from app.models.webhook import WebhookReceipt
from app.schemas.payment import CheckoutData
from app.services.booking_service import cancel_booking, lock_booking
from app.services.calendar_service import create_calendar_event
from app.services.errors import Conflict, NotFound
from app.services.providers import payment_provider
from app.utils.booking_states import apply_transition

DEFAULT_SLOT_PRICE_CENTS = 5000
DEFAULT_CURRENCY = "usd"


async def create_checkout_session(booking, db: AsyncSession) -> str:
    session_id, checkout_url = await payment_provider.create_checkout(booking.id)
    db.add(Payment(
        booking_id=booking.id, stripe_session_id=session_id,
        amount=DEFAULT_SLOT_PRICE_CENTS, currency=DEFAULT_CURRENCY, status="unpaid",
    ))
    await db.flush()
    return checkout_url


async def process_event(db: AsyncSession, event: dict) -> str:
    event_id, event_type = event.get("id"), event.get("type")
    if not isinstance(event_id, str) or not event_id or len(event_id) > 240:
        raise ValueError("A nonempty event ID up to 240 characters is required")
    if not isinstance(event_type, str) or not event_type:
        raise ValueError("Event type is required")
    if event_type not in {"checkout.session.completed", "checkout.session.expired"}:
        return "ignored"
    insert = sqlite_insert if db.bind.dialect.name == "sqlite" else pg_insert
    receipt = await db.execute(insert(WebhookReceipt)
        .values(event_key=f"stripe:{event_id}").on_conflict_do_nothing())
    if receipt.rowcount == 0:
        return "already_processed"

    data = CheckoutData.model_validate(event["data"]["object"])
    booking_id = data.metadata.booking_id
    booking = await lock_booking(db, booking_id)
    payment = await db.scalar(select(Payment).where(
        Payment.stripe_session_id == data.id,
        Payment.booking_id == booking_id,
    ))
    if payment is None:
        raise NotFound("Checkout session does not match this booking")
    if event_type == "checkout.session.expired":
        if booking.state == BookingState.REQUESTED:
            await cancel_booking(db, booking_id)
            payment.status = "expired"
        return "ok"
    if data.payment_status != "paid":
        # Do not retain a receipt for an unpaid completion: a later paid delivery can retry.
        raise Conflict("Checkout is not paid")
    if data.amount_total != payment.amount or data.currency != payment.currency:
        raise Conflict("Checkout amount or currency does not match")
    if payment.status in {"paid", "refunded"}:
        return "ok"  # A different event ID can describe the same checkout.
    payment.paid_at = datetime.now(timezone.utc)
    if booking.state == BookingState.CANCELLED:
        # A late simulated payment must never revive a cancelled reservation.
        payment.status = "refunded"
        return "ok"
    if booking.state != BookingState.REQUESTED:
        raise Conflict("Booking is not payable")
    payment.status = "paid"
    apply_transition(booking, BookingState.PAID)
    slot = await db.get(AvailabilitySlot, booking.slot_id)
    await create_calendar_event(db, booking, slot)
    apply_transition(booking, BookingState.CONFIRMED)
    await db.flush()
    return "ok"
