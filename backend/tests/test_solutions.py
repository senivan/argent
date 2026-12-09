from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from test_operations import create, m2_database, setup_catalogue  # noqa: F401


def req(**kwargs):
    return {"request_id": str(uuid4()), **kwargs}


@pytest.fixture
def lab(request):
    api, engine, _, _, (source, destination) = request.getfixturevalue("setup_catalogue")
    category = next(
        row["id"]
        for row in api.get("/catalogue/categories").json()["items"]
        if row["slug"] == "photochemistry"
    )

    def product(name, role):
        record = create(
            api,
            "/catalogue/products",
            name=name,
            category_id=category,
            unit="mL",
            tracking_policy="quantity_based",
        )
        response = api.put(
            f"/chemistry/products/{record['id']}", json={"form": "ready_to_use", "role": role}
        )
        assert response.status_code == 200, response.text
        return record

    concentrate = product("Synthetic concentrate", "developer")
    water = product("Synthetic water stock", "other")
    output = product("Synthetic preparation", "developer")
    concentrate_lot, water_lot = [
        create(
            api,
            "/inventory/lots",
            **req(
                product_id=item["id"],
                destination_id=source["id"],
                quantity="1000",
                unit="mL",
                acquired_on="2026-01-01",
            ),
        )
        for item in (concentrate, water)
    ]
    bottles = [
        create(
            api,
            "/chemistry/containers",
            code=f"SYN-{index}",
            location_id=location["id"],
            capacity_ml="1000",
        )
        for index, location in enumerate((source, destination, source))
    ]
    return (
        api,
        engine,
        (concentrate, water, output),
        (concentrate_lot, water_lot),
        (source, destination),
        bottles,
    )


def version(api, products, *, purpose="working", method="concentrate_to_final_volume", **overrides):
    concentrate, water, output = products
    identity = create(
        api,
        "/chemistry/formulations",
        name=f"Synthetic {purpose} {uuid4().hex[:6]}",
        purpose=purpose,
    )
    final = method == "concentrate_to_final_volume"
    body = req(
        output_product_id=output["id"],
        target_quantity="100",
        target_unit="mL",
        method=method,
        ratio_first=1,
        ratio_second=5 if final else 4,
        sources=[{"citation": "Synthetic source reference"}],
        preparation_notes="Synthetic order of steps",
        ingredients=[
            {"product_id": concentrate["id"], "quantity": "20", "unit": "mL"},
            {
                "product_id": water["id"],
                "unit": "mL",
                **({"measure": "top_up_to_final_volume"} if final else {"quantity": "80"}),
            },
        ],
    )
    return create(
        api, f"/chemistry/formulations/{identity['id']}/versions", **{**body, **overrides}
    )


def prep_inputs(recipe, lots, source, bottle, **changes):
    return req(
        version_id=recipe["id"],
        requested_quantity="100",
        final_quantity="100",
        final_basis="measured",
        container_id=bottle["id"],
        ingredients=[
            {
                "ingredient_id": step["id"],
                "lot_id": lot["id"],
                "source_id": source["id"],
                "quantity": quantity,
                "unit": "mL",
            }
            for step, lot, quantity in zip(recipe["ingredients"], lots, ("20", "77"), strict=True)
        ],
        **changes,
    )


def operate(api, key, action, **fields):
    return api.post(f"/chemistry/solutions/{key}/operations", json=req(action=action, **fields))


def test_scale_and_distinct_dilution_notations(lab):
    api, _, products, *_ = lab
    final = version(api, products)
    measured = version(api, products, method="concentrate_to_water")
    for item, expected in ((final, None), (measured, Decimal(160))):
        scaled = api.post(
            f"/chemistry/formulation-versions/{item['id']}/scale",
            json={"requested_quantity": "200"},
        )
        assert scaled.status_code == 200, scaled.text
        data = scaled.json()
        assert Decimal(data["ingredients"][0]["quantity"]) == 40
        actual = data["ingredients"][1]["quantity"]
        assert (Decimal(actual) if actual is not None else None) == expected
    result = api.post(
        f"/chemistry/formulations/{final['formulation_id']}/versions",
        json=req(
            output_product_id=products[2]["id"],
            target_quantity="100",
            target_unit="mL",
            method="concentrate_to_final_volume",
            ratio_first=1,
            ratio_second=4,
            sources=[{"citation": "Synthetic source"}],
            preparation_notes="Synthetic notes",
            ingredients=[
                {"product_id": products[0]["id"], "quantity": "20", "unit": "mL"},
                {
                    "product_id": products[1]["id"],
                    "measure": "top_up_to_final_volume",
                    "unit": "mL",
                },
            ],
        ),
    )
    assert result.status_code == 422


def test_publish_version_cannot_be_changed_or_extended(lab):
    api, engine, products, *_ = lab
    published = version(api, products)
    with pytest.raises(DBAPIError, match="versions are immutable"), engine.begin() as connection:
        connection.execute(
            text("UPDATE solution_formulation_versions SET target_quantity=2 WHERE id=:id"),
            {"id": published["id"]},
        )
    with pytest.raises(DBAPIError, match="ingredients are immutable"), engine.begin() as connection:
        connection.execute(
            text("""INSERT INTO solution_formulation_ingredients
            (id,version_id,position,product_id,quantity,unit,measure)
            VALUES (:row,:version,3,:product,1,'mL','fixed')"""),
            {"row": str(uuid4()), "version": published["id"], "product": products[0]["id"]},
        )
    newer = create(
        api,
        f"/chemistry/formulations/{published['formulation_id']}/versions",
        **req(
            output_product_id=products[2]["id"],
            target_quantity="100",
            target_unit="mL",
            method="concentrate_to_water",
            ratio_first=1,
            ratio_second=4,
            sources=[{"citation": "Another synthetic source"}],
            preparation_notes="Synthetic notes",
            ingredients=[
                {"product_id": products[0]["id"], "quantity": "20", "unit": "mL"},
                {"product_id": products[1]["id"], "quantity": "80", "unit": "mL"},
            ],
        ),
    )
    assert newer["revision"] == 2
    assert (
        api.get(f"/chemistry/formulation-versions/{published['id']}").json()["method"]
        == "concentrate_to_final_volume"
    )


def test_atomic_preparation_records_actual_top_up_and_rejects_unit_mismatch(lab):
    api, _, products, lots, (source, _), bottles = lab
    recipe = version(api, products)
    body = prep_inputs(recipe, lots, source, bottles[0])
    bad = {**body, "ingredients": [body["ingredients"][0], {**body["ingredients"][1], "unit": "g"}]}
    assert api.post("/chemistry/solutions", json=bad).status_code == 422
    too_much = {
        **body,
        "ingredients": [body["ingredients"][0], {**body["ingredients"][1], "quantity": "1001"}],
    }
    assert api.post("/chemistry/solutions", json=too_much).status_code == 409
    for item in lots:
        assert (
            Decimal(api.get(f"/chemistry/lots/{item['id']}").json()["balances"][0]["quantity"])
            == 1000
        )
    assert api.get("/chemistry/solutions").json()["total"] == 0
    assert api.get(f"/chemistry/containers/{bottles[0]['id']}").json()["lot_id"] is None

    batch = create(api, "/chemistry/solutions", **body)
    again = api.post("/chemistry/solutions", json=body)
    assert again.status_code == 201 and again.json()["lot_id"] == batch["lot_id"]
    assert Decimal(batch["final_quantity"]) == Decimal(batch["remaining_quantity"]) == 100
    assert [Decimal(item["quantity"]) for item in batch["ingredients"]] == [20, 77]
    assert (
        Decimal(api.get(f"/chemistry/lots/{lots[1]['id']}").json()["balances"][0]["quantity"])
        == 923
    )
    moves = api.get(f"/inventory/movements?lot_id={lots[0]['id']}").json()["items"]
    linked = next(item for item in moves if item["operation_type"] == "solution_workflow")
    assert linked["operation_id"] == batch["lot_id"]
    assert (
        api.post(
            f"/inventory/movements/{linked['id']}/reverse",
            json=req(reason="Cannot detach ingredient from completed preparation"),
        ).status_code
        == 409
    )


def test_usage_capacity_transfer_partial_withdrawal_and_disposal(lab):
    api, _, products, lots, (source, _), bottles = lab
    recipe = version(api, products)
    batch = create(
        api,
        "/chemistry/solutions",
        **prep_inputs(
            recipe,
            lots,
            source,
            bottles[0],
            capacity_basis="operator",
            capacity_unit="area_cm2",
            capacity_limit="240",
            capacity_definition="Synthetic measured area for this batch",
            capacity_source="Synthetic operator reference",
        ),
    )
    key = batch["lot_id"]
    for used in (35, 45):
        response = operate(api, key, "reuse", capacity_used=used)
        assert response.status_code == 200, response.text
        batch = response.json()
    assert Decimal(batch["remaining_quantity"]) == 100
    assert Decimal(batch["capacity_total_used"]) == 80
    assert Decimal(batch["remaining_capacity_estimate"]) == 160 and batch["use_count"] == 2
    observed = operate(
        api, key, "observe", opened_on=batch["prepared_at"][:10], reason="Opened for use"
    )
    assert observed.status_code == 200, observed.text
    moved = operate(api, key, "transfer", container_id=bottles[1]["id"])
    assert moved.status_code == 200, moved.text
    assert moved.json()["container_code"] == bottles[1]["code"]
    assert api.get(f"/chemistry/containers/{bottles[0]['id']}").json()["lot_id"] is None
    withdrawn = operate(api, key, "withdraw", quantity="15")
    assert withdrawn.status_code == 200, withdrawn.text
    assert Decimal(withdrawn.json()["remaining_quantity"]) == 85
    assert withdrawn.json()["remaining_capacity_estimate"] is None
    assert operate(api, key, "one_shot", quantity="10").status_code == 422
    discarded = operate(api, key, "dispose", quantity="85", reason="Synthetic disposal record")
    assert discarded.status_code == 200, discarded.text
    assert (
        not discarded.json()["available"] and Decimal(discarded.json()["remaining_quantity"]) == 0
    )
    assert [event["action"] for event in discarded.json()["events"]] == [
        "reuse",
        "reuse",
        "observe",
        "transfer",
        "withdraw",
        "dispose",
    ]
    assert api.get(f"/chemistry/containers/{bottles[1]['id']}").json()["lot_id"] is None


def test_replenishment_records_explicit_amount_and_distinct_provenance(lab):
    api, _, products, lots, (source, _), bottles = lab
    working = version(api, products)
    replenisher = version(api, products, purpose="replenisher")
    a = create(api, "/chemistry/solutions", **prep_inputs(working, lots, source, bottles[0]))
    b = create(api, "/chemistry/solutions", **prep_inputs(replenisher, lots, source, bottles[2]))
    response = operate(
        api,
        a["lot_id"],
        "replenish",
        replenisher_lot_id=b["lot_id"],
        quantity="20",
        final_quantity="117",
        reason="Synthetic measured result",
    )
    assert response.status_code == 200, response.text
    result = response.json()
    assert Decimal(result["remaining_quantity"]) == 117
    assert result["events"][-1]["related_lot_id"] == b["lot_id"]
    assert (
        Decimal(api.get(f"/chemistry/solutions/{b['lot_id']}").json()["remaining_quantity"]) == 80
    )
    assert result["remaining_capacity_estimate"] is None


def test_hold_remains_visible_without_available_stock_and_one_shot_depletes(lab):
    api, _, products, lots, (source, _), bottles = lab
    recipe = version(api, products)
    batch = create(api, "/chemistry/solutions", **prep_inputs(recipe, lots, source, bottles[0]))
    key = batch["lot_id"]
    response = operate(
        api, key, "observe", condition="changed", reason="Synthetic condition observed"
    )
    assert response.status_code == 200, response.text
    assert not response.json()["available"]
    row = api.get("/chemistry/stock", params={"product_id": products[2]["id"]}).json()["items"][0]
    assert Decimal(row["quantity"]) == 100 and Decimal(row["available_quantity"]) == 0
    assert operate(api, key, "reuse").status_code == 409
    assert (
        operate(api, key, "observe", condition="intact", reason="Synthetic hold review").status_code
        == 200
    )
    finished = operate(api, key, "one_shot", quantity="100")
    assert finished.status_code == 200, finished.text
    assert Decimal(finished.json()["remaining_quantity"]) == 0
    assert api.get(f"/chemistry/containers/{bottles[0]['id']}").json()["lot_id"] is None
