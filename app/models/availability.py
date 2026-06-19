"""
Availability slots – time blocks a consultant makes available for booking.
A slot can be a 'slot' (bookable) or a 'block' (non-bookable, like lunch).
"""
import uuid
from datetime import datetime
from sqlalchemy import Column, String, DateTime, Enum, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from app.core.database import Base
import enum


class SlotType(str, enum.Enum):
    SLOT = "slot"
    BLOCK = "block"


class AvailabilitySlot(Base):
    __tablename__ = "availability_slots"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    consultant_id = Column(UUID(as_uuid=True), ForeignKey("consultants.id"), nullable=False, index=True)
    start_time = Column(DateTime(timezone=True), nullable=False)
    end_time = Column(DateTime(timezone=True), nullable=False)
    type = Column(Enum(SlotType), default=SlotType.SLOT, nullable=False)
    is_booked = Column(Boolean, default=False)
    google_event_id = Column(String(255), nullable=True)   # synced calendar event

    consultant = relationship("Consultant", back_populates="slots")
    booking = relationship("Booking", back_populates="slot", uselist=False)