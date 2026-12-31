"""Match service references against a single, read-only ticket snapshot."""

import re
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from types import MappingProxyType

_IST = timezone(timedelta(hours=5, minutes=30))
_REFERENCE = re.compile(r"\bsr[ \t]*-?[ \t]*([0-9]+)\b(?![-./]\w)", re.I)
_FULL = re.compile(r"SR-[0-9]{5}")
_SLOT = re.compile(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]-(?:[01][0-9]|2[0-3]):[0-5][0-9]")


def timestamp(value: str) -> datetime:
    stamp = datetime.fromisoformat(value)
    if stamp.tzinfo is None:
        raise ValueError("Include the UTC offset on each timestamp.")
    return stamp.astimezone(_IST)


@dataclass(frozen=True, slots=True)
class Ticket:
    """Only these five fields may enter a decision or a reply."""

    ticket: str
    product: str | None
    status: str | None
    visit_date: str | None
    slot: str | None

    def scheduled_day(self) -> date | None:
        if (
            not isinstance(self.slot, str)
            or not _SLOT.fullmatch(self.slot)
            or self.slot[:5] >= self.slot[6:]
        ):
            return None
        try:
            return date.fromisoformat(self.visit_date) if self.visit_date else None
        except (TypeError, ValueError):
            return None


@dataclass(frozen=True, slots=True)
class TicketMatch:
    refs: tuple[str, ...]
    reference: str | None
    ticket: Ticket | None
    ambiguous: bool
    duplicate: bool
    remaining_text: str


@dataclass(frozen=True, slots=True)
class TicketCatalog:
    snapshot: datetime
    # A present key with value None indicates duplicate records.
    records: Mapping[str, Ticket | None]

    @classmethod
    def from_export(cls, export: dict) -> "TicketCatalog":
        records: dict[str, Ticket | None] = {}
        for raw in export["tickets"]:
            ref = raw["ticket"]
            if ref in records:
                records[ref] = None
                continue
            records[ref] = Ticket(
                ref, raw.get("product"), raw.get("status"), raw.get("visit_date"), raw.get("slot")
            )
        return cls(timestamp(export["exported_at"]), MappingProxyType(records))

    def match(self, text: str) -> TicketMatch:
        refs = tuple(sorted({"SR-" + digits for digits in _REFERENCE.findall(text)}))
        remaining = _REFERENCE.sub("", text)
        # A valid reference alongside a damaged one is not a unique match.
        ambiguous = len(refs) > 1 or bool(re.search(r"\bsr", remaining, re.I))
        ref = refs[0] if len(refs) == 1 and _FULL.fullmatch(refs[0]) and not ambiguous else None
        ticket = self.records.get(ref) if ref else None
        duplicate = ref is not None and ref in self.records and ticket is None
        return TicketMatch(refs, ref, ticket, ambiguous, duplicate, remaining)
