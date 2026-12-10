"""Immich v3.4.2 adapter, verified against the tagged OpenAPI schema."""

import base64
import json
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener
from uuid import UUID, uuid4

from argent.config import Settings


class ImmichError(Exception):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ImmichError("Immich redirected the request. Check its configured canonical URL.")


class Immich:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.base = str(settings.immich_url or "").rstrip("/") + "/api"
        self.opener = build_opener(NoRedirect())

    def request(self, method, path, data=None, content_type="application/json", limit=33554432):
        if not self.settings.immich_api_key or not self.settings.immich_url:
            raise ImmichError("Configure the Immich URL and server-side API key.")
        headers = {"x-api-key": self.settings.immich_api_key.get_secret_value()}
        if data is not None:
            headers["Content-Type"] = content_type
        try:
            request = Request(self.base + path, data=data, headers=headers, method=method)
            with self.opener.open(request, timeout=60) as response:
                body = response.read(limit + 1)
                if len(body) > limit:
                    raise ImmichError("Immich response exceeds the configured preview limit.")
                return body, response.headers.get_content_type()
        except HTTPError as exc:
            if exc.code in (401, 403, 404):
                raise ImmichError(
                    "The configured Immich account cannot access this resource."
                ) from None
            raise ImmichError(
                f"Immich returned HTTP {exc.code}. Retry after checking diagnostics."
            ) from None
        except URLError, TimeoutError, OSError:
            raise ImmichError("Immich is unreachable or the request timed out.") from None

    def json(self, method, path, data=None):
        body, _ = self.request(
            method, path, json.dumps(data).encode() if data is not None else None
        )
        try:
            value = json.loads(body)
            if not isinstance(value, dict):
                raise ValueError()
            return value
        except ValueError, TypeError:
            raise ImmichError("Immich returned an unexpected response.") from None

    def check(self):
        version = self.json("GET", "/server/version")
        actual = ".".join(str(version.get(k)) for k in ("major", "minor", "patch"))
        if actual != "3.4.2":
            raise ImmichError("This adapter requires the verified Immich v3.4.2 API contract.")
        return {"version": actual, "contract": "v3.4.2", "reachable": True}

    def diagnostics(self):
        result = self.check()
        account = self.json("GET", "/users/me")
        try:
            UUID(account["id"])
        except KeyError, ValueError, TypeError:
            raise ImmichError("Immich account authentication could not be verified.") from None
        return {**result, "authenticated": True}

    def asset(self, key: UUID):
        self.check()
        value = self.json("GET", f"/assets/{key}")
        try:
            if UUID(value["id"]) != key or value.get("isTrashed") or value.get("isOffline"):
                raise ValueError()
            checksum = base64.b64decode(value["checksum"], validate=True)
            if len(checksum) != 20 or not isinstance(value["originalFileName"], str):
                raise ValueError()
            return {
                "id": str(key),
                "original_filename": value["originalFileName"],
                "checksum": checksum.hex(),
                "file_format": value.get("originalMimeType"),
                "metadata": {k: value[k] for k in ("width", "height", "type") if k in value},
            }
        except ValueError, KeyError, TypeError:
            raise ImmichError(
                "The asset is unavailable or its response fails contract validation."
            ) from None

    def preview(self, key, size):
        self.asset(key)
        body, content_type = self.request("GET", f"/assets/{key}/thumbnail?size={size}")
        if content_type not in ("image/jpeg", "image/png", "image/webp", "image/avif"):
            raise ImmichError("Immich returned an unsupported preview content type.")
        return body, content_type

    def upload(self, path: Path, filename: str, checksum: str, created: str, modified: str):
        self.check()
        check = self.json(
            "POST",
            "/assets/bulk-upload-check",
            {"assets": [{"id": checksum, "checksum": checksum}]},
        )
        try:
            result = check["results"][0]
            if result["id"] != checksum:
                raise ValueError()
            if result["action"] == "reject":
                if result.get("reason") != "duplicate" or result.get("isTrashed"):
                    raise ImmichError("Immich rejected this original. Staging retained.")
                return UUID(result["assetId"])
            if result["action"] != "accept":
                raise ValueError()
        except ValueError, KeyError, IndexError, TypeError:
            raise ImmichError("Immich duplicate check failed contract validation.") from None
        boundary = "argent-" + uuid4().hex
        fields = {"fileCreatedAt": created, "fileModifiedAt": modified}
        prefix = b""
        for name, value in fields.items():
            prefix += (
                f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'
            ).encode()
        prefix += (
            f'--{boundary}\r\nContent-Disposition: form-data; name="assetData"; '
            f'filename="{filename}"\r\nContent-Type: application/octet-stream\r\n\r\n'
        ).encode()
        suffix = f"\r\n--{boundary}--\r\n".encode()

        def chunks():
            yield prefix
            with path.open("rb") as source:
                while chunk := source.read(1024 * 1024):
                    yield chunk
            yield suffix

        headers = {
            "x-api-key": self.settings.immich_api_key.get_secret_value(),
            "x-immich-checksum": checksum,
            "Content-Type": f"multipart/form-data; boundary={boundary}",
            "Content-Length": str(len(prefix) + path.stat().st_size + len(suffix)),
        }
        try:
            with self.opener.open(
                Request(self.base + "/assets", data=chunks(), headers=headers, method="POST"),
                timeout=120,
            ) as response:
                value = json.loads(response.read(1048576))
            return UUID(value["id"])
        except HTTPError, URLError, OSError, ValueError, KeyError, TypeError:
            raise ImmichError(
                "Upload failed or its acknowledgement was lost. Retained staging permits retry."
            ) from None
