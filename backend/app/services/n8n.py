"""Tell a local n8n webhook that a ticket was analyzed.

Temporarily disabled. Nothing in the running app calls this module, and the
webhook call inside notify_ticket_created is commented out. The code stays
so it can be turned back on later.
"""

import asyncio
import json
import logging
import urllib.error
import urllib.request
from datetime import datetime, timezone
from typing import Any

from app.core.config import get_settings

logger = logging.getLogger(__name__)


def build_ticket_event(document: dict[str, Any]) -> dict[str, str] | None:
    """Build the JSON body for n8n. None means analysis is not ready to branch on."""

    if document.get("analysis_status") != "completed" or not document.get("priority"):
        return None

    created = document.get("created_at")
    if isinstance(created, datetime):
        if created.tzinfo is None:
            created = created.replace(tzinfo=timezone.utc)
        created_at = created.isoformat()
    else:
        created_at = ""

    return {
        "event": "ticket.created",
        "ticket_id": str(document["_id"]),
        "category": str(document.get("category") or ""),
        "priority": str(document["priority"]),
        "sentiment": str(document.get("sentiment") or ""),
        "customer_message": str(document.get("message") or ""),
        "suggested_response": str(document.get("suggested_reply") or ""),
        "created_at": created_at,
    }


def post_webhook(url: str, payload: dict[str, str]) -> int:
    """POST the event. Returns the HTTP status. Raises if n8n cannot be reached.

    urllib is blocking, same as the Groq call. The async wrapper runs this in a thread.
    """

    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "ai-support-agent",
        },
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=5) as response:
        response.read()
        return int(response.status)


async def notify_ticket_created(document: dict[str, Any]) -> None:
    """Send the analyzed ticket to n8n. Never raises.

    Temporarily disabled. The return below stops the webhook. The old call is
    commented out underneath it.
    """

    ticket_id = str(document.get("_id", ""))
    logger.info("n8n webhook is temporarily disabled for ticket %s", ticket_id)
    return

    # payload = build_ticket_event(document)
    # if payload is None:
    #     logger.info("n8n webhook skipped because analysis is not completed for ticket %s", ticket_id)
    #     return
    #
    # url = get_settings().n8n_webhook_url
    # if not url:
    #     logger.info("n8n webhook skipped because N8N_WEBHOOK_URL is empty")
    #     return
    #
    # try:
    #     status = await asyncio.to_thread(post_webhook, url, payload)
    # except urllib.error.HTTPError as exc:
    #     logger.warning("n8n webhook returned HTTP %s for ticket %s", exc.code, ticket_id)
    #     return
    # except (urllib.error.URLError, TimeoutError, OSError):
    #     logger.warning("n8n webhook could not be reached for ticket %s", ticket_id)
    #     return
    # except Exception:
    #     logger.exception("n8n webhook failed for ticket %s", ticket_id)
    #     return
    #
    # logger.info("n8n webhook accepted ticket %s with HTTP %s", ticket_id, status)
