from decimal import Decimal

import pytest
from pydantic import ValidationError
from test_operations import m2_database, setup_catalogue  # noqa: F401

from argent.application.recipe_schemas import VersionInput


def synthetic():
    return {
        "name": "Synthetic recipe",
        "family": "custom",
        "validation_status": "experimental",
        "validation_evidence": "Synthetic test only",
        "compatibility": "Synthetic compatibility criteria",
        "steps": [
            {
                "name": "Synthetic development",
                "operation": "development",
                "duration_seconds": "90.125",
                "required_parameters": ["duration_seconds"],
            },
            {"name": "Synthetic combined blix", "operation": "other"},
        ],
    }


def test_duration_and_required_parameters():
    data = synthetic()
    assert VersionInput.model_validate(data).steps[0].duration_seconds == Decimal("90.125")
    data["steps"][0]["duration_seconds"] = None
    with pytest.raises(ValidationError):
        VersionInput.model_validate(data)
    data = synthetic()
    del data["validation_evidence"]
    with pytest.raises(ValidationError):
        VersionInput.model_validate(data)


def test_recipe_publication_clone_and_order(request):
    api, *_ = request.getfixturevalue("setup_catalogue")
    identity = api.post("/recipes", json={"name": "Synthetic B&W identity"}).json()
    draft = api.post(f"/recipes/{identity['id']}/versions", json=synthetic())
    assert draft.status_code == 201, draft.text
    version = draft.json()
    key = version["id"]
    assert version["content"]["steps"][1]["name"] == "Synthetic combined blix"
    assert (
        api.post(f"/recipes/versions/{key}/state", json={"state": "published"}).status_code == 200
    )
    assert api.put(f"/recipes/versions/{key}", json=synthetic()).status_code == 409
    clone = api.post(f"/recipes/versions/{key}/clone")
    assert clone.status_code == 201, clone.text
    assert clone.json()["revision"] == 2 and clone.json()["state"] == "draft"
    assert clone.json()["content"] == version["content"]
