from datetime import datetime
from uuid import UUID
from pydantic import AwareDatetime, BaseModel, ConfigDict, model_validator
from app.models.availability import SlotType


class AvailabilitySlotCreate(BaseModel):
    start_time: AwareDatetime
    end_time: AwareDatetime
    type: SlotType = SlotType.SLOT

    @model_validator(mode="after")
    def ordered_interval(self):
        if self.end_time <= self.start_time:
            raise ValueError("end_time must be after start_time")
        return self


class AvailabilitySlotRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    consultant_id: UUID
    start_time: datetime
    end_time: datetime
    type: SlotType
    is_booked: bool
    google_event_id: str | None = None
