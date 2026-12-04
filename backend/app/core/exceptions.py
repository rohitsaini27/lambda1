"""Turn Python exceptions into clear HTTP responses.

Routes should not hide errors. These handlers log the real cause for you
and send the client a short, safe message.
"""

import logging

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.core.access import AgentAccessError
from app.db.mongodb import DatabaseNotConfiguredError
from app.services.groq import GroqAnalysisError, GroqNotConfiguredError
from app.services.health import DatabaseUnavailableError
from app.services.tickets import (
    EmptyTicketUpdateError,
    InvalidTicketIdError,
    TicketConflictError,
    TicketNotFoundError,
)

logger = logging.getLogger(__name__)


def register_exception_handlers(app: FastAPI) -> None:
    """Attach handlers to the app. FastAPI calls the matching one when an error escapes a route."""

    @app.exception_handler(AgentAccessError)
    async def agent_access_handler(request: Request, exc: AgentAccessError) -> JSONResponse:
        logger.warning("Agent access denied on %s %s", request.method, request.url.path)
        return JSONResponse(status_code=exc.status_code, content={"detail": str(exc)})

    @app.exception_handler(GroqNotConfiguredError)
    async def groq_not_configured_handler(
        request: Request, exc: GroqNotConfiguredError
    ) -> JSONResponse:
        logger.warning("Groq not configured on %s %s", request.method, request.url.path)
        return JSONResponse(status_code=503, content={"detail": str(exc)})

    @app.exception_handler(GroqAnalysisError)
    async def groq_analysis_handler(request: Request, exc: GroqAnalysisError) -> JSONResponse:
        # 502 means this API is up, but Groq did not return a usable answer.
        logger.error("Groq analysis failed on %s %s", request.method, request.url.path)
        return JSONResponse(status_code=502, content={"detail": str(exc)})

    @app.exception_handler(DatabaseNotConfiguredError)
    async def database_not_configured_handler(
        request: Request, exc: DatabaseNotConfiguredError
    ) -> JSONResponse:
        # Expected while .env is still empty. Warn, and do not print a traceback.
        logger.warning("Database not configured on %s %s", request.method, request.url.path)
        return JSONResponse(status_code=503, content={"detail": str(exc)})

    @app.exception_handler(DatabaseUnavailableError)
    async def database_unavailable_handler(
        request: Request, exc: DatabaseUnavailableError
    ) -> JSONResponse:
        # 503 means "the server is up, but a dependency it needs is not."
        logger.error("Database unavailable on %s %s", request.method, request.url.path)
        return JSONResponse(status_code=503, content={"detail": str(exc)})

    @app.exception_handler(InvalidTicketIdError)
    async def invalid_ticket_id_handler(
        request: Request, exc: InvalidTicketIdError
    ) -> JSONResponse:
        # 400 means the client sent a bad id, not that the server failed.
        return JSONResponse(status_code=400, content={"detail": str(exc)})

    @app.exception_handler(TicketConflictError)
    async def ticket_conflict_handler(request: Request, exc: TicketConflictError) -> JSONResponse:
        # 409 means the complaint already belongs to another agent.
        return JSONResponse(status_code=409, content={"detail": str(exc)})

    @app.exception_handler(TicketNotFoundError)
    async def ticket_not_found_handler(request: Request, exc: TicketNotFoundError) -> JSONResponse:
        # 404 means the id was valid, but no ticket uses it.
        return JSONResponse(status_code=404, content={"detail": str(exc)})

    @app.exception_handler(EmptyTicketUpdateError)
    async def empty_ticket_update_handler(
        request: Request, exc: EmptyTicketUpdateError
    ) -> JSONResponse:
        # 422 means the JSON was readable, but it did not contain a usable change.
        return JSONResponse(status_code=422, content={"detail": str(exc)})

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        # Pydantic produces this when incoming data does not match a schema.
        # errors() can contain exception objects. jsonable_encoder turns them into plain JSON.
        return JSONResponse(
            status_code=422,
            content={
                "detail": "Request validation failed",
                "errors": jsonable_encoder(exc.errors()),
            },
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        # HTTPException is more specific, so FastAPI still uses its own handler for those.
        # logger.exception records the traceback. The client does not receive it.
        logger.exception("Unhandled error on %s %s", request.method, request.url.path)
        return JSONResponse(status_code=500, content={"detail": "Internal server error"})
