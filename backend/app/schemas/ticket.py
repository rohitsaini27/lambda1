"""JSON shapes for the ticket endpoints.

A Pydantic model describes one request or response. FastAPI rejects JSON
that does not match, and shows these models on the /docs page.
"""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

# Literal means the value must be one of these exact strings.
TicketStatus = Literal["open", "in_progress", "resolved"]
AnalysisStatus = Literal["completed", "skipped", "failed"]
ComplaintCategory = Literal["Payment", "Account", "Technical", "Billing", "General"]
ComplaintPriority = Literal["Low", "Medium", "High"]
ComplaintSentiment = Literal["Positive", "Neutral", "Negative"]


def match_choice(value: object, choices: tuple[str, ...]) -> str:
    """Accept a choice even if the model changes the letter case."""

    if not isinstance(value, str):
        raise ValueError("expected text")
    lookup = {choice.lower(): choice for choice in choices}
    found = lookup.get(value.strip().lower())
    if found is None:
        raise ValueError("value is not allowed")
    return found


def normalize_email(value: str) -> str:
    """Accept a simple email without adding another package.

    This is not a full email check. It only blocks blank values and values
    that have no name or no domain.
    """

    cleaned = value.strip()
    if "@" not in cleaned or cleaned.startswith("@") or cleaned.endswith("@"):
        raise ValueError("Enter an email like customer@example.com")
    return cleaned


def normalize_text(value: str) -> str:
    """Remove surrounding spaces. A value that is only spaces is rejected."""

    cleaned = value.strip()
    if not cleaned:
        raise ValueError("This field cannot be blank")
    return cleaned


class TicketCreate(BaseModel):
    """Body for POST /tickets. Status is not accepted: a new ticket starts as open."""

    customer_name: str = Field(min_length=1, max_length=100)
    customer_email: str = Field(min_length=3, max_length=200)
    message: str = Field(min_length=1, max_length=5000)

    @field_validator("customer_name", "message")
    @classmethod
    def text_must_not_be_blank(cls, value: str) -> str:
        return normalize_text(value)

    @field_validator("customer_email")
    @classmethod
    def email_must_have_a_domain(cls, value: str) -> str:
        return normalize_email(value)


class TicketUpdate(BaseModel):
    """Body for PATCH /tickets/{id}. Send only the fields you want to change."""

    customer_name: str | None = Field(default=None, min_length=1, max_length=100)
    customer_email: str | None = Field(default=None, min_length=3, max_length=200)
    message: str | None = Field(default=None, min_length=1, max_length=5000)
    status: TicketStatus | None = None
    # Not stored as its own field. Used only to sign the status-change record.
    agent_name: str | None = Field(default=None, min_length=1, max_length=120)

    @field_validator("customer_name", "message", "agent_name")
    @classmethod
    def text_must_not_be_blank(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return normalize_text(value)

    @field_validator("customer_email")
    @classmethod
    def email_must_have_a_domain(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return normalize_email(value)


class ComplaintAnalysis(BaseModel):
    """The four fields Groq must return for one complaint."""

    category: ComplaintCategory
    priority: ComplaintPriority
    sentiment: ComplaintSentiment
    suggested_reply: str = Field(min_length=1, max_length=2000)

    @field_validator("category", mode="before")
    @classmethod
    def clean_category(cls, value: object) -> str:
        return match_choice(value, ("Payment", "Account", "Technical", "Billing", "General"))

    @field_validator("priority", mode="before")
    @classmethod
    def clean_priority(cls, value: object) -> str:
        return match_choice(value, ("Low", "Medium", "High"))

    @field_validator("sentiment", mode="before")
    @classmethod
    def clean_sentiment(cls, value: object) -> str:
        return match_choice(value, ("Positive", "Neutral", "Negative"))

    @field_validator("suggested_reply")
    @classmethod
    def reply_must_not_be_blank(cls, value: str) -> str:
        return normalize_text(value)


class TicketResponse(BaseModel):
    """One ticket as the API returns it. id is the string form of MongoDB's _id.

    Analysis fields stay empty until Groq has read the complaint.
    """

    id: str
    reference: str | None = None
    customer_name: str
    customer_email: str
    message: str
    status: TicketStatus
    created_at: datetime
    category: str | None = None
    priority: str | None = None
    sentiment: str | None = None
    suggested_reply: str | None = None
    analysis_status: AnalysisStatus = "skipped"
    # Set by FastAPI after analysis. "HIGH priority" or "normal priority". Replaces the n8n IF node.
    automation_result: str | None = None
    approved_reply: str | None = None
    approved_at: datetime | None = None
    agent_name: str | None = None
    assignee: str | None = None
    internal_note: str | None = None
    activity: list["TicketActivity"] = Field(default_factory=list)
    # Set when an agent removes the complaint from the queue. The document is still stored.
    deleted_at: datetime | None = None


class TicketActivity(BaseModel):
    """One line in the handling record. The customer never receives this list."""

    agent_name: str
    action: str
    detail: str
    at: datetime


class TicketAssign(BaseModel):
    """The agent who is taking this complaint. A second agent cannot take it."""

    agent_name: str = Field(min_length=1, max_length=120)

    @field_validator("agent_name")
    @classmethod
    def name_must_not_be_blank(cls, value: str) -> str:
        return normalize_text(value)


class TicketNote(BaseModel):
    """A note only the agent desk can see."""

    agent_name: str = Field(min_length=1, max_length=120)
    note: str = Field(min_length=1, max_length=2000)

    @field_validator("agent_name", "note")
    @classmethod
    def text_must_not_be_blank(cls, value: str) -> str:
        return normalize_text(value)


class TicketApproval(BaseModel):
    """The reply an agent is willing to show the customer."""

    agent_name: str = Field(min_length=1, max_length=120)
    reply: str = Field(min_length=1, max_length=2000)

    @field_validator("agent_name", "reply")
    @classmethod
    def must_not_be_blank(cls, value: str) -> str:
        return normalize_text(value)


class TicketLookup(BaseModel):
    """What a customer types to check a complaint. The number is enough. Email is optional."""

    reference: str = Field(min_length=1, max_length=100)
    customer_email: str | None = Field(default=None, max_length=254)

    @field_validator("reference")
    @classmethod
    def reference_is_easy_to_match(cls, value: str) -> str:
        return value.replace(" ", "").strip().upper()

    @field_validator("customer_email")
    @classmethod
    def email_must_look_valid(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        return normalize_email(value)


class CustomerTicketView(BaseModel):
    """The only fields a customer is allowed to see. Other people's complaints are not included."""

    id: str
    reference: str | None = None
    message: str
    status: TicketStatus
    created_at: datetime
    approved_reply: str | None = None
    approved_at: datetime | None = None
    agent_name: str | None = None
    removed: bool = False
