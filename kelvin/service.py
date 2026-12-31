"""Application use cases shared by HTTP and the offline command."""

from copy import deepcopy
from dataclasses import dataclass

from .domain.replay import replay_messages
from .domain.tickets import TicketCatalog


def _outbox(rows: list[dict]) -> list[dict]:
    return [
        {
            "in_reply_to": row["id"],
            "ticket": row["ticket"]["ticket"],
            "subject": "Re: " + row["subject"],
            "body": row["reply"],
        }
        for row in rows
        if row["action"] == "auto_reply"
    ]


@dataclass(frozen=True, slots=True, repr=False)
class InboxService:
    """One replay per snapshot. Mutable result objects never cross requests."""

    _catalog: TicketCatalog
    _report: dict
    _outbox: list[dict]

    @classmethod
    def from_data(cls, data: dict) -> "InboxService":
        export = data["open_tickets_export"]
        catalog = TicketCatalog.from_export(export)
        rows = replay_messages(data["inbox"], catalog)
        report = {"mode": "simulation", "snapshot": export["exported_at"], "messages": rows}
        return cls(catalog, report, _outbox(rows))

    def report(self) -> dict:
        return deepcopy(self._report)

    def outbox(self) -> list[dict]:
        return deepcopy(self._outbox)

    def trial(self, *, subject: str, body: str) -> dict:
        """Reuse the index but start with fresh history, even on repeated trials."""
        message = {
            "id": "trial",
            "received": self._report["snapshot"],
            "subject": subject,
            "body": body,
        }
        (row,) = replay_messages([message], self._catalog)
        return row
