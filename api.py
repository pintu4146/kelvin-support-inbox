"""FastAPI backend for the Kelvin inbox. Delivery is always simulated."""

from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from inbox import replay
from reports import dashboard, decisions, outbox, read_input


class TrialEmail(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    subject: str = Field(min_length=1, max_length=160, examples=["Service status"])
    body: str = Field(min_length=1, max_length=1400, examples=["When is my visit for SR-40087?"])


class Ticket(BaseModel):
    ticket: str
    product: str | None
    status: str | None
    visit_date: str | None
    slot: str | None


class Decision(BaseModel):
    id: str
    received: str
    subject: str
    body: str
    refs: list[str]
    ticket: Ticket | None
    previous: list[str]
    prediction: Literal["status", "other"]
    action: Literal["auto_reply", "review", "route"]
    priority: Literal["normal", "high", "urgent"]
    category: str
    queue: str
    reason: str
    reply: str | None


class InboxReport(BaseModel):
    mode: Literal["simulation"]
    snapshot: str
    messages: list[Decision]


class Reply(BaseModel):
    in_reply_to: str
    ticket: str
    subject: str
    body: str


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Direct ASGI launch uses the bundled sample. The CLI can supply another
    # dataset and its already-computed report before Uvicorn starts.
    if not hasattr(app.state, "report"):
        data = read_input()
        app.state.export = data["open_tickets_export"]
        app.state.report = decisions(data)
    yield


app = FastAPI(
    title="Kelvin Support Inbox",
    description="Inspect the replay and test fictional incoming emails. No mail is sent.",
    version="1.0.0",
    lifespan=lifespan,
)


@app.exception_handler(RequestValidationError)
async def invalid_email(request: Request, exc: RequestValidationError):
    # Default validation responses can echo unmasked email text.
    return JSONResponse(status_code=422, content={
        "detail": "Provide only a subject (1–160 characters) and body (1–1400 characters)."
    })


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def review_inbox():
    return dashboard()


@app.get("/api/inbox", response_model=InboxReport)
def get_inbox():
    """Return the masked messages, ticket evidence and routing decisions."""
    return app.state.report


@app.get("/api/outbox", response_model=list[Reply])
def get_outbox():
    """List the simulated replies in receipt order."""
    return outbox(app.state.report)


@app.post("/api/trial", response_model=Decision)
@app.post("/trial", response_model=Decision, include_in_schema=False)
def try_email(email: TrialEmail):
    """Process a single test at snapshot time, without changing the replay."""
    export = app.state.export
    message = {"id": "trial", "received": export["exported_at"], **email.model_dump()}
    row, = replay({"inbox": [message], "open_tickets_export": export})
    return row
