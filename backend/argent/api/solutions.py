from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query

from argent.api.database import DatabaseSession
from argent.application.catalogue_schemas import Page
from argent.application.solution_schemas import (
    FormulationInput,
    FormulationRead,
    Operation,
    PrepareInput,
    ScaleInput,
    ScaleRead,
    SolutionDetail,
    SolutionSummary,
    VersionInput,
    VersionRead,
    VersionSummary,
)
from argent.application.solutions import Solutions

router = APIRouter(prefix="/chemistry", tags=["formulations and prepared solutions"])
Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0)]


@router.get("/formulations")
def formulations(
    session: DatabaseSession,
    q: Annotated[str | None, Query(max_length=200)] = None,
    limit: Limit = 25,
    offset: Offset = 0,
) -> Page[FormulationRead]:
    return Solutions(session).formulations(q, limit, offset)


@router.post("/formulations", status_code=201)
def create_formulation(payload: FormulationInput, session: DatabaseSession) -> FormulationRead:
    return Solutions(session).create_formulation(payload)


@router.get("/formulations/{key}")
def formulation(key: UUID, session: DatabaseSession) -> FormulationRead:
    return Solutions(session).formulation(key)


@router.get("/formulations/{key}/versions")
def versions(
    key: UUID, session: DatabaseSession, limit: Limit = 25, offset: Offset = 0
) -> Page[VersionSummary]:
    return Solutions(session).versions(key, limit, offset)


@router.post("/formulations/{key}/versions", status_code=201)
def publish(key: UUID, payload: VersionInput, session: DatabaseSession) -> VersionRead:
    return Solutions(session).publish(key, payload)


@router.get("/formulation-versions/{key}")
def version(key: UUID, session: DatabaseSession) -> VersionRead:
    return Solutions(session).version(key)


@router.post("/formulation-versions/{key}/scale")
def scale(key: UUID, payload: ScaleInput, session: DatabaseSession) -> ScaleRead:
    return Solutions(session).scale(key, payload.requested_quantity)


@router.get("/solutions")
def solutions(
    session: DatabaseSession, limit: Limit = 25, offset: Offset = 0, active_only: bool = False
) -> Page[SolutionSummary]:
    return Solutions(session).list(limit, offset, active_only)


@router.post("/solutions", status_code=201)
def prepare(payload: PrepareInput, session: DatabaseSession) -> SolutionDetail:
    return Solutions(session).prepare(payload)


@router.get("/solutions/{key}")
def solution(key: UUID, session: DatabaseSession) -> SolutionDetail:
    return Solutions(session).detail(key)


@router.post("/solutions/{key}/operations")
def operate(key: UUID, payload: Operation, session: DatabaseSession) -> SolutionDetail:
    return Solutions(session).operate(key, payload)
