"""
Availability service: CRUD for slots and blocks that a consultant offers.
Each slot can later be booked; blocks are reserved (e.g. lunch) and never bookable.
"""
from datetime import datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.availability import AvailabilitySlot, SlotType
from app.schemas.availability import AvailabilitySlotCreate, AvailabilitySlotRead


async def create_slot(
    db: AsyncSession, consultant_id: UUID, slot_in: AvailabilitySlotCreate
) -> AvailabilitySlot:
    """
    Create a new availability slot or block.
    Validates that end_time is after start_time.
    """
    if slot_in.end_time <= slot_in.start_time:
        raise ValueError("end_time must be after start_time")

    slot = AvailabilitySlot(
        consultant_id=consultant_id,
        start_time=slot_in.start_time,
        end_time=slot_in.end_time,
        type=slot_in.type,
    )
    db.add(slot)
    await db.flush()
    await db.refresh(slot)
    return slot


async def get_available_slots(
    db: AsyncSession, consultant_id: UUID
) -> list[AvailabilitySlot]:
    """
    Return all bookable slots that are not yet booked for a consultant.
    """
    query = select(AvailabilitySlot).where(
        AvailabilitySlot.consultant_id == consultant_id,
        AvailabilitySlot.type == SlotType.SLOT,
        AvailabilitySlot.is_booked == False,
    )
    result = await db.execute(query)
    return result.scalars().all()


async def mark_slot_booked(db: AsyncSession, slot_id: UUID) -> None:
    """
    Atomically mark a slot as booked.
    Should be called inside a transaction with SELECT FOR UPDATE to avoid races.
    """
    slot = await db.get(AvailabilitySlot, slot_id)
    if not slot:
        raise ValueError("Slot not found")
    if slot.is_booked:
        raise ValueError("Slot already booked")
    slot.is_booked = True
    db.add(slot)