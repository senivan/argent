from enum import StrEnum


class RollState(StrEnum):
    UNEXPOSED = "unexposed"
    LOADED = "loaded"
    PARTIAL = "partially_exposed"
    EXPOSED = "exposed"
    QUEUED = "awaiting_development"
    DEVELOPED = "developed"
    LOST = "lost"
    DISCARDED = "discarded"


FRESH = {RollState.UNEXPOSED, RollState.PARTIAL}
EXPOSED = {RollState.EXPOSED, RollState.QUEUED}
TERMINAL = {RollState.LOST, RollState.DISCARDED}


class EquipmentCategory(StrEnum):
    CAMERA = "camera"
    LENS = "lens"
    TANK = "development_tank"
    THERMOMETER = "thermometer"
    SENSOR = "sensor"
    OTHER = "other"


class EquipmentStatus(StrEnum):
    OPERATIONAL = "operational"
    SERVICE = "needs_service"
    RETIRED = "retired"


class ContainerType(StrEnum):
    TRAY = "tray_position"
    POD = "exposed_film_pod"
    CANISTER = "canister"
    OTHER = "other"


class Protection(StrEnum):
    UNKNOWN = "unknown"
    UNVERIFIED = "unverified"
    VERIFIED = "verified"
