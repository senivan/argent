from collections.abc import Sequence
from uuid import NAMESPACE_URL, UUID, uuid5

from sqlalchemy import exists, func, or_, select
from sqlalchemy.orm import InstrumentedAttribute, Session
from sqlalchemy.sql.elements import ColumnElement

from argent.application.catalogue_schemas import (
    CatalogueSchema,
    CategoryInput,
    FilmProductInput,
    IdentifierInput,
    ProductCreate,
    ProductInput,
    SupplierProductInput,
)
from argent.domain.barcode_reference import ProductSuggestion
from argent.domain.catalogue import BARCODE_TYPES, IdentifierType, TrackingPolicy, parse_barcode
from argent.integrations.barcode_reference import film_reference, lookup_upcitemdb
from argent.integrations.catalogue import (
    FilmProduct,
    FilmStock,
    Manufacturer,
    Product,
    ProductCategory,
    ProductIdentifier,
    SupplierProduct,
)
from argent.integrations.chemistry import ChemicalProduct
from argent.integrations.film import FilmRoll
from argent.integrations.inventory import InventoryLot, PurchaseOrderItem
from argent.integrations.postgres import Base


class CatalogueNotFound(Exception):
    pass


class CatalogueConflict(Exception):
    pass


class CatalogueInvalid(Exception):
    pass


class Catalogue:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get[Record: Base](self, model: type[Record], record_id: UUID) -> Record:
        record = self.session.get(model, record_id)
        if record is None:
            raise CatalogueNotFound("Catalogue record not found.")
        return record

    def page[Record: Base](
        self,
        model: type[Record],
        order: InstrumentedAttribute,
        predicates: Sequence[ColumnElement[bool]],
        limit: int,
        offset: int,
    ) -> tuple[Sequence[Record], int]:
        total = self.session.scalar(select(func.count()).select_from(model).where(*predicates))
        records = self.session.scalars(
            select(model).where(*predicates).order_by(order, model.id).limit(limit).offset(offset)
        ).all()
        return records, total or 0

    def save[Record: Base](
        self, model: type[Record], payload: CatalogueSchema, record_id: UUID | None = None
    ) -> Record:
        record = self.get(model, record_id) if record_id else model()
        for key, value in payload.model_dump().items():
            setattr(record, key, value)
        self.session.add(record)
        self.session.commit()
        return record

    def save_category(
        self, payload: CategoryInput, category_id: UUID | None = None
    ) -> ProductCategory:
        # Serialize reparenting so concurrent requests cannot introduce a cycle.
        self.session.execute(select(func.pg_advisory_xact_lock(651093740)))
        parent_id = payload.parent_id
        while parent_id is not None:
            if parent_id == category_id:
                raise CatalogueInvalid("A category cannot be its own ancestor.")
            parent_id = self.get(ProductCategory, parent_id).parent_id
        return self.save(ProductCategory, payload, category_id)

    def save_product(self, payload: ProductInput, product_id: UUID | None = None) -> Product:
        product = self._lock_product(product_id) if product_id else Product()
        if product_id:
            previous_film, next_film = product.film, payload.film
            packaging_changed = previous_film is not None and (
                next_film is None
                or (previous_film.film_stock_id, previous_film.format, previous_film.package_count)
                != (next_film.film_stock_id, next_film.format, next_film.package_count)
            )
            unit_changed = (product.unit, product.tracking_policy) != (
                payload.unit,
                payload.tracking_policy,
            )
            if self.session.get(ChemicalProduct, product_id) and (unit_changed or payload.film):
                raise CatalogueConflict(
                    "Retain the unit and tracking policy of the chemistry specification."
                )
            if unit_changed or packaging_changed:
                referenced = self.session.scalar(
                    select(
                        exists().where(PurchaseOrderItem.product_id == product_id)
                        | exists().where(InventoryLot.product_id == product_id)
                        | exists().where(FilmRoll.product_id == product_id)
                    )
                )
                if referenced:
                    raise CatalogueConflict(
                        "Stock or orders already reference these product specifications."
                    )
        if product_id and product.manufacturer_id != payload.manufacturer_id:
            if any(item.kind == IdentifierType.MANUFACTURER_SKU for item in product.identifiers):
                raise CatalogueConflict(
                    "Remove the manufacturer SKU identifiers before changing manufacturer."
                )

        for key, value in payload.model_dump(
            exclude={"film", "manufacturer_sku", "identifiers"}
        ).items():
            setattr(product, key, value)
        if payload.film is None:
            product.film = None
        else:
            if product.film is None:
                product.film = FilmProduct()
            for key, value in payload.film.model_dump().items():
                setattr(product.film, key, value)
        self.session.add(product)
        self.session.flush()

        primary = next((item for item in product.identifiers if item.is_primary), None)
        if primary and primary.value != payload.manufacturer_sku:
            primary.is_primary = False
            self.session.flush()
        if payload.manufacturer_sku and (primary is None or not primary.is_primary):
            identifier = self._associate(
                product,
                IdentifierInput(
                    kind=IdentifierType.MANUFACTURER_SKU, value=payload.manufacturer_sku
                ),
                allow_existing=True,
            )
            identifier.is_primary = True
        if isinstance(payload, ProductCreate):
            for item in payload.identifiers:
                self._associate(product, item)
        self.session.commit()
        return product

    def products(
        self,
        *,
        q: str | None,
        category_id: UUID | None,
        manufacturer_id: UUID | None,
        film_stock_id: UUID | None,
        tracking_policy: str | None,
        active: bool | None,
        limit: int,
        offset: int,
    ) -> tuple[Sequence[Product], int]:
        predicates = []
        if q:
            predicates.append(
                or_(
                    Product.name.icontains(q, autoescape=True),
                    Product.description.icontains(q, autoescape=True),
                    Product.identifiers.any(ProductIdentifier.value.icontains(q, autoescape=True)),
                )
            )
        for column, value in (
            (Product.category_id, category_id),
            (Product.manufacturer_id, manufacturer_id),
            (Product.tracking_policy, tracking_policy),
            (Product.active, active),
        ):
            if value is not None:
                predicates.append(column == value)
        if film_stock_id is not None:
            predicates.append(Product.film.has(FilmProduct.film_stock_id == film_stock_id))
        return self.page(Product, Product.name, predicates, limit, offset)

    def deactivate_product(self, product_id: UUID) -> Product:
        product = self._lock_product(product_id)
        product.active = False
        self.session.commit()
        return product

    def associate(self, product_id: UUID, payload: IdentifierInput) -> ProductIdentifier:
        identifier = self._associate(self._lock_product(product_id), payload)
        self.session.commit()
        return identifier

    def remove_identifier(self, product_id: UUID, identifier_id: UUID) -> None:
        product = self._lock_product(product_id)
        identifier = next((item for item in product.identifiers if item.id == identifier_id), None)
        if identifier is None:
            raise CatalogueNotFound("Product identifier not found.")
        if identifier.is_primary:
            raise CatalogueConflict("Edit the product to change or clear its primary SKU.")
        if identifier.kind == IdentifierType.RETAILER_SKU and self.session.scalar(
            select(SupplierProduct.id).where(
                SupplierProduct.supplier_id == identifier.supplier_id,
                SupplierProduct.product_id == product_id,
                SupplierProduct.supplier_sku == identifier.value,
            )
        ):
            raise CatalogueConflict("Update the supplier listing before removing its SKU.")
        self.session.delete(identifier)
        self.session.commit()

    def lookup_barcode(self, value: str) -> tuple[IdentifierType, Product | None]:
        kind, lookup_value = _validated_barcode(value)
        product = self.session.scalar(
            select(Product)
            .join(ProductIdentifier)
            .where(
                ProductIdentifier.namespace == "gtin",
                ProductIdentifier.lookup_value == lookup_value,
            )
        )
        return kind, product

    def suggest_barcode(self, value: str, *, online: bool) -> ProductSuggestion | None:
        _, lookup_value = _validated_barcode(value)
        reference = film_reference(lookup_value)
        if reference or not online:
            return reference
        # Release the catalogue read transaction before the optional network request.
        self.session.rollback()
        return lookup_upcitemdb(value, lookup_value)

    def import_film_reference(self, barcode: str) -> Product:
        kind, lookup_value = _validated_barcode(barcode)
        suggestion = film_reference(lookup_value)
        if not suggestion or not suggestion.film:
            raise CatalogueNotFound("No verified film reference exists for this barcode.")
        film = suggestion.film

        # Serialize confirmation requests so both formats can share one manufacturer and stock.
        self.session.execute(select(func.pg_advisory_xact_lock(651093741)))
        _, existing = self.lookup_barcode(barcode)
        if existing is not None:
            return existing
        category = self.session.get(
            ProductCategory, uuid5(NAMESPACE_URL, "urn:argent:category:photographic-film")
        )
        if category is None:
            raise CatalogueConflict("The seeded Photographic film category is missing.")

        manufacturers = self.session.scalars(
            select(Manufacturer).where(
                or_(
                    Manufacturer.slug == film.manufacturer_slug,
                    func.lower(Manufacturer.name).in_(
                        (film.manufacturer_name.lower(), *film.manufacturer_aliases)
                    ),
                )
            )
        ).all()
        if len(manufacturers) > 1:
            raise CatalogueConflict("Several manufacturers match this reference. Use manual entry.")
        if manufacturers:
            manufacturer = manufacturers[0]
        else:
            manufacturer = Manufacturer(
                name=film.manufacturer_name,
                slug=film.manufacturer_slug,
                website=str(film.manufacturer_website),
            )
            self.session.add(manufacturer)
            self.session.flush()

        matching_product = self.session.scalar(
            select(Product)
            .join(ProductIdentifier)
            .where(
                ProductIdentifier.namespace == f"manufacturer:{manufacturer.id}",
                ProductIdentifier.lookup_value == film.manufacturer_sku,
            )
        )
        if matching_product is not None:
            self.associate(matching_product.id, IdentifierInput(kind=kind, value=barcode))
            return matching_product

        stocks = self.session.scalars(
            select(FilmStock).where(
                FilmStock.manufacturer_id == manufacturer.id,
                func.lower(FilmStock.commercial_name) == film.commercial_name.lower(),
            )
        ).all()
        if len(stocks) > 1:
            raise CatalogueConflict("Several film stocks match this reference. Use manual entry.")
        if stocks:
            stock = stocks[0]
        else:
            stock = FilmStock(
                manufacturer_id=manufacturer.id,
                commercial_name=film.commercial_name,
                nominal_iso=film.nominal_iso,
                film_type=film.film_type,
                nominal_process=film.nominal_process,
                technical_documentation_url=str(film.technical_documentation_url),
            )
            self.session.add(stock)
            self.session.flush()

        return self.save_product(
            ProductCreate(
                category_id=category.id,
                manufacturer_id=manufacturer.id,
                manufacturer_sku=film.manufacturer_sku,
                name=suggestion.name,
                unit="package" if film.package_count > 1 else "roll",
                tracking_policy=TrackingPolicy.INDIVIDUAL,
                film=FilmProductInput(
                    film_stock_id=stock.id,
                    format=film.format,
                    exposure_count=film.exposure_count,
                    package_count=film.package_count,
                ),
                identifiers=[IdentifierInput(kind=kind, value=barcode)],
            )
        )

    def save_listing(
        self, payload: SupplierProductInput, listing_id: UUID | None = None
    ) -> SupplierProduct:
        product = self._lock_product(payload.product_id)
        if listing_id is not None:
            listing = self.get(SupplierProduct, listing_id)
            if (listing.supplier_id, listing.product_id) != (
                payload.supplier_id,
                payload.product_id,
            ):
                raise CatalogueInvalid("A listing's supplier and product cannot be changed.")
        if payload.supplier_sku is not None:
            self._associate(
                product,
                IdentifierInput(
                    kind=IdentifierType.RETAILER_SKU,
                    value=payload.supplier_sku,
                    supplier_id=payload.supplier_id,
                ),
                allow_existing=True,
            )
        return self.save(SupplierProduct, payload, listing_id)

    def _lock_product(self, product_id: UUID) -> Product:
        product = self.session.scalar(
            select(Product).where(Product.id == product_id).with_for_update()
        )
        if product is None:
            raise CatalogueNotFound("Product not found.")
        return product

    def _associate(
        self, product: Product, payload: IdentifierInput, *, allow_existing: bool = False
    ) -> ProductIdentifier:
        value = payload.value
        lookup_value = value
        if payload.supplier_id is not None and payload.kind != IdentifierType.RETAILER_SKU:
            raise CatalogueInvalid("Only retailer SKUs accept a supplier.")
        if payload.namespace is not None and payload.kind != IdentifierType.INTERNAL:
            raise CatalogueInvalid("Only internal identifiers accept a custom namespace.")

        if payload.kind in BARCODE_TYPES.values():
            kind, lookup_value = _validated_barcode(value)
            if kind != payload.kind:
                raise CatalogueInvalid(
                    "Barcode length does not match the selected identifier type."
                )
            namespace = "gtin"
        elif payload.kind == IdentifierType.MANUFACTURER_SKU:
            if product.manufacturer_id is None:
                raise CatalogueInvalid("A manufacturer SKU requires a manufacturer on the product.")
            namespace = f"manufacturer:{product.manufacturer_id}"
        elif payload.kind == IdentifierType.RETAILER_SKU:
            if payload.supplier_id is None:
                raise CatalogueInvalid("A retailer SKU requires a supplier.")
            namespace = f"supplier:{payload.supplier_id}"
        else:
            namespace = f"internal:{payload.namespace or 'argent'}"

        if allow_existing:
            for identifier in product.identifiers:
                if identifier.namespace == namespace and identifier.lookup_value == lookup_value:
                    return identifier
        identifier = ProductIdentifier(
            kind=payload.kind,
            namespace=namespace,
            value=value,
            lookup_value=lookup_value,
            supplier_id=payload.supplier_id,
        )
        product.identifiers.append(identifier)
        return identifier


def _validated_barcode(value: str) -> tuple[IdentifierType, str]:
    try:
        return parse_barcode(value)
    except ValueError as exc:
        raise CatalogueInvalid(str(exc)) from exc
