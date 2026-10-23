"""Booking state changes share the caller's database transaction."""
from datetime import datetime, timezone
from uuid import UUID
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.availability import AvailabilitySlot, SlotType
from app.models.booking import Booking, BookingState
from app.models.consultant import Consultant
from app.models.payment import Payment
from app.schemas.booking import BookingCreate
from app.services.calendar_service import delete_calendar_event
from app.services.errors import Conflict, NotFound
from app.utils.booking_states import apply_transition


async def create_booking(db: AsyncSession, booking_in: BookingCreate) -> Booking:
    slot = await db.get(AvailabilitySlot, booking_in.slot_id)
    if slot is None:
        raise NotFound("Slot not found")
    consultant = await db.get(Consultant, slot.consultant_id)
    if not consultant.is_active:
        raise Conflict("Consultant is inactive")
    # Conditional UPDATE arbitrates competing requests on SQLite and PostgreSQL.
    claimed = await db.scalar(update(AvailabilitySlot).where(
        AvailabilitySlot.id == slot.id,
        AvailabilitySlot.is_booked.is_(False),
        AvailabilitySlot.type == SlotType.SLOT,
        AvailabilitySlot.start_time > datetime.now(timezone.utc),
    ).values(is_booked=True).returning(AvailabilitySlot.id)
      .execution_options(synchronize_session=False))
    if claimed is None:
        raise Conflict("Slot is booked, blocked, or in the past")
    booking = Booking(
        consultant_id=slot.consultant_id, slot_id=slot.id,
        client_email=str(booking_in.client_email), client_name=booking_in.client_name,
        state=BookingState.REQUESTED,
    )
    db.add(booking)
    await db.flush()
    return booking


async def lock_booking(db: AsyncSession, booking_id: UUID) -> Booking:
    # No-op write acquires a transaction lock even where SELECT FOR UPDATE is ignored.
    locked = await db.scalar(update(Booking).where(Booking.id == booking_id)
        .values(updated_at=Booking.updated_at).returning(Booking.id)
        .execution_options(synchronize_session=False))
    if locked is None:
        raise NotFound("Booking not found")
    return await db.scalar(select(Booking).where(Booking.id == booking_id)
                           .execution_options(populate_existing=True))


async def cancel_booking(db: AsyncSession, booking_id: UUID) -> Booking:
    booking = await lock_booking(db, booking_id)
    if booking.state == BookingState.CANCELLED:
        return booking
    slot = await db.get(AvailabilitySlot, booking.slot_id)
    await delete_calendar_event(db, booking, slot)
    payment = await db.scalar(select(Payment).where(Payment.booking_id == booking.id))
    if payment is not None:
        payment.status = "refunded" if payment.status == "paid" else "cancelled"
    apply_transition(booking, BookingState.CANCELLED)
    slot.is_booked = False
    await db.flush()
    return booking
