"""A slot retains cancelled booking history and permits one active booking."""
import enum
import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, Enum, ForeignKey, Index, String, Uuid, text
from sqlalchemy.orm import relationship
from app.core.database import Base, UTCDateTime


class BookingState(str, enum.Enum):
    REQUESTED = "requested"
    PAID = "paid"
    CONFIRMED = "confirmed"
    CANCELLED = "cancelled"


class Booking(Base):
    __tablename__ = "bookings"
    __table_args__ = (
        Index("uq_bookings_active_slot", "slot_id", unique=True,
              sqlite_where=text("state != 'cancelled'"),
              postgresql_where=text("state != 'cancelled'")),
    )
    id = Column(Uuid, primary_key=True, default=uuid.uuid4)
    consultant_id = Column(Uuid, ForeignKey("consultants.id"), nullable=False)
    slot_id = Column(Uuid, ForeignKey("availability_slots.id"), nullable=False)
    client_email = Column(String(255), nullable=False)
    client_name = Column(String(255), nullable=False)
    state = Column(Enum(BookingState, values_callable=lambda e: [v.value for v in e]), default=BookingState.REQUESTED, nullable=False)
    created_at = Column(UTCDateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(UTCDateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    consultant = relationship("Consultant", back_populates="bookings")
    slot = relationship("AvailabilitySlot", back_populates="bookings", lazy="raise")
    payment = relationship("Payment", back_populates="booking", uselist=False, lazy="raise")
