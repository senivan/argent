from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query

from argent.api.database import DatabaseSession
from argent.application.catalogue_schemas import Page
from argent.application.film import Film
from argent.application.film_registry import FilmRegistry
from argent.application.film_schemas import (
    BinderInput,
    BinderRead,
    ContainerInput,
    ContainerRead,
    EquipmentInput,
    EquipmentRead,
    LotMaterialization,
    Operation,
    ProjectInput,
    ProjectRead,
    RollDetail,
    RollPage,
    RollRegistration,
    SleeveInput,
    SleeveRead,
)
from argent.domain.film import EquipmentCategory, RollState
from argent.integrations.film import (
    ArchiveBinder,
    ArchiveSleeve,
    Equipment,
    Project,
    StorageContainer,
)

router = APIRouter(prefix="/film", tags=["film lifecycle"])
Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0)]


@router.get("/rolls")
def rolls(
    session: DatabaseSession,
    q: Annotated[str | None, Query(max_length=200)] = None,
    state: RollState | None = None,
    product_id: UUID | None = None,
    lot_id: UUID | None = None,
    location_id: UUID | None = None,
    camera_id: UUID | None = None,
    compatible_camera_id: UUID | None = None,
    project_id: UUID | None = None,
    container_id: UUID | None = None,
    queue: bool = False,
    available: bool = False,
    refrigerator: bool = False,
    limit: Limit = 25,
    offset: Offset = 0,
) -> RollPage:
    return Film(session).rolls(
        q=q,
        state=state,
        product_id=product_id,
        lot_id=lot_id,
        location_id=location_id,
        camera_id=camera_id,
        compatible_camera_id=compatible_camera_id,
        project_id=project_id,
        container_id=container_id,
        queue=queue,
        available=available,
        refrigerator=refrigerator,
        limit=limit,
        offset=offset,
    )


@router.post("/rolls", status_code=201)
def register(payload: RollRegistration, session: DatabaseSession) -> RollDetail:
    return Film(session).register(payload)


@router.get("/rolls/{roll_id}")
def roll(roll_id: UUID, session: DatabaseSession) -> RollDetail:
    return Film(session).detail(roll_id)


@router.post("/rolls/{roll_id}/operations")
def operate(roll_id: UUID, payload: Operation, session: DatabaseSession) -> RollDetail:
    return Film(session).operate(roll_id, payload)


@router.post("/lots/{lot_id}/materialize", status_code=201)
def materialize(lot_id: UUID, payload: LotMaterialization, session: DatabaseSession) -> list[UUID]:
    return Film(session).materialize(lot_id, payload)


@router.get("/projects")
def projects(session: DatabaseSession, limit: Limit = 25, offset: Offset = 0) -> Page[ProjectRead]:
    records, total = FilmRegistry(session).page(Project, Project.name, limit, offset)
    return Page(
        items=[ProjectRead.model_validate(row) for row in records],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.post("/projects", status_code=201)
def create_project(payload: ProjectInput, session: DatabaseSession) -> ProjectRead:
    return FilmRegistry(session).project(payload)


@router.put("/projects/{key}")
def update_project(key: UUID, payload: ProjectInput, session: DatabaseSession) -> ProjectRead:
    return FilmRegistry(session).project(payload, key)


@router.get("/equipment")
def equipment(
    session: DatabaseSession,
    category: EquipmentCategory | None = None,
    limit: Limit = 25,
    offset: Offset = 0,
) -> Page[EquipmentRead]:
    registry = FilmRegistry(session)
    filters = [Equipment.category == category] if category else []
    records, total = registry.page(Equipment, Equipment.code, limit, offset, *filters)
    return Page(
        items=[registry.equipment_read(row) for row in records],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.post("/equipment", status_code=201)
def create_equipment(payload: EquipmentInput, session: DatabaseSession) -> EquipmentRead:
    return FilmRegistry(session).equipment(payload)


@router.put("/equipment/{key}")
def update_equipment(key: UUID, payload: EquipmentInput, session: DatabaseSession) -> EquipmentRead:
    return FilmRegistry(session).equipment(payload, key)


@router.get("/containers")
def containers(
    session: DatabaseSession, limit: Limit = 25, offset: Offset = 0
) -> Page[ContainerRead]:
    registry = FilmRegistry(session)
    records, total = registry.page(StorageContainer, StorageContainer.code, limit, offset)
    return Page(
        items=[registry.container_read(row) for row in records],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.post("/containers", status_code=201)
def create_container(payload: ContainerInput, session: DatabaseSession) -> ContainerRead:
    return FilmRegistry(session).container(payload)


@router.put("/containers/{key}")
def update_container(key: UUID, payload: ContainerInput, session: DatabaseSession) -> ContainerRead:
    return FilmRegistry(session).container(payload, key)


@router.get("/binders")
def binders(session: DatabaseSession, limit: Limit = 25, offset: Offset = 0) -> Page[BinderRead]:
    records, total = FilmRegistry(session).page(ArchiveBinder, ArchiveBinder.code, limit, offset)
    return Page(
        items=[BinderRead.model_validate(row) for row in records],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.post("/binders", status_code=201)
def create_binder(payload: BinderInput, session: DatabaseSession) -> BinderRead:
    return FilmRegistry(session).binder(payload)


@router.get("/sleeves")
def sleeves(session: DatabaseSession, limit: Limit = 25, offset: Offset = 0) -> Page[SleeveRead]:
    registry = FilmRegistry(session)
    records, total = registry.page(ArchiveSleeve, ArchiveSleeve.position, limit, offset)
    return Page(
        items=[registry.sleeve_read(row) for row in records],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.post("/sleeves", status_code=201)
def create_sleeve(payload: SleeveInput, session: DatabaseSession) -> SleeveRead:
    return FilmRegistry(session).sleeve(payload)
