from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query

from argent.api.database import DatabaseSession
from argent.application.catalogue_schemas import Page
from argent.application.chemistry import Chemistry
from argent.application.chemistry_schemas import (
    ChemicalProductInput,
    ChemicalProductRead,
    ContainerInput,
    ContainerRead,
    LotDetail,
    LotUpdate,
    SubstanceInput,
    SubstanceRead,
    UnpackInput,
    UnpackRead,
)
from argent.application.inventory import Inventory
from argent.application.inventory_schemas import BalanceRead, ReversalCreate

router = APIRouter(prefix="/chemistry", tags=["chemistry catalogue and inventory"])
Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0)]
Search = Annotated[str | None, Query(max_length=200)]


@router.get("/substances")
def substances(
    session: DatabaseSession, q: Search = None, limit: Limit = 25, offset: Offset = 0
) -> Page[SubstanceRead]:
    return Chemistry(session).substances(q, limit, offset)


@router.post("/substances", status_code=201)
def create_substance(payload: SubstanceInput, session: DatabaseSession) -> SubstanceRead:
    return Chemistry(session).save_substance(payload)


@router.get("/substances/{key}")
def substance(key: UUID, session: DatabaseSession) -> SubstanceRead:
    return Chemistry(session).substance(key)


@router.put("/substances/{key}")
def update_substance(key: UUID, payload: SubstanceInput, session: DatabaseSession) -> SubstanceRead:
    return Chemistry(session).save_substance(payload, key)


@router.get("/products")
def products(
    session: DatabaseSession, q: Search = None, limit: Limit = 25, offset: Offset = 0
) -> Page[ChemicalProductRead]:
    return Chemistry(session).products(q, limit, offset)


@router.get("/products/{key}")
def product(key: UUID, session: DatabaseSession) -> ChemicalProductRead:
    return Chemistry(session).product(key)


@router.put("/products/{key}")
def save_product(
    key: UUID, payload: ChemicalProductInput, session: DatabaseSession
) -> ChemicalProductRead:
    return Chemistry(session).save_product(key, payload)


@router.get("/stock")
def stock(
    session: DatabaseSession,
    product_id: UUID | None = None,
    location_id: UUID | None = None,
    limit: Limit = 25,
    offset: Offset = 0,
) -> Page[BalanceRead]:
    rows, total = Inventory(session).balances(
        product_id, location_id, limit, offset, chemistry_only=True
    )
    return Page(items=rows, total=total, limit=limit, offset=offset)


@router.get("/lots/{lot_id}")
def lot(lot_id: UUID, session: DatabaseSession) -> LotDetail:
    return Chemistry(session).lot(lot_id)


@router.put("/lots/{lot_id}")
def update_lot(lot_id: UUID, payload: LotUpdate, session: DatabaseSession) -> LotDetail:
    return Chemistry(session).save_lot(lot_id, payload)


@router.post("/lots/{lot_id}/unpack", status_code=201)
def unpack(lot_id: UUID, payload: UnpackInput, session: DatabaseSession) -> UnpackRead:
    return Chemistry(session).unpack(lot_id, payload)


@router.get("/unpacks/{key}")
def unpack_result(key: UUID, session: DatabaseSession) -> UnpackRead:
    return Chemistry(session).unpack_result(key)


@router.post("/unpacks/{key}/reverse")
def reverse_unpack(key: UUID, payload: ReversalCreate, session: DatabaseSession) -> UnpackRead:
    return Chemistry(session).reverse_unpack(key, payload)


@router.get("/containers")
def containers(
    session: DatabaseSession, location_id: UUID | None = None, limit: Limit = 25, offset: Offset = 0
) -> Page[ContainerRead]:
    return Chemistry(session).containers(location_id, limit, offset)


@router.post("/containers", status_code=201)
def create_container(payload: ContainerInput, session: DatabaseSession) -> ContainerRead:
    return Chemistry(session).save_container(payload)


@router.get("/containers/{key}")
def container(key: UUID, session: DatabaseSession) -> ContainerRead:
    return Chemistry(session).container(key)


@router.put("/containers/{key}")
def update_container(key: UUID, payload: ContainerInput, session: DatabaseSession) -> ContainerRead:
    return Chemistry(session).save_container(payload, key)
