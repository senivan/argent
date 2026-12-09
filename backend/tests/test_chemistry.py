from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy.exc import DBAPIError
from test_operations import (
    create,
    delivery,
    draft,
    m2_database,  # noqa: F401
    order_action,
    receipt_request,
    setup_catalogue,  # noqa: F401
)

from argent.config import Settings


def identity(**kwargs):
    return {"request_id": str(uuid4()), **kwargs}


@pytest.fixture
def chemistry(request):
    api, engine, supplier, _, locations = request.getfixturevalue("setup_catalogue")
    category = next(
        row["id"]
        for row in api.get("/catalogue/categories").json()["items"]
        if row["slug"] == "photochemistry"
    )

    def specification(name, unit, **spec):
        product = create(
            api,
            "/catalogue/products",
            name=name,
            unit=unit,
            category_id=category,
            tracking_policy="quantity_based",
        )
        result = api.put(f"/chemistry/products/{product['id']}", json=spec)
        assert result.status_code == 200, result.text
        return product

    powder = specification("Synthetic dry component", "g", form="powder", role="developer")
    liquid = specification(
        "Synthetic liquid component", "mL", form="liquid_concentrate", role="fixer"
    )
    kit = specification(
        "Synthetic test kit",
        "package",
        form="processing_kit",
        role="multiple",
        components=[
            {"product_id": liquid["id"], "label": "Part A", "quantity": "250", "unit": "mL"},
            {"product_id": powder["id"], "label": "Part B", "quantity": "60", "unit": "g"},
        ],
    )
    return api, engine, supplier, locations, kit, liquid, powder


def purchased(api, supplier, product, location):
    order = draft(api, supplier, [product])
    order_action(api, order["id"], "place")
    response = api.post(
        f"/procurement/orders/{order['id']}/receipts",
        json=receipt_request([delivery(order["items"][0], "2", location)]),
    )
    assert response.status_code == 201, response.text
    entry = response.json()["items"][0]
    assert entry["chemical_stock"]
    return entry["lot_id"], order


def info(api, lot):
    response = api.get(f"/chemistry/lots/{lot}")
    assert response.status_code == 200, response.text
    return response.json()


def test_kit_unpack_provenance_and_consistency(chemistry):
    api, _, supplier, (source, _), kit, liquid, powder = chemistry
    lot, order = purchased(api, supplier, kit, source)
    payload = identity(source_id=source["id"], package_count=2)
    unpack = create(api, f"/chemistry/lots/{lot}/unpack", **payload)
    assert api.post(f"/chemistry/lots/{lot}/unpack", json=payload).json() == unpack
    assert len(unpack["component_lot_ids"]) == 4
    assert info(api, lot)["balances"] == []
    assert not info(api, lot)["opened_on"]
    children = [info(api, key) for key in unpack["component_lot_ids"]]
    assert {item["parent_lot_id"] for item in children} == {lot}
    assert {item["unpack_id"] for item in children} == {unpack["id"]}
    assert [
        (item["product_id"], item["unit"], Decimal(item["balances"][0]["quantity"]))
        for item in children
    ] == [
        (liquid["id"], "mL", Decimal(250)),
        (powder["id"], "g", Decimal(60)),
        (liquid["id"], "mL", Decimal(250)),
        (powder["id"], "g", Decimal(60)),
    ]
    assert (
        api.get(f"/procurement/orders/{order['id']}").json()["receipts"][0]["items"][0]["lot_id"]
        == lot
    )
    assert (
        api.get("/chemistry/stock").json()["total"]
        == api.get("/inventory/balances").json()["total"]
        == 4
    )
    assert all(item["unit_cost"] is None for item in children)
    assert info(api, lot)["unit_cost"] is not None


def test_partial_consumption_units_bottle_transfer_and_correction(chemistry):
    api, _, supplier, (source, other), kit, *_ = chemistry
    lot, _ = purchased(api, supplier, kit, source)
    unpack = create(
        api, f"/chemistry/lots/{lot}/unpack", **identity(source_id=source["id"], package_count=1)
    )
    liquid, _ = unpack["component_lot_ids"]
    small = create(
        api, "/chemistry/containers", code="Small", location_id=source["id"], capacity_ml="200"
    )
    bottle = create(
        api,
        "/chemistry/containers",
        code="Bottle A",
        location_id=source["id"],
        capacity_ml="300",
        material="glass",
    )
    endpoint = f"/chemistry/lots/{liquid}"
    assert api.put(endpoint, json=identity(container_id=small["id"])).status_code == 409
    meta = identity(
        container_id=bottle["id"],
        opened_on="2026-01-01",
        manufacturer_lot_code="A-BATCH",
        concentration_value="2",
        concentration_unit="g/L",
    )
    opened = api.put(endpoint, json=meta)
    assert opened.status_code == 200, opened.text
    retried = api.put(endpoint, json=meta).json()
    assert retried["events"] == opened.json()["events"]
    assert Decimal(retried["concentration_value"]) == Decimal(opened.json()["concentration_value"])
    assert opened.json()["events"][0]["action"] == "opened"
    assert opened.json()["manufacturer_lot_code"] == "A-BATCH"
    consumed = identity(
        kind="consumption",
        lot_id=liquid,
        source_id=source["id"],
        quantity="25",
        unit="mL",
        reason="Measured stock withdrawal",
    )
    assert api.post("/inventory/movements", json={**consumed, "unit": "g"}).status_code == 422
    movement = create(api, "/inventory/movements", **consumed)
    assert Decimal(info(api, liquid)["balances"][0]["quantity"]) == 225
    transfer = identity(
        kind="transfer",
        lot_id=liquid,
        source_id=source["id"],
        destination_id=other["id"],
        quantity="200",
        unit="mL",
        reason="Move bottle",
    )
    assert api.post("/inventory/movements", json=transfer).status_code == 409
    moved = create(api, "/inventory/movements", **{**transfer, "quantity": "225"})
    assert api.get(f"/chemistry/containers/{bottle['id']}").json()["location_id"] == other["id"]
    assert (
        api.post(
            f"/inventory/movements/{movement['id']}/reverse",
            json=identity(reason="Correct measurement"),
        ).status_code
        == 409
    )
    result = api.post(
        f"/inventory/movements/{moved['id']}/reverse", json=identity(reason="Move correction")
    )
    assert result.status_code == 201, result.text
    corrected = api.post(
        f"/inventory/movements/{movement['id']}/reverse",
        json=identity(reason="Correct measurement"),
    )
    assert corrected.status_code == 201, corrected.text
    assert Decimal(info(api, liquid)["balances"][0]["quantity"]) == 250
    assert (
        api.post(
            f"/chemistry/unpacks/{unpack['id']}/reverse", json=identity(reason="Undo")
        ).status_code
        == 409
    )


def test_unpack_rollback_and_grouped_reversal(chemistry):
    api, _, supplier, (source, _), kit, *_ = chemistry
    lot, _ = purchased(api, supplier, kit, source)
    endpoint = f"/chemistry/lots/{lot}/unpack"
    payload = identity(source_id=source["id"], package_count=3)
    failed = api.post(endpoint, json=payload)
    assert failed.status_code == 409, failed.text
    assert len(info(api, lot)["components"]) == 0
    assert Decimal(info(api, lot)["balances"][0]["quantity"]) == 2
    unpack = create(api, endpoint, **{**payload, "package_count": 1})
    child = unpack["component_lot_ids"][0]
    credit = api.get("/inventory/movements", params={"lot_id": child}).json()["items"][0]
    assert (
        api.post(
            f"/inventory/movements/{credit['id']}/reverse", json=identity(reason="Wrong record")
        ).status_code
        == 409
    )
    payload = identity(reason="Recorded unopened package twice")
    reversal = api.post(f"/chemistry/unpacks/{unpack['id']}/reverse", json=payload)
    assert reversal.status_code == 200, reversal.text
    assert (
        api.post(f"/chemistry/unpacks/{unpack['id']}/reverse", json=payload).json()
        == reversal.json()
    )
    assert Decimal(info(api, lot)["balances"][0]["quantity"]) == 2
    assert all(info(api, item)["balances"] == [] for item in unpack["component_lot_ids"])


def test_source_documentation_and_identity(chemistry):
    api, _, _, _, _, liquid, _ = chemistry
    identity_record = create(
        api,
        "/chemistry/substances",
        name="Synthetic identity fixture",
        identifiers=[{"namespace": "reference", "value": "FIXTURE-1"}],
    )
    path = f"/chemistry/products/{liquid['id']}"
    product = api.get(path).json()
    assert product["ingredients"] == []
    assert product["supplied_quantity"] is None
    assert api.get("/chemistry/substances", params={"q": "FIXTURE-1"}).json()["total"] == 1
    payload = {
        "form": "liquid_concentrate",
        "role": "fixer",
        "ingredients": [{"substance_id": identity_record["id"]}],
    }
    assert api.put(path, json=payload).status_code == 422
    payload["ingredients"][0]["source_url"] = "https://example.invalid/document"
    updated = api.put(path, json=payload)
    assert updated.status_code == 200, updated.text
    assert updated.json()["ingredients"][0]["source_url"] == "https://example.invalid/document"


def test_component_write_failure_rolls_back_parent_and_earlier_components(chemistry):
    api, engine, supplier, (source, _), kit, *_ = chemistry
    lot, _ = purchased(api, supplier, kit, source)
    with engine.begin() as connection:
        connection.exec_driver_sql("""
            CREATE FUNCTION reject_test_second_component() RETURNS trigger LANGUAGE plpgsql AS $$
            BEGIN
                IF right(NEW.component_label, 6) = 'Part B' THEN
                    RAISE check_violation USING MESSAGE = 'Synthetic second component rejection';
                END IF;
                RETURN NEW;
            END;
            $$;
        """)
        connection.exec_driver_sql("""
            CREATE TRIGGER reject_test_second_component
            BEFORE INSERT ON chemical_lots
            FOR EACH ROW EXECUTE FUNCTION reject_test_second_component()
        """)
    payload = identity(source_id=source["id"], package_count=1)
    path = f"/chemistry/lots/{lot}/unpack"
    failed = api.post(path, json=payload)
    assert failed.status_code == 422, failed.text
    parent = info(api, lot)
    assert not parent["components"] and Decimal(parent["balances"][0]["quantity"]) == 2
    assert api.get("/chemistry/stock").json()["total"] == 1
    with engine.begin() as connection:
        connection.exec_driver_sql("DROP TRIGGER reject_test_second_component ON chemical_lots")
    assert api.post(path, json=payload).status_code == 201


def test_packaged_concentrate_has_distinct_package_and_measured_lots(chemistry):
    api, _, supplier, (source, _), *_ = chemistry
    category = next(
        row["id"]
        for row in api.get("/catalogue/categories").json()["items"]
        if row["slug"] == "photochemistry"
    )
    sku = create(
        api,
        "/catalogue/products",
        name="Synthetic packaged concentrate",
        unit="package",
        category_id=category,
        tracking_policy="quantity_based",
    )
    spec = api.put(
        f"/chemistry/products/{sku['id']}",
        json={
            "form": "liquid_concentrate",
            "role": "fixer",
            "supplied_quantity": "500",
            "supplied_unit": "mL",
        },
    )
    assert spec.status_code == 200, spec.text
    lot, _ = purchased(api, supplier, sku, source)
    result = create(
        api, f"/chemistry/lots/{lot}/unpack", **identity(source_id=source["id"], package_count=1)
    )
    remaining = api.get("/chemistry/stock", params={"product_id": sku["id"]}).json()["items"]
    assert {
        (item["id"], item["balance_unit"], Decimal(item["available_quantity"]))
        for item in remaining
    } == {
        (lot, "package", Decimal(1)),
        (result["component_lot_ids"][0], "mL", Decimal(500)),
    }


def test_downgrade_preserves_registered_purchase_provenance(chemistry):
    api, engine, supplier, (source, _), kit, *_ = chemistry
    lot, _ = purchased(api, supplier, kit, source)
    unpack = create(
        api, f"/chemistry/lots/{lot}/unpack", **identity(source_id=source["id"], package_count=1)
    )
    config = Config(Path(__file__).resolve().parents[1] / "alembic.ini")
    config.attributes["settings"] = Settings(_env_prefix="ARGENT_TEST_")
    with pytest.raises(DBAPIError, match="preserve package registration provenance"):
        with engine.begin() as connection:
            config.attributes["connection"] = connection
            command.downgrade(config, "0004")
    assert info(api, unpack["component_lot_ids"][0])["parent_lot_id"] == lot
