import logging

from app.core.database import async_session
from app.models.booking import Booking
from app.services.booking_service import confirm_booking, cancel_booking
from app.services.calendar_service import create_calendar_event, CalendarNotConfigured

logger = logging.getLogger("slotwise.background")


async def sync_booking_to_calendar(booking_id: str) -> None:
    async with async_session() as db:
        try:
            booking = await db.get(Booking, booking_id)
            if not booking or booking.state.value != "paid":
                return
            event_id = await create_calendar_event(db, booking.slot)
            booking.slot.google_event_id = event_id
            db.add(booking.slot)
            await confirm_booking(db, booking.id)
            await db.commit()
        except CalendarNotConfigured:
            logger.warning(f"Calendar not configured for booking {booking_id}, confirming anyway")
            await confirm_booking(db, booking_id)
            await db.commit()
        except Exception:
            await db.rollback()
            logger.exception(f"Calendar sync failed for booking {booking_id}")


async def process_payment_failure(booking_id: str) -> None:
    async with async_session() as db:
        try:
            await cancel_booking(db, booking_id)
            await db.commit()
        except Exception:
            await db.rollback()
            logger.exception(f"Failed to cancel booking {booking_id}")