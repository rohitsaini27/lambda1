"""HTTP routes for health checks.

These functions stay thin: they call a service and return a schema.
"""

from fastapi import APIRouter

from app.core.config import database_is_configured, get_settings
from app.db.mongodb import get_database
from app.schemas.health import DatabaseHealthResponse, HealthResponse
from app.services.health import check_database_connection

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    """Confirm the API process is running. This does not contact the database."""

    return HealthResponse(status="ok")


@router.get("/health/db", response_model=DatabaseHealthResponse)
async def database_health() -> DatabaseHealthResponse:
    """Ping MongoDB when a connection string is configured.

    DatabaseDep is not used here. FastAPI runs a dependency before the function
    body, so it cannot be skipped while .env is still empty. Ticket routes call
    get_database() only when they are about to use MongoDB.
    """

    if not database_is_configured(get_settings()):
        return DatabaseHealthResponse(status="skipped", database="not_configured")

    await check_database_connection(get_database())
    return DatabaseHealthResponse(status="ok", database="connected")
