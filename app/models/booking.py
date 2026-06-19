"""
Booking model – a client's reservation of an availability slot.
State machine transitions are handled in the domain layer (utils/booking_states.py).
"""
import uuid
from datetime import datetime
from sqlalchemy import Column, String, DateTime, Enum, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from app.core.database import Base
import enum


class BookingState(str, enum.Enum):
    REQUESTED = "requested"
    PAID = "paid"
    CONFIRMED = "confirmed"
    CANCELLED = "cancelled"


class Booking(Base):
    __tablename__ = "bookings"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    consultant_id = Column(UUID(as_uuid=True), ForeignKey("consultants.id"), nullable=False)
    slot_id = Column(UUID(as_uuid=True), ForeignKey("availability_slots.id"), unique=True, nullable=False)
    client_email = Column(String(255), nullable=False)
    client_name = Column(String(255), nullable=False)
    state = Column(Enum(BookingState), default=BookingState.REQUESTED, nullable=False)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    updated_at = Column(DateTime(timezone=True), onupdate=datetime.utcnow)

    # Relationships
    consultant = relationship("Consultant", back_populates="bookings")
    slot = relationship("AvailabilitySlot", back_populates="booking")
    payment = relationship("Payment", back_populates="booking", uselist=False)