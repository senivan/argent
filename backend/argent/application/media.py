import hashlib
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.orm import Session

from argent.application.catalogue import CatalogueConflict, CatalogueInvalid, CatalogueNotFound
from argent.application.inventory import request_digest
from argent.config import Settings
from argent.integrations.film import ArchivedNegative, FilmRoll, Project
from argent.integrations.immich import Immich, ImmichError
from argent.integrations.media import CalibrationObject, Frame, MediaAsset


class Media:
    def __init__(self, session: Session, settings: Settings, adapter=None):
        self.session = session
        self.settings = settings
        self.adapter = adapter or Immich(settings)

    def get(self, model, key):
        item = self.session.get(model, key)
        if item is None:
            raise CatalogueNotFound("Photographic record not found.")
        return item

    @staticmethod
    def read(item):
        return {
            column.key: getattr(item, column.key)
            for column in item.__table__.columns
            if column.key not in {"digest", "request_id"}
        }

    def frame(self, payload):
        digest = request_digest("frame", payload, payload.roll_id)
        previous = self.session.scalar(
            sa.select(Frame).where(Frame.request_id == payload.request_id)
        )
        if previous:
            if previous.digest != digest:
                raise CatalogueConflict("Frame request key already used with different metadata.")
            return self.read(previous)
        self.get(FilmRoll, payload.roll_id)
        if payload.project_id:
            self.get(Project, payload.project_id)
        if payload.negative_id:
            negative = self.get(ArchivedNegative, payload.negative_id)
            if negative.roll_id != payload.roll_id:
                raise CatalogueInvalid("The physical negative location belongs to another roll.")
        row = Frame(
            digest=digest,
            **payload.model_dump(mode="json", exclude={"exposure"}),
            exposure=payload.exposure.model_dump(mode="json") if payload.exposure else None,
        )
        # UUID columns use UUID values, while only structured exposure is JSON encoded.
        for name in ("request_id", "roll_id", "project_id", "negative_id"):
            setattr(row, name, getattr(payload, name))
        self.session.add(row)
        self.session.commit()
        return self.read(row)

    def target(self, payload):
        if payload.frame_id:
            self.get(Frame, payload.frame_id)
        else:
            self.get(CalibrationObject, payload.calibration_id)

    def associate(self, payload):
        self.target(payload)
        if not payload.immich_asset_id:
            raise CatalogueInvalid("Provide the existing Immich asset UUID.")
        digest = request_digest("associate", payload, payload.frame_id or payload.calibration_id)
        self.session.execute(
            sa.text("SELECT pg_advisory_xact_lock(hashtext(:key))"),
            {"key": str(payload.immich_asset_id)},
        )
        previous = self.session.scalar(
            sa.select(MediaAsset).where(
                sa.or_(
                    MediaAsset.request_id == payload.request_id,
                    MediaAsset.immich_asset_id == payload.immich_asset_id,
                )
            )
        )
        if previous:
            if (
                previous.frame_id != payload.frame_id
                or previous.calibration_id != payload.calibration_id
                or previous.role != payload.role
                or previous.detached_at
            ):
                raise CatalogueConflict("This asset already has a different physical association.")
            if previous.request_id == payload.request_id and previous.digest != digest:
                raise CatalogueConflict("Association request key already used.")
            self.adapter.asset(payload.immich_asset_id)
            return self.read(previous)
        info = self.adapter.asset(payload.immich_asset_id)
        row = MediaAsset(
            **payload.model_dump(),
            digest=digest,
            original_filename=info["original_filename"],
            file_format=info["file_format"],
            checksum=info["checksum"],
            state="verified",
            details=info["metadata"],
            ingested_at=datetime.now(UTC),
        )
        self.session.add(row)
        self.session.commit()
        return self.read(row)

    def begin(self, payload):
        self.target(payload)
        if payload.immich_asset_id:
            raise CatalogueInvalid("Use existing association for assets already in Immich.")
        digest = request_digest("ingestion", payload, payload.frame_id or payload.calibration_id)
        previous = self.session.scalar(
            sa.select(MediaAsset).where(MediaAsset.request_id == payload.request_id)
        )
        if previous:
            if previous.digest != digest:
                raise CatalogueConflict(
                    "Ingestion request key already used with different metadata."
                )
            return self.read(previous)
        row = MediaAsset(
            request_id=payload.request_id,
            digest=digest,
            frame_id=payload.frame_id,
            calibration_id=payload.calibration_id,
            role=payload.role,
            original_filename=payload.filename,
            state="pending",
            details={
                "file_created_at": payload.file_created_at.isoformat(),
                "file_modified_at": payload.file_modified_at.isoformat(),
            },
            ingested_at=datetime.now(UTC),
        )
        self.session.add(row)
        self.session.commit()
        return self.read(row)

    def path(self, key):
        root = Path(self.settings.media_staging_dir)
        root.mkdir(mode=0o700, parents=True, exist_ok=True)
        return root / str(key)

    def ingest(self, key):
        row = self.session.get(MediaAsset, key, with_for_update=True)
        if row is None:
            raise CatalogueNotFound("Ingestion not found.")
        path = self.path(key)
        if row.state == "verified":
            path.unlink(missing_ok=True)
            return self.read(row)
        if row.detached_at:
            raise CatalogueConflict("The association has been detached.")
        if not path.is_file():
            raise CatalogueInvalid("Supply the complete staged original before retrying.")
        with path.open("rb") as source:
            checksum = hashlib.file_digest(source, "sha1").hexdigest()
        if row.checksum and row.checksum != checksum:
            raise CatalogueConflict("Staged content differs from the original ingestion attempt.")
        row.checksum = checksum
        self.session.commit()
        self.session.refresh(row, with_for_update=True)
        if row.state == "verified":
            path.unlink(missing_ok=True)
            return self.read(row)
        try:
            if row.immich_asset_id:
                remote_id = row.immich_asset_id
            else:
                remote_id = self.adapter.upload(
                    path,
                    row.original_filename,
                    checksum,
                    row.details["file_created_at"],
                    row.details["file_modified_at"],
                )
            self.session.execute(
                sa.text("SELECT pg_advisory_xact_lock(hashtext(:key))"), {"key": str(remote_id)}
            )
            other = self.session.scalar(
                sa.select(MediaAsset).where(
                    MediaAsset.immich_asset_id == remote_id, MediaAsset.id != row.id
                )
            )
            if other:
                if (
                    other.frame_id != row.frame_id
                    or other.calibration_id != row.calibration_id
                    or other.role != row.role
                    or other.detached_at
                ):
                    raise ImmichError(
                        "Duplicate asset has a different association. Original retained."
                    )
                info = self.adapter.asset(remote_id)
                if info["checksum"] != checksum:
                    raise ImmichError("Duplicate checksum differs. Original retained.")
                row.details = {**row.details, "reconciled_to": str(other.id)}
            else:
                row.immich_asset_id = remote_id
                row.state = "uploaded"
                self.session.commit()
                self.session.refresh(row, with_for_update=True)
                info = self.adapter.asset(remote_id)
                if info["checksum"] != checksum:
                    raise ImmichError("Immich checksum verification failed. Original retained.")
                row.file_format = info["file_format"]
                row.details = {**row.details, **info["metadata"]}
            row.state = "verified"
            row.error = None
            self.session.commit()
            path.unlink(missing_ok=True)
        except ImmichError as exc:
            row.state = "failed"
            row.error = str(exc)
            self.session.commit()
        return self.read(row)

    def preview(self, key, size):
        row = self.get(MediaAsset, key)
        if row.details.get("reconciled_to") and not row.detached_at:
            row = self.get(MediaAsset, UUID(row.details["reconciled_to"]))
        if row.detached_at or row.state != "verified" or not row.immich_asset_id:
            raise CatalogueNotFound("No authorised preview is associated with this record.")
        return self.adapter.preview(row.immich_asset_id, size)
