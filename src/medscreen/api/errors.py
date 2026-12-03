"""One error format for the whole API: {"code", "message", "details"}."""
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from medscreen.api.schemas import ErrorOut
from medscreen.domain.errors import (
    AssistantUnavailable,
    InvalidImage,
    InvalidQuestionnaire,
    MedScreenError,
    RetinaModelUnavailable,
)

STATUS_CODES = {InvalidQuestionnaire: 422, InvalidImage: 422, RetinaModelUnavailable: 503, AssistantUnavailable: 503}
ERROR_RESPONSES = {422: {"model": ErrorOut}, 503: {"model": ErrorOut}}  # for the OpenAPI docs


def _response(status: int, code: str, message: str, details: list[str]) -> JSONResponse:
    return JSONResponse(ErrorOut(code=code, message=message, details=details).model_dump(), status_code=status)


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(MedScreenError)
    def domain_error(_: Request, error: MedScreenError) -> JSONResponse:
        return _response(STATUS_CODES.get(type(error), 500), type(error).__name__, error.message, error.details)

    @app.exception_handler(RequestValidationError)
    def bad_request(_: Request, error: RequestValidationError) -> JSONResponse:
        details = [f"{'.'.join(str(x) for x in e['loc'])}: {e['msg']}" for e in error.errors()]
        return _response(422, "InvalidRequest", "The request has missing or invalid fields.", details)
