"""Simulated calendar effects and their durable audit trail."""
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.calendar_event import CalendarEventSyncLog
from app.services.providers import calendar_provider


async def create_calendar_event(db: AsyncSession, booking, slot) -> str:
    event_id = await calendar_provider.create_event(booking.id, slot)
    db.add(CalendarEventSyncLog(booking_id=booking.id, google_event_id=event_id, action="created"))
    slot.google_event_id = event_id
    await db.flush()
    return event_id


async def delete_calendar_event(db: AsyncSession, booking, slot) -> None:
    if slot.google_event_id:
        await calendar_provider.delete_event(slot.google_event_id)
        db.add(CalendarEventSyncLog(
            booking_id=booking.id, google_event_id=slot.google_event_id, action="deleted",
        ))
        slot.google_event_id = None
        await db.flush()
