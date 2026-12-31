"""Avoid reflecting private text from invalid email requests."""

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


async def invalid_request(request: Request, exc: RequestValidationError) -> JSONResponse:
    # FastAPI's default validation response includes the original input.
    return JSONResponse(
        status_code=422,
        content={
            "detail": "Provide only a subject (1–160 characters) and body (1–1400 characters)."
        },
    )
