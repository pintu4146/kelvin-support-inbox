"""Replay mail in receipt order. History belongs to one replay only."""

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import asdict

from .intent import predict
from .policy import decide
from .privacy import mask
from .tickets import TicketCatalog, timestamp


def replay_messages(messages: Iterable[dict], catalog: TicketCatalog) -> list[dict]:
    history: dict[str, list[str]] = defaultdict(list)
    seen: set[str] = set()
    rows = []
    ordered = sorted(messages, key=lambda mail: timestamp(mail["received"]))
    for message in ordered:
        mid = message["id"]
        if mid in seen:
            raise ValueError("Duplicate message ID in inbox.")
        seen.add(mid)
        subject, body = mask(message["subject"]), mask(message["body"])
        text = (subject + "\n" + body).casefold()
        match = catalog.match(text)
        previous = history[match.reference].copy() if match.reference else []
        prediction = predict(text)
        outcome = decide(
            text,
            match,
            prediction=prediction,
            snapshot=catalog.snapshot,
            received=timestamp(message["received"]),
            repeat=bool(previous),
        )
        rows.append(
            {
                "id": mid,
                "received": message["received"],
                "subject": subject,
                "body": body,
                "refs": list(match.refs),
                "ticket": asdict(match.ticket) if match.ticket else None,
                "previous": previous,
                "prediction": prediction,
                **outcome,
            }
        )
        if match.reference:
            history[match.reference].append(mid)
    return rows


def replay(data: dict) -> list[dict]:
    return replay_messages(data["inbox"], TicketCatalog.from_export(data["open_tickets_export"]))
