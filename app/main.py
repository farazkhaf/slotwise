"""
FastAPI application with mounted routers, middleware, health checks,
and OpenAPI documentation.
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routers import consultants, bookings, webhooks
from app.core.database import engine, Base

app = FastAPI(
    title="Slotwise — Consultant Booking & Availability API",
    description="Backend for managing consultant availability and client bookings with Google Calendar sync and Stripe payments.",
    version="0.1.0",
)

# CORS middleware (tighten in production)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount routers
app.include_router(consultants.router, prefix="/consultants", tags=["Consultants"])
app.include_router(bookings.router, prefix="/bookings", tags=["Bookings"])
app.include_router(webhooks.router, prefix="/webhooks", tags=["Webhooks"])


@app.on_event("startup")
async def startup():
    """
    Startup event: creates database tables (if not using migrations).
    In production, use Alembic migrations instead of create_all.
    """
    # For development only – create tables automatically
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


@app.get("/health", tags=["Health"])
async def health():
    """
    Health check endpoint.
    """
    return {"status": "ok"}