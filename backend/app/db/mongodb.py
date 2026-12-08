"""MongoDB connection using PyMongo's async client.

Async is useful here because a database call spends most of its time waiting
on the network. While this request waits, the server can work on other requests.
The "await" keyword marks those waiting points.

If .env has no connection string yet, startup skips the client. The rest of
the API still runs. Filling in the string later is enough; this file stays the same.
"""

import asyncio
import logging
from typing import Annotated

from fastapi import Depends
from pymongo import AsyncMongoClient
from pymongo.asynchronous.database import AsyncDatabase

from app.core.config import database_is_configured, get_settings

logger = logging.getLogger(__name__)

# Module-level state: one shared client per process (and per warm Lambda container).
# We also track the asyncio event loop it was created on so we safely recreate it
# if a serverless runtime or test runner swaps event loops.
_client: AsyncMongoClient | None = None
_client_loop: asyncio.AbstractEventLoop | None = None
_index_ensured: bool = False


class DatabaseNotConfiguredError(Exception):
    """Raised when code asks for MongoDB before .env has a connection string.

    This is a normal Python exception. The API layer turns it into HTTP 503.
    """


def _get_or_create_client() -> AsyncMongoClient:
    """Return the shared AsyncMongoClient, creating it lazily on first use.

    On AWS Lambda (where FastAPI lifespan is disabled), this lets the first
    request create the client and warm invocations reuse the connection pool.
    """

    global _client, _client_loop

    settings = get_settings()
    if not database_is_configured(settings):
        raise DatabaseNotConfiguredError(
            "Database is not configured. Add MONGODB_URI and DATABASE_NAME "
            "to backend/.env (or Lambda environment variables), then restart."
        )

    try:
        current_loop = asyncio.get_running_loop()
    except RuntimeError:
        current_loop = None

    needs_new_client = (
        _client is None
        or (current_loop is not None and _client_loop is not current_loop)
        or (_client_loop is not None and _client_loop.is_closed())
    )
    if needs_new_client:
        # serverSelectionTimeoutMS is how long a command waits for MongoDB, in milliseconds.
        # maxPoolSize keeps each Lambda container's connection count small on Atlas.
        _client = AsyncMongoClient(
            settings.mongodb_uri,
            serverSelectionTimeoutMS=5000,
            maxPoolSize=settings.mongodb_max_pool_size,
        )
        _client_loop = current_loop

    return _client


async def ensure_indexes() -> None:
    """Create the sparse unique index on tickets.reference once per process."""

    global _index_ensured

    settings = get_settings()
    if _index_ensured or not database_is_configured(settings):
        return

    client = _get_or_create_client()
    # Sparse so older complaints without a reference are left alone.
    # Unique so two customers never share a number like CS-K7M4P2.
    await client[settings.database_name]["tickets"].create_index(
        "reference",
        unique=True,
        sparse=True,
        name="reference_unique",
    )
    _index_ensured = True


async def connect_to_database() -> None:
    """Create the MongoDB client and ensure indexes during local Uvicorn startup.

    On AWS Lambda, Mangum runs with lifespan='off', so this hook is skipped
    and _get_or_create_client() initializes the client lazily instead.
    """

    settings = get_settings()
    if not database_is_configured(settings):
        logger.warning(
            "MongoDB is not configured. The API is running without a database. "
            "Set MONGODB_URI and DATABASE_NAME in backend/.env, then restart."
        )
        return

    _get_or_create_client()
    await ensure_indexes()


async def close_database_connection() -> None:
    """Close the client during application shutdown so sockets are released."""

    global _client, _client_loop, _index_ensured

    if _client is not None:
        await _client.close()
        _client = None
        _client_loop = None
        _index_ensured = False


def get_database() -> AsyncDatabase:
    """Return the configured database from the shared client.

    A route should not build its own client. It asks for the database through
    this function, or through the DatabaseDep dependency below.
    """

    client = _get_or_create_client()
    settings = get_settings()
    return client[settings.database_name]


def get_database_dependency() -> AsyncDatabase:
    """FastAPI dependency wrapper around get_database().

    Depends() tells FastAPI to call this function and pass the result into a route.
    """

    return get_database()


# Annotated stores the dependency on the type itself, so routes can write:
#     database: DatabaseDep
# instead of repeating Depends(...) on every endpoint.
DatabaseDep = Annotated[AsyncDatabase, Depends(get_database_dependency)]
