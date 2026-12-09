from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy.orm import Session

from argent.application.catalogue import CatalogueInvalid
from argent.domain.catalogue import FilmFormat, TrackingPolicy
from argent.domain.film import RollState
from argent.integrations.catalogue import FilmProduct
from argent.integrations.film import ContainerOccupancy, FilmLifecycleEvent, FilmRoll
from argent.integrations.inventory import InventoryLot

MAX_ROLLS_PER_OPERATION = 10_000


def new_roll(film: FilmProduct, at: datetime, **fields) -> FilmRoll:
    roll_id = uuid4()
    return FilmRoll(
        id=roll_id,
        code=f"R-{roll_id.hex[:16].upper()}",
        product_id=film.product_id,
        film_stock_id=film.film_stock_id,
        format=film.format,
        registered_at=at,
        **fields,
    )


def add_lot_rolls(
    session: Session,
    lot: InventoryLot,
    location_id: UUID,
    at: datetime,
    actor: str,
    operation: str,
    operation_id: UUID,
    *,
    count: int | None = None,
    first_position: int = 1,
) -> list[UUID]:
    if lot.tracking_policy != TrackingPolicy.INDIVIDUAL:
        return []
    film = session.get(FilmProduct, lot.product_id)
    if film is None or film.format == FilmFormat.SHEET:
        return []
    if count is None:
        count = int(lot.initial_quantity) * film.package_count
    if count > MAX_ROLLS_PER_OPERATION:
        raise CatalogueInvalid(
            "Receive or register film in smaller entries (up to 10,000 rolls per lot)."
        )
    ids = []
    for position in range(first_position, first_position + count):
        roll = new_roll(
            film,
            at,
            lot_id=lot.id,
            lot_position=position,
            state=RollState.UNEXPOSED,
            emulsion_batch=lot.manufacturer_lot_code,
            expiration_date=lot.expiration_date,
            acquired_on=lot.acquired_on,
        )
        session.add(roll)
        ids.append(roll.id)
    session.flush()
    for roll_id in ids:
        session.add(ContainerOccupancy(roll_id=roll_id, location_id=location_id, placed_at=at))
        session.add(
            FilmLifecycleEvent(
                roll_id=roll_id,
                new_state=RollState.UNEXPOSED,
                occurred_at=at,
                actor=actor,
                operation=operation,
                operation_id=operation_id,
            )
        )
    return ids
