from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import DBAPIError, InterfaceError, OperationalError
from sqlalchemy.exc import TimeoutError as SATimeoutError

from utils.exceptions import AppError, DatabaseUnavailableError
from utils.logging import get_logger

logger = get_logger(__name__)

DATABASE_FAILURES = (OperationalError, InterfaceError, SATimeoutError, DBAPIError)


def _database_unavailable_response() -> JSONResponse:
    error = DatabaseUnavailableError()
    return JSONResponse(
        status_code=error.status_code,
        content={"error": {"code": error.code, "message": error.message}},
    )


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def app_error_handler(_request: Request, exc: AppError) -> JSONResponse:
        payload: dict[str, object] = {"code": exc.code, "message": exc.message}
        payload.update(exc.extra)
        return JSONResponse(
            status_code=exc.status_code,
            content={"error": payload},
        )

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(
        _request: Request,
        exc: RequestValidationError,
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={
                "error": {
                    "code": "validation_error",
                    "message": "Request validation failed",
                    "details": exc.errors(),
                }
            },
        )

    @app.exception_handler(OperationalError)
    async def operational_error_handler(_request: Request, exc: OperationalError) -> JSONResponse:
        logger.exception("Database operational error: %s", exc)
        return _database_unavailable_response()

    @app.exception_handler(InterfaceError)
    async def interface_error_handler(_request: Request, exc: InterfaceError) -> JSONResponse:
        logger.exception("Database interface error: %s", exc)
        return _database_unavailable_response()

    @app.exception_handler(SATimeoutError)
    async def pool_timeout_handler(_request: Request, exc: SATimeoutError) -> JSONResponse:
        logger.exception("Database pool timeout: %s", exc)
        return _database_unavailable_response()

    @app.exception_handler(DBAPIError)
    async def dbapi_error_handler(_request: Request, exc: DBAPIError) -> JSONResponse:
        if exc.connection_invalidated or isinstance(
            exc.orig,
            (OperationalError, InterfaceError),
        ):
            logger.exception("Database connection failure: %s", exc)
            return _database_unavailable_response()
        logger.exception("Unhandled database error: %s", exc)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"error": {"code": "internal_error", "message": "Internal server error"}},
        )

    @app.exception_handler(Exception)
    async def unhandled_error_handler(_request: Request, exc: Exception) -> JSONResponse:
        if isinstance(exc, DATABASE_FAILURES):
            logger.exception("Database unavailable: %s", exc)
            return _database_unavailable_response()
        logger.exception("Unhandled error: %s", exc)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"error": {"code": "internal_error", "message": "Internal server error"}},
        )
