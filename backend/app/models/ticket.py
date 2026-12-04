"""The dictionary stored in the MongoDB tickets collection.

Schemas describe the JSON at the edge of the API. This module describes
the document we write into the database.
"""

import secrets
from datetime import datetime, timezone

# A brand-new complaint is always open. An agent changes it later with PATCH.
OPEN_STATUS = "open"
# Letters that look alike are left out, so CS-K7M4P2 is easy to read aloud.
REFERENCE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def new_reference() -> str:
    """Return a short public number such as CS-K7M4P2. The MongoDB id stays internal."""

    body = "".join(secrets.choice(REFERENCE_ALPHABET) for _ in range(6))
    return f"CS-{body}"


def new_ticket_document(customer_name: str, customer_email: str, message: str) -> dict[str, str | datetime]:
    """Build the document inserted by POST /tickets.

    datetime.now(timezone.utc) stores a UTC time, so the value does not
    depend on the clock zone of the computer running the API.
    """

    return {
        "reference": new_reference(),
        "customer_name": customer_name,
        "customer_email": customer_email,
        "message": message,
        "status": OPEN_STATUS,
        "created_at": datetime.now(timezone.utc),
    }
