"""Response shapes for the health endpoints.

A Pydantic model is a typed description of JSON. FastAPI uses it to validate
the response and to build the automatic API docs.
"""

from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: str


class DatabaseHealthResponse(BaseModel):
    status: str
    database: str
