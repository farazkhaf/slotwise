"""Serialize slot creation per consultant and reject overlapping intervals."""
from datetime import datetime, timezone
from uuid import UUID
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.availability import AvailabilitySlot, SlotType
from app.models.consultant import Consultant
from app.schemas.availability import AvailabilitySlotCreate
from app.services.errors import Conflict, NotFound


async def create_slot(db: AsyncSession, consultant_id: UUID, slot_in: AvailabilitySlotCreate):
    # A write locks the profile on both PostgreSQL and SQLite, including an empty schedule.
    locked = await db.scalar(
        update(Consultant).where(Consultant.id == consultant_id, Consultant.is_active.is_(True))
        .values(is_active=Consultant.is_active).returning(Consultant.id)
    )
    if locked is None:
        raise NotFound("Active consultant not found")
    if slot_in.start_time <= datetime.now(timezone.utc):
        raise Conflict("Slots must start in the future")
    overlap = await db.scalar(select(AvailabilitySlot.id).where(
        AvailabilitySlot.consultant_id == consultant_id,
        AvailabilitySlot.start_time < slot_in.end_time,
        AvailabilitySlot.end_time > slot_in.start_time,
    ).limit(1))
    if overlap:
        raise Conflict("Slot overlaps an existing slot or block")
    slot = AvailabilitySlot(consultant_id=consultant_id, **slot_in.model_dump())
    db.add(slot)
    await db.flush()
    return slot


async def get_available_slots(db: AsyncSession, consultant_id: UUID):
    consultant = await db.get(Consultant, consultant_id)
    if consultant is None or not consultant.is_active:
        raise NotFound("Active consultant not found")
    return (await db.scalars(select(AvailabilitySlot).where(
        AvailabilitySlot.consultant_id == consultant_id,
        AvailabilitySlot.type == SlotType.SLOT,
        AvailabilitySlot.is_booked.is_(False),
        AvailabilitySlot.start_time > datetime.now(timezone.utc),
    ).order_by(AvailabilitySlot.start_time))).all()
