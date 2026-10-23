"""Exercise Alembic, including an existing 001 database with booking history."""
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]


def alembic(url, *args):
    result = subprocess.run(
        [sys.executable, "-m", "alembic", *args], cwd=ROOT,
        env={**os.environ, "DATABASE_URL": url}, capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    return result.stdout + result.stderr


def test_upgrade_existing_001_database(tmp_path):
    file = tmp_path / "legacy.db"
    url = f"sqlite+aiosqlite:///{file}"
    alembic(url, "upgrade", "001")
    consultant, slot, booking = [uuid4().hex for _ in range(3)]
    with sqlite3.connect(file) as db:
        db.execute("INSERT INTO consultants (id,email,name,is_active) VALUES (?,?,?,1)",
                   (consultant, "legacy@example.com", "Legacy"))
        db.execute("""INSERT INTO availability_slots
            (id,consultant_id,start_time,end_time,type,is_booked) VALUES (?,?,?,?,'slot',0)""",
                   (slot, consultant, "2035-01-01 12:00:00", "2035-01-01 13:00:00"))
        db.execute("""INSERT INTO bookings
            (id,consultant_id,slot_id,client_email,client_name,state,created_at)
            VALUES (?,?,?,?,?,'cancelled','2030-01-01 00:00:00')""",
                   (booking, consultant, slot, "old@example.com", "Old"))
        db.execute("INSERT INTO payments (id,booking_id,stripe_session_id,amount) VALUES (?,?,?,5000)",
                   (uuid4().hex, booking, "cs_legacy"))
    alembic(url, "upgrade", "head")
    with sqlite3.connect(file) as db:
        assert db.execute("SELECT state FROM bookings WHERE id=?", (booking,)).fetchone() == ("cancelled",)
        db.execute("""INSERT INTO bookings
            (id,consultant_id,slot_id,client_email,client_name,state,created_at)
            VALUES (?,?,?,?,?,'requested','2030-01-01 00:00:00')""",
                   (uuid4().hex, consultant, slot, "new@example.com", "New"))
        assert db.execute("SELECT currency,status FROM payments").fetchone() == ("usd", "unpaid")
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
    alembic(url, "check")
    downgrade = subprocess.run([sys.executable, "-m", "alembic", "downgrade", "001"],
        cwd=ROOT, env={**os.environ, "DATABASE_URL": url}, capture_output=True, text=True)
    assert downgrade.returncode != 0
    assert "cancellation/rebooking history" in downgrade.stderr
    alembic(url, "check")  # A refused downgrade must leave schema and history intact.


def test_fresh_migration_round_trip(tmp_path):
    url = f"sqlite+aiosqlite:///{tmp_path / 'fresh.db'}"
    alembic(url, "upgrade", "head")
    alembic(url, "check")
    alembic(url, "downgrade", "base")
    alembic(url, "upgrade", "head")
