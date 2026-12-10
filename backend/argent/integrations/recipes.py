from datetime import datetime
from uuid import UUID, uuid4

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from argent.integrations.postgres import Base


class DevelopmentRecipe(Base):
    __tablename__ = "development_recipes"
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(sa.String(200))


class DevelopmentRecipeVersion(Base):
    __tablename__ = "development_recipe_versions"
    __table_args__ = (
        sa.UniqueConstraint("recipe_id", "revision"),
        sa.CheckConstraint("revision > 0"),
        sa.CheckConstraint("state IN ('draft','published','superseded','retired')"),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    recipe_id: Mapped[UUID] = mapped_column(sa.ForeignKey("development_recipes.id"))
    revision: Mapped[int]
    state: Mapped[str] = mapped_column(sa.String(20))
    content: Mapped[dict] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True))
