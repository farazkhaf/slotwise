import json
import stripe
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.config import settings
from app.core.database import get_db
from app.services.errors import Conflict, NotFound
from app.services.payment_service import process_event

router = APIRouter()


@router.post("/stripe")
async def stripe_webhook(request: Request, db: AsyncSession = Depends(get_db)):
    """Signed Stripe-shaped demo events. No real Stripe checkout is created."""
    signature = request.headers.get("stripe-signature")
    if not signature:
        raise HTTPException(400, "Missing stripe-signature header")
    payload = await request.body()
    try:
        if not isinstance(json.loads(payload), dict):
            raise ValueError("Event must be a JSON object")
        event = stripe.Webhook.construct_event(payload, signature, settings.STRIPE_WEBHOOK_SECRET)
    except (ValueError, stripe.error.SignatureVerificationError):
        raise HTTPException(400, "Invalid webhook payload or signature")
    try:
        async with db.begin():
            result = await process_event(db, event)
    except (Conflict, NotFound):
        raise
    except (KeyError, TypeError, ValueError):
        raise HTTPException(400, "Malformed checkout event")
    return {"status": result}
