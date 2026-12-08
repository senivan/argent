import os
from collections.abc import Iterator
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import Engine

from argent.config import Settings
from argent.domain.catalogue import IdentifierType, parse_barcode
from argent.integrations.postgres import create_database_engine
from argent.main import create_app

PREFIX = "/catalogue"
UPC = "036000291452"
EAN = "0036000291452"
GTIN = "00036000291452"
EAN8 = "96385074"


@pytest.mark.parametrize(
    ("barcode", "kind", "key"),
    [
        (UPC, IdentifierType.UPC_A, GTIN),
        (EAN, IdentifierType.EAN_13, GTIN),
        (GTIN, IdentifierType.GTIN_14, GTIN),
        (EAN8, IdentifierType.EAN_8, "00000096385074"),
    ],
)
def test_barcode_formats(barcode: str, kind: IdentifierType, key: str) -> None:
    assert parse_barcode(barcode) == (kind, key)


@pytest.mark.parametrize("barcode", ["036000291453", "03600", "０36000291452", "03600029145a"])
def test_invalid_barcodes(barcode: str) -> None:
    with pytest.raises(ValueError):
        parse_barcode(barcode)


@pytest.fixture(scope="module")
def database() -> Iterator[tuple[Settings, Engine]]:
    if not os.getenv("ARGENT_TEST_DB_PASSWORD"):
        pytest.skip("Set ARGENT_TEST_DB_* to run PostgreSQL catalogue integration tests.")
    settings = Settings(_env_prefix="ARGENT_TEST_")
    config = Config(Path(__file__).resolve().parents[1] / "alembic.ini")
    config.attributes["settings"] = settings
    command.upgrade(config, "head")
    engine = create_database_engine(settings)
    try:
        yield settings, engine
    finally:
        engine.dispose()


@pytest.fixture
def api(database: tuple[Settings, Engine]) -> Iterator[TestClient]:
    settings, engine = database
    app = create_app(settings)
    with engine.connect() as connection, connection.begin():
        connection.begin_nested()
        app.state.database_engine = connection
        with TestClient(app) as client:
            yield client
        connection.rollback()


def create(api: TestClient, resource: str, **body):
    response = api.post(f"{PREFIX}/{resource}", json=body)
    assert response.status_code == 201, response.text
    return response.json()


@pytest.fixture
def category_id(api: TestClient) -> str:
    categories = api.get(f"{PREFIX}/categories").json()
    assert categories["total"] == 8
    return next(item["id"] for item in categories["items"] if item["slug"] == "photographic-film")


def product_payload(category_id: str, **overrides) -> dict:
    return {
        "name": "Test retail product",
        "category_id": category_id,
        "unit": "package",
        "tracking_policy": "quantity_based",
        **overrides,
    }


def test_two_retail_formats_share_one_film_stock(api: TestClient, category_id: str) -> None:
    manufacturer = create(
        api,
        "manufacturers",
        name="Test manufacturer",
        slug="test-manufacturer",
        website="https://example.test",
    )
    stock = create(
        api,
        "film-stocks",
        manufacturer_id=manufacturer["id"],
        commercial_name="Test emulsion",
        nominal_iso=100,
        film_type="monochrome_negative",
    )
    retail = [
        create(
            api,
            "products",
            **product_payload(
                category_id,
                name=f"Test {film_format}",
                manufacturer_id=manufacturer["id"],
                film={"film_stock_id": stock["id"], "format": film_format, "package_count": count},
            ),
        )
        for film_format, count in [("135", 1), ("120", 5)]
    ]

    assert retail[0]["id"] != retail[1]["id"] != stock["id"]
    assert [record["film"]["package_count"] for record in retail] == [1, 5]
    assert {record["film"]["film_stock_id"] for record in retail} == {stock["id"]}
    result = api.get(f"{PREFIX}/products", params={"film_stock_id": stock["id"]}).json()
    assert result["total"] == 2
    assert api.get(f"{PREFIX}/film-stocks/{stock['id']}").json()["nominal_iso"] == 100


def test_barcode_lookup_and_multiple_identifiers(api: TestClient, category_id: str) -> None:
    unresolved = api.get(f"{PREFIX}/barcodes/{UPC}")
    assert unresolved.status_code == 200
    assert unresolved.json() == {"status": "unresolved", "barcode": UPC, "kind": "upc_a"}
    assert api.get(f"{PREFIX}/barcodes/036000291453").status_code == 422

    product = create(
        api,
        "products",
        **product_payload(
            category_id,
            identifiers=[{"kind": "upc_a", "value": UPC}],
        ),
    )
    product_id = product["id"]
    create(api, f"products/{product_id}/identifiers", kind="ean_8", value=EAN8)
    create(
        api, f"products/{product_id}/identifiers", kind="internal", value="0007", namespace="lab"
    )

    identifiers = api.get(f"{PREFIX}/products/{product_id}/identifiers").json()
    assert {item["value"] for item in identifiers} == {UPC, EAN8, "0007"}
    for barcode in (UPC, EAN, GTIN, EAN8):
        result = api.get(f"{PREFIX}/barcodes/{barcode}").json()
        assert result["status"] == "resolved"
        assert result["product"]["id"] == product_id


def test_identifiers_reject_wrong_checksum_type_and_duplicate_alias(
    api: TestClient, category_id: str
) -> None:
    first = create(api, "products", **product_payload(category_id))
    second = create(api, "products", **product_payload(category_id))
    create(api, f"products/{first['id']}/identifiers", kind="upc_a", value=UPC)
    for product_id, kind, value, expected in [
        (first["id"], "upc_a", UPC, 409),
        (second["id"], "ean_13", EAN, 409),
        (second["id"], "upc_a", UPC[:-1] + "3", 422),
        (second["id"], "ean_13", UPC, 422),
    ]:
        response = api.post(
            f"{PREFIX}/products/{product_id}/identifiers", json={"kind": kind, "value": value}
        )
        assert response.status_code == expected, response.text

    response = api.post(
        f"{PREFIX}/products",
        json=product_payload(
            category_id, name="Rolled back", identifiers=[{"kind": "gtin_14", "value": GTIN}]
        ),
    )
    assert response.status_code == 409
    assert api.get(f"{PREFIX}/products", params={"q": "Rolled back"}).json()["total"] == 0


def test_supplier_sku_is_scoped_and_linked_to_observation(
    api: TestClient, category_id: str
) -> None:
    a = create(api, "suppliers", name="Test supplier A", default_currency="USD")
    b = create(api, "suppliers", name="Test supplier B")
    first = create(api, "products", **product_payload(category_id))
    second = create(api, "products", **product_payload(category_id))
    listing = create(
        api,
        "supplier-products",
        supplier_id=a["id"],
        product_id=first["id"],
        supplier_sku="0021",
        last_price="12.3400",
        currency="USD",
        availability="in_stock",
        observed_at="2026-01-01T00:00:00Z",
    )
    assert listing["last_price"] == "12.3400"
    other = create(
        api,
        f"products/{second['id']}/identifiers",
        kind="retailer_sku",
        value="0021",
        supplier_id=b["id"],
    )
    assert other["namespace"] == f"supplier:{b['id']}"
    identifiers = api.get(f"{PREFIX}/products/{first['id']}/identifiers").json()
    assert identifiers[0]["namespace"] == f"supplier:{a['id']}"
    for payload in [
        {"kind": "retailer_sku", "value": "0021", "supplier_id": a["id"]},
        {"kind": "retailer_sku", "value": "0021"},
    ]:
        response = api.post(f"{PREFIX}/products/{second['id']}/identifiers", json=payload)
        assert response.status_code == (409 if "supplier_id" in payload else 422)
    response = api.post(
        f"{PREFIX}/supplier-products",
        json={"supplier_id": b["id"], "product_id": first["id"], "last_price": "1.00"},
    )
    assert response.status_code == 422


def test_manufacturer_primary_sku_shares_identifier_namespace(
    api: TestClient, category_id: str
) -> None:
    manufacturer = create(api, "manufacturers", name="Test maker", slug="test-maker")
    payload = product_payload(
        category_id, manufacturer_id=manufacturer["id"], manufacturer_sku="0040"
    )
    product = create(api, "products", **payload)
    assert product["manufacturer_sku"] == "0040"
    assert product["identifiers"][0]["is_primary"] is True
    assert api.post(f"{PREFIX}/products", json=payload).status_code == 409

    response = api.put(
        f"{PREFIX}/products/{product['id']}", json={**payload, "manufacturer_sku": "0041"}
    )
    assert response.status_code == 200, response.text
    assert response.json()["manufacturer_sku"] == "0041"
    assert {item["value"] for item in response.json()["identifiers"]} == {"0040", "0041"}


def test_product_filtering_pagination_and_deactivation(api: TestClient, category_id: str) -> None:
    one = create(api, "products", **product_payload(category_id, name="Test A"))
    two = create(
        api,
        "products",
        **product_payload(
            category_id,
            name="Test B",
            identifiers=[{"kind": "upc_a", "value": UPC}],
        ),
    )
    create(
        api,
        "products",
        **product_payload(category_id, name="Test C", tracking_policy="individual"),
    )
    params = {
        "q": "Test",
        "tracking_policy": "quantity_based",
        "category_id": category_id,
        "limit": 1,
    }
    first = api.get(f"{PREFIX}/products", params=params).json()
    second = api.get(f"{PREFIX}/products", params={**params, "offset": 1}).json()
    assert first["total"] == second["total"] == 2
    assert first["items"][0]["id"] == one["id"]
    assert second["items"][0]["id"] == two["id"]

    removed = api.post(f"{PREFIX}/products/{two['id']}/deactivate")
    assert removed.status_code == 200
    assert removed.json()["active"] is False
    assert api.get(f"{PREFIX}/products", params={**params, "active": True}).json()["total"] == 1
    assert api.get(f"{PREFIX}/products/{two['id']}").json()["active"] is False
    assert api.get(f"{PREFIX}/barcodes/{UPC}").json()["product"]["id"] == two["id"]


def test_referential_integrity_and_category_cycles(api: TestClient, category_id: str) -> None:
    absent = str(uuid4())
    assert api.post(f"{PREFIX}/products", json=product_payload(absent)).status_code == 422
    assert (
        api.post(
            f"{PREFIX}/products",
            json=product_payload(
                category_id,
                film={"film_stock_id": absent, "format": "135", "package_count": 1},
            ),
        ).status_code
        == 422
    )
    parent = create(api, "categories", name="Test root", slug="test-root")
    child = create(api, "categories", name="Test child", slug="test-child", parent_id=parent["id"])
    response = api.put(
        f"{PREFIX}/categories/{parent['id']}",
        json={"name": "Test root", "slug": "test-root", "parent_id": child["id"]},
    )
    assert response.status_code == 422
    assert api.get(f"{PREFIX}/categories/{parent['id']}").json()["parent_id"] is None


def test_barcode_reference_suggests_without_writing_and_imports_both_formats(
    api: TestClient,
) -> None:
    first_barcode = "019498182624"
    alias = "0019498182624"
    second_barcode = "019498182631"
    response = api.get(f"{PREFIX}/barcodes/{alias}", params={"suggest": True})
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["status"] == "suggested"
    assert result["suggestion"]["film"]["exposure_count"] == 36
    assert result["suggestion"]["film"]["nominal_iso"] == 125
    assert api.get(f"{PREFIX}/products").json()["total"] == 0
    assert api.get(f"{PREFIX}/manufacturers").json()["total"] == 0
    assert api.get(f"{PREFIX}/film-stocks").json()["total"] == 0

    responses = [
        api.post(f"{PREFIX}/barcodes/{code}/import") for code in (first_barcode, second_barcode)
    ]
    assert [response.status_code for response in responses] == [200, 200], [
        response.text for response in responses
    ]
    first, second = (response.json() for response in responses)
    assert first["id"] != second["id"]
    assert first["film"]["format"] == "135"
    assert second["film"]["format"] == "120"
    assert second["film"]["exposure_count"] is None
    assert first["film"]["film_stock_id"] == second["film"]["film_stock_id"]
    assert first["manufacturer_id"] == second["manufacturer_id"]
    assert api.get(f"{PREFIX}/manufacturers").json()["total"] == 1
    assert api.get(f"{PREFIX}/film-stocks").json()["total"] == 1
    assert api.post(f"{PREFIX}/barcodes/{alias}/import").json()["id"] == first["id"]
    assert api.get(f"{PREFIX}/barcodes/{alias}?suggest=true").json()["status"] == "resolved"
    assert api.post(f"{PREFIX}/barcodes/{UPC}/import").status_code == 404


def test_barcode_reference_reuses_an_existing_manufacturer_sku(
    api: TestClient, category_id: str
) -> None:
    manufacturer = create(api, "manufacturers", name="Harman Technology Limited", slug="harman-ltd")
    existing = create(
        api,
        "products",
        **product_payload(
            category_id,
            manufacturer_id=manufacturer["id"],
            manufacturer_sku="1182626",
        ),
    )
    response = api.post(f"{PREFIX}/barcodes/019498182624/import")
    assert response.status_code == 200, response.text
    assert response.json()["id"] == existing["id"]
    assert response.json()["name"] == existing["name"]
    assert api.get(f"{PREFIX}/manufacturers").json()["total"] == 1
    assert api.get(f"{PREFIX}/film-stocks").json()["total"] == 0
