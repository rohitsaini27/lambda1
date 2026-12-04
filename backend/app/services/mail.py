"""Email the approved reply to the customer.

Nothing is sent until SMTP_USER and SMTP_PASSWORD are set in backend/.env.
A mail failure is logged and swallowed so the saved approval is still returned.
"""

import asyncio
import logging
import smtplib
from email.message import EmailMessage
from typing import Any

from app.core.config import get_settings, mail_is_configured

logger = logging.getLogger(__name__)


def build_reply_message(sender: str, recipient: str, reference: str, reply: str, agent_name: str) -> EmailMessage:
    """Build the plain-text mail. The customer address comes from the saved complaint."""

    message = EmailMessage()
    message["From"] = sender
    message["To"] = recipient
    message["Subject"] = f"Reply to your complaint {reference}"
    closing = f"\n\n{agent_name}" if agent_name else ""
    message.set_content(f"Hello,\n\nHere is the reply to complaint {reference}:\n\n{reply}{closing}\n")
    return message


def send_reply_message(host: str, port: int, user: str, password: str, message: EmailMessage) -> None:
    """Send one message through Gmail. This blocks, so the async wrapper runs it in a thread."""

    with smtplib.SMTP(host, port, timeout=10) as smtp:
        smtp.ehlo()
        smtp.starttls()
        smtp.ehlo()
        smtp.login(user, password)
        smtp.send_message(message)


async def notify_reply_approved(document: dict[str, Any]) -> None:
    """Mail the approved reply. Never raises."""

    ticket_id = str(document.get("_id", ""))
    settings = get_settings()
    if not mail_is_configured(settings):
        logger.info("reply email skipped because SMTP is not configured for ticket %s", ticket_id)
        return

    recipient = str(document.get("customer_email") or "").strip()
    reply = str(document.get("approved_reply") or "").strip()
    if not recipient or not reply:
        logger.info("reply email skipped because the complaint has no address or reply for ticket %s", ticket_id)
        return

    reference = str(document.get("reference") or ticket_id)
    message = build_reply_message(
        settings.smtp_user,
        recipient,
        reference,
        reply,
        str(document.get("agent_name") or "").strip(),
    )
    try:
        await asyncio.to_thread(
            send_reply_message,
            settings.smtp_host,
            settings.smtp_port,
            settings.smtp_user,
            settings.smtp_password,
            message,
        )
    except (smtplib.SMTPException, OSError, TimeoutError):
        logger.warning("reply email could not be sent for ticket %s", ticket_id)
        return
    except Exception:
        logger.exception("reply email failed for ticket %s", ticket_id)
        return

    logger.info("reply email accepted for ticket %s", ticket_id)
