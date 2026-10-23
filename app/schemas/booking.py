from datetime import datetime
from uuid import UUID
from typing import Annotated
from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints
from app.models.booking import BookingState


class BookingCreate(BaseModel):
    slot_id: UUID
    client_email: EmailStr = Field(max_length=255)
    client_name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]


class BookingRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    consultant_id: UUID
    slot_id: UUID
    client_email: str
    client_name: str
    state: BookingState
    created_at: datetime


class BookingCreateResponse(BookingRead):
    checkout_url: str
