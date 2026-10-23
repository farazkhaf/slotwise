"""Consultant profile. Legacy Google fields are retained for schema compatibility."""
import uuid
from sqlalchemy import Boolean, Column, String, Uuid
from sqlalchemy.orm import relationship
from app.core.database import Base


class Consultant(Base):
    __tablename__ = "consultants"
    id = Column(Uuid, primary_key=True, default=uuid.uuid4)
    email = Column(String(255), unique=True, nullable=False)
    name = Column(String(255), nullable=False)
    google_calendar_id = Column(String(255))
    google_refresh_token = Column(String(512))
    is_active = Column(Boolean, default=True, nullable=False)

    slots = relationship("AvailabilitySlot", back_populates="consultant")
    bookings = relationship("Booking", back_populates="consultant")
