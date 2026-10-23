"""Local provider adapters. These perform no network requests or real charges."""
from uuid import uuid4


class DemoPaymentProvider:
    async def create_checkout(self, booking_id):
        session_id = f"cs_demo_{uuid4().hex}"
        return session_id, f"/demo/checkouts/{session_id}"


class DemoCalendarProvider:
    async def create_event(self, booking_id, slot):
        return f"demo_{booking_id.hex}"

    async def delete_event(self, event_id):
        return None


payment_provider = DemoPaymentProvider()
calendar_provider = DemoCalendarProvider()
