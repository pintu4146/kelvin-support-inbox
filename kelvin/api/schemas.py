"""HTTP contracts. Keep validation and OpenAPI separate from the replay engine."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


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


class ValidationProblem(BaseModel):
    detail: str
