from pydantic import BaseModel
from datetime import datetime
from uuid import UUID
from app.models.availability import SlotType


class AvailabilitySlotCreate(BaseModel):
    start_time: datetime
    end_time: datetime
    type: SlotType = SlotType.SLOT


class AvailabilitySlotRead(BaseModel):
    id: UUID
    consultant_id: UUID
    start_time: datetime
    end_time: datetime
    type: SlotType
    is_booked: bool
    google_event_id: str | None = None

    class Config:
        from_attributes = True