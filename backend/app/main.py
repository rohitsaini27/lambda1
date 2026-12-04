"""FastAPI application entry point.

Run it from the backend folder:

    uvicorn app.main:app --reload
"""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes.health import router as health_router
from app.api.routes.tickets import router as ticket_router
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.db.mongodb import close_database_connection, connect_to_database

# basicConfig sets a simple log format for the whole process. Call it once, here.
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown hook.

    Code before "yield" runs once when the server starts.
    Code after "yield" runs once when the server stops.
    async with is how Python writes this "do this, pause, then clean up" pattern.
    """

    logger.info("Starting %s", get_settings().app_name)
    await connect_to_database()
    yield
    logger.info("Stopping application")
    await close_database_connection()


def create_app() -> FastAPI:
    """Build the FastAPI app. A function makes the setup easy to follow and to reuse."""

    settings = get_settings()
    app = FastAPI(title=settings.app_name, lifespan=lifespan)

    # CORS lets the React app on port 5173 call this API from the browser.
    # allow_credentials works only with an explicit origin, not with "*".
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(app)
    app.include_router(health_router)
    app.include_router(ticket_router)
    return app


app = create_app()
