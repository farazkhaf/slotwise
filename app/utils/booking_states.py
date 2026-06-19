"""
Booking state machine.

States: requested → paid → confirmed → cancelled
Allowed transitions:
- requested → paid (Stripe webhook confirms payment)
- paid → confirmed (Google Calendar sync successful)
- paid → cancelled (client cancels before confirmation)
- requested → cancelled (client cancels before payment)
- confirmed → cancelled (client cancels after confirmation)

Transition validation is performed in service layer to avoid invalid state changes.
"""
from app.models.booking import BookingState
from typing import Dict, Set

# Map from current state to allowed next states
BOOKING_TRANSITIONS: Dict[BookingState, Set[BookingState]] = {
    BookingState.REQUESTED: {BookingState.PAID, BookingState.CANCELLED},
    BookingState.PAID: {BookingState.CONFIRMED, BookingState.CANCELLED},
    BookingState.CONFIRMED: {BookingState.CANCELLED},
    BookingState.CANCELLED: set(),  # Terminal state
}


def transition_allowed(current: BookingState, target: BookingState) -> bool:
    """
    Check if a transition from `current` to `target` is valid.
    """
    return target in BOOKING_TRANSITIONS.get(current, set())


def apply_transition(booking, target_state: BookingState) -> None:
    """
    Attempt to change the booking's state, raising ValueError if invalid.
    The caller should commit the DB session after this.
    """
    if not transition_allowed(booking.state, target_state):
        raise ValueError(
            f"Invalid transition from {booking.state.value} to {target_state.value}"
        )
    booking.state = target_state