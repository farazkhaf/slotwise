"""
Test all valid and invalid transitions of the booking state machine.
"""
import pytest
from app.models.booking import BookingState
from app.utils.booking_states import transition_allowed, BOOKING_TRANSITIONS


class TestBookingTransitions:
    def test_requested_to_paid_allowed(self):
        assert transition_allowed(BookingState.REQUESTED, BookingState.PAID) is True

    def test_requested_to_cancelled_allowed(self):
        assert transition_allowed(BookingState.REQUESTED, BookingState.CANCELLED) is True

    def test_requested_to_confirmed_not_allowed(self):
        assert transition_allowed(BookingState.REQUESTED, BookingState.CONFIRMED) is False

    def test_paid_to_confirmed_allowed(self):
        assert transition_allowed(BookingState.PAID, BookingState.CONFIRMED) is True

    def test_paid_to_cancelled_allowed(self):
        assert transition_allowed(BookingState.PAID, BookingState.CANCELLED) is True

    def test_paid_back_to_requested_not_allowed(self):
        assert transition_allowed(BookingState.PAID, BookingState.REQUESTED) is False

    def test_confirmed_to_cancelled_allowed(self):
        assert transition_allowed(BookingState.CONFIRMED, BookingState.CANCELLED) is True

    def test_confirmed_to_paid_not_allowed(self):
        assert transition_allowed(BookingState.CONFIRMED, BookingState.PAID) is False

    def test_cancelled_is_terminal(self):
        for state in BookingState:
            assert transition_allowed(BookingState.CANCELLED, state) is False


class TestBookingStateMachineIntegration:
    @pytest.mark.asyncio
    async def test_full_lifecycle(self, db_session):
        """
        Simulate a booking from creation (requested) → paid → confirmed → cancelled.
        Uses real DB models but in-memory SQLite.
        """
        from app.models.consultant import Consultant
        from app.models.availability import AvailabilitySlot, SlotType
        from app.models.booking import Booking, BookingState
        from app.utils.booking_states import apply_transition
        from datetime import datetime, timezone, timedelta

        # Create consultant and slot
        consultant = Consultant(email="t@t.com", name="Test")
        db_session.add(consultant)
        await db_session.flush()

        now = datetime.now(timezone.utc)
        slot = AvailabilitySlot(
            consultant_id=consultant.id,
            start_time=now + timedelta(days=1),
            end_time=now + timedelta(days=1, hours=1),
            type=SlotType.SLOT,
            is_booked=False,
        )
        db_session.add(slot)
        await db_session.flush()

        booking = Booking(
            consultant_id=consultant.id,
            slot_id=slot.id,
            client_email="c@c.com",
            client_name="Client",
            state=BookingState.REQUESTED,
        )
        db_session.add(booking)
        await db_session.flush()

        # requested → paid
        apply_transition(booking, BookingState.PAID)
        assert booking.state == BookingState.PAID

        # paid → confirmed
        apply_transition(booking, BookingState.CONFIRMED)
        assert booking.state == BookingState.CONFIRMED

        # confirmed → cancelled
        apply_transition(booking, BookingState.CANCELLED)
        assert booking.state == BookingState.CANCELLED

        # Invalid transition should raise
        with pytest.raises(ValueError):
            apply_transition(booking, BookingState.PAID)