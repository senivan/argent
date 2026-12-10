import hmac
import os
from datetime import UTC, datetime
from typing import Annotated, Literal
from uuid import UUID

import sqlalchemy as sa
from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, Response

from argent.api.database import DatabaseSession
from argent.application.catalogue import CatalogueConflict
from argent.application.media import Media
from argent.application.media_schemas import (
    AssetInput,
    CalibrationInput,
    FrameInput,
    IngestionInput,
)
from argent.integrations.immich import Immich, ImmichError
from argent.integrations.media import CalibrationObject, Frame, MediaAsset


def authorised(request: Request, authorization: Annotated[str | None, Header()] = None):
    secret = request.app.state.settings.media_token
    if (
        not secret
        or not authorization
        or not hmac.compare_digest(authorization, "Bearer " + secret.get_secret_value())
    ):
        raise HTTPException(401, "Authenticate to the private photographic workspace.")


router = APIRouter(
    prefix="/photography", tags=["private photography"], dependencies=[Depends(authorised)]
)


def service(request, session):
    return Media(session, request.app.state.settings)


@router.get("/integration")
def diagnostics(request: Request):
    settings = request.app.state.settings
    try:
        return {
            **Immich(settings).diagnostics(),
            "configured": bool(settings.immich_api_key),
            "upload_supported": True,
        }
    except ImmichError as exc:
        return {
            "configured": bool(settings.immich_api_key),
            "reachable": False,
            "error": str(exc),
            "upload_supported": False,
        }


@router.get("/frames")
def frames(
    request: Request,
    session: DatabaseSession,
    roll_id: UUID,
    limit: int = Query(100, ge=1, le=100),
    offset: int = Query(0, ge=0),
):
    query = sa.select(Frame).where(Frame.roll_id == roll_id)
    return {
        "items": [
            {
                **Media.read(row),
                "thumbnail_asset_id": session.scalar(
                    sa.select(MediaAsset.id)
                    .where(
                        MediaAsset.frame_id == row.id,
                        MediaAsset.state == "verified",
                        MediaAsset.detached_at.is_(None),
                        MediaAsset.immich_asset_id.is_not(None),
                    )
                    .order_by(MediaAsset.ingested_at)
                    .limit(1)
                ),
            }
            for row in session.scalars(query.order_by(Frame.position).limit(limit).offset(offset))
        ],
        "total": session.scalar(sa.select(sa.func.count()).select_from(query.subquery())),
        "limit": limit,
        "offset": offset,
    }


@router.post("/frames", status_code=201)
def create_frame(payload: FrameInput, request: Request, session: DatabaseSession):
    return service(request, session).frame(payload)


@router.get("/frames/{key}")
def frame_detail(key: UUID, request: Request, session: DatabaseSession):
    media = service(request, session)
    frame = media.get(Frame, key)
    assets = session.scalars(
        sa.select(MediaAsset).where(MediaAsset.frame_id == key).order_by(MediaAsset.ingested_at)
    )
    return {**media.read(frame), "assets": [media.read(a) for a in assets]}


@router.post("/calibration-objects", status_code=201)
def calibration(payload: CalibrationInput, session: DatabaseSession):
    row = CalibrationObject(**payload.model_dump())
    session.add(row)
    session.commit()
    return Media.read(row)


@router.post("/assets", status_code=201)
def associate(payload: AssetInput, request: Request, session: DatabaseSession):
    try:
        return service(request, session).associate(payload)
    except ImmichError as exc:
        raise HTTPException(502, str(exc)) from None


@router.post("/ingestions", status_code=201)
def begin(payload: IngestionInput, request: Request, session: DatabaseSession):
    return service(request, session).begin(payload)


@router.put("/ingestions/{key}/content")
async def stage(key: UUID, request: Request, session: DatabaseSession):
    media = service(request, session)
    row = session.get(MediaAsset, key, with_for_update=True)
    if row is None:
        raise HTTPException(404, "Ingestion not found.")
    if row.state not in ("pending", "failed") or row.immich_asset_id or row.detached_at:
        raise CatalogueConflict("This ingestion cannot accept replacement bytes.")
    path = media.path(key)
    if path.exists():
        raise CatalogueConflict("A complete staged original already exists. Retry its ingestion.")
    partial = path.with_suffix(".partial")
    try:
        total = 0
        with partial.open("wb") as target:
            os.chmod(partial, 0o600)
            async for chunk in request.stream():
                total += len(chunk)
                if total > request.app.state.settings.media_max_upload_bytes:
                    raise HTTPException(413, "Original exceeds the configured staging limit.")
                target.write(chunk)
            if total == 0:
                raise HTTPException(422, "An empty original cannot be ingested.")
            target.flush()
            os.fsync(target.fileno())
        partial.replace(path)
        return {"staged": True, "bytes": total}
    finally:
        partial.unlink(missing_ok=True)


@router.post("/ingestions/{key}/retry")
def ingest(key: UUID, request: Request, session: DatabaseSession):
    return service(request, session).ingest(key)


@router.get("/assets/{key}/preview")
def preview(
    key: UUID,
    request: Request,
    session: DatabaseSession,
    size: Literal["thumbnail", "preview"] = "thumbnail",
):
    try:
        body, content_type = service(request, session).preview(key, size)
        return Response(
            body,
            media_type=content_type,
            headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"},
        )
    except ImmichError as exc:
        raise HTTPException(502, str(exc)) from None


@router.post("/assets/{key}/detach")
def detach(key: UUID, request: Request, session: DatabaseSession):
    row = service(request, session).get(MediaAsset, key)
    row.detached_at = row.detached_at or datetime.now(UTC)
    session.commit()
    return Media.read(row)
