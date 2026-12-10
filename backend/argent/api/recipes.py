from uuid import UUID

import sqlalchemy as sa
from fastapi import APIRouter, Query

from argent.api.database import DatabaseSession
from argent.application.recipe_schemas import RecipeInput, StateInput, VersionInput
from argent.application.recipes import Recipes
from argent.integrations.recipes import DevelopmentRecipe, DevelopmentRecipeVersion

router = APIRouter(prefix="/recipes", tags=["development recipes"])


@router.get("")
def library(
    session: DatabaseSession,
    q: str = "",
    limit: int = Query(25, ge=1, le=100),
    offset: int = Query(0, ge=0),
):
    statement = sa.select(DevelopmentRecipe).where(DevelopmentRecipe.name.ilike(f"%{q}%"))
    total = session.scalar(sa.select(sa.func.count()).select_from(statement.subquery()))
    rows = session.scalars(
        statement.order_by(DevelopmentRecipe.name, DevelopmentRecipe.id).limit(limit).offset(offset)
    )
    return {
        "items": [{"id": row.id, "name": row.name} for row in rows],
        "total": total,
        "limit": limit,
        "offset": offset,
    }


@router.post("", status_code=201)
def create(payload: RecipeInput, session: DatabaseSession):
    item = DevelopmentRecipe(name=payload.name)
    session.add(item)
    session.commit()
    return {"id": item.id, "name": item.name}


@router.get("/{key}")
def detail(key: UUID, session: DatabaseSession):
    service = Recipes(session)
    item = service.get(DevelopmentRecipe, key)
    versions = session.scalars(
        sa.select(DevelopmentRecipeVersion)
        .where(DevelopmentRecipeVersion.recipe_id == key)
        .order_by(DevelopmentRecipeVersion.revision.desc())
    )
    return {"id": item.id, "name": item.name, "versions": [service.read(v) for v in versions]}


@router.post("/{key}/versions", status_code=201)
def draft(key: UUID, payload: VersionInput, session: DatabaseSession):
    return Recipes(session).draft(key, payload)


@router.get("/versions/{key}")
def version(key: UUID, session: DatabaseSession):
    service = Recipes(session)
    return service.read(service.get(DevelopmentRecipeVersion, key))


@router.put("/versions/{key}")
def edit(key: UUID, payload: VersionInput, session: DatabaseSession):
    return Recipes(session).edit(key, payload)


@router.post("/versions/{key}/state")
def transition(key: UUID, payload: StateInput, session: DatabaseSession):
    return Recipes(session).transition(key, payload.state)


@router.post("/versions/{key}/clone", status_code=201)
def clone(key: UUID, session: DatabaseSession):
    service = Recipes(session)
    item = service.get(DevelopmentRecipeVersion, key)
    return service.draft(item.recipe_id, VersionInput.model_validate(item.content))
