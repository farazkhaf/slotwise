"""Receipts commit with their effects, so failed deliveries remain retryable."""
from datetime import datetime, timezone
from sqlalchemy import Column, String
from app.core.database import Base, UTCDateTime


class WebhookReceipt(Base):
    __tablename__ = "webhook_receipts"
    event_key = Column(String(255), primary_key=True)
    processed_at = Column(UTCDateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
