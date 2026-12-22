from fastapi import APIRouter, Response, status
from sqlalchemy import text

from api.v1.schemas.health import HealthResponse, ReadyResponse
from config import get_settings
from db.session import get_session_factory
from utils.logging import get_logger

router = APIRouter(tags=["health"])
logger = get_logger(__name__)


@router.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    settings = get_settings()
    return HealthResponse(
        status="ok",
        service=settings.app_name,
        environment=settings.app_env,
    )


@router.get("/health/ready", response_model=ReadyResponse)
async def ready(response: Response) -> ReadyResponse:
    database_ok = False
    try:
        async with get_session_factory()() as session:
            await session.execute(text("SELECT 1"))
        database_ok = True
    except Exception:
        logger.exception("Database readiness check failed")

    if not database_ok:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return ReadyResponse(status="degraded", database=False)

    return ReadyResponse(status="ok", database=True)
