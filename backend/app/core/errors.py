"""Error responses in the RFC 9457 "Problem Details" format."""

import logging
from http import HTTPStatus
from typing import Any, ClassVar

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from starlette.exceptions import HTTPException

logger = logging.getLogger(__name__)

PROBLEM_JSON = "application/problem+json"


class FieldProblem(BaseModel):
    field: str = Field(examples=["query.limit"])
    message: str = Field(examples=["Input should be less than or equal to 100"])


class ProblemDetails(BaseModel):
    type: str = Field(
        default="about:blank",
        description="Stable identifier of the problem type.",
        examples=["urn:problem:validation-error"],
    )
    title: str = Field(examples=["Validation error"])
    status: int = Field(examples=[422])
    detail: str | None = Field(default=None, examples=["The request is invalid."])
    instance: str | None = Field(default=None, examples=["/api/v1/transactions"])
    errors: list[FieldProblem] | None = Field(
        default=None, description="Invalid fields. Present only for validation errors."
    )


class AppError(Exception):
    """Base class for expected business errors.

    Services raise subclasses without knowing about HTTP; the handler below
    translates them into a response.
    """

    status: ClassVar[HTTPStatus] = HTTPStatus.BAD_REQUEST
    type: ClassVar[str] = "urn:problem:bad-request"
    title: ClassVar[str] = "Bad request"
    headers: ClassVar[dict[str, str] | None] = None

    def __init__(self, detail: str | None = None) -> None:
        super().__init__(detail or self.title)
        self.detail = detail

    def response_headers(self) -> dict[str, str] | None:
        return self.headers


class UnauthorizedError(AppError):
    status = HTTPStatus.UNAUTHORIZED
    type = "urn:problem:unauthorized"
    title = "Authentication required"
    # RFC 9110 requires a 401 response to name the expected authentication scheme.
    headers = {"WWW-Authenticate": "Bearer"}  # noqa: RUF012 - read-only class constant


class ForbiddenError(AppError):
    status = HTTPStatus.FORBIDDEN
    type = "urn:problem:forbidden"
    title = "Insufficient permissions"


class NotFoundError(AppError):
    status = HTTPStatus.NOT_FOUND
    type = "urn:problem:not-found"
    title = "Resource not found"


def problem_response(
    request: Request, problem: ProblemDetails, headers: dict[str, str] | None = None
) -> JSONResponse:
    problem.instance = request.url.path
    return JSONResponse(
        problem.model_dump(exclude_none=True),
        status_code=problem.status,
        headers=headers,
        media_type=PROBLEM_JSON,
    )


async def handle_app_error(request: Request, exc: AppError) -> JSONResponse:
    return problem_response(
        request,
        ProblemDetails(type=exc.type, title=exc.title, status=exc.status, detail=exc.detail),
        headers=exc.response_headers(),
    )


async def handle_http_exception(request: Request, exc: HTTPException) -> JSONResponse:
    title = HTTPStatus(exc.status_code).phrase
    # Starlette uses the status phrase as the default detail, which would repeat the title.
    detail = exc.detail if exc.detail != title else None
    return problem_response(
        request,
        ProblemDetails(title=title, status=exc.status_code, detail=detail),
        headers=dict(exc.headers) if exc.headers else None,
    )


async def handle_validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    # Rejected input is left out on purpose: it may contain a password or other personal data.
    errors = [
        FieldProblem(field=".".join(str(part) for part in error["loc"]), message=error["msg"])
        for error in exc.errors()
    ]
    return problem_response(
        request,
        ProblemDetails(
            type="urn:problem:validation-error",
            title="Validation error",
            status=HTTPStatus.UNPROCESSABLE_ENTITY,
            detail="The request is invalid.",
            errors=errors,
        ),
    )


async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    logger.error("Unhandled error on %s %s", request.method, request.url.path, exc_info=exc)
    return problem_response(
        request,
        ProblemDetails(
            title=HTTPStatus.INTERNAL_SERVER_ERROR.phrase,
            status=HTTPStatus.INTERNAL_SERVER_ERROR,
        ),
    )


# Declared as the default response, this also replaces FastAPI's built-in 422 schema,
# which does not describe what the handlers above actually return.
ERROR_RESPONSES: dict[int | str, dict[str, Any]] = {
    "default": {"model": ProblemDetails, "description": "Error in the RFC 9457 format"}
}


def use_problem_media_type(app: FastAPI) -> None:
    """Document errors as application/problem+json.

    FastAPI always documents a response model under the route's own media type.
    """
    generate_openapi = app.openapi

    def openapi() -> dict[str, Any]:
        if app.openapi_schema is None:
            for path in generate_openapi()["paths"].values():
                for operation in path.values():
                    content = operation["responses"]["default"]["content"]
                    content[PROBLEM_JSON] = content.pop("application/json")
        return generate_openapi()

    app.openapi = openapi  # type: ignore[method-assign]


def register_error_handlers(app: FastAPI) -> None:
    app.exception_handler(AppError)(handle_app_error)
    app.exception_handler(HTTPException)(handle_http_exception)
    app.exception_handler(RequestValidationError)(handle_validation_error)
    app.exception_handler(Exception)(handle_unexpected_error)
    use_problem_media_type(app)
