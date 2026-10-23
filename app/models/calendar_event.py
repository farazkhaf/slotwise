"""Durable audit trail of simulated calendar effects."""
import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, ForeignKey, String, Uuid
from app.core.database import Base, UTCDateTime


class CalendarEventSyncLog(Base):
    __tablename__ = "calendar_event_sync_logs"
    id = Column(Uuid, primary_key=True, default=uuid.uuid4)
    booking_id = Column(Uuid, ForeignKey("bookings.id"))
    google_event_id = Column(String(255), nullable=False)
    action = Column(String(50), nullable=False)
    processed_at = Column(UTCDateTime, default=lambda: datetime.now(timezone.utc))
    payload = Column(String)
