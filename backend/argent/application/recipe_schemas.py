from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Schema(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Source(Schema):
    citation: str = Field(min_length=1, max_length=2000)
    url: str | None = None


class Agitation(Schema):
    method: str | None = None
    initial_seconds: Decimal | None = Field(default=None, ge=0)
    interval_seconds: Decimal | None = Field(default=None, gt=0)
    duration_seconds: Decimal | None = Field(default=None, gt=0)
    frequency_per_minute: Decimal | None = Field(default=None, gt=0)
    rotation_rpm: Decimal | None = Field(default=None, gt=0)
    instructions: str | None = None


class Step(Schema):
    name: str = Field(min_length=1, max_length=200)
    operation: Literal[
        "pre_soak",
        "development",
        "stop_or_rinse",
        "bleaching",
        "fixing",
        "washing",
        "final_rinse",
        "stabilisation",
        "other",
    ]
    chemical_role: str | None = None
    formulation_version_id: UUID | None = None
    duration_seconds: Decimal | None = Field(default=None, gt=0, max_digits=12, decimal_places=3)
    temperature_c: Decimal | None = None
    tolerance_c: Decimal | None = Field(default=None, ge=0)
    volume_ml: Decimal | None = Field(default=None, gt=0)
    required_parameters: list[
        Literal[
            "duration_seconds",
            "temperature_c",
            "volume_ml",
            "chemical_role",
            "formulation_version_id",
            "agitation",
        ]
    ] = []
    agitation: Agitation | None = None
    transition: str | None = None
    equipment_constraints: str | None = None
    sources: list[Source] = []
    notes: str | None = None

    @model_validator(mode="after")
    def required_values(self):
        for key in self.required_parameters:
            if getattr(self, key) is None:
                raise ValueError(f"Required parameter {key} is missing.")
        if self.tolerance_c is not None and self.temperature_c is None:
            raise ValueError("A temperature tolerance requires a target.")
        return self


class RecipeInput(Schema):
    name: str = Field(min_length=1, max_length=200)


class VersionInput(Schema):
    name: str = Field(min_length=1, max_length=200)
    description: str | None = None
    family: str = Field(min_length=1, max_length=100)
    film_stock_ids: list[UUID] = []
    compatibility: str | None = None
    exposure_index: int | None = Field(default=None, gt=0)
    exposure_adjustment_stops: Decimal | None = None
    sources: list[Source] = []
    validation_status: Literal[
        "manufacturer_documented", "operator_defined", "experimental", "experimentally_validated"
    ]
    validation_evidence: str = Field(min_length=1)
    revision_notes: str | None = None
    steps: list[Step] = Field(min_length=1, max_length=100)


class StateInput(Schema):
    state: Literal["published", "superseded", "retired"]
