from decimal import Decimal
from enum import StrEnum


class ChemicalForm(StrEnum):
    CONCENTRATE = "liquid_concentrate"
    POWDER = "powder"
    KIT = "processing_kit"
    SOLUTION = "ready_to_use"
    REAGENT = "raw_reagent"
    OTHER = "other"


class ProcessingRole(StrEnum):
    DEVELOPER = "developer"
    FIXER = "fixer"
    BLEACH = "bleach"
    STOP = "stop_bath"
    WETTING = "wetting_agent"
    WASH = "wash_aid"
    REAGENT = "reagent"
    MULTI = "multiple"
    OTHER = "other"


class PhysicalCondition(StrEnum):
    UNKNOWN = "unknown"
    INTACT = "intact"
    CHANGED = "changed"
    DAMAGED = "damaged"


class Measure(StrEnum):
    G = "g"
    KG = "kg"
    ML = "mL"
    L = "L"


VOLUME = {Measure.ML: Decimal(1), Measure.L: Decimal(1000)}
PACKAGE = "package"
