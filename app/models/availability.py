"""Explicit non-overlapping slots and unavailable blocks."""
import enum
import uuid
from sqlalchemy import Boolean, CheckConstraint, Column, Enum, ForeignKey, String, Uuid
from sqlalchemy.orm import relationship
from app.core.database import Base, UTCDateTime


class SlotType(str, enum.Enum):
    SLOT = "slot"
    BLOCK = "block"


class AvailabilitySlot(Base):
    __tablename__ = "availability_slots"
    __table_args__ = (
        CheckConstraint("end_time > start_time", name="ck_slot_interval"),
    )
    id = Column(Uuid, primary_key=True, default=uuid.uuid4)
    consultant_id = Column(Uuid, ForeignKey("consultants.id"), nullable=False, index=True)
    start_time = Column(UTCDateTime, nullable=False)
    end_time = Column(UTCDateTime, nullable=False)
    type = Column(Enum(SlotType, values_callable=lambda e: [v.value for v in e]), default=SlotType.SLOT, nullable=False)
    is_booked = Column(Boolean, default=False, nullable=False)
    google_event_id = Column(String(255))

    consultant = relationship("Consultant", back_populates="slots")
    bookings = relationship("Booking", back_populates="slot")
