"""Slotwise local booking demo. All provider effects are simulated."""
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError
from app.core.database import engine
from app.routers import bookings, consultants, demo, webhooks
from app.services.errors import Conflict, NotFound


@asynccontextmanager
async def lifespan(app):
    yield
    await engine.dispose()


app = FastAPI(
    title="Slotwise - Booking API Demo",
    description="A local consultation booking demo with simulated payments and calendar events. No real charges or calendar access.",
    version="0.2.0",
    lifespan=lifespan,
)
app.include_router(consultants.router, prefix="/consultants", tags=["Consultants"])
app.include_router(bookings.router, prefix="/bookings", tags=["Bookings"])
app.include_router(webhooks.router, prefix="/webhooks", tags=["Webhooks"])
app.include_router(demo.router, prefix="/demo", tags=["Demo"])


@app.exception_handler(NotFound)
async def not_found(request: Request, exc: NotFound):
    return JSONResponse(status_code=404, content={"detail": str(exc)})


@app.exception_handler(Conflict)
async def conflict(request: Request, exc: Conflict):
    return JSONResponse(status_code=409, content={"detail": str(exc)})


@app.exception_handler(IntegrityError)
async def integrity_error(request: Request, exc: IntegrityError):
    return JSONResponse(status_code=409, content={"detail": "Conflicting record"})


@app.get("/health", tags=["Health"])
async def health():
    return {"status": "ok", "mode": "demo"}
