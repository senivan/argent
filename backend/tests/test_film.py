from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from threading import Barrier
from uuid import uuid4

import pytest
from sqlalchemy import text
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


@pytest.fixture
def lab(request):
    api, engine, supplier, _, _ = request.getfixturevalue("setup_catalogue")
    categories = {
        row["slug"]: row["id"] for row in api.get("/catalogue/categories").json()["items"]
    }
    brand = create(api, "/catalogue/manufacturers", name="Example Films", slug="example-films")
    stock = create(
        api,
        "/catalogue/film-stocks",
        manufacturer_id=brand["id"],
        commercial_name="Example stock",
        nominal_iso=400,
        film_type="monochrome_negative",
    )
    film = create(
        api,
        "/catalogue/products",
        category_id=categories["photographic-film"],
        name="Example stock triple pack",
        unit="package",
        tracking_policy="individual",
        film={"film_stock_id": stock["id"], "format": "135", "package_count": 3},
    )
    fridge = create(
        api,
        "/inventory/locations",
        code="F01",
        name="Test refrigerator",
        location_type="refrigerator",
    )
    shelf = create(
        api,
        "/inventory/locations",
        code="F01-A",
        name="Test shelf",
        location_type="shelf",
        parent_id=fridge["id"],
    )
    pod = create(
        api,
        "/film/containers",
        code="P01",
        kind="exposed_film_pod",
        formats=["135"],
        capacity=1,
        location_id=shelf["id"],
    )
    camera = create(
        api,
        "/film/equipment",
        code="C01",
        category="camera",
        manufacturer="Example",
        model="Single roll",
        location_id=shelf["id"],
        camera={"formats": ["135"]},
    )
    return api, engine, supplier, film, stock, fridge, shelf, pod, camera


def op(api, roll, action, *, status=200, **fields):
    body = {"request_id": str(uuid4()), "action": action, **fields}
    response = api.post(f"/film/rolls/{roll['id']}/operations", json=body)
    assert response.status_code == status, response.text
    return response.json()


def registered(api, film, **fields):
    return create(api, "/film/rolls", request_id=str(uuid4()), product_id=film["id"], **fields)


def show(api, roll_id):
    response = api.get(f"/film/rolls/{roll_id}")
    assert response.status_code == 200, response.text
    return response.json()


def test_multipack_receipt_and_availability_share_one_authority(lab):
    api, _, supplier, film, stock, fridge, shelf, pod, camera = lab
    order = draft(api, supplier, [film])
    order_action(api, order["id"], "place")
    endpoint = f"/procurement/orders/{order['id']}/receipts"
    request = receipt_request([delivery(order["items"][0], "3", shelf, accepted="2", rejected="1")])
    receipt = api.post(endpoint, json=request)
    assert receipt.status_code == 201, receipt.text
    retry = api.post(endpoint, json=request)
    assert retry.status_code == 201
    assert retry.json()["id"] == receipt.json()["id"]
    assert retry.json()["items"][0]["film_roll_count"] == 6
    entry = receipt.json()["items"][0]
    assert entry["film_roll_count"] == 6
    lot_id = entry["lot_id"]
    rolls = api.get("/film/rolls", params={"lot_id": lot_id, "refrigerator": True}).json()
    assert rolls["total"] == 6
    assert len({row["code"] for row in rolls["items"]}) == 6
    assert {row["film_stock_id"] for row in rolls["items"]} == {stock["id"]}
    assert {row["product_id"] for row in rolls["items"]} == {film["id"]}
    assert rolls["items"][0]["location_code"] == shelf["code"]
    movement = api.get("/inventory/movements", params={"lot_id": lot_id}).json()["items"][0]
    assert float(movement["quantity"]) == 2 and movement["unit"] == "package"

    roll = rolls["items"][0]
    other = rolls["items"][1]
    op(api, roll, "store", placement={"container_id": pod["id"]})
    op(api, roll, "load", camera_id=camera["id"], intended_ei=400)
    row = api.get("/inventory/balances", params={"product_id": film["id"]}).json()["items"][0]
    assert float(row["available_quantity"]) == 5 and row["balance_unit"] == "roll"
    assert row["unit"] == "package" and not row["pending_individual"]
    assert (
        api.get("/film/rolls", params={"available": True, "location_id": fridge["id"]}).json()[
            "total"
        ]
        == 5
    )
    assert not show(api, roll["id"])["available"]
    assert show(api, other["id"])["available"]
    reversal = api.post(
        f"/inventory/movements/{movement['id']}/reverse",
        json={
            "request_id": str(uuid4()),
            "reason": "Do not reverse a materialized lot",
        },
    )
    assert reversal.status_code == 409, reversal.text


def test_existing_registration_preserves_unknowns_and_idempotency(lab):
    api, _, _, film, _, _, shelf, _, _ = lab
    payload = {
        "request_id": str(uuid4()),
        "product_id": film["id"],
        "state": "exposed",
        "placement": {"location_id": shelf["id"]},
    }
    response = api.post("/film/rolls", json=payload)
    assert response.status_code == 201, response.text
    roll = response.json()
    assert api.post("/film/rolls", json=payload).json() == roll
    assert api.post("/film/rolls", json={**payload, "state": "unexposed"}).status_code == 409
    assert roll["lot_id"] is None and roll["acquired_on"] is None and roll["exposed_at"] is None
    assert roll["assignments"] == [] and roll["exposures"] == [] and roll["development"] == []
    assert api.get("/film/rolls?queue=true").json()["total"] == 1
    op(api, roll, "correct", state="lost", reason="No longer found")
    corrected = show(api, roll["id"])
    assert [event["operation"] for event in corrected["events"]] == ["register", "correct"]
    assert corrected["storage"][0]["removed_at"] is not None


def test_partial_reload_and_external_development_and_archive(lab):
    api, _, _, film, _, fridge, shelf, pod, camera = lab
    project = create(api, "/film/projects", name="Synthetic project")
    roll = registered(api, film, placement={"location_id": shelf["id"]})
    op(api, roll, "develop", status=409, process="C-41")
    op(api, roll, "archive", status=409, positions=[{"sleeve_id": str(uuid4())}])
    op(api, roll, "load", camera_id=camera["id"], intended_ei=800, project_id=project["id"])
    partial = op(
        api,
        roll,
        "finish",
        result="partially_exposed",
        actual_ei=640,
        exposed_frames=15,
        intention="Test intention",
        placement={"container_id": pod["id"]},
    )
    assert partial["state"] == "partially_exposed" and partial["container_code"] == "P01"
    assert not partial["available"] and partial["exposures"][0]["ei"] == 640
    op(api, roll, "load", camera_id=camera["id"], intended_ei=400)
    op(api, roll, "finish", status=422, result="unexposed", placement={"location_id": shelf["id"]})
    op(api, roll, "finish", result="exposed", placement={"location_id": fridge["id"]})
    queued = op(api, roll, "queue", priority=3)
    assert queued["state"] == "awaiting_development" and queued["priority"] == 3
    assert len(queued["assignments"]) == 2 and all(a["unloaded_at"] for a in queued["assignments"])
    assert len(queued["exposures"]) == 2
    assert (
        api.get(
            "/film/rolls", params={"q": "Synthetic project", "project_id": project["id"]}
        ).json()["total"]
        == 1
    )
    developed = op(
        api,
        roll,
        "develop",
        laboratory="Example service",
        process="Known process",
        duration_seconds=420,
    )
    assert developed["state"] == "developed"
    assert developed["development"][0]["temperature_c"] is None
    assert developed["development"][0]["duration_seconds"] == 420
    binder = create(api, "/film/binders", code="B01", formats=["135"], location_id=shelf["id"])
    sleeves = [
        create(api, "/film/sleeves", binder_id=binder["id"], position=i, format="135")
        for i in (1, 2)
    ]
    archived = op(
        api,
        roll,
        "archive",
        positions=[
            {
                "sleeve_id": sleeves[0]["id"],
                "strip_start": 1,
                "strip_end": 3,
                "frame_start": 0,
                "frame_end": 17,
            },
            {"sleeve_id": sleeves[1]["id"], "strip_start": 4, "frame_start": 18, "frame_end": 29},
        ],
    )
    assert [row["position"] for row in archived["archive"]] == [1, 2]
    assert archived["state"] == "developed" and archived["archived"]
    assert (
        api.get("/film/rolls", params={"location_id": fridge["id"], "q": "B01"}).json()["total"]
        == 1
    )
    assert api.get("/film/rolls?queue=true").json()["total"] == 0
    op(api, roll, "store", status=409, placement={"location_id": shelf["id"]})


@pytest.mark.parametrize("action", ["load", "store"])
def test_concurrent_assignment_and_occupancy(lab, action):
    api, _, _, film, _, _, shelf, pod, camera = lab
    rolls = [registered(api, film, placement={"location_id": shelf["id"]}) for _ in range(2)]
    barrier = Barrier(2)

    def attempt(roll):
        details = (
            {"camera_id": camera["id"], "intended_ei": 400}
            if action == "load"
            else {"placement": {"container_id": pod["id"]}}
        )
        barrier.wait(timeout=5)
        return api.post(
            f"/film/rolls/{roll['id']}/operations",
            json={
                "request_id": str(uuid4()),
                "action": action,
                **details,
            },
        )

    with ThreadPoolExecutor(max_workers=2) as executor:
        responses = list(executor.map(attempt, rolls))
    assert sorted(response.status_code for response in responses) == [200, 409]
    records = [show(api, roll["id"]) for roll in rolls]
    assert (
        sum(
            (roll["state"] == "loaded" if action == "load" else roll["container_id"] == pod["id"])
            for roll in records
        )
        == 1
    )
    assert sorted(len(roll["events"]) for roll in records) == [1, 2]


def test_film_roll_cannot_be_loaded_in_two_cameras(lab):
    api, _, _, film, _, _, shelf, _, camera = lab
    roll = registered(api, film)
    other = create(
        api,
        "/film/equipment",
        code="C02",
        category="camera",
        manufacturer="Example",
        model="Another single roll",
        location_id=shelf["id"],
        camera={"formats": ["135"]},
    )
    op(api, roll, "load", camera_id=camera["id"], intended_ei=200)
    op(api, roll, "load", status=409, camera_id=other["id"], intended_ei=200)
    assert (
        api.get("/film/equipment?category=camera").json()["items"][0]["loaded_roll_id"]
        == roll["id"]
    )


def test_container_move_tracks_intervals_and_failed_unload_rolls_back(lab):
    api, engine, _, film, _, fridge, shelf, pod, camera = lab
    stored = registered(api, film, placement={"container_id": pod["id"]})
    changed = {key: value for key, value in pod.items() if key not in ("id", "occupants")}
    changed["location_id"] = fridge["id"]
    response = api.put(f"/film/containers/{pod['id']}", json=changed)
    assert response.status_code == 200, response.text
    storage = show(api, stored["id"])["storage"]
    assert [item["location_code"] for item in storage] == [shelf["code"], fridge["code"]]
    assert storage[0]["removed_at"] == storage[1]["placed_at"]
    roll = registered(api, film)
    op(api, roll, "load", camera_id=camera["id"], intended_ei=200)
    key = str(uuid4())
    op(
        api,
        roll,
        "finish",
        status=409,
        request_id=key,
        result="exposed",
        placement={"container_id": pod["id"]},
    )
    assert show(api, roll["id"])["state"] == "loaded"
    at = (datetime.now(UTC) - timedelta(seconds=1)).isoformat()
    op(
        api,
        roll,
        "finish",
        status=422,
        request_id=key,
        result="exposed",
        ended_at="2000-01-01T00:00:00Z",
        placement={"location_id": shelf["id"]},
    )
    saved = op(
        api,
        roll,
        "finish",
        request_id=key,
        result="exposed",
        placement={"location_id": shelf["id"]},
    )
    retry = op(
        api,
        roll,
        "finish",
        request_id=key,
        result="exposed",
        placement={"location_id": shelf["id"]},
    )
    assert saved == retry and len(retry["events"]) == 3
    op(
        api,
        roll,
        "finish",
        request_id=key,
        result="exposed",
        ended_at=at,
        status=409,
        placement={"location_id": shelf["id"]},
    )
    with (
        pytest.raises(DBAPIError, match="Film lifecycle events are immutable"),
        engine.begin() as connection,
    ):
        connection.execute(text("DELETE FROM film_lifecycle_events"))


def test_failed_receipt_does_not_leave_multipack_rolls(lab):
    api, _, supplier, film, _, _, shelf, _, _ = lab
    order = draft(api, supplier, [film])
    order_action(api, order["id"], "place")
    entry = delivery(order["items"][0], "2", shelf)
    path = f"/procurement/orders/{order['id']}/receipts"
    failed = api.post(path, json=receipt_request([entry, {**entry, "order_item_id": str(uuid4())}]))
    assert failed.status_code == 422, failed.text
    assert api.get("/film/rolls").json()["total"] == 0
    assert api.get("/inventory/balances", params={"product_id": film["id"]}).json()["total"] == 0
    assert api.post(path, json=receipt_request([entry])).status_code == 201
    assert api.get("/film/rolls").json()["total"] == 6


def test_legacy_lot_reconciliation_with_explicit_package_count(lab):
    api, engine, _, film, _, _, shelf, _, _ = lab
    lot_id = str(uuid4())
    with engine.begin() as connection:
        connection.execute(
            text("""
            INSERT INTO inventory_lots (
                id, product_id, acquired_on, initial_quantity, unit, tracking_policy)
            VALUES (:lot, :product, CURRENT_DATE, 2, 'package', 'individual')
        """),
            {"lot": lot_id, "product": film["id"]},
        )
        connection.execute(
            text("""
            INSERT INTO inventory_movements (id, product_id, lot_id, quantity, unit, destination_id,
                kind, occurred_at, operation_type, operation_id, reason, actor)
            VALUES (:id, :product, :lot, 2, 'package', :location, 'adjustment', now(),
                'registration', :lot, 'Legacy example', 'test')
        """),
            {"id": str(uuid4()), "lot": lot_id, "product": film["id"], "location": shelf["id"]},
        )
    payload = {"request_id": str(uuid4()), "rolls_per_package": 2}
    path = f"/film/lots/{lot_id}/materialize"
    result = api.post(path, json=payload)
    assert result.status_code == 201, result.text
    assert len(result.json()) == 4 and api.post(path, json=payload).json() == result.json()
    assert api.post(path, json={**payload, "request_id": str(uuid4())}).status_code == 409
    roll = show(api, result.json()[0])
    assert roll["events"][0]["operation"] == "materialize" and roll["lot_id"] == lot_id


def test_existing_known_exposure_and_oldest_expiry_selection(lab):
    api, _, _, film, _, _, shelf, _, camera = lab
    project = create(api, "/film/projects", name="Recovered field notes")
    exposed = registered(
        api,
        film,
        state="exposed",
        exposure={
            "project_id": project["id"],
            "ei": 800,
            "exposed_frames": 16,
            "ended_at": "2026-01-01T14:00:00+02:00",
        },
    )
    assert exposed["assignments"] == []
    assert exposed["exposures"][0]["assignment_id"] is None
    assert exposed["exposures"][0]["ei"] == 800
    assert exposed["exposed_at"] == "2026-01-01T12:00:00Z"
    records = api.get("/film/rolls", params={"project_id": project["id"], "q": "field notes"})
    assert records.json()["total"] == 1

    for expiration in (None, "2028-01-01", "2027-01-01"):
        registered(api, film, expiration_date=expiration, placement={"location_id": shelf["id"]})
    compatible = {"available": True, "compatible_camera_id": camera["id"]}
    result = api.get("/film/rolls", params=compatible)
    assert [item["expiration_date"] for item in result.json()["items"]] == [
        "2027-01-01",
        "2028-01-01",
        None,
    ]
    assert all(
        item["state"] == "unexposed" and item["camera_id"] is None
        for item in result.json()["items"]
    )


def test_equipment_registration_consumes_pending_lot_units(lab):
    api, _, supplier, _, _, _, shelf, _, _ = lab
    categories = {
        row["slug"]: row["id"] for row in api.get("/catalogue/categories").json()["items"]
    }
    product = create(
        api,
        "/catalogue/products",
        category_id=categories["photographic-equipment"],
        name="Example tank",
        unit="each",
        tracking_policy="individual",
    )
    order = draft(api, supplier, [product])
    order_action(api, order["id"], "place")
    receipt = api.post(
        f"/procurement/orders/{order['id']}/receipts",
        json=receipt_request([delivery(order["items"][0], "1", shelf)]),
    )
    entry = receipt.json()["items"][0]
    assert not entry["film_roll_count"]
    data = {
        "manufacturer": "Example",
        "model": "Tank",
        "category": "development_tank",
        "lot_id": entry["lot_id"],
        "product_id": product["id"],
        "location_id": shelf["id"],
    }
    equipment = create(api, "/film/equipment", code="T01", **data)
    assert equipment["acquired_on"] is not None
    assert api.post("/film/equipment", json={"code": "T02", **data}).status_code == 409
    assert api.get("/inventory/balances", params={"product_id": product["id"]}).json()["total"] == 0
