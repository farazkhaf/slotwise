from pydantic import BaseModel, EmailStr
from uuid import UUID
from datetime import datetime
from typing import Optional
from app.models.booking import BookingState


class BookingCreate(BaseModel):
    slot_id: UUID
    client_email: EmailStr
    client_name: str


class BookingRead(BaseModel):
    id: UUID
    consultant_id: UUID
    slot_id: UUID
    client_email: str
    client_name: str
    state: BookingState
    created_at: datetime

    class Config:
        from_attributes = True


class BookingCreateResponse(BookingRead):
    checkout_url: str