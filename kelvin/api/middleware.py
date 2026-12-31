"""Apply response policies consistently across the dashboard and JSON API."""

from fastapi import Request, Response
from starlette.middleware.base import RequestResponseEndpoint


async def private_responses(request: Request, call_next: RequestResponseEndpoint) -> Response:
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response
