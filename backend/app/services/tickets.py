"""Ticket create, read, update, and delete.

Routes choose the HTTP path and status code. This module talks to MongoDB.
"""

import asyncio
import logging
from datetime import datetime, timezone
from typing import Any

from bson import ObjectId
from bson.errors import InvalidId
from pymongo import DESCENDING, ReturnDocument
from pymongo.errors import DuplicateKeyError, PyMongoError

from app.core.config import get_settings, groq_is_configured
from app.db.mongodb import get_database
from app.models.ticket import new_ticket_document
from app.schemas.ticket import (
    CustomerTicketView,
    TicketActivity,
    TicketApproval,
    TicketAssign,
    TicketCreate,
    TicketLookup,
    TicketNote,
    TicketResponse,
    TicketUpdate,
)
from app.services.automation import handling_path
from app.services.groq import GroqAnalysisError, GroqNotConfiguredError, request_analysis
from app.services.mail import notify_reply_approved
# n8n is temporarily disabled. The module is kept. Do not import the webhook caller.
# from app.services.n8n import notify_ticket_created
from app.services.health import DatabaseUnavailableError

logger = logging.getLogger(__name__)

# A collection is a named group of documents. "tickets" is that name.
TICKETS_COLLECTION = "tickets"


class InvalidTicketIdError(Exception):
    """Raised when the id in the URL is not a MongoDB ObjectId."""


class TicketConflictError(Exception):
    """Raised when another agent already owns the complaint."""


class TicketNotFoundError(Exception):
    """Raised when no document has the requested id."""


class EmptyTicketUpdateError(Exception):
    """Raised when PATCH is sent with no fields to change."""


def parse_ticket_id(ticket_id: str) -> ObjectId:
    """Turn the URL id into the type MongoDB stores.

    ObjectId is a 12-byte id. Clients send it as a 24-character hex string.
    "raise ... from exc" keeps the original parse error attached for the logs.
    """

    try:
        return ObjectId(ticket_id)
    except InvalidId as exc:
        raise InvalidTicketIdError("Ticket id must be a 24-character MongoDB id.") from exc


def as_utc(value: datetime) -> datetime:
    """Attach UTC when MongoDB returns a datetime with no timezone.

    A new ticket is saved with a UTC timezone. A later read can come back
    without one. Without this, the browser would treat that clock time as local.
    """

    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


def to_ticket_response(document: dict[str, Any]) -> TicketResponse:
    """Copy a MongoDB document into the response model.

    The stored key is _id. The API calls it id, which is normal JSON.
    """

    return TicketResponse(
        id=str(document["_id"]),
        reference=document.get("reference"),
        customer_name=document["customer_name"],
        customer_email=document["customer_email"],
        message=document["message"],
        status=document["status"],
        created_at=as_utc(document["created_at"]),
        category=document.get("category"),
        priority=document.get("priority"),
        sentiment=document.get("sentiment"),
        suggested_reply=document.get("suggested_reply"),
        analysis_status=document.get("analysis_status", "skipped"),
        automation_result=document.get("automation_result"),
        approved_reply=document.get("approved_reply"),
        approved_at=as_utc(document["approved_at"]) if document.get("approved_at") is not None else None,
        agent_name=document.get("agent_name"),
        assignee=document.get("assignee"),
        internal_note=document.get("internal_note"),
        activity=to_activity(document.get("activity")),
        deleted_at=as_utc(document["deleted_at"]) if document.get("deleted_at") is not None else None,
    )


def to_activity(raw: object) -> list[TicketActivity]:
    """Turn stored activity dicts into response models. A missing list means no record yet."""

    if not isinstance(raw, list):
        return []
    items: list[TicketActivity] = []
    for entry in raw:
        if not isinstance(entry, dict) or not isinstance(entry.get("at"), datetime):
            continue
        items.append(
            TicketActivity(
                agent_name=str(entry.get("agent_name", "")),
                action=str(entry.get("action", "")),
                detail=str(entry.get("detail", "")),
                at=as_utc(entry["at"]),
            )
        )
    return items


def activity_entry(agent_name: str, action: str, detail: str) -> dict[str, str | datetime]:
    """One handling record. at is UTC so every desk shows the same moment."""

    return {
        "agent_name": agent_name,
        "action": action,
        "detail": detail,
        "at": datetime.now(timezone.utc),
    }


def queue_sort_key(document: dict[str, Any]) -> tuple[int, int, float]:
    """Unanswered complaints come first. Inside those, High and the oldest wait come first."""

    created = document.get("created_at")
    stamp = created.timestamp() if isinstance(created, datetime) else 0.0
    rank = {"High": 0, "Medium": 1, "Low": 2}.get(document.get("priority"), 3)
    unanswered = 0 if document.get("status") != "resolved" else 1
    age = stamp if unanswered == 0 else -stamp
    return (unanswered, rank, age)


async def await_database(operation):
    """Await one driver call. A network or server error becomes HTTP 503 later.

    The argument is a coroutine, the object returned by an async function
    before it is awaited. Awaiting it here runs the database call.
    """

    try:
        return await operation
    except PyMongoError as exc:
        logger.exception("Ticket database operation failed")
        raise DatabaseUnavailableError("Database is unavailable") from exc


async def store_analysis(document: dict[str, Any], fields: dict[str, str]) -> dict[str, Any]:
    """Write analysis fields onto an existing ticket and return the new document."""

    updated = await await_database(
        get_database()[TICKETS_COLLECTION].find_one_and_update(
            {"_id": document["_id"]},
            {"$set": fields},
            return_document=ReturnDocument.AFTER,
        )
    )
    if updated is None:
        raise TicketNotFoundError("Ticket not found")
    return updated


async def record_priority_path(document: dict[str, Any]) -> dict[str, Any]:
    """Save the path n8n used to choose. Skips the write when analysis is not ready."""

    if document.get("analysis_status") != "completed":
        return document
    path = handling_path(document.get("priority"))
    if path is None:
        return document
    logger.info("priority path %s for ticket %s", path, document.get("_id"))
    return await store_analysis(document, {"automation_result": path})


async def analyze_document(document: dict[str, Any], *, required: bool) -> dict[str, Any]:
    """Fill category, priority, sentiment, and suggested_reply when Groq is configured.

    required=False is used while saving a new ticket: a Groq failure still keeps the ticket.
    required=True is used by the Analyze button: the caller hears about the failure.
    asyncio.to_thread runs the blocking Groq call off the event loop.
    """

    settings = get_settings()
    if not groq_is_configured(settings):
        if required:
            raise GroqNotConfiguredError(
                "Groq is not configured. Add GROQ_API_KEY to backend/.env and restart the server."
            )
        return document

    try:
        analysis = await asyncio.to_thread(
            request_analysis,
            settings.groq_api_key,
            settings.groq_model,
            document["message"],
            settings.groq_timeout_seconds,
        )
    except GroqAnalysisError:
        logger.exception("Complaint analysis failed")
        document = await store_analysis(document, {"analysis_status": "failed"})
        if required:
            raise
        return document

    fields: dict[str, str] = {
        "category": analysis.category,
        "priority": analysis.priority,
        "sentiment": analysis.sentiment,
        "suggested_reply": analysis.suggested_reply,
        "analysis_status": "completed",
    }
    # Analysis means an agent should look at it. Leave resolved tickets resolved.
    if document.get("status") == "open":
        fields["status"] = "in_progress"
    return await store_analysis(document, fields)


async def create_ticket(ticket: TicketCreate) -> TicketResponse:
    """Insert one complaint and return it, including the new id.

    get_database() is called here, after the route has accepted the JSON.
    A bad request is reported even when MongoDB is not configured yet.
    """

    document: dict[str, Any] | None = None
    result = None
    for _ in range(5):
        candidate = new_ticket_document(
            customer_name=ticket.customer_name,
            customer_email=ticket.customer_email,
            message=ticket.message,
        )
        try:
            # insert_one returns an object with inserted_id. It does not return the document.
            result = await get_database()[TICKETS_COLLECTION].insert_one(candidate)
        except DuplicateKeyError:
            # Another complaint already uses this CS- number. Try a new one.
            continue
        except PyMongoError as exc:
            logger.exception("Ticket database operation failed")
            raise DatabaseUnavailableError("Database is unavailable") from exc
        document = candidate
        break
    if document is None or result is None:
        raise DatabaseUnavailableError("Could not assign a complaint number. Try again.")
    document["_id"] = result.inserted_id
    document = await analyze_document(document, required=False)
    # n8n is temporarily disabled. The webhook call is preserved here and is not run.
    # Priority routing now happens in record_priority_path.
    # await notify_ticket_created(document)
    document = await record_priority_path(document)
    return to_ticket_response(document)


async def list_tickets(limit: int, *, removed: bool = False) -> list[TicketResponse]:
    """Return the queue with High priority first.

    removed=False is the live queue. removed=True is the soft-deleted list.
    A missing deleted_at counts as still in the queue.
    MongoDB cannot sort High/Medium/Low as words in that order, so we load up to
    100 tickets and sort them in Python. Unanalyzed tickets stay at the bottom.
    """

    scan = 100
    query: dict[str, Any] = {"deleted_at": {"$ne": None}} if removed else {"deleted_at": None}
    cursor = get_database()[TICKETS_COLLECTION].find(query).sort("created_at", DESCENDING).limit(scan)
    documents = await await_database(cursor.to_list(length=scan))
    documents.sort(key=queue_sort_key)
    return [to_ticket_response(document) for document in documents[:limit]]


async def get_ticket(ticket_id: str) -> TicketResponse:
    """Return one ticket, or raise TicketNotFoundError."""

    object_id = parse_ticket_id(ticket_id)
    document = await await_database(get_database()[TICKETS_COLLECTION].find_one({"_id": object_id}))
    if document is None:
        raise TicketNotFoundError("Ticket not found")
    return to_ticket_response(document)


async def update_ticket(ticket_id: str, ticket: TicketUpdate) -> TicketResponse:
    """Change only the fields present in the PATCH body.

    exclude_unset drops fields the client did not send.
    exclude_none drops JSON null, so null does not erase a stored value.
    $set updates those keys and leaves the rest of the document alone.
    The id is checked before get_database(), so a bad id does not require MongoDB.
    """

    object_id = parse_ticket_id(ticket_id)
    changes = ticket.model_dump(exclude_unset=True, exclude_none=True)
    actor = changes.pop("agent_name", None)
    if not changes:
        raise EmptyTicketUpdateError("Send at least one field to change.")

    update: dict[str, Any] = {"$set": changes}
    if "status" in changes and actor:
        update["$push"] = {"activity": activity_entry(str(actor), "status", str(changes["status"]))}

    # AFTER asks MongoDB to return the document after the update.
    document = await await_database(
        get_database()[TICKETS_COLLECTION].find_one_and_update(
            {"_id": object_id},
            update,
            return_document=ReturnDocument.AFTER,
        )
    )
    if document is None:
        raise TicketNotFoundError("Ticket not found")
    return to_ticket_response(document)


async def analyze_ticket(ticket_id: str) -> TicketResponse:
    """Run Groq on a complaint that is already stored."""

    object_id = parse_ticket_id(ticket_id)
    document = await await_database(get_database()[TICKETS_COLLECTION].find_one({"_id": object_id}))
    if document is None:
        raise TicketNotFoundError("Ticket not found")
    document = await analyze_document(document, required=True)
    return to_ticket_response(document)


async def approve_ticket(ticket_id: str, approval: TicketApproval) -> TicketResponse:
    """Save the reply the customer will see and mark the complaint resolved."""

    object_id = parse_ticket_id(ticket_id)
    document = await await_database(
        get_database()[TICKETS_COLLECTION].find_one_and_update(
            {"_id": object_id},
            {
                "$set": {
                    "approved_reply": approval.reply,
                    "agent_name": approval.agent_name,
                    "approved_at": datetime.now(timezone.utc),
                    "status": "resolved",
                },
                "$push": {"activity": activity_entry(approval.agent_name, "approved", "Reply saved for the customer")},
            },
            return_document=ReturnDocument.AFTER,
        )
    )
    if document is None:
        raise TicketNotFoundError("Ticket not found")
    # The reply is already stored. A mail failure does not undo the approval.
    await notify_reply_approved(document)
    return to_ticket_response(document)


async def lookup_ticket(lookup: TicketLookup) -> CustomerTicketView:
    """Return one complaint for this number.

    Email is optional. If the customer typed one, it still has to match.
    A wrong email gets the same 'not found' as a missing number.
    """

    query: dict[str, Any] = {"reference": lookup.reference}
    # Complaints saved before short numbers existed are still found by the old id.
    if len(lookup.reference) == 24 and ObjectId.is_valid(lookup.reference):
        query = {"$or": [{"reference": lookup.reference}, {"_id": ObjectId(lookup.reference)}]}

    document = await await_database(get_database()[TICKETS_COLLECTION].find_one(query))
    if document is None:
        raise TicketNotFoundError("Complaint not found")
    stored_email = str(document.get("customer_email", "")).lower()
    if lookup.customer_email and stored_email != lookup.customer_email.lower():
        raise TicketNotFoundError("Complaint not found")

    approved_at = document.get("approved_at")
    return CustomerTicketView(
        id=str(document["_id"]),
        reference=document.get("reference"),
        message=document["message"],
        status=document["status"],
        created_at=as_utc(document["created_at"]),
        approved_reply=document.get("approved_reply"),
        approved_at=as_utc(approved_at) if approved_at is not None else None,
        agent_name=document.get("agent_name"),
        removed=document.get("deleted_at") is not None,
    )


async def assign_ticket(ticket_id: str, assignment: TicketAssign) -> TicketResponse:
    """Give the complaint to one agent. A different agent is refused."""

    object_id = parse_ticket_id(ticket_id)
    current = await await_database(get_database()[TICKETS_COLLECTION].find_one({"_id": object_id}))
    if current is None:
        raise TicketNotFoundError("Ticket not found")
    owner = str(current.get("assignee") or "")
    if owner and owner.lower() != assignment.agent_name.lower():
        raise TicketConflictError(f"Already assigned to {owner}.")

    document = await await_database(
        get_database()[TICKETS_COLLECTION].find_one_and_update(
            {"_id": object_id},
            {
                "$set": {"assignee": assignment.agent_name},
                "$push": {"activity": activity_entry(assignment.agent_name, "assigned", assignment.agent_name)},
            },
            return_document=ReturnDocument.AFTER,
        )
    )
    if document is None:
        raise TicketNotFoundError("Ticket not found")
    return to_ticket_response(document)


async def save_note(ticket_id: str, note: TicketNote) -> TicketResponse:
    """Store a note the customer cannot see, and record who wrote it."""

    object_id = parse_ticket_id(ticket_id)
    document = await await_database(
        get_database()[TICKETS_COLLECTION].find_one_and_update(
            {"_id": object_id},
            {
                "$set": {"internal_note": note.note},
                "$push": {"activity": activity_entry(note.agent_name, "note", note.note)},
            },
            return_document=ReturnDocument.AFTER,
        )
    )
    if document is None:
        raise TicketNotFoundError("Ticket not found")
    return to_ticket_response(document)


async def hide_ticket(ticket_id: str) -> TicketResponse:
    """Soft delete. The complaint leaves the queue, but the document stays."""

    object_id = parse_ticket_id(ticket_id)
    document = await await_database(
        get_database()[TICKETS_COLLECTION].find_one_and_update(
            {"_id": object_id},
            {"$set": {"deleted_at": datetime.now(timezone.utc)}},
            return_document=ReturnDocument.AFTER,
        )
    )
    if document is None:
        raise TicketNotFoundError("Ticket not found")
    return to_ticket_response(document)


async def restore_ticket(ticket_id: str) -> TicketResponse:
    """Put a soft-deleted complaint back on the queue."""

    object_id = parse_ticket_id(ticket_id)
    document = await await_database(
        get_database()[TICKETS_COLLECTION].find_one_and_update(
            {"_id": object_id},
            {"$unset": {"deleted_at": ""}},
            return_document=ReturnDocument.AFTER,
        )
    )
    if document is None:
        raise TicketNotFoundError("Ticket not found")
    return to_ticket_response(document)


async def delete_ticket(ticket_id: str) -> None:
    """Hard delete. The document is removed from the database."""

    object_id = parse_ticket_id(ticket_id)
    result = await await_database(get_database()[TICKETS_COLLECTION].delete_one({"_id": object_id}))
    if result.deleted_count == 0:
        raise TicketNotFoundError("Ticket not found")
