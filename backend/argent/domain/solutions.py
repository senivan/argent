from decimal import ROUND_HALF_EVEN, Decimal, localcontext
from enum import StrEnum

from argent.domain.chemistry import VOLUME, Measure, PhysicalCondition

HOLD_CONDITIONS = {PhysicalCondition.CHANGED, PhysicalCondition.DAMAGED}


class SolutionPurpose(StrEnum):
    STOCK = "stock"
    WORKING = "working"
    REPLENISHER = "replenisher"


class FormulationMethod(StrEnum):
    MEASURED = "measured_ingredients"
    KIT = "kit"
    RAW = "raw_reagents"
    WATER_RATIO = "concentrate_to_water"
    FINAL_RATIO = "concentrate_to_final_volume"


class StepMeasure(StrEnum):
    FIXED = "fixed"
    TOP_UP = "top_up_to_final_volume"


class CapacityBasis(StrEnum):
    UNKNOWN = "unknown"
    MANUFACTURER = "manufacturer"
    OPERATOR = "operator"


class CapacityUnit(StrEnum):
    FILM_EQUIVALENT = "film_equivalent"
    AREA_CM2 = "area_cm2"


class UseAction(StrEnum):
    WITHDRAW = "withdraw"
    ONE_SHOT = "one_shot"
    REUSE = "reuse"
    DISPOSE = "dispose"
    TRANSFER = "transfer"
    REPLENISH = "replenish"
    OBSERVE = "observe"
    INGREDIENT = "ingredient"


def volume_ml(quantity: Decimal, unit: Measure) -> Decimal:
    return quantity * VOLUME[unit]


def scaled_amount(quantity: Decimal, reference: Decimal, requested: Decimal) -> Decimal:
    with localcontext() as precision:
        precision.prec = 60
        result = (quantity * requested / reference).quantize(
            Decimal("0.000001"), rounding=ROUND_HALF_EVEN
        )
    if not Decimal(0) < result < Decimal("1000000000000"):
        raise ValueError(
            "The scaled amount is outside the inventory precision. Choose a different size."
        )
    return result
