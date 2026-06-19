# Import models so that Alembic can detect them
from app.models.consultant import Consultant
from app.models.booking import Booking
from app.models.availability import AvailabilitySlot
from app.models.payment import Payment
from app.models.calendar_event import CalendarEventSyncLog