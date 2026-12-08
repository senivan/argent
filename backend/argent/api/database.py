from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, HTTPException, Request
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from argent.application.catalogue import CatalogueConflict, CatalogueInvalid, CatalogueNotFound


def get_session(request: Request) -> Iterator[Session]:
    with Session(request.app.state.database_engine, expire_on_commit=False) as session:
        try:
            yield session
        except CatalogueNotFound as exc:
            raise HTTPException(404, str(exc)) from exc
        except CatalogueConflict as exc:
            raise HTTPException(409, str(exc)) from exc
        except CatalogueInvalid as exc:
            raise HTTPException(422, str(exc)) from exc
        except IntegrityError as exc:
            state = getattr(exc.orig, "sqlstate", None)
            if state == "23505":
                raise HTTPException(
                    409, "That catalogue key or identifier is already assigned."
                ) from exc
            if state == "23503":
                raise HTTPException(422, "A referenced catalogue record does not exist.") from exc
            if state in {"23502", "23514"}:
                raise HTTPException(422, "The record violates a catalogue constraint.") from exc
            raise


DatabaseSession = Annotated[Session, Depends(get_session, scope="function")]
