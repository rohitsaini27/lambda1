"""HTTP routes for support tickets.

Each function takes the request, calls the ticket service, and returns a schema.
The service asks for the database when it is ready to use it.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response

from app.core.access import require_agent
from app.schemas.ticket import (
    CustomerTicketView,
    TicketApproval,
    TicketAssign,
    TicketCreate,
    TicketLookup,
    TicketNote,
    TicketResponse,
    TicketUpdate,
)
from app.services import tickets as ticket_service

router = APIRouter(prefix="/tickets", tags=["tickets"])

# ge and le are the smallest and largest values FastAPI will accept.
LimitQuery = Annotated[int, Query(ge=1, le=100, description="Maximum number of tickets to return.")]


@router.post("", status_code=201, response_model=TicketResponse)
async def create_ticket(ticket: TicketCreate) -> TicketResponse:
    """Store a new complaint. Groq analysis runs when GROQ_API_KEY is set."""

    return await ticket_service.create_ticket(ticket)


@router.post("/lookup", response_model=CustomerTicketView)
async def lookup_ticket(lookup: TicketLookup) -> CustomerTicketView:
    """Let a customer see their own complaint. The email must match the one they used."""

    return await ticket_service.lookup_ticket(lookup)


@router.post("/{ticket_id}/analyze", response_model=TicketResponse, dependencies=[Depends(require_agent)])
async def analyze_ticket(ticket_id: str) -> TicketResponse:
    """Ask Groq to read this complaint again."""

    return await ticket_service.analyze_ticket(ticket_id)


@router.post("/{ticket_id}/assign", response_model=TicketResponse, dependencies=[Depends(require_agent)])
async def assign_ticket(ticket_id: str, assignment: TicketAssign) -> TicketResponse:
    """Give this complaint to one agent."""

    return await ticket_service.assign_ticket(ticket_id, assignment)


@router.post("/{ticket_id}/note", response_model=TicketResponse, dependencies=[Depends(require_agent)])
async def save_note(ticket_id: str, note: TicketNote) -> TicketResponse:
    """Save a note the customer cannot see."""

    return await ticket_service.save_note(ticket_id, note)


@router.post("/{ticket_id}/approve", response_model=TicketResponse, dependencies=[Depends(require_agent)])
async def approve_ticket(ticket_id: str, approval: TicketApproval) -> TicketResponse:
    """Save the reply the customer will see and mark the complaint resolved."""

    return await ticket_service.approve_ticket(ticket_id, approval)


@router.get("", response_model=list[TicketResponse], dependencies=[Depends(require_agent)])
async def list_tickets(limit: LimitQuery = 50, removed: bool = False) -> list[TicketResponse]:
    """List the live queue, or the soft-deleted complaints when removed is true."""

    return await ticket_service.list_tickets(limit, removed=removed)


@router.post("/{ticket_id}/hide", response_model=TicketResponse, dependencies=[Depends(require_agent)])
async def hide_ticket(ticket_id: str) -> TicketResponse:
    """Soft delete. The complaint leaves the queue and stays in the database."""

    return await ticket_service.hide_ticket(ticket_id)


@router.post("/{ticket_id}/restore", response_model=TicketResponse, dependencies=[Depends(require_agent)])
async def restore_ticket(ticket_id: str) -> TicketResponse:
    """Put a soft-deleted complaint back on the queue."""

    return await ticket_service.restore_ticket(ticket_id)


@router.get("/{ticket_id}", response_model=TicketResponse, dependencies=[Depends(require_agent)])
async def get_ticket(ticket_id: str) -> TicketResponse:
    """Return one complaint by its id."""

    return await ticket_service.get_ticket(ticket_id)


@router.patch("/{ticket_id}", response_model=TicketResponse, dependencies=[Depends(require_agent)])
async def update_ticket(ticket_id: str, ticket: TicketUpdate) -> TicketResponse:
    """Change name, email, message, or status. Omitted fields stay as they are."""

    return await ticket_service.update_ticket(ticket_id, ticket)


@router.delete("/{ticket_id}", status_code=204, dependencies=[Depends(require_agent)])
async def delete_ticket(ticket_id: str) -> Response:
    """Hard delete. 204 means the complaint is gone from the database."""

    await ticket_service.delete_ticket(ticket_id)
    return Response(status_code=204)
