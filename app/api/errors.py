"""Turns service errors into HTTP errors, in one place for all routers."""
from fastapi import HTTPException

from app.services.errors import ConflictError, InvalidRequestError, NotFoundError
from app.services.post_service import InvalidPostError


def to_http(error: Exception) -> HTTPException:
    if isinstance(error, NotFoundError):
        return HTTPException(status_code=404, detail=str(error))
    if isinstance(error, ConflictError):
        return HTTPException(status_code=409, detail=str(error))
    if isinstance(error, (InvalidRequestError, InvalidPostError)):
        return HTTPException(status_code=422, detail=str(error))
    raise error
