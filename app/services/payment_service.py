import logging
from uuid import UUID

import stripe
from sqlalchemy import func
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.booking import Booking
from app.models.payment import Payment
from app.services.booking_service import confirm_payment

logger = logging.getLogger("slotwise.payment")
stripe.api_key = settings.STRIPE_SECRET_KEY

# Price configuration – this would come from the consultant profile
# defaults kept for intial testing
DEFAULT_SLOT_PRICE_CENTS = 5000
DEFAULT_CURRENCY = "usd"


async def create_checkout_session(booking: Booking, db: AsyncSession) -> str:
    session = stripe.checkout.Session.create(
        payment_method_types=["card"],
        line_items=[{
            "price_data": {
                "currency": DEFAULT_CURRENCY,
                "product_data": {"name": "Consultation"},
                "unit_amount": DEFAULT_SLOT_PRICE_CENTS,
            },
            "quantity": 1,
        }],
        mode="payment",
        success_url="https://example.com/success?session_id={CHECKOUT_SESSION_ID}",
        cancel_url="https://example.com/cancel",
        metadata={"booking_id": str(booking.id)},
    )

    payment = Payment(
        booking_id=booking.id,
        stripe_session_id=session.id,
        amount=DEFAULT_SLOT_PRICE_CENTS,
        currency=DEFAULT_CURRENCY,
        status="unpaid",
    )
    db.add(payment)
    await db.commit()

    logger.info(f"Checkout session {session.id} created for booking {booking.id}")
    return session.url


async def process_checkout_completed(db: AsyncSession, event: dict) -> None:
    """Update payment and booking after successful checkout."""
    session_data = event["data"]["object"]
    if session_data["payment_status"] != "paid":
        logger.warning(f"Payment status is {session_data['payment_status']}, ignoring")
        return

    booking_id = UUID(session_data["metadata"]["booking_id"])
    session_id = session_data["id"]

    # Update payment record
    payment = await db.scalar(
        Payment.__table__.select().where(Payment.stripe_session_id == session_id)
    )
    if not payment:
        raise ValueError(f"No payment record found for session {session_id}")

    payment.status = "paid"
    payment.paid_at = func.now()
    db.add(payment)

    # Advance booking state
    await confirm_payment(db, booking_id)
    await db.commit()
    logger.info(f"Booking {booking_id} paid and confirmed")