from collections.abc import Callable
from typing import Literal

from fastapi import APIRouter, Response
from fastapi import status as http_status
from pydantic import BaseModel


class Health(BaseModel):
    status: Literal["ok"] = "ok"


class Readiness(BaseModel):
    status: Literal["ready", "unavailable"]
    database: Literal["up", "down"]


def health_router(check_database: Callable[[], bool]) -> APIRouter:
    router = APIRouter(tags=["health"])

    @router.get("/health")
    def health() -> Health:
        return Health()

    @router.get("/ready", responses={503: {"model": Readiness}})
    def readiness(response: Response) -> Readiness:
        if check_database():
            return Readiness(status="ready", database="up")

        response.status_code = http_status.HTTP_503_SERVICE_UNAVAILABLE
        return Readiness(status="unavailable", database="down")

    return router
