from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from uuid import UUID, uuid4

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column, relationship

from argent.domain.catalogue import (
    Availability,
    FilmFormat,
    FilmType,
    IdentifierType,
    TrackingPolicy,
)
from argent.integrations.postgres import Base


def enum_column(enum: type[StrEnum], name: str) -> sa.Enum:
    return sa.Enum(
        enum,
        name=name,
        native_enum=False,
        create_constraint=True,
        values_callable=lambda values: [member.value for member in values],
    )


class Manufacturer(Base):
    __tablename__ = "manufacturers"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(sa.String(200))
    slug: Mapped[str] = mapped_column(sa.String(120), unique=True)
    country: Mapped[str | None] = mapped_column(sa.String(2))
    website: Mapped[str | None] = mapped_column(sa.String(2048))
    notes: Mapped[str | None] = mapped_column(sa.Text)
    active: Mapped[bool] = mapped_column(server_default=sa.true())


class Supplier(Base):
    __tablename__ = "suppliers"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(sa.String(200))
    website: Mapped[str | None] = mapped_column(sa.String(2048))
    contact_name: Mapped[str | None] = mapped_column(sa.String(200))
    contact_email: Mapped[str | None] = mapped_column(sa.String(254))
    contact_phone: Mapped[str | None] = mapped_column(sa.String(50))
    country: Mapped[str | None] = mapped_column(sa.String(2))
    default_currency: Mapped[str | None] = mapped_column(sa.String(3))
    notes: Mapped[str | None] = mapped_column(sa.Text)
    active: Mapped[bool] = mapped_column(server_default=sa.true())


class ProductCategory(Base):
    __tablename__ = "product_categories"
    __table_args__ = (sa.CheckConstraint("parent_id <> id", name="ck_category_not_own_parent"),)

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(sa.String(200))
    slug: Mapped[str] = mapped_column(sa.String(120), unique=True)
    parent_id: Mapped[UUID | None] = mapped_column(
        sa.ForeignKey("product_categories.id", ondelete="RESTRICT"), index=True
    )


class Product(Base):
    __tablename__ = "products"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    manufacturer_id: Mapped[UUID | None] = mapped_column(
        sa.ForeignKey("manufacturers.id", ondelete="RESTRICT"), index=True
    )
    category_id: Mapped[UUID] = mapped_column(
        sa.ForeignKey("product_categories.id", ondelete="RESTRICT"), index=True
    )
    name: Mapped[str] = mapped_column(sa.String(200))
    description: Mapped[str | None] = mapped_column(sa.Text)
    unit: Mapped[str] = mapped_column(sa.String(32))
    tracking_policy: Mapped[TrackingPolicy] = mapped_column(
        enum_column(TrackingPolicy, "product_tracking_policy")
    )
    active: Mapped[bool] = mapped_column(server_default=sa.true())

    film: Mapped[FilmProduct | None] = relationship(
        cascade="all, delete-orphan", single_parent=True, lazy="selectin"
    )
    identifiers: Mapped[list[ProductIdentifier]] = relationship(
        lazy="selectin", order_by=lambda: (ProductIdentifier.kind, ProductIdentifier.value)
    )

    @property
    def manufacturer_sku(self) -> str | None:
        return next((item.value for item in self.identifiers if item.is_primary), None)


class FilmStock(Base):
    __tablename__ = "film_stocks"
    __table_args__ = (sa.CheckConstraint("nominal_iso > 0", name="ck_film_stock_positive_iso"),)

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    manufacturer_id: Mapped[UUID] = mapped_column(
        sa.ForeignKey("manufacturers.id", ondelete="RESTRICT"), index=True
    )
    commercial_name: Mapped[str] = mapped_column(sa.String(200))
    nominal_iso: Mapped[int | None]
    film_type: Mapped[FilmType] = mapped_column(enum_column(FilmType, "film_type"))
    nominal_process: Mapped[str | None] = mapped_column(sa.String(120))
    technical_documentation_url: Mapped[str | None] = mapped_column(sa.String(2048))
    notes: Mapped[str | None] = mapped_column(sa.Text)


class FilmProduct(Base):
    __tablename__ = "film_products"
    __table_args__ = (
        sa.CheckConstraint("exposure_count > 0", name="ck_film_product_positive_exposures"),
        sa.CheckConstraint("length_mm > 0", name="ck_film_product_positive_length"),
        sa.CheckConstraint("package_count > 0", name="ck_film_product_positive_package_count"),
    )

    product_id: Mapped[UUID] = mapped_column(
        sa.ForeignKey("products.id", ondelete="RESTRICT"), primary_key=True
    )
    film_stock_id: Mapped[UUID] = mapped_column(
        sa.ForeignKey("film_stocks.id", ondelete="RESTRICT"), index=True
    )
    format: Mapped[FilmFormat] = mapped_column(enum_column(FilmFormat, "film_format"))
    exposure_count: Mapped[int | None]
    length_mm: Mapped[Decimal | None] = mapped_column(sa.Numeric(12, 3))
    package_count: Mapped[int]
    packaging_notes: Mapped[str | None] = mapped_column(sa.Text)


class ProductIdentifier(Base):
    __tablename__ = "product_identifiers"
    __table_args__ = (
        sa.UniqueConstraint("namespace", "lookup_value", name="uq_identifier_namespace_value"),
        sa.CheckConstraint(
            "NOT is_primary OR kind = 'manufacturer_sku'", name="ck_identifier_primary_kind"
        ),
        sa.CheckConstraint(
            "(kind = 'retailer_sku') = (supplier_id IS NOT NULL)",
            name="ck_identifier_supplier_scope",
        ),
        sa.CheckConstraint(
            "(kind IN ('ean_8', 'ean_13', 'upc_a', 'gtin_14')) = (namespace = 'gtin')",
            name="ck_identifier_gtin_scope",
        ),
        sa.CheckConstraint(
            "(namespace = 'gtin' AND lookup_value = lpad(value, 14, '0') AND value ~ "
            "'^[0-9]+$' AND length(value) = CASE kind WHEN 'ean_8' THEN 8 "
            "WHEN 'upc_a' THEN 12 WHEN 'ean_13' THEN 13 WHEN 'gtin_14' THEN 14 END) "
            "OR (namespace <> 'gtin' AND lookup_value = value)",
            name="ck_identifier_lookup_value",
        ),
        sa.CheckConstraint(
            "(kind <> 'retailer_sku' OR namespace = 'supplier:' || CAST(supplier_id AS text)) "
            "AND (kind <> 'manufacturer_sku' OR namespace LIKE 'manufacturer:%') "
            "AND (kind <> 'internal' OR namespace LIKE 'internal:%')",
            name="ck_identifier_namespace",
        ),
        sa.Index(
            "uq_identifier_primary_manufacturer_sku",
            "product_id",
            unique=True,
            postgresql_where=sa.text("is_primary"),
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    product_id: Mapped[UUID] = mapped_column(
        sa.ForeignKey("products.id", ondelete="RESTRICT"), index=True
    )
    kind: Mapped[IdentifierType] = mapped_column(enum_column(IdentifierType, "identifier_type"))
    namespace: Mapped[str] = mapped_column(sa.String(120))
    value: Mapped[str] = mapped_column(sa.String(120))
    lookup_value: Mapped[str] = mapped_column(sa.String(120))
    supplier_id: Mapped[UUID | None] = mapped_column(
        sa.ForeignKey("suppliers.id", ondelete="RESTRICT"), index=True
    )
    is_primary: Mapped[bool] = mapped_column(server_default=sa.false())


class SupplierProduct(Base):
    __tablename__ = "supplier_products"
    __table_args__ = (
        sa.UniqueConstraint("supplier_id", "product_id", name="uq_supplier_product"),
        sa.UniqueConstraint("supplier_id", "supplier_sku", name="uq_supplier_listing_sku"),
        sa.CheckConstraint("last_price >= 0", name="ck_supplier_listing_price"),
        sa.CheckConstraint(
            "(last_price IS NULL) = (currency IS NULL)", name="ck_supplier_listing_currency"
        ),
        sa.CheckConstraint(
            "(observed_at IS NOT NULL) = (last_price IS NOT NULL OR availability IS NOT NULL)",
            name="ck_supplier_listing_observation",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    supplier_id: Mapped[UUID] = mapped_column(sa.ForeignKey("suppliers.id", ondelete="RESTRICT"))
    product_id: Mapped[UUID] = mapped_column(
        sa.ForeignKey("products.id", ondelete="RESTRICT"), index=True
    )
    supplier_sku: Mapped[str | None] = mapped_column(sa.String(120))
    product_url: Mapped[str | None] = mapped_column(sa.String(2048))
    last_price: Mapped[Decimal | None] = mapped_column(sa.Numeric(14, 4))
    currency: Mapped[str | None] = mapped_column(sa.String(3))
    availability: Mapped[Availability | None] = mapped_column(
        enum_column(Availability, "supplier_availability")
    )
    observed_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))
