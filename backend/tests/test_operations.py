import os
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from pathlib import Path
from threading import Barrier
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session
from sqlalchemy.schema import CreateSchema, DropSchema

from argent.application.catalogue import CatalogueConflict
from argent.application.inventory import Inventory
from argent.application.inventory_schemas import MovementCreate
from argent.config import Settings
from argent.integrations.postgres import database_url
from argent.main import create_app


@pytest.fixture
def m2_database() -> Iterator[tuple[TestClient, Engine]]:
    if not os.getenv("ARGENT_TEST_DB_PASSWORD"):
        pytest.skip("Set ARGENT_TEST_DB_* for PostgreSQL operations integration tests.")
    settings = Settings(_env_prefix="ARGENT_TEST_")
    url = database_url(settings)
    admin = create_engine(url, connect_args={"connect_timeout": 2})
    schema = f"m2_test_{uuid4().hex}"
    with admin.begin() as connection:
        connection.execute(CreateSchema(schema))
    engine = create_engine(
        url,
        connect_args={"connect_timeout": 2, "options": f"-csearch_path={schema}"},
    )
    try:
        config = Config(Path(__file__).resolve().parents[1] / "alembic.ini")
        config.attributes["settings"] = settings
        with engine.begin() as connection:
            config.attributes["connection"] = connection
            command.upgrade(config, "head")
        app = create_app(settings)
        app.state.database_engine = engine
        with TestClient(app) as client:
            yield client, engine
    finally:
        engine.dispose()
        with admin.begin() as connection:
            connection.execute(DropSchema(schema, cascade=True))
        admin.dispose()


def create(client, path, **payload):
    response = client.post(path, json=payload)
    assert response.status_code == 201, response.text
    return response.json()


@pytest.fixture
def setup_catalogue(m2_database):
    api, engine = m2_database
    categories = {
        item["slug"]: item["id"] for item in api.get("/catalogue/categories").json()["items"]
    }
    supplier = create(api, "/catalogue/suppliers", name="Test supplier")
    film = create(
        api,
        "/catalogue/products",
        category_id=categories["photographic-film"],
        name="Test film",
        unit="roll",
        tracking_policy="individual",
    )
    equipment = create(
        api,
        "/catalogue/products",
        category_id=categories["photographic-equipment"],
        name="Test equipment",
        unit="each",
        tracking_policy="non_inventoried",
    )
    archive = create(
        api,
        "/catalogue/products",
        category_id=categories["archival-materials"],
        name="Test archival stock",
        unit="sheet",
        tracking_policy="quantity_based",
    )
    source = create(
        api, "/inventory/locations", code="CAB", name="Cabinet", location_type="cabinet"
    )
    other = create(
        api,
        "/inventory/locations",
        code="CAB-1",
        name="Shelf",
        location_type="shelf",
        parent_id=source["id"],
    )
    return api, engine, supplier, (film, equipment, archive), (source, other)


def draft(api, supplier, products, **overrides):
    return create(
        api,
        "/procurement/orders",
        **{
            "supplier_id": supplier["id"],
            "order_date": "2026-03-01",
            "currency": "USD",
            "shipping_cost": "0.3000",
            "discount": "0.0100",
            "other_charges": "0.0100",
            "items": [
                {
                    "product_id": product["id"],
                    "ordered_quantity": "4",
                    "unit_price": "2.1234",
                    "unit_discount": "0.0001",
                }
                for product in products
            ],
            **overrides,
        },
    )


def order_action(api, order_id, action):
    response = api.post(f"/procurement/orders/{order_id}/{action}")
    assert response.status_code == 200, response.text
    return response.json()


def delivery(item, quantity, destination=None, *, accepted=None, rejected="0", unit=None):
    return {
        "order_item_id": item["id"],
        "unit": unit or item["unit"],
        "received_quantity": quantity,
        "accepted_quantity": accepted if accepted is not None else quantity,
        "rejected_quantity": rejected,
        "destination_id": destination["id"] if destination else None,
    }


def receipt_request(items, **overrides):
    return {"request_id": str(uuid4()), "items": items, **overrides}


def receive(api, order_id, body, status=201):
    response = api.post(f"/procurement/orders/{order_id}/receipts", json=body)
    assert response.status_code == status, response.text
    return response.json()


def stock(api, product, location=None):
    parameters = {"product_id": product["id"]}
    if location is not None:
        parameters["location_id"] = location["id"]
    return api.get("/inventory/balances", params=parameters).json()["items"]


def register(api, product, location, quantity="5.5", **overrides):
    return create(
        api,
        "/inventory/lots",
        **{
            "request_id": str(uuid4()),
            "product_id": product["id"],
            "quantity": quantity,
            "destination_id": location["id"],
            "unit": product["unit"],
            "acquired_on": "2026-02-01",
            "unit_cost": "1.2345",
            "currency": "USD",
            **overrides,
        },
    )


def move_request(lot, source=None, destination=None, **overrides):
    return {
        "request_id": str(uuid4()),
        "lot_id": lot["id"],
        "quantity": "2",
        "unit": lot["unit"],
        "kind": "transfer",
        "reason": "Test movement",
        "source_id": source["id"] if source else None,
        "destination_id": destination["id"] if destination else None,
        **overrides,
    }


def test_partial_and_complete_receipts_preserve_stock_and_payment(setup_catalogue):
    api, _, supplier, (film, equipment, archive), (source, _) = setup_catalogue
    order = draft(api, supplier, (film, equipment, archive))
    order_id = order["id"]
    assert order["status"] == "draft"
    assert order_action(api, order_id, "place")["status"] == "ordered"
    response = api.put(f"/procurement/orders/{order_id}/payment", json={"payment_status": "paid"})
    assert response.json()["status"] == "ordered"
    film_line, equipment_line, archive_line = order["items"]
    first = receive(
        api,
        order_id,
        receipt_request(
            [
                delivery(film_line, "2", source),
                delivery(archive_line, "2", source, accepted="1.5", rejected="0.5"),
            ]
        ),
    )
    assert first["items"][0]["lot_id"]
    partial = api.get(f"/procurement/orders/{order_id}").json()
    assert partial["status"] == "partially_received"
    assert partial["payment_status"] == "paid"
    assert Decimal(partial["items"][2]["received_quantity"]) == 2
    assert Decimal(partial["items"][2]["outstanding_quantity"]) == Decimal("2.5")
    receive(
        api,
        order_id,
        receipt_request(
            [
                delivery(film_line, "2", source),
                delivery(equipment_line, "4"),
                delivery(archive_line, "2.5", source),
            ]
        ),
    )
    complete = api.get(f"/procurement/orders/{order_id}").json()
    assert complete["status"] == "received"
    assert len(complete["receipts"]) == 2
    assert all(Decimal(line["outstanding_quantity"]) == 0 for line in complete["items"])
    assert all(Decimal(row["available_quantity"]) == 0 for row in stock(api, film))
    assert sum(Decimal(row["quantity"]) for row in stock(api, film)) == 4
    assert stock(api, equipment) == []
    archive_stock = stock(api, archive)
    assert sum(Decimal(row["quantity"]) for row in archive_stock) == 4
    assert {row["unit_cost"] for row in archive_stock} == {"2.1233"}
    history = api.get("/inventory/movements", params={"product_id": archive["id"]}).json()
    assert history["total"] == 2
    assert {item["operation_type"] for item in history["items"]} == {"goods_receipt"}
    assert api.get(f"/procurement/receipts/{first['id']}").json()["order_id"] == order_id


def test_receipt_idempotency_and_over_receipt(setup_catalogue):
    api, _, supplier, (_, _, archive), (source, _) = setup_catalogue
    order = order_action(api, draft(api, supplier, [archive])["id"], "place")
    order_id, item = order["id"], order["items"][0]
    body = receipt_request([delivery(item, "3", source)])
    first = receive(api, order_id, body)
    assert receive(api, order_id, body)["id"] == first["id"]
    receive(api, order_id, {**body, "notes": "changed"}, 409)
    receive(api, order_id, receipt_request([delivery(item, "2", source)]), 409)
    assert len(stock(api, archive)) == 1
    receive(api, order_id, receipt_request([delivery(item, "1", source)]))
    assert receive(api, order_id, body)["id"] == first["id"]


def test_receipt_rolls_back_stock_and_order_state(setup_catalogue):
    api, _, supplier, (film, _, archive), (source, _) = setup_catalogue
    order = order_action(api, draft(api, supplier, [archive, film])["id"], "place")
    order_id = order["id"]
    archive_line, film_line = order["items"]
    body = receipt_request([delivery(archive_line, "1", source), delivery(film_line, "1")])
    receive(api, order_id, body, 422)
    assert stock(api, archive) == []
    assert api.get("/inventory/movements").json()["total"] == 0
    unchanged = api.get(f"/procurement/orders/{order_id}").json()
    assert unchanged["receipts"] == []
    assert unchanged["status"] == "ordered"
    body["items"][1]["destination_id"] = source["id"]
    receive(api, order_id, body)
    assert len(stock(api, archive)) == 1


def test_concurrent_consumption_cannot_double_spend_a_lot(setup_catalogue):
    api, engine, _, (_, _, archive), (source, _) = setup_catalogue
    lot = register(api, archive, source, quantity="5")
    gate = Barrier(2)

    def consume():
        with Session(engine) as session:
            payload = MovementCreate.model_validate(
                move_request(lot, source, kind="consumption", quantity="4")
            )
            gate.wait(timeout=5)
            try:
                Inventory(session).move(payload)
            except CatalogueConflict:
                return "insufficient"
            return "consumed"

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = [pool.submit(consume) for _ in range(2)]
        assert sorted(result.result(timeout=10) for result in results) == [
            "consumed",
            "insufficient",
        ]
    assert Decimal(stock(api, archive, source)[0]["quantity"]) == 1
    assert api.get("/inventory/movements").json()["total"] == 2


def test_transfers_adjustments_reversals_and_immutable_history(setup_catalogue):
    api, engine, _, (_, _, archive), (source, other) = setup_catalogue
    request_id = str(uuid4())
    lot = register(api, archive, source, request_id=request_id)
    assert register(api, archive, source, request_id=request_id)["id"] == lot["id"]
    transfer = move_request(lot, source, other, quantity="1.123456")
    moved = create(api, "/inventory/movements", **transfer)
    assert create(api, "/inventory/movements", **transfer)["id"] == moved["id"]
    assert Decimal(stock(api, archive, other)[0]["quantity"]) == Decimal("1.123456")
    assert Decimal(stock(api, archive, source)[0]["quantity"]) == Decimal("4.376544")
    adjustment = create(
        api,
        "/inventory/movements",
        **move_request(lot, destination=source, kind="adjustment", quantity="0.5"),
    )
    reverse_body = {"request_id": str(uuid4()), "reason": "Correct destination"}
    reversal = create(api, f"/inventory/movements/{moved['id']}/reverse", **reverse_body)
    assert reversal["reverses_id"] == moved["id"]
    assert (
        create(api, f"/inventory/movements/{moved['id']}/reverse", **reverse_body)["id"]
        == reversal["id"]
    )
    response = api.post(
        f"/inventory/movements/{moved['id']}/reverse",
        json={**reverse_body, "request_id": str(uuid4())},
    )
    assert response.status_code == 409
    assert stock(api, archive, other) == []
    assert Decimal(stock(api, archive, source)[0]["quantity"]) == 6
    assert api.get(f"/inventory/movements/{moved['id']}").json()["reversed_by_id"] == reversal["id"]
    assert api.get(f"/inventory/movements/{adjustment['id']}").json()["kind"] == "adjustment"
    with engine.connect() as connection, pytest.raises(DBAPIError, match="immutable"):
        connection.execute(text("UPDATE inventory_movements SET reason = 'edited'"))


def test_negative_stock_unit_and_individual_validation(setup_catalogue):
    api, _, supplier, (film, _, archive), (source, other) = setup_catalogue
    lot = register(api, archive, source, quantity="2")
    pending = register(api, film, source, quantity="2")
    for body, status in [
        (move_request(lot, source, other, quantity="2.01"), 409),
        (move_request(lot, source, other, unit="kg"), 422),
        (move_request(lot, source, kind="adjustment", quantity="3"), 409),
        (move_request(pending, source, other, quantity="1"), 409),
    ]:
        assert api.post("/inventory/movements", json=body).status_code == status
    order = order_action(api, draft(api, supplier, [film])["id"], "place")
    receive(api, order["id"], receipt_request([delivery(order["items"][0], "0.5", source)]), 422)
    receive(
        api,
        order["id"],
        receipt_request([delivery(order["items"][0], "1", source, unit="sheet")]),
        422,
    )
    assert Decimal(stock(api, archive, source)[0]["quantity"]) == 2


def test_purchase_prices_expenditure_precision_and_cancellation(setup_catalogue):
    api, _, supplier, (_, _, archive), (source, _) = setup_catalogue
    listing = create(
        api,
        "/catalogue/supplier-products",
        supplier_id=supplier["id"],
        product_id=archive["id"],
        last_price="9.9999",
        currency="USD",
        observed_at="2026-03-01T12:00:00Z",
    )
    order = draft(
        api,
        supplier,
        [archive],
        items=[
            {
                "product_id": archive["id"],
                "ordered_quantity": "3.1254",
                "unit_price": "0.1234",
                "unit_discount": "0.0234",
            }
        ],
    )
    assert Decimal(order["goods_total"]) == Decimal("0.31254")
    order = order_action(api, order["id"], "place")
    response = api.put(
        f"/catalogue/supplier-products/{listing['id']}",
        json={
            "supplier_id": supplier["id"],
            "product_id": archive["id"],
            "last_price": "99.9999",
            "currency": "USD",
            "observed_at": "2026-03-02T12:00:00Z",
        },
    )
    assert response.status_code == 200, response.text
    receive(api, order["id"], receipt_request([delivery(order["items"][0], "1.1254", source)]))
    partial = api.get(f"/procurement/orders/{order['id']}").json()
    assert Decimal(partial["items"][0]["unit_price"]) == Decimal("0.1234")
    assert Decimal(stock(api, archive)[0]["unit_cost"]) == Decimal("0.1000")
    assert order_action(api, order["id"], "cancel")["status"] == "received"
    for group in ["supplier", "category", "month"]:
        response = api.get(
            "/procurement/expenditure", params={"group": group, "start": "2026-03-01"}
        )
        assert response.status_code == 200, response.text
        summary = response.json()[0]
        assert Decimal(summary["goods"]) == Decimal("0.11254")
        expected = Decimal("0.11254") if group == "category" else Decimal("0.41254")
        assert Decimal(summary["total"]) == expected
        assert summary["currency"] == "USD"
    assert api.get("/procurement/expenditure", params={"start": "2026-04-01"}).json() == []


def test_storage_cycles_and_case_insensitive_codes(setup_catalogue):
    api, _, _, _, (source, other) = setup_catalogue
    response = api.put(
        f"/inventory/locations/{source['id']}",
        json={
            "code": "CAB",
            "name": "Cabinet",
            "location_type": "cabinet",
            "parent_id": other["id"],
        },
    )
    assert response.status_code == 422
    response = api.post(
        "/inventory/locations",
        json={
            "code": "cab",
            "name": "Duplicate",
            "location_type": "box",
        },
    )
    assert response.status_code == 409
    assert api.get(f"/inventory/locations/{source['id']}").json()["parent_id"] is None
