"""Allow rebooking and add transactional webhook receipts.

Revision ID: 002
Revises: 001
"""
from alembic import op
import sqlalchemy as sa

revision = "002"
down_revision = "001"
branch_labels = None
depends_on = None


def upgrade():
    # Backfill previously nullable fields before tightening model guarantees.
    op.execute("UPDATE consultants SET is_active = true WHERE is_active IS NULL")
    op.execute("UPDATE availability_slots SET is_booked = false WHERE is_booked IS NULL")
    op.execute("UPDATE bookings SET created_at = CURRENT_TIMESTAMP WHERE created_at IS NULL")
    op.execute("UPDATE payments SET currency = 'usd' WHERE currency IS NULL")
    op.execute("UPDATE payments SET status = 'unpaid' WHERE status IS NULL")
    with op.batch_alter_table("consultants") as batch:
        batch.alter_column("is_active", existing_type=sa.Boolean(), nullable=False)
    with op.batch_alter_table("bookings", naming_convention={
        "uq": "uq_%(table_name)s_%(column_0_name)s",
    }) as batch:
        name = "uq_bookings_slot_id" if op.get_bind().dialect.name == "sqlite" else "bookings_slot_id_key"
        batch.drop_constraint(name, type_="unique")
        batch.alter_column("created_at", existing_type=sa.DateTime(timezone=True), nullable=False)
    op.create_index(
        "uq_bookings_active_slot", "bookings", ["slot_id"], unique=True,
        sqlite_where=sa.text("state != 'cancelled'"),
        postgresql_where=sa.text("state != 'cancelled'"),
    )
    op.create_index("ix_availability_slots_consultant_id", "availability_slots", ["consultant_id"])
    with op.batch_alter_table("availability_slots") as batch:
        batch.create_check_constraint("ck_slot_interval", "end_time > start_time")
        batch.alter_column("is_booked", existing_type=sa.Boolean(), nullable=False)
    with op.batch_alter_table("payments") as batch:
        batch.alter_column("currency", existing_type=sa.String(3), nullable=False)
        batch.alter_column("status", existing_type=sa.String(50), nullable=False)
    op.create_table(
        "webhook_receipts",
        sa.Column("event_key", sa.String(255), primary_key=True),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade():
    if op.get_bind().scalar(sa.text(
        "SELECT slot_id FROM bookings GROUP BY slot_id HAVING COUNT(*) > 1 LIMIT 1"
    )):
        raise RuntimeError("Cannot downgrade: cancellation/rebooking history needs the 002 schema")
    op.drop_table("webhook_receipts")
    with op.batch_alter_table("payments") as batch:
        batch.alter_column("currency", existing_type=sa.String(3), nullable=True)
        batch.alter_column("status", existing_type=sa.String(50), nullable=True)
    with op.batch_alter_table("availability_slots") as batch:
        batch.drop_constraint("ck_slot_interval", type_="check")
        batch.alter_column("is_booked", existing_type=sa.Boolean(), nullable=True)
    with op.batch_alter_table("consultants") as batch:
        batch.alter_column("is_active", existing_type=sa.Boolean(), nullable=True)
    op.drop_index("ix_availability_slots_consultant_id", table_name="availability_slots")
    op.drop_index("uq_bookings_active_slot", table_name="bookings")
    with op.batch_alter_table("bookings") as batch:
        batch.create_unique_constraint("bookings_slot_id_key", ["slot_id"])
        batch.alter_column("created_at", existing_type=sa.DateTime(timezone=True), nullable=True)
