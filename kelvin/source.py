"""Read and validate the file boundary without printing mailbox contents."""

import json
from pathlib import Path

from .domain.tickets import timestamp
from .service import InboxService


class DatasetError(ValueError):
    """Invalid input safe to describe in startup logs."""


def _require_text(record: dict, fields: tuple[str, ...], location: str) -> None:
    for key in fields:
        value = record.get(key)
        if not isinstance(value, str) or not value.strip():
            raise DatasetError(f"{location}.{key} must be a nonempty string.")


def _validate(data: dict) -> None:
    if not isinstance(data, dict) or not isinstance(data.get("inbox"), list):
        raise DatasetError("Expected an inbox array.")
    export = data.get("open_tickets_export")
    if not isinstance(export, dict) or not isinstance(export.get("tickets"), list):
        raise DatasetError("Expected open_tickets_export.tickets to be an array.")
    _require_text(export, ("exported_at",), "open_tickets_export")
    seen = set()
    for i, message in enumerate(data["inbox"]):
        location = f"inbox[{i}]"
        if not isinstance(message, dict):
            raise DatasetError(f"{location} must be a message object.")
        _require_text(message, ("id", "received"), location)
        if not all(isinstance(message.get(k), str) for k in ("subject", "body")):
            raise DatasetError(f"{location} needs a subject and body of type string.")
        if message["id"] in seen:
            raise DatasetError(f"{location} repeats a message ID.")
        seen.add(message["id"])
        _check_time(message["received"], location + ".received")

    _check_time(export["exported_at"], "open_tickets_export.exported_at")
    for i, ticket in enumerate(export["tickets"]):
        if not isinstance(ticket, dict):
            raise DatasetError(f"tickets[{i}] must be a ticket object.")
        _require_text(ticket, ("ticket",), f"tickets[{i}]")
        # Missing service details are valid input. The policy will hold the reply.
        for key in ("product", "status", "visit_date", "slot"):
            if ticket.get(key) is not None and not isinstance(ticket[key], str):
                raise DatasetError(f"tickets[{i}].{key} must be a string or null.")


def _check_time(value: str, location: str) -> None:
    try:
        timestamp(value)
    except (ValueError, OverflowError):
        raise DatasetError(f"{location} needs a valid timestamp with UTC offset.") from None


def load_service(path: Path) -> InboxService:
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        raise DatasetError(
            "Cannot read the inbox file. Check its path and UTF-8 JSON format."
        ) from None
    _validate(data)
    return InboxService.from_data(data)
