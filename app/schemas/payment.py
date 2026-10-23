"""Validate the subset of checkout data used by the demo."""
from uuid import UUID
from pydantic import BaseModel, Field


class CheckoutMetadata(BaseModel):
    booking_id: UUID


class CheckoutData(BaseModel):
    id: str = Field(min_length=1, max_length=255)
    metadata: CheckoutMetadata
    payment_status: str | None = None
    amount_total: int | None = Field(default=None, strict=True)
    currency: str | None = None
