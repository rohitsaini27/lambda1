"""Ask Groq to read one complaint.

The HTTP call lives in request_analysis(). Nothing in this file runs until
a ticket is analyzed and GROQ_API_KEY is set.
"""

import json
import logging
import urllib.error
import urllib.request

from pydantic import ValidationError

from app.schemas.ticket import ComplaintAnalysis

logger = logging.getLogger(__name__)

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"

SYSTEM_PROMPT = """You analyze one customer support complaint.
Reply with a JSON object and no other text. Use exactly these fields:
- category: Payment, Account, Technical, Billing, or General
- priority: Low, Medium, or High
- sentiment: Positive, Neutral, or Negative
- suggested_reply: one short paragraph a support agent could send

Do not invent a refund, a payment, or a claim that the account is already fixed.
"""


class GroqNotConfiguredError(Exception):
    """Raised when analysis is requested before GROQ_API_KEY is set."""


class GroqAnalysisError(Exception):
    """Raised when Groq does not return a usable analysis."""


def build_request_body(model: str, complaint: str) -> dict:
    """Build the JSON body Groq expects.

    response_format asks the model for a JSON object. temperature 0 asks
    for the most predictable wording instead of a creative variation.
    """

    return {
        "model": model,
        "temperature": 0,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": complaint},
        ],
    }


def parse_analysis_text(content: str) -> ComplaintAnalysis:
    """Turn the model's text into a checked ComplaintAnalysis.

    json.loads reads the text into a dictionary. Pydantic then checks that
    category, priority, sentiment, and suggested_reply are usable values.
    """

    try:
        data = json.loads(content)
    except json.JSONDecodeError as exc:
        raise GroqAnalysisError("Groq could not analyze this complaint.") from exc

    try:
        return ComplaintAnalysis.model_validate(data)
    except ValidationError as exc:
        raise GroqAnalysisError("Groq could not analyze this complaint.") from exc


def request_analysis(
    api_key: str,
    model: str,
    complaint: str,
    timeout_seconds: int = 20,
) -> ComplaintAnalysis:
    """Send one complaint to Groq and return the checked analysis.

    urllib is synchronous: this function waits until Groq answers.
    The ticket service runs it in a worker thread so the API can keep serving.
    """

    body = json.dumps(build_request_body(model, complaint)).encode("utf-8")
    request = urllib.request.Request(
        GROQ_URL,
        data=body,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            # Groq's edge rejects Python's default client with HTTP 403 error 1010.
            "User-Agent": "ai-support-agent",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(request, timeout=timeout_seconds) as response:
            payload = json.loads(response.read().decode("utf-8"))
        content = payload["choices"][0]["message"]["content"]
    except urllib.error.HTTPError as exc:
        # Log the status code only. The body and the API key stay out of the log.
        logger.error("Groq returned HTTP %s", exc.code)
        raise GroqAnalysisError("Groq could not analyze this complaint.") from exc
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, KeyError, IndexError, TypeError) as exc:
        logger.exception("Groq request failed")
        raise GroqAnalysisError("Groq could not analyze this complaint.") from exc

    if not isinstance(content, str):
        raise GroqAnalysisError("Groq could not analyze this complaint.")
    return parse_analysis_text(content)
