from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.availability import AvailabilitySlot, SlotType
from app.schemas.booking import BookingCreate, BookingRead, BookingCreateResponse
from app.services.booking_service import create_booking
from app.services.payment_service import create_checkout_session
from app.models.booking import Booking

router = APIRouter()


@router.get("/availability/{consultant_id}")
async def get_availability(consultant_id: str, db: AsyncSession = Depends(get_db)):
    """Return all bookable slots for a consultant."""
    slots = await db.execute(
        AvailabilitySlot.__table__.select().where(
            AvailabilitySlot.consultant_id == consultant_id,
            AvailabilitySlot.type == SlotType.SLOT,
            AvailabilitySlot.is_booked == False,
        )
    )
    return slots.scalars().all()


@router.post("/", response_model=BookingCreateResponse, status_code=status.HTTP_201_CREATED)
async def reserve_slot(booking_in: BookingCreate, db: AsyncSession = Depends(get_db)):
    """
    Reserve a slot and create a Stripe Checkout session.
    Returns the booking details and a payment URL.
    """
    booking = await create_booking(db, booking_in)
    checkout_url = await create_checkout_session(booking, db)
    return BookingCreateResponse(
        id=booking.id,
        consultant_id=booking.consultant_id,
        slot_id=booking.slot_id,
        client_email=booking.client_email,
        client_name=booking.client_name,
        state=booking.state,
        created_at=booking.created_at,
        checkout_url=checkout_url,
    )


@router.get("/{booking_id}", response_model=BookingRead)
async def get_booking(booking_id: str, db: AsyncSession = Depends(get_db)):
    booking = await db.get(Booking, booking_id)
    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")
    return booking