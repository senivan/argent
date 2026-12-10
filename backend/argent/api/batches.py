from uuid import UUID

import sqlalchemy as sa
from fastapi import APIRouter, Query

from argent.api.database import DatabaseSession
from argent.application.batch_schemas import BatchAction, BatchInput
from argent.application.batches import Batches
from argent.integrations.batches import BatchRoll, DevelopmentBatch

router = APIRouter(prefix="/development-batches", tags=["development execution"])


@router.get("")
def batches(
    session: DatabaseSession,
    roll_id: UUID | None = None,
    limit: int = Query(25, ge=1, le=100),
    offset: int = Query(0, ge=0),
):
    query = sa.select(DevelopmentBatch)
    if roll_id:
        query = query.join(BatchRoll).where(BatchRoll.roll_id == roll_id)
    total = session.scalar(sa.select(sa.func.count()).select_from(query.subquery()))
    rows = session.scalars(
        query.order_by(DevelopmentBatch.created_at.desc()).limit(limit).offset(offset)
    )
    return {
        "items": [
            {"id": row.id, "code": row.code, "status": row.status, "created_at": row.created_at}
            for row in rows
        ],
        "total": total,
        "limit": limit,
        "offset": offset,
    }


@router.post("", status_code=201)
def create(payload: BatchInput, session: DatabaseSession):
    return Batches(session).create(payload)


@router.get("/{key}")
def detail(key: UUID, session: DatabaseSession):
    return Batches(session).detail(key)


@router.post("/{key}/actions")
def act(key: UUID, payload: BatchAction, session: DatabaseSession):
    return Batches(session).act(key, payload)
