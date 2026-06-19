import logging
from uuid import UUID
from datetime import datetime, timezone

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.consultant import Consultant
from app.models.availability import AvailabilitySlot

logger = logging.getLogger("slotwise.calendar")

class CalendarNotConfigured(Exception):
    """Raised when Google Calendar credentials are missing."""
    pass


def _build_service(consultant: Consultant):
    if not consultant.google_refresh_token:
        raise CalendarNotConfigured(f"Consultant {consultant.id} has no Google refresh token")
    creds = Credentials(
        token=None,
        refresh_token=consultant.google_refresh_token,
        client_id=settings.GOOGLE_CLIENT_ID,
        client_secret=settings.GOOGLE_CLIENT_SECRET,
        token_uri="https://oauth2.googleapis.com/token",
    )
    return build("calendar", "v3", credentials=creds)


async def create_calendar_event(db: AsyncSession, slot: AvailabilitySlot) -> str:
    """Create a Google Calendar event for a slot. Returns the event ID."""
    consultant = await db.get(Consultant, slot.consultant_id)
    if not consultant:
        raise ValueError("Consultant not found")
    service = _build_service(consultant)

    event_body = {
        "summary": "Available" if slot.type.value == "slot" else "Blocked",
        "start": {"dateTime": slot.start_time.isoformat(), "timeZone": "UTC"},
        "end": {"dateTime": slot.end_time.isoformat(), "timeZone": "UTC"},
    }
    created = service.events().insert(calendarId=consultant.google_calendar_id, body=event_body).execute()
    return created["id"]


async def delete_calendar_event(db: AsyncSession, slot: AvailabilitySlot) -> None:
    """Remove a previously created event from Google Calendar."""
    if not slot.google_event_id:
        return
    consultant = await db.get(Consultant, slot.consultant_id)
    if not consultant:
        return
    service = _build_service(consultant)
    try:
        service.events().delete(calendarId=consultant.google_calendar_id, eventId=slot.google_event_id).execute()
    except Exception as exc:
        logger.error(f"Failed to delete event {slot.google_event_id}: {exc}")


async def process_calendar_notification(db: AsyncSession, resource_id: str) -> None:
    """
    Handle a Google Calendar push notification by fetching the latest changes
    for the associated consultant and updating local slots.
    """
    # Find the consultant by calendar resource ID
    result = await db.execute(
        Consultant.__table__.select().where(Consultant.google_calendar_id == resource_id)
    )
    consultant_row = result.first()
    if not consultant_row:
        logger.warning(f"No consultant found for calendar resource {resource_id}")
        return

    consultant = await db.get(Consultant, consultant_row.id)
    service = _build_service(consultant)

    # Fetch events updated since the last known sync token.
    # For simplicity we fetch all future events;
    # to-do: use incremental sync.
    now = datetime.now(timezone.utc).isoformat()
    events_result = service.events().list(
        calendarId=resource_id,
        timeMin=now,
        singleEvents=True,
        orderBy="startTime",
    ).execute()

    google_events = events_result.get("items", [])
    google_event_ids = {ev["id"] for ev in google_events}

    # Fetch existing locally‑synced slots for this consultant
    local_slots = await db.execute(
        AvailabilitySlot.__table__.select().where(
            AvailabilitySlot.consultant_id == consultant.id,
            AvailabilitySlot.google_event_id.isnot(None),
        )
    )
    local_slot_map = {slot.google_event_id: slot for slot in local_slots.scalars()}

    # Delete local slots whose Google events no longer exist
    for gid, slot in local_slot_map.items():
        if gid not in google_event_ids:
            logger.info(f"Deleting local slot {slot.id} (Google event {gid} removed)")
            await db.delete(slot)

    # Create new local slots for Google events we don't have
    for ev in google_events:
        if ev["id"] not in local_slot_map:
            start = datetime.fromisoformat(ev["start"]["dateTime"])
            end = datetime.fromisoformat(ev["end"]["dateTime"])
            slot_type = "block" if ev.get("summary") == "Blocked" else "slot"
            new_slot = AvailabilitySlot(
                consultant_id=consultant.id,
                start_time=start,
                end_time=end,
                type=slot_type,
                google_event_id=ev["id"],
            )
            db.add(new_slot)
            logger.info(f"Created local slot from Google event {ev['id']}")

    await db.commit()