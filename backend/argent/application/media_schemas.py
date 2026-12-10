from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime, Field, model_validator

from argent.application.recipe_schemas import Schema


class Exposure(Schema):
    exposed_at: AwareDatetime | None = None
    exposure_index: int | None = Field(default=None, gt=0)
    shutter_seconds: Decimal | None = Field(default=None, gt=0)
    aperture: Decimal | None = Field(default=None, gt=0)
    focal_length_mm: Decimal | None = Field(default=None, gt=0)
    notes: str | None = None


class FrameInput(Schema):
    request_id: UUID
    roll_id: UUID
    position: str = Field(min_length=1, max_length=120)
    format: str | None = Field(default=None, max_length=120)
    orientation: Literal["portrait", "landscape", "square", "other"] | None = None
    exposure: Exposure | None = None
    project_id: UUID | None = None
    negative_id: UUID | None = None
    notes: str | None = None


class AssetInput(Schema):
    request_id: UUID
    frame_id: UUID | None = None
    calibration_id: UUID | None = None
    role: Literal[
        "acquisition_original",
        "negative_master",
        "positive_master",
        "calibration_capture",
        "artistic_interpretation",
    ]
    immich_asset_id: UUID | None = None

    @model_validator(mode="after")
    def target(self):
        if (self.frame_id is None) == (self.calibration_id is None):
            raise ValueError("Select exactly one frame or calibration object.")
        return self


class IngestionInput(AssetInput):
    filename: str = Field(min_length=1, max_length=255, pattern=r'^[^\x00-\x1f/\\"]+$')
    file_created_at: AwareDatetime
    file_modified_at: AwareDatetime


class CalibrationInput(Schema):
    name: str = Field(min_length=1, max_length=200)
    notes: str | None = None
