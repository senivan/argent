from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy import or_, select

from argent.api.database import DatabaseSession
from argent.application.catalogue import (
    Catalogue,
)
from argent.application.catalogue_schemas import (
    CategoryInput,
    CategoryRead,
    FilmStockInput,
    FilmStockRead,
    IdentifierInput,
    IdentifierRead,
    ManufacturerInput,
    ManufacturerRead,
    Page,
    ProductCreate,
    ProductInput,
    ProductRead,
    ProductSummary,
    ResolvedBarcode,
    SuggestedBarcode,
    SupplierInput,
    SupplierProductInput,
    SupplierProductRead,
    SupplierRead,
    UnresolvedBarcode,
)
from argent.domain.catalogue import Availability, TrackingPolicy
from argent.integrations.catalogue import (
    FilmStock,
    Manufacturer,
    Product,
    ProductCategory,
    ProductIdentifier,
    Supplier,
    SupplierProduct,
)

router = APIRouter(prefix="/catalogue", tags=["catalogue"])


def get_catalogue(session: DatabaseSession) -> Catalogue:
    return Catalogue(session)


Service = Annotated[Catalogue, Depends(get_catalogue)]
Search = Annotated[str | None, Query(max_length=200)]
Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0, le=2_147_483_647)]


@router.get("/manufacturers")
def manufacturers(
    catalogue: Service,
    q: Search = None,
    active: bool | None = None,
    limit: Limit = 25,
    offset: Offset = 0,
) -> Page[ManufacturerRead]:
    filters = []
    if q:
        filters.append(Manufacturer.name.icontains(q, autoescape=True))
    if active is not None:
        filters.append(Manufacturer.active == active)
    items, total = catalogue.page(Manufacturer, Manufacturer.name, filters, limit, offset)
    return Page[ManufacturerRead](items=items, total=total, limit=limit, offset=offset)


@router.get("/manufacturers/{record_id}", response_model=ManufacturerRead)
def manufacturer(record_id: UUID, catalogue: Service) -> Manufacturer:
    return catalogue.get(Manufacturer, record_id)


@router.post("/manufacturers", status_code=201, response_model=ManufacturerRead)
def create_manufacturer(payload: ManufacturerInput, catalogue: Service) -> Manufacturer:
    return catalogue.save(Manufacturer, payload)


@router.put("/manufacturers/{record_id}", response_model=ManufacturerRead)
def update_manufacturer(
    record_id: UUID, payload: ManufacturerInput, catalogue: Service
) -> Manufacturer:
    return catalogue.save(Manufacturer, payload, record_id)


@router.get("/suppliers")
def suppliers(
    catalogue: Service,
    q: Search = None,
    active: bool | None = None,
    limit: Limit = 25,
    offset: Offset = 0,
) -> Page[SupplierRead]:
    filters = []
    if q:
        filters.append(Supplier.name.icontains(q, autoescape=True))
    if active is not None:
        filters.append(Supplier.active == active)
    items, total = catalogue.page(Supplier, Supplier.name, filters, limit, offset)
    return Page[SupplierRead](items=items, total=total, limit=limit, offset=offset)


@router.get("/suppliers/{record_id}", response_model=SupplierRead)
def supplier(record_id: UUID, catalogue: Service) -> Supplier:
    return catalogue.get(Supplier, record_id)


@router.post("/suppliers", status_code=201, response_model=SupplierRead)
def create_supplier(payload: SupplierInput, catalogue: Service) -> Supplier:
    return catalogue.save(Supplier, payload)


@router.put("/suppliers/{record_id}", response_model=SupplierRead)
def update_supplier(record_id: UUID, payload: SupplierInput, catalogue: Service) -> Supplier:
    return catalogue.save(Supplier, payload, record_id)


@router.get("/categories")
def categories(
    catalogue: Service,
    q: Search = None,
    parent_id: UUID | None = None,
    limit: Limit = 25,
    offset: Offset = 0,
) -> Page[CategoryRead]:
    filters = []
    if q:
        filters.append(ProductCategory.name.icontains(q, autoescape=True))
    if parent_id is not None:
        filters.append(ProductCategory.parent_id == parent_id)
    items, total = catalogue.page(ProductCategory, ProductCategory.name, filters, limit, offset)
    return Page[CategoryRead](items=items, total=total, limit=limit, offset=offset)


@router.get("/categories/{record_id}", response_model=CategoryRead)
def category(record_id: UUID, catalogue: Service) -> ProductCategory:
    return catalogue.get(ProductCategory, record_id)


@router.post("/categories", status_code=201, response_model=CategoryRead)
def create_category(payload: CategoryInput, catalogue: Service) -> ProductCategory:
    return catalogue.save_category(payload)


@router.put("/categories/{record_id}", response_model=CategoryRead)
def update_category(record_id: UUID, payload: CategoryInput, catalogue: Service) -> ProductCategory:
    return catalogue.save_category(payload, record_id)


@router.get("/film-stocks")
def film_stocks(
    catalogue: Service,
    q: Search = None,
    manufacturer_id: UUID | None = None,
    limit: Limit = 25,
    offset: Offset = 0,
) -> Page[FilmStockRead]:
    filters = []
    if q:
        filters.append(FilmStock.commercial_name.icontains(q, autoescape=True))
    if manufacturer_id is not None:
        filters.append(FilmStock.manufacturer_id == manufacturer_id)
    items, total = catalogue.page(FilmStock, FilmStock.commercial_name, filters, limit, offset)
    return Page[FilmStockRead](items=items, total=total, limit=limit, offset=offset)


@router.get("/film-stocks/{record_id}", response_model=FilmStockRead)
def film_stock(record_id: UUID, catalogue: Service) -> FilmStock:
    return catalogue.get(FilmStock, record_id)


@router.post("/film-stocks", status_code=201, response_model=FilmStockRead)
def create_film_stock(payload: FilmStockInput, catalogue: Service) -> FilmStock:
    return catalogue.save(FilmStock, payload)


@router.put("/film-stocks/{record_id}", response_model=FilmStockRead)
def update_film_stock(record_id: UUID, payload: FilmStockInput, catalogue: Service) -> FilmStock:
    return catalogue.save(FilmStock, payload, record_id)


@router.get("/products")
def products(
    catalogue: Service,
    q: Search = None,
    category_id: UUID | None = None,
    manufacturer_id: UUID | None = None,
    film_stock_id: UUID | None = None,
    tracking_policy: TrackingPolicy | None = None,
    active: bool | None = None,
    limit: Limit = 25,
    offset: Offset = 0,
) -> Page[ProductSummary]:
    items, total = catalogue.products(
        q=q,
        category_id=category_id,
        manufacturer_id=manufacturer_id,
        film_stock_id=film_stock_id,
        tracking_policy=tracking_policy,
        active=active,
        limit=limit,
        offset=offset,
    )
    return Page[ProductSummary](items=items, total=total, limit=limit, offset=offset)


@router.get("/products/{record_id}", response_model=ProductRead)
def product(record_id: UUID, catalogue: Service) -> Product:
    return catalogue.get(Product, record_id)


@router.post("/products", status_code=201, response_model=ProductRead)
def create_product(payload: ProductCreate, catalogue: Service) -> Product:
    return catalogue.save_product(payload)


@router.put("/products/{record_id}", response_model=ProductRead)
def update_product(record_id: UUID, payload: ProductInput, catalogue: Service) -> Product:
    return catalogue.save_product(payload, record_id)


@router.post("/products/{record_id}/deactivate", response_model=ProductRead)
def deactivate_product(record_id: UUID, catalogue: Service) -> Product:
    return catalogue.deactivate_product(record_id)


@router.get("/products/{record_id}/identifiers", response_model=list[IdentifierRead])
def identifiers(record_id: UUID, catalogue: Service) -> list[ProductIdentifier]:
    return catalogue.get(Product, record_id).identifiers


@router.post("/products/{record_id}/identifiers", status_code=201, response_model=IdentifierRead)
def associate_identifier(
    record_id: UUID, payload: IdentifierInput, catalogue: Service
) -> ProductIdentifier:
    return catalogue.associate(record_id, payload)


@router.delete("/products/{record_id}/identifiers/{identifier_id}", status_code=204)
def delete_identifier(record_id: UUID, identifier_id: UUID, catalogue: Service) -> Response:
    catalogue.remove_identifier(record_id, identifier_id)
    return Response(status_code=204)


@router.get("/barcodes/{barcode}")
def lookup_barcode(
    barcode: str, catalogue: Service, request: Request, suggest: bool = False
) -> ResolvedBarcode | UnresolvedBarcode | SuggestedBarcode:
    kind, product_record = catalogue.lookup_barcode(barcode)
    if product_record is None:
        if suggest and (
            suggestion := catalogue.suggest_barcode(
                barcode, online=request.app.state.barcode_upcitemdb_enabled
            )
        ):
            return SuggestedBarcode(barcode=barcode, kind=kind, suggestion=suggestion)
        return UnresolvedBarcode(barcode=barcode, kind=kind)
    return ResolvedBarcode(
        barcode=barcode, kind=kind, product=ProductRead.model_validate(product_record)
    )


@router.post("/barcodes/{barcode}/import", response_model=ProductRead)
def import_barcode_reference(barcode: str, catalogue: Service) -> Product:
    return catalogue.import_film_reference(barcode)


@router.get("/supplier-products")
def supplier_products(
    catalogue: Service,
    q: Search = None,
    supplier_id: UUID | None = None,
    product_id: UUID | None = None,
    availability: Availability | None = None,
    limit: Limit = 25,
    offset: Offset = 0,
) -> Page[SupplierProductRead]:
    filters = []
    if q:
        filters.append(
            or_(
                SupplierProduct.supplier_sku.icontains(q, autoescape=True),
                SupplierProduct.product_id.in_(
                    select(Product.id).where(Product.name.icontains(q, autoescape=True))
                ),
            )
        )
    if supplier_id is not None:
        filters.append(SupplierProduct.supplier_id == supplier_id)
    if product_id is not None:
        filters.append(SupplierProduct.product_id == product_id)
    if availability is not None:
        filters.append(SupplierProduct.availability == availability)
    items, total = catalogue.page(
        SupplierProduct, SupplierProduct.supplier_sku, filters, limit, offset
    )
    return Page[SupplierProductRead](items=items, total=total, limit=limit, offset=offset)


@router.get("/supplier-products/{record_id}", response_model=SupplierProductRead)
def supplier_product(record_id: UUID, catalogue: Service) -> SupplierProduct:
    return catalogue.get(SupplierProduct, record_id)


@router.post("/supplier-products", status_code=201, response_model=SupplierProductRead)
def create_supplier_product(payload: SupplierProductInput, catalogue: Service) -> SupplierProduct:
    return catalogue.save_listing(payload)


@router.put("/supplier-products/{record_id}", response_model=SupplierProductRead)
def update_supplier_product(
    record_id: UUID, payload: SupplierProductInput, catalogue: Service
) -> SupplierProduct:
    return catalogue.save_listing(payload, record_id)
