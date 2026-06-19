"""initial tables

Revision ID: 001
Revises: 
Create Date: 2025-04-01 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = '001'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Consultants
    op.create_table(
        'consultants',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('email', sa.String(255), unique=True, nullable=False),
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('google_calendar_id', sa.String(255), nullable=True),
        sa.Column('google_refresh_token', sa.String(512), nullable=True),
        sa.Column('is_active', sa.Boolean(), default=True),
    )

    # Availability slots
    op.create_table(
        'availability_slots',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('consultant_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('consultants.id'), nullable=False),
        sa.Column('start_time', sa.DateTime(timezone=True), nullable=False),
        sa.Column('end_time', sa.DateTime(timezone=True), nullable=False),
        sa.Column('type', sa.Enum('slot', 'block', name='slottype'), nullable=False),
        sa.Column('is_booked', sa.Boolean(), default=False),
        sa.Column('google_event_id', sa.String(255), nullable=True),
    )

    # Bookings
    op.create_table(
        'bookings',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('consultant_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('consultants.id'), nullable=False),
        sa.Column('slot_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('availability_slots.id'), unique=True, nullable=False),
        sa.Column('client_email', sa.String(255), nullable=False),
        sa.Column('client_name', sa.String(255), nullable=False),
        sa.Column('state', sa.Enum('requested', 'paid', 'confirmed', 'cancelled', name='bookingstate'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True)),
        sa.Column('updated_at', sa.DateTime(timezone=True)),
    )

    # Payments
    op.create_table(
        'payments',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('booking_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('bookings.id'), unique=True, nullable=False),
        sa.Column('stripe_session_id', sa.String(255), unique=True, nullable=False),
        sa.Column('amount', sa.Integer(), nullable=False),
        sa.Column('currency', sa.String(3), default='usd'),
        sa.Column('status', sa.String(50), default='pending'),
        sa.Column('paid_at', sa.DateTime(timezone=True), nullable=True),
    )

    # Calendar sync log
    op.create_table(
        'calendar_event_sync_logs',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('booking_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('bookings.id'), nullable=True),
        sa.Column('google_event_id', sa.String(255), nullable=False),
        sa.Column('action', sa.String(50), nullable=False),
        sa.Column('processed_at', sa.DateTime(timezone=True)),
        sa.Column('payload', sa.String(), nullable=True),
    )


def downgrade() -> None:
    op.drop_table('calendar_event_sync_logs')
    op.drop_table('payments')
    op.drop_table('bookings')
    op.drop_table('availability_slots')
    op.drop_table('consultants')
    op.execute('DROP TYPE IF EXISTS slottype')
    op.execute('DROP TYPE IF EXISTS bookingstate')