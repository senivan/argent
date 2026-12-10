from datetime import datetime
from uuid import UUID, uuid4

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from argent.integrations.postgres import Base


class DevelopmentBatch(Base):
    __tablename__ = "development_batches"
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    code: Mapped[str] = mapped_column(sa.String(40), unique=True)
    request_id: Mapped[UUID] = mapped_column(unique=True)
    digest: Mapped[str] = mapped_column(sa.String(64))
    recipe_version_id: Mapped[UUID] = mapped_column(sa.ForeignKey("development_recipe_versions.id"))
    tank_id: Mapped[UUID] = mapped_column(sa.ForeignKey("lab_equipment.id"))
    status: Mapped[str] = mapped_column(sa.String(20))
    plan: Mapped[dict] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True))


class BatchRoll(Base):
    __tablename__ = "development_batch_rolls"
    __table_args__ = (
        sa.Index(
            "uq_active_batch_roll", "roll_id", unique=True, postgresql_where=sa.text("active")
        ),
    )
    batch_id: Mapped[UUID] = mapped_column(
        sa.ForeignKey("development_batches.id"), primary_key=True
    )
    roll_id: Mapped[UUID] = mapped_column(sa.ForeignKey("film_rolls.id"), primary_key=True)
    active: Mapped[bool]


class BatchEvent(Base):
    __tablename__ = "development_batch_events"
    id: Mapped[UUID] = mapped_column(primary_key=True)
    batch_id: Mapped[UUID] = mapped_column(sa.ForeignKey("development_batches.id"), index=True)
    digest: Mapped[str] = mapped_column(sa.String(64))
    occurred_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True))
    data: Mapped[dict] = mapped_column(JSONB)
