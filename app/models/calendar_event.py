"""
Calendar event sync log – records every Google Calendar event change received via webhook.
Used for debugging and idempotency.
"""
import uuid
from datetime import datetime
from sqlalchemy import Column, String, DateTime, ForeignKey
from sqlalchemy.dialects.postgresql import UUID

from app.core.database import Base


class CalendarEventSyncLog(Base):
    __tablename__ = "calendar_event_sync_logs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    booking_id = Column(UUID(as_uuid=True), ForeignKey("bookings.id"), nullable=True)
    google_event_id = Column(String(255), nullable=False)
    action = Column(String(50), nullable=False)  # created, updated, deleted
    processed_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    payload = Column(String, nullable=True)  # JSON string of webhook body (sanitized)