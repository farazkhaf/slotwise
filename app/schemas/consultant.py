from typing import Annotated
from uuid import UUID
from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints


class ConsultantCreate(BaseModel):
    email: EmailStr = Field(max_length=255)
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]


class ConsultantRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    email: str
    name: str
    is_active: bool
