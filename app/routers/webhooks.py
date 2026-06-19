import logging
import stripe
from fastapi import APIRouter, Request, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.services.payment_service import process_checkout_completed
from app.services.calendar_service import process_calendar_notification
from app.utils.idempotency import check_and_set_idempotency

logger = logging.getLogger("slotwise.webhooks")
router = APIRouter()


@router.post("/stripe")
async def stripe_webhook(request: Request, db: AsyncSession = Depends(get_db)):
    """Handle Stripe webhook events with signature verification and idempotency."""
    payload = await request.body()
    sig_header = request.headers.get("stripe-signature")
    if not sig_header:
        raise HTTPException(status_code=400, detail="Missing stripe-signature header")

    try:
        event = stripe.Webhook.construct_event(payload, sig_header, settings.STRIPE_WEBHOOK_SECRET)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid payload")
    except stripe.error.SignatureVerificationError:
        raise HTTPException(status_code=400, detail="Invalid signature")

    event_id = event["id"]
    if not event_id:
        raise HTTPException(status_code=400, detail="No event ID")

    if await check_and_set_idempotency(f"stripe:{event_id}"):
        logger.info(f"Stripe event {event_id} already processed")
        return {"status": "already_processed"}

    event_type = event["type"]
    if event_type == "checkout.session.completed":
        await process_checkout_completed(db, event)
    else:
        logger.info(f"Ignoring Stripe event type: {event_type}")

    return {"status": "ok"}


@router.post("/google-calendar")
async def google_calendar_webhook(request: Request, db: AsyncSession = Depends(get_db)):
    """Handle Google Calendar push notifications."""
    headers = request.headers
    channel_token = headers.get("X-Goog-Channel-Token")
    if not channel_token or channel_token != settings.GOOGLE_WEBHOOK_SECRET:
        raise HTTPException(status_code=401, detail="Invalid or missing channel token")

    resource_id = headers.get("X-Goog-Resource-Id")
    if not resource_id:
        raise HTTPException(status_code=400, detail="Missing X-Goog-Resource-Id header")

    message_number = headers.get("X-Goog-Message-Number", "")
    idempotency_key = f"google:{resource_id}:{message_number}" if message_number else f"google:{resource_id}"
    if await check_and_set_idempotency(idempotency_key):
        logger.info(f"Google notification {idempotency_key} already processed")
        return {"status": "already_processed"}

    await process_calendar_notification(db, resource_id)
    return {"status": "ok"}