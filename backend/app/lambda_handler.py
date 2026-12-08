"""AWS Lambda entry point for the FastAPI application.

AWS Lambda invokes `handler(event, context)`, whereas FastAPI is an ASGI app.
Mangum translates API Gateway HTTP API (v2) events into ASGI requests.

Configured in AWS SAM as:
    Handler: app.lambda_handler.handler
"""

import logging
import os

from mangum import Mangum

from app.main import app

# Lambda configures its own root log handler before importing user code,
# so set our app logger level explicitly to ensure INFO logs appear in CloudWatch.
logging.getLogger("app").setLevel(logging.INFO)

# Optional: set API_GATEWAY_BASE_PATH if deploying behind a named stage (e.g. "/prod").
# With API Gateway HTTP API's $default stage, "/" works out of the box.
base_path = os.getenv("API_GATEWAY_BASE_PATH", "/").strip() or "/"

# lifespan="off" prevents Mangum from running FastAPI startup/shutdown on every
# Lambda invocation, allowing warm containers to reuse the MongoDB client pool.
handler = Mangum(
    app,
    lifespan="off",
    api_gateway_base_path=base_path,
)
