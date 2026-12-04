"""MongoDB connection using PyMongo's async client.

Async is useful here because a database call spends most of its time waiting
on the network. While this request waits, the server can work on other requests.
The "await" keyword marks those waiting points.

If .env has no connection string yet, startup skips the client. The rest of
the API still runs. Filling in the string later is enough; this file stays the same.
"""

import logging
from typing import Annotated

from fastapi import Depends
from pymongo import AsyncMongoClient
from pymongo.asynchronous.database import AsyncDatabase

from app.core.config import database_is_configured, get_settings

logger = logging.getLogger(__name__)

# Module-level state: one shared client for the whole process.
# None means MongoDB is not configured, or connect_to_database() has not finished.
_client: AsyncMongoClient | None = None


class DatabaseNotConfiguredError(Exception):
    """Raised when code asks for MongoDB before .env has a connection string.

    This is a normal Python exception. The API layer turns it into HTTP 503.
    """


async def connect_to_database() -> None:
    """Create the MongoDB client during application startup, when settings exist.

    Creating the client prepares the connection settings. PyMongo opens the
    actual network connection on the first database operation, such as a ping.
    """

    global _client

    settings = get_settings()
    if not database_is_configured(settings):
        logger.warning(
            "MongoDB is not configured. The API is running without a database. "
            "Set MONGODB_URI and DATABASE_NAME in backend/.env, then restart."
        )
        return

    # serverSelectionTimeoutMS is how long a command waits for MongoDB, in milliseconds.
    # Five seconds is enough to notice a bad address without hanging /health/db for half a minute.
    _client = AsyncMongoClient(
        settings.mongodb_uri,
        serverSelectionTimeoutMS=5000,
    )
    # Sparse so older complaints without a reference are left alone.
    # Unique so two customers never share a number like CS-K7M4P2.
    await _client[settings.database_name]["tickets"].create_index(
        "reference",
        unique=True,
        sparse=True,
        name="reference_unique",
    )


async def close_database_connection() -> None:
    """Close the client during application shutdown so sockets are released."""

    global _client

    if _client is not None:
        await _client.close()
        _client = None


def get_database() -> AsyncDatabase:
    """Return the configured database from the shared client.

    A route should not build its own client. It asks for the database through
    this function, or through the DatabaseDep dependency below.
    """

    if _client is None:
        if not database_is_configured(get_settings()):
            raise DatabaseNotConfiguredError(
                "Database is not configured. Add MONGODB_URI and DATABASE_NAME "
                "to backend/.env, then restart the server."
            )
        raise RuntimeError("Database client is not ready. Startup has not finished.")

    settings = get_settings()
    return _client[settings.database_name]


def get_database_dependency() -> AsyncDatabase:
    """FastAPI dependency wrapper around get_database().

    Depends() tells FastAPI to call this function and pass the result into a route.
    """

    return get_database()


# Annotated stores the dependency on the type itself, so routes can write:
#     database: DatabaseDep
# instead of repeating Depends(...) on every endpoint.
DatabaseDep = Annotated[AsyncDatabase, Depends(get_database_dependency)]
