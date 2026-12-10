from datetime import UTC, datetime

import sqlalchemy as sa
from sqlalchemy.orm import Session

from argent.application.catalogue import CatalogueConflict, CatalogueNotFound
from argent.application.recipe_schemas import VersionInput
from argent.integrations.catalogue import FilmStock
from argent.integrations.recipes import DevelopmentRecipe, DevelopmentRecipeVersion
from argent.integrations.solutions import FormulationVersion


class Recipes:
    def __init__(self, session: Session):
        self.session = session

    def get(self, model, key):
        item = self.session.get(model, key)
        if item is None:
            raise CatalogueNotFound("Recipe record not found.")
        return item

    def read(self, item):
        return {
            "id": item.id,
            "recipe_id": item.recipe_id,
            "revision": item.revision,
            "state": item.state,
            "created_at": item.created_at,
            "content": item.content,
        }

    def validate_references(self, content):
        for key in content.film_stock_ids:
            self.get(FilmStock, key)
        for step in content.steps:
            if step.formulation_version_id:
                self.get(FormulationVersion, step.formulation_version_id)

    def draft(self, key, content: VersionInput):
        self.validate_references(content)
        self.session.execute(
            sa.select(DevelopmentRecipe).where(DevelopmentRecipe.id == key).with_for_update()
        ).scalar_one_or_none()
        self.get(DevelopmentRecipe, key)
        revision = (
            self.session.scalar(
                sa.select(sa.func.max(DevelopmentRecipeVersion.revision)).where(
                    DevelopmentRecipeVersion.recipe_id == key
                )
            )
            or 0
        )
        item = DevelopmentRecipeVersion(
            recipe_id=key,
            revision=revision + 1,
            state="draft",
            content=content.model_dump(mode="json"),
            created_at=datetime.now(UTC),
        )
        self.session.add(item)
        self.session.commit()
        return self.read(item)

    def edit(self, key, content):
        item = self.session.scalar(
            sa.select(DevelopmentRecipeVersion)
            .where(DevelopmentRecipeVersion.id == key)
            .with_for_update()
        )
        if item is None:
            raise CatalogueNotFound("Version not found.")
        if item.state != "draft":
            raise CatalogueConflict("Published content is immutable. Copy into a new draft.")
        self.validate_references(content)
        item.content = content.model_dump(mode="json")
        self.session.commit()
        return self.read(item)

    def transition(self, key, state):
        item = self.get(DevelopmentRecipeVersion, key)
        self.session.refresh(item, with_for_update=True)
        allowed = {
            "draft": {"published", "retired"},
            "published": {"superseded", "retired"},
            "superseded": {"retired"},
            "retired": set(),
        }
        if state != item.state and state not in allowed[item.state]:
            raise CatalogueConflict("Invalid recipe lifecycle transition.")
        item.state = state
        self.session.commit()
        return self.read(item)
