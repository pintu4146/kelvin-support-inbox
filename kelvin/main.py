"""Assemble the ASGI application. Only this layer wires HTTP to the data source."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from starlette.concurrency import run_in_threadpool

from .api.errors import invalid_request
from .api.middleware import private_responses
from .api.routes import router
from .config import Settings
from .service import InboxService
from .source import load_service
from .web import render_dashboard


def create_app(settings: Settings | None = None, *, service: InboxService | None = None) -> FastAPI:
    """Start a private snapshot per worker or use the CLI's completed replay."""
    config = settings if settings is not None else Settings.from_env()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[dict]:
        inbox = service
        if inbox is None:
            inbox = await run_in_threadpool(load_service, config.input_path)
        page = await run_in_threadpool(render_dashboard)
        # Starlette copies this mapping into each request's state.
        yield {"inbox_service": inbox, "dashboard": page}

    app = FastAPI(
        title="Kelvin Support Inbox",
        description="Inspect the replay and test fictional incoming emails. No mail is sent.",
        version="1.0.0",
        lifespan=lifespan,
        openapi_url="/openapi.json" if config.docs_enabled else None,
    )
    app.middleware("http")(private_responses)
    app.add_exception_handler(RequestValidationError, invalid_request)
    app.include_router(router)
    return app
