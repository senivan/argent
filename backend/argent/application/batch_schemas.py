from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime, Field, model_validator

from argent.application.recipe_schemas import Schema


class Assignment(Schema):
    step: int = Field(ge=0)
    solution_id: UUID
    mode: Literal["reuse", "one_shot"]
    volume_ml: Decimal = Field(gt=0)
    capacity_used: Decimal | None = Field(default=None, ge=0)


class BatchInput(Schema):
    request_id: UUID
    recipe_version_id: UUID
    roll_ids: list[UUID] = Field(min_length=1)
    tank_id: UUID
    equipment_ids: list[UUID] = []
    operator: str = Field(min_length=1, max_length=120)
    planned_at: AwareDatetime | None = None
    tank_formats: list[str] = []
    tank_roll_capacity: int | None = Field(default=None, gt=0)
    tank_constraint_source: str | None = None
    assignments: list[Assignment] = []
    notes: str | None = None


class BatchAction(Schema):
    request_id: UUID
    action: Literal[
        "plan", "start", "step_start", "step_end", "observation", "complete", "abort", "fail"
    ]
    occurred_at: AwareDatetime | None = None
    step: int | None = Field(default=None, ge=0)
    temperature_c: Decimal | None = None
    agitation: bool = False
    notes: str | None = None
    deviation: str | None = None
    outcome: Literal["developed", "uncertain", "failed"] | None = None
    acknowledge_warnings: bool = False

    @model_validator(mode="after")
    def validate_action(self):
        if self.action in {"step_start", "step_end"} and self.step is None:
            raise ValueError("Select a step.")
        if self.action == "complete" and self.outcome is None:
            raise ValueError("Confirm the processing outcome.")
        return self
