"""Deliberately unauthenticated local simulation controls."""
from html import escape
from fastapi import APIRouter, Depends
from fastapi.responses import HTMLResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.models.payment import Payment
from app.services.errors import NotFound
from app.services.payment_service import process_event

router = APIRouter()


async def get_payment(db, session_id):
    payment = await db.scalar(select(Payment).where(Payment.stripe_session_id == session_id))
    if payment is None:
        raise NotFound("Checkout not found")
    return payment


def checkout_event(payment, event_type="checkout.session.completed"):
    return {
        "id": f"evt_demo_{payment.stripe_session_id}_{event_type.rsplit('.', 1)[-1]}",
        "type": event_type,
        "data": {"object": {
            "id": payment.stripe_session_id,
            "metadata": {"booking_id": str(payment.booking_id)},
            "payment_status": "paid",
            "amount_total": payment.amount,
            "currency": payment.currency,
        }},
    }


@router.get("/checkouts/{session_id}", response_class=HTMLResponse)
async def checkout_page(session_id: str, db: AsyncSession = Depends(get_db)):
    payment = await get_payment(db, session_id)
    safe_id = escape(payment.stripe_session_id, quote=True)
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
    <title>Slotwise simulated checkout</title></head><body>
    <h1>Simulated checkout</h1><p>No money will be charged.</p>
    <p>Consultation: {payment.amount / 100:.2f} {escape(payment.currency.upper())}</p>
    <p>Status: {escape(payment.status)}</p>
    <form method="post" action="/demo/checkouts/{safe_id}/complete">
    <button>Simulate successful payment</button></form>
    <form method="post" action="/demo/checkouts/{safe_id}/expire">
    <button>Simulate checkout expiry</button></form>
    <p><a href="/docs">API documentation</a></p></body></html>"""


@router.get("/checkouts/{session_id}/event")
async def event_payload(session_id: str, db: AsyncSession = Depends(get_db)):
    """Payload for exercising signed webhook delivery from a script."""
    return checkout_event(await get_payment(db, session_id))


@router.post("/checkouts/{session_id}/complete")
async def complete(session_id: str, db: AsyncSession = Depends(get_db)):
    async with db.begin():
        result = await process_event(db, checkout_event(await get_payment(db, session_id)))
    return {"status": result}


@router.post("/checkouts/{session_id}/expire")
async def expire(session_id: str, db: AsyncSession = Depends(get_db)):
    async with db.begin():
        result = await process_event(db, checkout_event(
            await get_payment(db, session_id), "checkout.session.expired",
        ))
    return {"status": result}
