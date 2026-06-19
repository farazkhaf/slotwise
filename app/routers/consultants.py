"""
Consultant endpoints: create and retrieve consultant profiles.
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.consultant import Consultant
from app.schemas.consultant import ConsultantCreate, ConsultantRead
from typing import List

router = APIRouter()


@router.post("/", response_model=ConsultantRead, status_code=status.HTTP_201_CREATED)
async def create_consultant(consultant_in: ConsultantCreate, db: AsyncSession = Depends(get_db)):
    """
    Register a new consultant.
    """
    # Check if email already exists
    existing = await db.execute(
        Consultant.__table__.select().where(Consultant.email == consultant_in.email)
    )
    if existing.first():
        raise HTTPException(status_code=400, detail="Email already registered")

    consultant = Consultant(**consultant_in.model_dump())
    db.add(consultant)
    await db.flush()
    return consultant


@router.get("/", response_model=List[ConsultantRead])
async def list_consultants(db: AsyncSession = Depends(get_db)):
    """
    List all active consultants.
    """
    result = await db.execute(
        Consultant.__table__.select().where(Consultant.is_active == True)
    )
    return result.scalars().all()


@router.get("/{consultant_id}", response_model=ConsultantRead)
async def get_consultant(consultant_id: str, db: AsyncSession = Depends(get_db)):
    """
    Retrieve a single consultant by ID.
    """
    result = await db.get(Consultant, consultant_id)
    if not result:
        raise HTTPException(status_code=404, detail="Consultant not found")
    return result

@router.post(
    "/{consultant_id}/slots",
    response_model=AvailabilitySlotRead,
    status_code=status.HTTP_201_CREATED,
)
async def add_slot(
    consultant_id: UUID,
    slot_in: AvailabilitySlotCreate,
    db: AsyncSession = Depends(get_db),
):
    """
    Create a new availability slot (or block) for a consultant.
    """
    from app.services.availability import create_slot

    consultant = await db.get(Consultant, consultant_id)
    if not consultant:
        raise HTTPException(status_code=404, detail="Consultant not found")
    try:
        slot = await create_slot(db, consultant_id, slot_in)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return slot