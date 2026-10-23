from uuid import UUID
from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.models.booking import Booking
from app.models.calendar_event import CalendarEventSyncLog
from app.schemas.availability import AvailabilitySlotRead
from app.schemas.booking import BookingCreate, BookingRead, BookingCreateResponse
from app.services.availability import get_available_slots
from app.services.booking_service import create_booking, cancel_booking
from app.services.payment_service import create_checkout_session
from app.services.errors import NotFound

router = APIRouter()


@router.get("/availability/{consultant_id}", response_model=list[AvailabilitySlotRead])
async def get_availability(consultant_id: UUID, db: AsyncSession = Depends(get_db)):
    return await get_available_slots(db, consultant_id)


@router.post("/", response_model=BookingCreateResponse, status_code=201)
async def reserve_slot(booking_in: BookingCreate, db: AsyncSession = Depends(get_db)):
    async with db.begin():
        booking = await create_booking(db, booking_in)
        checkout_url = await create_checkout_session(booking, db)
        response = BookingCreateResponse(
            **BookingRead.model_validate(booking).model_dump(), checkout_url=checkout_url,
        )
    return response


@router.get("/{booking_id}", response_model=BookingRead)
async def get_booking(booking_id: UUID, db: AsyncSession = Depends(get_db)):
    booking = await db.get(Booking, booking_id)
    if booking is None:
        raise NotFound("Booking not found")
    return booking


@router.post("/{booking_id}/cancel", response_model=BookingRead)
async def cancel(booking_id: UUID, db: AsyncSession = Depends(get_db)):
    async with db.begin():
        booking = await cancel_booking(db, booking_id)
    return booking


@router.get("/{booking_id}/calendar-events")
async def calendar_events(booking_id: UUID, db: AsyncSession = Depends(get_db)):
    if await db.get(Booking, booking_id) is None:
        raise NotFound("Booking not found")
    records = (await db.scalars(select(CalendarEventSyncLog)
        .where(CalendarEventSyncLog.booking_id == booking_id)
        .order_by(CalendarEventSyncLog.processed_at))).all()
    return [{"event_id": r.google_event_id, "action": r.action, "at": r.processed_at} for r in records]
