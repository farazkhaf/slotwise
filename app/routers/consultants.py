from uuid import UUID
from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.models.consultant import Consultant
from app.schemas.consultant import ConsultantCreate, ConsultantRead
from app.schemas.availability import AvailabilitySlotCreate, AvailabilitySlotRead
from app.services.availability import create_slot
from app.services.errors import NotFound

router = APIRouter()


@router.post("/", response_model=ConsultantRead, status_code=201)
async def create_consultant(consultant_in: ConsultantCreate, db: AsyncSession = Depends(get_db)):
    async with db.begin():
        consultant = Consultant(**consultant_in.model_dump())
        db.add(consultant)
        await db.flush()
    return consultant


@router.get("/", response_model=list[ConsultantRead])
async def list_consultants(db: AsyncSession = Depends(get_db)):
    return (await db.scalars(select(Consultant).where(Consultant.is_active.is_(True))
                             .order_by(Consultant.name))).all()


@router.get("/{consultant_id}", response_model=ConsultantRead)
async def get_consultant(consultant_id: UUID, db: AsyncSession = Depends(get_db)):
    consultant = await db.get(Consultant, consultant_id)
    if consultant is None:
        raise NotFound("Consultant not found")
    return consultant


@router.post("/{consultant_id}/slots", response_model=AvailabilitySlotRead, status_code=201)
async def add_slot(consultant_id: UUID, slot_in: AvailabilitySlotCreate,
                   db: AsyncSession = Depends(get_db)):
    async with db.begin():
        slot = await create_slot(db, consultant_id, slot_in)
    return slot
