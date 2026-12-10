import base64
import hashlib
import json
from email.message import Message
from unittest.mock import MagicMock, Mock, patch
from uuid import uuid4

import pytest
from pydantic import SecretStr
from test_film import lab as film_lab  # noqa: F401
from test_film import registered
from test_operations import m2_database, setup_catalogue  # noqa: F401

from argent.config import Settings
from argent.integrations.immich import Immich, ImmichError


class FakeImmich:
    def __init__(self):
        self.key = uuid4()
        self.content = b"synthetic original bytes"
        self.fail_upload = False
        self.fail_read = False
        self.uploads = 0

    def asset(self, key):
        if self.fail_read:
            raise ImmichError("Synthetic inaccessible asset")
        return {
            "id": str(key),
            "original_filename": "synthetic.tif",
            "file_format": "image/tiff",
            "checksum": hashlib.sha1(self.content).hexdigest(),
            "metadata": {"width": 100, "height": 150},
        }

    def upload(self, *args):
        self.uploads += 1
        if self.fail_upload:
            raise ImmichError("Synthetic failed upload")
        return self.key

    def preview(self, key, size):
        self.asset(key)
        return b"synthetic preview", "image/jpeg"


@pytest.fixture
def media_lab(request, tmp_path):
    api, _, _, film, *_ = request.getfixturevalue("film_lab")
    roll = registered(api, film)
    api.app.state.settings.media_token = SecretStr("synthetic-operator-token")
    api.app.state.settings.media_staging_dir = str(tmp_path)
    api.headers["authorization"] = "Bearer synthetic-operator-token"
    adapter = FakeImmich()
    with patch("argent.application.media.Immich", return_value=adapter):
        response = api.post(
            "/photography/frames",
            json={"request_id": str(uuid4()), "roll_id": roll["id"], "position": "12A"},
        )
        assert response.status_code == 201, response.text
        yield api, adapter, response.json(), tmp_path


def test_media_authorisation_and_physical_identity(media_lab):
    api, adapter, frame, _ = media_lab
    key = uuid4()
    payload = {
        "request_id": str(key),
        "frame_id": frame["id"],
        "immich_asset_id": str(adapter.key),
        "role": "negative_master",
    }
    for _ in range(2):
        response = api.post("/photography/assets", json=payload)
        assert response.status_code == 201, response.text
    assets = api.get("/photography/frames/" + frame["id"]).json()["assets"]
    assert len(assets) == 1
    asset_id = assets[0]["id"]
    response = api.get(f"/photography/assets/{asset_id}/preview")
    assert response.status_code == 200 and response.headers["cache-control"] == "private, no-store"
    assert api.get(f"/photography/assets/{uuid4()}/preview").status_code == 404
    api.headers.pop("authorization")
    assert api.get("/photography/frames/" + frame["id"]).status_code == 401
    assert api.get(f"/photography/assets/{asset_id}/preview").status_code == 401


def test_inaccessible_asset_and_detach_leave_frame(media_lab):
    api, adapter, frame, _ = media_lab
    body = {
        "request_id": str(uuid4()),
        "frame_id": frame["id"],
        "immich_asset_id": str(adapter.key),
        "role": "positive_master",
    }
    adapter.fail_read = True
    assert api.post("/photography/assets", json=body).status_code == 502
    assert api.get("/photography/frames/" + frame["id"]).json()["assets"] == []
    adapter.fail_read = False
    record = api.post("/photography/assets", json=body).json()
    assert api.post("/photography/assets/" + record["id"] + "/detach").status_code == 200
    assert api.get("/photography/assets/" + record["id"] + "/preview").status_code == 404
    assert api.get("/photography/frames/" + frame["id"]).status_code == 200


def ingestion(api, frame):
    response = api.post(
        "/photography/ingestions",
        json={
            "request_id": str(uuid4()),
            "frame_id": frame["id"],
            "role": "acquisition_original",
            "filename": "synthetic.tif",
            "file_created_at": "2026-01-01T00:00:00Z",
            "file_modified_at": "2026-01-01T00:00:00Z",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


def test_failed_upload_retry_verification_and_staging(media_lab):
    api, adapter, frame, directory = media_lab
    key = ingestion(api, frame)
    assert (
        api.put(f"/photography/ingestions/{key}/content", content=adapter.content).status_code
        == 200
    )
    adapter.fail_upload = True
    result = api.post(f"/photography/ingestions/{key}/retry")
    assert result.status_code == 200, result.text
    assert result.json()["state"] == "failed" and (directory / key).exists()
    adapter.fail_upload = False
    result = api.post(f"/photography/ingestions/{key}/retry")
    assert result.status_code == 200, result.text
    assert result.json()["state"] == "verified" and not (directory / key).exists()
    assert api.post(f"/photography/ingestions/{key}/retry").json()["state"] == "verified"
    assert adapter.uploads == 2


def test_duplicate_ingestion_reconciles_without_new_frame(media_lab):
    api, adapter, frame, directory = media_lab
    for _ in range(2):
        key = ingestion(api, frame)
        assert (
            api.put(f"/photography/ingestions/{key}/content", content=adapter.content).status_code
            == 200
        )
        response = api.post(f"/photography/ingestions/{key}/retry")
        assert response.status_code == 200, response.text
        assert response.json()["state"] == "verified"
        assert not (directory / key).exists()
    records = api.get("/photography/frames/" + frame["id"]).json()["assets"]
    assert len([a for a in records if a["immich_asset_id"]]) == 1
    assert len(records) == 2 and records[1]["details"]["reconciled_to"] == records[0]["id"]


def test_wrong_checksum_retains_original(media_lab):
    api, adapter, frame, directory = media_lab
    key = ingestion(api, frame)
    api.put(f"/photography/ingestions/{key}/content", content=b"different synthetic file")
    result = api.post(f"/photography/ingestions/{key}/retry")
    assert result.status_code == 200 and result.json()["state"] == "failed"
    assert (directory / key).exists()


def test_versioned_adapter_contract_and_preview_type():
    settings = Settings(
        db_password=SecretStr("synthetic"),
        immich_url="http://example.invalid",
        IMMICH_API_KEY=SecretStr("synthetic-key"),
    )
    adapter = Immich(settings)
    adapter.json = Mock(return_value={"major": 3, "minor": 4, "patch": 1})
    with pytest.raises(ImmichError):
        adapter.asset(uuid4())
    key = uuid4()
    info = {
        "id": str(key),
        "checksum": base64.b64encode(bytes(20)).decode(),
        "originalFileName": "synthetic.tif",
        "originalMimeType": "image/tiff",
    }
    adapter.json = Mock(side_effect=[{"major": 3, "minor": 4, "patch": 2}, info])
    assert adapter.asset(key)["checksum"] == bytes(20).hex()
    adapter.asset = Mock(return_value={})
    adapter.request = Mock(return_value=(b"unexpected", "text/html"))
    with pytest.raises(ImmichError):
        adapter.preview(key, "thumbnail")


def test_adapter_sends_only_server_side_credentials():
    settings = Settings(
        db_password=SecretStr("synthetic"),
        immich_url="http://example.invalid",
        IMMICH_API_KEY=SecretStr("synthetic-key"),
    )
    adapter = Immich(settings)
    response = Mock()
    response.read.return_value = json.dumps({"major": 3, "minor": 4, "patch": 2}).encode()
    response.headers = Message()
    response.headers["Content-Type"] = "application/json"
    adapter.opener = MagicMock()
    adapter.opener.open.return_value.__enter__.return_value = response
    assert adapter.check()["version"] == "3.4.2"
    request = adapter.opener.open.call_args.args[0]
    assert request.full_url == "http://example.invalid/api/server/version"
    assert request.headers["X-api-key"] == "synthetic-key"


def test_multiple_assets_and_nonsequential_frames(media_lab):
    api, adapter, frame, _ = media_lab
    for position in ("1", "37B", "strip-2-left"):
        response = api.post(
            "/photography/frames",
            json={"request_id": str(uuid4()), "roll_id": frame["roll_id"], "position": position},
        )
        assert response.status_code == 201, response.text
    duplicate = api.post(
        "/photography/frames",
        json={"request_id": str(uuid4()), "roll_id": frame["roll_id"], "position": "12A"},
    )
    assert duplicate.status_code == 409
    for role in ("negative_master", "positive_master"):
        response = api.post(
            "/photography/assets",
            json={
                "request_id": str(uuid4()),
                "frame_id": frame["id"],
                "immich_asset_id": str(uuid4()),
                "role": role,
            },
        )
        assert response.status_code == 201, response.text
    assert len(api.get("/photography/frames/" + frame["id"]).json()["assets"]) == 2


def test_adapter_upload_uses_verified_multipart_contract(tmp_path):

    path = tmp_path / "synthetic.tif"
    path.write_bytes(b"synthetic-content")
    adapter = Immich(
        Settings(
            db_password=SecretStr("synthetic"),
            immich_url="http://example.invalid",
            IMMICH_API_KEY=SecretStr("synthetic-key"),
        )
    )
    adapter.check = Mock(return_value={})
    adapter.json = Mock(return_value={"results": [{"id": "0" * 40, "action": "accept"}]})
    key = uuid4()
    response = MagicMock()
    response.read.return_value = json.dumps({"id": str(key), "status": "created"}).encode()
    adapter.opener = MagicMock()
    adapter.opener.open.return_value.__enter__.return_value = response
    assert (
        adapter.upload(
            path, "synthetic.tif", "0" * 40, "2026-01-01T00:00:00Z", "2026-01-01T00:00:00Z"
        )
        == key
    )
    request = adapter.opener.open.call_args.args[0]
    body = b"".join(request.data)
    assert len(body) == int(request.headers["Content-length"])
    assert b'name="fileCreatedAt"' in body and b'name="fileModifiedAt"' in body
    assert b'name="assetData"' in body and b"synthetic-content" in body
    assert b"deviceId" not in body and b"synthetic-key" not in body
