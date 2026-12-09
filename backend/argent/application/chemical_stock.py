from decimal import Decimal
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.orm import Session

from argent.application.catalogue import CatalogueConflict, CatalogueInvalid
from argent.domain.chemistry import PACKAGE, VOLUME
from argent.integrations.chemistry import (
    ChemicalContainer,
    ChemicalLot,
    ChemicalProduct,
    ChemicalUnpack,
)
from argent.integrations.inventory import InventoryLot, stock_balances


def lot_quantity(session: Session, lot_id: UUID, location_id: UUID | None = None) -> Decimal:
    query = sa.select(sa.func.sum(stock_balances.c.quantity)).where(
        stock_balances.c.lot_id == lot_id
    )
    if location_id is not None:
        query = query.where(stock_balances.c.location_id == location_id)
    return session.scalar(query) or Decimal(0)


def check_package_unit(session: Session, product_id: UUID, unit: str, quantity: Decimal) -> None:
    if unit == PACKAGE and quantity != int(quantity) and session.get(ChemicalProduct, product_id):
        raise CatalogueInvalid("Chemical package stock must use whole packages.")


def check_capacity(container: ChemicalContainer, unit: str, quantity: Decimal) -> None:
    if unit in VOLUME and container.capacity_ml is not None:
        if quantity * VOLUME[unit] > container.capacity_ml:
            raise CatalogueConflict("The recorded volume exceeds the container's nominal capacity.")


def adjust_bound_container(
    session: Session,
    lot: InventoryLot,
    quantity: Decimal,
    source_id: UUID | None,
    destination_id: UUID | None,
) -> None:
    meta = session.get(ChemicalLot, lot.id)
    if meta is None:
        return
    if meta.unpack_id is not None and session.get(ChemicalUnpack, meta.unpack_id).reversed_id:
        raise CatalogueConflict("This component lot belongs to a reversed package registration.")
    if meta.container_id is None:
        return
    container = session.get(ChemicalContainer, meta.container_id, with_for_update=True)
    available = lot_quantity(session, lot.id, container.location_id)
    if source_id is not None and source_id != container.location_id:
        raise CatalogueConflict(
            "The stock movement must start at the occupied container's location."
        )
    if destination_id is not None and destination_id != container.location_id:
        if source_id is None or quantity != available:
            raise CatalogueConflict(
                "Transfer the entire container contents to change its location."
            )
        container.location_id = destination_id
    if source_id is None and destination_id is not None:
        check_capacity(container, lot.unit, available + quantity)
