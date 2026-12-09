from datetime import date, datetime
from decimal import Decimal
from uuid import UUID, uuid4

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column

from argent.domain.chemistry import ChemicalForm, Measure, PhysicalCondition, ProcessingRole
from argent.integrations.catalogue import enum_column
from argent.integrations.inventory import QUANTITY
from argent.integrations.postgres import Base


def reference(table: str, key: str = "id"):
    return sa.ForeignKey(f"{table}.{key}", ondelete="RESTRICT")


class ChemicalSubstance(Base):
    __tablename__ = "chemical_substances"
    __table_args__ = (
        sa.CheckConstraint("molar_mass_g_mol > 0", name="ck_chemical_substance_molar_mass"),
        sa.CheckConstraint(
            "purity_percent > 0 AND purity_percent <= 100", name="ck_chemical_purity"
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(sa.String(200))
    formula: Mapped[str | None] = mapped_column(sa.String(120))
    molar_mass_g_mol: Mapped[Decimal | None] = mapped_column(QUANTITY)
    purity_percent: Mapped[Decimal | None] = mapped_column(QUANTITY)
    hydrate_form: Mapped[str | None] = mapped_column(sa.String(120))
    sds_url: Mapped[str | None] = mapped_column(sa.Text)
    technical_url: Mapped[str | None] = mapped_column(sa.Text)
    notes: Mapped[str | None] = mapped_column(sa.Text)


class SubstanceIdentifier(Base):
    __tablename__ = "chemical_substance_identifiers"
    __table_args__ = (sa.UniqueConstraint("namespace", "value", name="uq_chemical_identifier"),)

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    substance_id: Mapped[UUID] = mapped_column(reference("chemical_substances"), index=True)
    namespace: Mapped[str] = mapped_column(sa.String(40))
    value: Mapped[str] = mapped_column(sa.String(120))


class ChemicalProduct(Base):
    __tablename__ = "chemical_products"
    __table_args__ = (
        sa.CheckConstraint("supplied_quantity > 0", name="ck_chemical_supplied_quantity"),
        sa.CheckConstraint(
            "(supplied_quantity IS NULL) = (supplied_unit IS NULL)",
            name="ck_chemical_supplied_pair",
        ),
    )

    product_id: Mapped[UUID] = mapped_column(reference("products"), primary_key=True)
    form: Mapped[ChemicalForm] = mapped_column(enum_column(ChemicalForm, "chemical_form"))
    role: Mapped[ProcessingRole] = mapped_column(enum_column(ProcessingRole, "chemical_role"))
    substance_id: Mapped[UUID | None] = mapped_column(reference("chemical_substances"))
    supplied_quantity: Mapped[Decimal | None] = mapped_column(QUANTITY)
    supplied_unit: Mapped[Measure | None] = mapped_column(
        enum_column(Measure, "chemical_supplied_unit")
    )
    sds_url: Mapped[str | None] = mapped_column(sa.Text)
    technical_url: Mapped[str | None] = mapped_column(sa.Text)
    storage_requirements: Mapped[str | None] = mapped_column(sa.Text)
    notes: Mapped[str | None] = mapped_column(sa.Text)


class ChemicalIngredient(Base):
    __tablename__ = "chemical_ingredients"
    __table_args__ = (
        sa.UniqueConstraint("product_id", "substance_id", name="uq_chemical_ingredient"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    product_id: Mapped[UUID] = mapped_column(
        reference("chemical_products", "product_id"), index=True
    )
    substance_id: Mapped[UUID] = mapped_column(reference("chemical_substances"))
    source_url: Mapped[str] = mapped_column(sa.Text)
    reported_amount: Mapped[str | None] = mapped_column(sa.String(120))


class KitComponent(Base):
    __tablename__ = "chemical_kit_components"
    __table_args__ = (
        sa.UniqueConstraint("kit_id", "label", name="uq_chemical_kit_label"),
        sa.CheckConstraint("quantity > 0", name="ck_chemical_kit_quantity"),
        sa.CheckConstraint("kit_id <> product_id", name="ck_chemical_kit_self"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    kit_id: Mapped[UUID] = mapped_column(reference("chemical_products", "product_id"), index=True)
    product_id: Mapped[UUID] = mapped_column(reference("chemical_products", "product_id"))
    label: Mapped[str] = mapped_column(sa.String(120))
    quantity: Mapped[Decimal] = mapped_column(QUANTITY)
    unit: Mapped[Measure] = mapped_column(enum_column(Measure, "chemical_component_unit"))


class ChemicalContainer(Base):
    __tablename__ = "chemical_containers"
    __table_args__ = (
        sa.Index("uq_chemical_container_code_ci", sa.text("lower(code)"), unique=True),
        sa.CheckConstraint("capacity_ml > 0", name="ck_chemical_container_capacity"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    code: Mapped[str] = mapped_column(sa.String(80))
    location_id: Mapped[UUID] = mapped_column(reference("storage_locations"), index=True)
    material: Mapped[str | None] = mapped_column(sa.String(120))
    capacity_ml: Mapped[Decimal | None] = mapped_column(QUANTITY)
    protection: Mapped[str | None] = mapped_column(sa.Text)
    protection_source_url: Mapped[str | None] = mapped_column(sa.Text)
    notes: Mapped[str | None] = mapped_column(sa.Text)
    active: Mapped[bool]


class ChemicalUnpack(Base):
    __tablename__ = "chemical_unpacks"
    __table_args__ = (sa.CheckConstraint("package_count > 0", name="ck_chemical_unpack_quantity"),)

    id: Mapped[UUID] = mapped_column(primary_key=True)
    parent_lot_id: Mapped[UUID] = mapped_column(reference("inventory_lots"), index=True)
    digest: Mapped[str] = mapped_column(sa.String(64))
    package_count: Mapped[int]
    reversed_id: Mapped[UUID | None] = mapped_column(unique=True)
    reversal_digest: Mapped[str | None] = mapped_column(sa.String(64))


class ChemicalLot(Base):
    __tablename__ = "chemical_lots"
    __table_args__ = (
        sa.CheckConstraint(
            "(concentration_value IS NULL) = (concentration_unit IS NULL)",
            name="ck_chemical_conc_pair",
        ),
        sa.CheckConstraint("concentration_value > 0", name="ck_chemical_concentration"),
    )

    lot_id: Mapped[UUID] = mapped_column(reference("inventory_lots"), primary_key=True)
    unpack_id: Mapped[UUID | None] = mapped_column(reference("chemical_unpacks"), index=True)
    component_label: Mapped[str | None] = mapped_column(sa.String(150))
    container_id: Mapped[UUID | None] = mapped_column(reference("chemical_containers"), unique=True)
    opened_on: Mapped[date | None]
    condition: Mapped[PhysicalCondition] = mapped_column(
        enum_column(PhysicalCondition, "chemical_condition")
    )
    storage_requirements: Mapped[str | None] = mapped_column(sa.Text)
    concentration_value: Mapped[Decimal | None] = mapped_column(QUANTITY)
    concentration_unit: Mapped[str | None] = mapped_column(sa.String(24))
    sds_url: Mapped[str | None] = mapped_column(sa.Text)
    technical_url: Mapped[str | None] = mapped_column(sa.Text)
    notes: Mapped[str | None] = mapped_column(sa.Text)


class ChemicalLotEvent(Base):
    __tablename__ = "chemical_lot_events"

    id: Mapped[UUID] = mapped_column(primary_key=True)
    lot_id: Mapped[UUID] = mapped_column(reference("inventory_lots"), index=True)
    occurred_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True))
    actor: Mapped[str] = mapped_column(sa.String(120))
    action: Mapped[str] = mapped_column(sa.String(24))
    opened_on: Mapped[date | None]
    expires_on: Mapped[date | None]
    manufacturer_lot_code: Mapped[str | None] = mapped_column(sa.String(120))
    container_id: Mapped[UUID | None] = mapped_column(reference("chemical_containers"))
    condition: Mapped[PhysicalCondition] = mapped_column(
        enum_column(PhysicalCondition, "chemical_event_condition")
    )
    notes: Mapped[str | None] = mapped_column(sa.Text)
    digest: Mapped[str] = mapped_column(sa.String(64))
