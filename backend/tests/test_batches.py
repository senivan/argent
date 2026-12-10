from uuid import uuid4

import pytest
from test_film import lab as film_lab  # noqa: F401
from test_film import registered
from test_operations import create, m2_database, setup_catalogue  # noqa: F401
from test_recipes import synthetic
from test_solutions import lab as chemistry_lab  # noqa: F401
from test_solutions import prep_inputs, version


@pytest.fixture
def batch_lab(request):
    api, engine, _, film, stock, _, shelf, *_ = request.getfixturevalue("film_lab")
    roll = registered(api, film, state="exposed")
    tank = create(
        api,
        "/film/equipment",
        code="SYN-TANK",
        category="development_tank",
        manufacturer="Synthetic",
        model="Synthetic tank",
        location_id=shelf["id"],
    )
    recipe = create(api, "/recipes", name="Synthetic batch recipe")
    document = synthetic()
    document["film_stock_ids"] = [stock["id"]]
    version = create(api, f"/recipes/{recipe['id']}/versions", **document)
    response = api.post(f"/recipes/versions/{version['id']}/state", json={"state": "published"})
    assert response.status_code == 200, response.text
    payload = {
        "request_id": str(uuid4()),
        "recipe_version_id": version["id"],
        "roll_ids": [roll["id"]],
        "tank_id": tank["id"],
        "operator": "Synthetic operator",
    }
    return api, engine, roll, payload


def action(api, batch, name, **fields):
    return api.post(
        f"/development-batches/{batch}/actions",
        json={"request_id": str(uuid4()), "action": name, **fields},
    )


def test_batch_execution_recovery_finalisation_and_conflicts(batch_lab):
    api, _, roll, payload = batch_lab
    response = api.post("/development-batches", json=payload)
    assert response.status_code == 201, response.text
    batch = response.json()["id"]
    assert api.post("/development-batches", json=payload).json()["id"] == batch
    assert (
        api.post("/development-batches", json={**payload, "request_id": str(uuid4())}).status_code
        == 409
    )
    assert action(api, batch, "plan").status_code == 422
    for name in ("plan", "start"):
        assert action(api, batch, name, acknowledge_warnings=True).status_code == 200
    assert action(api, batch, "step_start", step=1).status_code == 409
    for step in range(2):
        assert action(api, batch, "step_start", step=step).status_code == 200
        recovered = api.get(f"/development-batches/{batch}").json()
        assert recovered["events"][-1]["action"] == "step_start"
        assert action(api, batch, "step_end", step=step, temperature_c="20.1").status_code == 200
    final = {"request_id": str(uuid4()), "action": "complete", "outcome": "developed"}
    response = api.post(f"/development-batches/{batch}/actions", json=final)
    assert response.status_code == 200, response.text
    assert api.post(f"/development-batches/{batch}/actions", json=final).status_code == 200
    assert api.get(f"/film/rolls/{roll['id']}").json()["state"] == "developed"


def test_aborted_batch_releases_roll_without_marking_developed(batch_lab):
    api, _, roll, payload = batch_lab
    batch = create(api, "/development-batches", **payload)
    assert (
        action(api, batch["id"], "abort", notes="Synthetic interrupted process").status_code == 200
    )
    assert api.get(f"/film/rolls/{roll['id']}").json()["state"] == "exposed"
    replacement = api.post("/development-batches", json={**payload, "request_id": str(uuid4())})
    assert replacement.status_code == 201, replacement.text


def test_documented_capacity_rejects_overloaded_tank(batch_lab):
    api, _, _, payload = batch_lab
    response = api.post(
        "/development-batches",
        json={**payload, "tank_formats": ["120"], "tank_constraint_source": "Synthetic constraint"},
    )
    assert response.status_code == 422, response.text
    assert api.get("/development-batches").json()["total"] == 0


def test_step_usage_retry_and_abort_preserve_chemistry_accounting(batch_lab, request):
    api, _, _, payload = batch_lab
    _, _, products, lots, (source, _), bottles = request.getfixturevalue("chemistry_lab")
    formula = version(api, products)
    solution = create(api, "/chemistry/solutions", **prep_inputs(formula, lots, source, bottles[0]))
    batch = create(
        api,
        "/development-batches",
        **{
            **payload,
            "assignments": [
                {
                    "step": 0,
                    "solution_id": solution["lot_id"],
                    "mode": "one_shot",
                    "volume_ml": "100",
                }
            ],
        },
    )
    key = batch["id"]
    for name in ("plan", "start"):
        response = action(api, key, name, acknowledge_warnings=True)
        assert response.status_code == 200, response.text
    use = {"request_id": str(uuid4()), "action": "step_start", "step": 0}
    for _ in range(2):
        response = api.post(f"/development-batches/{key}/actions", json=use)
        assert response.status_code == 200, response.text
    remaining = api.get("/chemistry/solutions/" + solution["lot_id"]).json()
    assert float(remaining["remaining_quantity"]) == 0
    assert len(remaining["events"]) == 1
    assert action(api, key, "abort", deviation="Synthetic interruption").status_code == 200
    assert (
        float(api.get("/chemistry/solutions/" + solution["lot_id"]).json()["remaining_quantity"])
        == 0
    )


def test_finalisation_rolls_back_all_rolls_when_one_is_no_longer_exposed(batch_lab):
    from sqlalchemy import text

    api, engine, roll, payload = batch_lab
    film_roll = api.get(f"/film/rolls/{roll['id']}").json()
    second = registered(api, {"id": film_roll["product_id"]}, state="exposed")
    roll_ids = sorted([roll["id"], second["id"]])
    batch = create(api, "/development-batches", **{**payload, "roll_ids": roll_ids})
    key = batch["id"]
    for name in ("plan", "start"):
        assert action(api, key, name, acknowledge_warnings=True).status_code == 200
    for step in range(2):
        assert action(api, key, "step_start", step=step).status_code == 200
        assert action(api, key, "step_end", step=step).status_code == 200
    with engine.begin() as connection:
        connection.execute(
            text("UPDATE film_rolls SET state='lost' WHERE id=:id"), {"id": roll_ids[-1]}
        )
    response = action(api, key, "complete", outcome="developed")
    assert response.status_code == 409, response.text
    assert api.get(f"/development-batches/{key}").json()["status"] == "running"
    assert api.get(f"/film/rolls/{roll_ids[-1]}").json()["state"] == "lost"
    assert api.get(f"/film/rolls/{roll_ids[0]}").json()["state"] == "exposed"


def test_concurrent_batch_claims_have_one_winner(batch_lab):
    from concurrent.futures import ThreadPoolExecutor

    api, _, _, payload = batch_lab

    def claim(_):
        return api.post(
            "/development-batches", json={**payload, "request_id": str(uuid4())}
        ).status_code

    with ThreadPoolExecutor(max_workers=2) as workers:
        results = list(workers.map(claim, range(2)))
    assert sorted(results) == [201, 409]
