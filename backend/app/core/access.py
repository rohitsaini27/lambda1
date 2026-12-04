"""Gate for agent-only routes.

The public form can create a complaint. Listing, editing, deleting, analyzing,
and approving require the passphrase from AGENT_KEY.
"""

import secrets
from typing import Annotated

from fastapi import Header

from app.core.config import get_settings


class AgentAccessError(Exception):
    """The caller is not allowed to use an agent route."""

    def __init__(self, status_code: int, detail: str) -> None:
        self.status_code = status_code
        super().__init__(detail)


def require_agent(x_agent_key: Annotated[str, Header()] = "") -> None:
    """Reject the request unless the X-Agent-Key header matches AGENT_KEY.

    compare_digest checks the two strings without stopping early on the first
    different character. A missing key and a wrong key both return 401.
    """

    expected = get_settings().agent_key
    if not expected:
        raise AgentAccessError(
            503,
            "Agent access is not configured. Set AGENT_KEY in backend/.env and restart the server.",
        )
    if not secrets.compare_digest(x_agent_key, expected):
        raise AgentAccessError(401, "The agent key is wrong.")
