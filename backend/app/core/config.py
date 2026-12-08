"""Load application settings from environment variables.

Secrets such as a database password stay out of the source code.
Copy backend/.env.example to backend/.env. The database values can stay
empty until you have a MongoDB connection string.
"""

import os
from functools import lru_cache
from pathlib import Path

from pydantic import BaseModel

# This file lives at backend/app/core/config.py.
# parents[2] is the backend folder, so we find .env no matter where the server is started.
BACKEND_DIR = Path(__file__).resolve().parents[2]
ENV_FILE = BACKEND_DIR / ".env"


DEFAULT_CORS_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
]


class Settings(BaseModel):
    """Configuration the rest of the app can rely on.

    Pydantic checks the types. Empty strings are valid for the database fields,
    so the API can start before MongoDB is available.
    """

    mongodb_uri: str = ""
    database_name: str = ""
    mongodb_max_pool_size: int = 5
    app_name: str = "AI Customer Support"
    # The React dev server (Vite) runs on port 5173.
    # localhost and 127.0.0.1 are different origins to a browser, so both are listed.
    cors_origins: list[str] = list(DEFAULT_CORS_ORIGINS)
    groq_api_key: str = ""
    # Used only when groq_api_key is set. Change GROQ_MODEL in .env if Groq rejects this name.
    groq_model: str = "openai/gpt-oss-20b"
    # Kept below API Gateway's 30-second timeout so Lambda can fail gracefully.
    groq_timeout_seconds: int = 20
    # Shared passphrase for the agent desk. The public complaint form does not use it.
    agent_key: str = ""
    # Kept for the commented-out n8n webhook. The running app does not call it.
    n8n_webhook_url: str = ""
    # Gmail SMTP. Empty user or password means an approval is saved and no mail is sent.
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""


def database_is_configured(settings: Settings) -> bool:
    """Return True only when both database settings have a value.

    A non-empty string is truthy in Python, so this is false while either
    value is still blank. Paste the Atlas string into .env later; no code change.
    """

    return bool(settings.mongodb_uri and settings.database_name)


def groq_is_configured(settings: Settings) -> bool:
    """Return True when a Groq API key is present. The model name has a default."""

    return bool(settings.groq_api_key)


def mail_is_configured(settings: Settings) -> bool:
    """Return True when Gmail can be contacted. Host, user, and password are all required."""

    return bool(settings.smtp_host and settings.smtp_user and settings.smtp_password)


def load_dotenv_file(path: Path = ENV_FILE) -> None:
    """Read KEY=VALUE lines from a .env file into the process environment.

    Variables already set in the shell are left unchanged.
    A missing file is fine: you can export the variables yourself instead.
    """

    if not path.is_file():
        return

    # encoding="utf-8" avoids Windows surprises with non-ASCII characters.
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue

        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        # setdefault does not overwrite a variable that is already set.
        os.environ.setdefault(key, value)


@lru_cache
def get_settings() -> Settings:
    """Build Settings once and reuse that object.

    lru_cache remembers the return value, so we do not re-read the file on every call.
    """

    load_dotenv_file()

    # Missing keys become empty strings. The server still starts.
    mongodb_uri = os.getenv("MONGODB_URI", "").strip()
    database_name = os.getenv("DATABASE_NAME", "").strip()
    mongodb_max_pool_size_text = os.getenv("MONGODB_MAX_POOL_SIZE", "").strip() or "5"
    raw_cors_origins = os.getenv("CORS_ORIGINS", "").strip()
    cors_origins = (
        [origin.strip().rstrip("/") for origin in raw_cors_origins.split(",") if origin.strip()]
        if raw_cors_origins
        else list(DEFAULT_CORS_ORIGINS)
    )
    groq_api_key = os.getenv("GROQ_API_KEY", "").strip()
    groq_model = os.getenv("GROQ_MODEL", "").strip() or "openai/gpt-oss-20b"
    groq_timeout_text = os.getenv("GROQ_TIMEOUT_SECONDS", "").strip() or "20"
    agent_key = os.getenv("AGENT_KEY", "").strip()
    n8n_webhook_url = os.getenv("N8N_WEBHOOK_URL", "").strip()
    smtp_host = os.getenv("SMTP_HOST", "").strip() or "smtp.gmail.com"
    smtp_port_text = os.getenv("SMTP_PORT", "").strip() or "587"
    smtp_user = os.getenv("SMTP_USER", "").strip()
    # Google shows the app password in groups of four. Spaces are not part of the secret.
    smtp_password = os.getenv("SMTP_PASSWORD", "").replace(" ", "").strip()

    try:
        smtp_port = int(smtp_port_text)
    except ValueError:
        smtp_port = 587

    try:
        groq_timeout_seconds = max(1, int(groq_timeout_text))
    except ValueError:
        groq_timeout_seconds = 20

    try:
        mongodb_max_pool_size = max(1, int(mongodb_max_pool_size_text))
    except ValueError:
        mongodb_max_pool_size = 5

    return Settings(
        mongodb_uri=mongodb_uri,
        database_name=database_name,
        mongodb_max_pool_size=mongodb_max_pool_size,
        cors_origins=cors_origins,
        groq_api_key=groq_api_key,
        groq_model=groq_model,
        groq_timeout_seconds=groq_timeout_seconds,
        agent_key=agent_key,
        n8n_webhook_url=n8n_webhook_url,
        smtp_host=smtp_host,
        smtp_port=smtp_port,
        smtp_user=smtp_user,
        smtp_password=smtp_password,
    )
