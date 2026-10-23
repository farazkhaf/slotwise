"""One simulated checkout per booking; amounts are integer minor units."""
import uuid
from sqlalchemy import Column, ForeignKey, Integer, String, Uuid
from sqlalchemy.orm import relationship
from app.core.database import Base, UTCDateTime


class Payment(Base):
    __tablename__ = "payments"
    id = Column(Uuid, primary_key=True, default=uuid.uuid4)
    booking_id = Column(Uuid, ForeignKey("bookings.id"), unique=True, nullable=False)
    stripe_session_id = Column(String(255), unique=True, nullable=False)
    amount = Column(Integer, nullable=False)
    currency = Column(String(3), default="usd", nullable=False)
    status = Column(String(50), default="unpaid", nullable=False)
    paid_at = Column(UTCDateTime)
    booking = relationship("Booking", back_populates="payment", lazy="raise")
