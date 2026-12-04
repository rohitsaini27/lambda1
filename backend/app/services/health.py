"""Health-check logic, kept out of the route functions.

Routes decide HTTP details (paths and status codes). This module decides
how we ask the database whether it is reachable.
"""

import logging

from pymongo.asynchronous.database import AsyncDatabase
from pymongo.errors import PyMongoError

logger = logging.getLogger(__name__)


class DatabaseUnavailableError(Exception):
    """Raised when MongoDB does not answer a health check.

    This is a normal Python exception, not an HTTP error. The API layer
    catches it and responds with status 503.
    """


async def check_database_connection(database: AsyncDatabase) -> None:
    """Ping MongoDB. "ping" is a cheap command that only checks the connection.

    "raise ... from exc" keeps the original error attached. Python still has
    the full cause in the logs, and the caller sees our clearer error.
    """

    try:
        await database.command("ping")
    except PyMongoError as exc:
        logger.exception("MongoDB ping failed")
        raise DatabaseUnavailableError("Database is unavailable") from exc
