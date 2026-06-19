"""
Booking service: handles the full lifecycle of a booking.
Creates the booking, validates state transitions, and triggers follow‑up actions.
"""
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.booking import Booking, BookingState
from app.models.availability import AvailabilitySlot
from app.schemas.booking import BookingCreate
from app.utils.booking_states import apply_transition
from app.services.availability import mark_slot_booked


async def create_booking(
    db: AsyncSession, booking_in: BookingCreate
) -> Booking:
    """
    Reserve a slot for a client.
    - Validates the slot exists and is available.
    - Marks the slot as booked.
    - Creates a Booking in 'requested' state.
    """
    # 1. Validate and lock slot
    slot = await db.get(AvailabilitySlot, booking_in.slot_id)
    if not slot:
        raise ValueError("Slot not found")
    if slot.is_booked:
        raise ValueError("Slot already booked")

    # In a production system, use SELECT FOR UPDATE to prevent race conditions.
    # For this skeleton we simply set it.
    await mark_slot_booked(db, booking_in.slot_id)

    # 2. Create booking
    booking = Booking(
        consultant_id=slot.consultant_id,
        slot_id=slot.id,
        client_email=booking_in.client_email,
        client_name=booking_in.client_name,
        state=BookingState.REQUESTED,
    )
    db.add(booking)
    await db.flush()
    await db.refresh(booking)

    # 3. A Stripe Checkout session will be created by the caller (router)
    return booking


async def confirm_payment(db: AsyncSession, booking_id: UUID) -> Booking:
    """
    Transition a booking from 'requested' (or 'paid') to 'paid' and then
    to 'confirmed' after calendar sync. In the real flow, the webhook handler
    would call this after payment succeeds.
    """
    booking = await db.get(Booking, booking_id)
    if not booking:
        raise ValueError("Booking not found")

    # Payment received → move to paid (if not already)
    if booking.state == BookingState.REQUESTED:
        apply_transition(booking, BookingState.PAID)
    elif booking.state != BookingState.PAID:
        raise ValueError("Booking is not in a payable state")

    db.add(booking)
    await db.flush()
    return booking


async def confirm_booking(db: AsyncSession, booking_id: UUID) -> Booking:
    """
    Final confirmation after successful calendar sync.
    Transition: paid → confirmed.
    """
    booking = await db.get(Booking, booking_id)
    if not booking:
        raise ValueError("Booking not found")
    apply_transition(booking, BookingState.CONFIRMED)
    db.add(booking)
    await db.flush()
    return booking


async def cancel_booking(db: AsyncSession, booking_id: UUID) -> Booking:
    """
    Cancel a booking from any non‑terminal state.
    """
    booking = await db.get(Booking, booking_id)
    if not booking:
        raise ValueError("Booking not found")
    apply_transition(booking, BookingState.CANCELLED)
    # Free the slot again
    if booking.slot:
        booking.slot.is_booked = False
        db.add(booking.slot)
    db.add(booking)
    await db.flush()
    return booking