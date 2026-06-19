from pydantic import BaseModel, EmailStr
from uuid import UUID
from typing import Optional


class ConsultantCreate(BaseModel):
    email: EmailStr
    name: str
    google_calendar_id: Optional[str] = None


class ConsultantRead(BaseModel):
    id: UUID
    email: str
    name: str
    is_active: bool

    class Config:
        from_attributes = True