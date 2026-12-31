"""Decide whether one incoming email qualifies for an automatic reply."""

import re
from datetime import datetime, timedelta

from .replies import status_reply
from .tickets import TicketMatch
from .triage import Outcome, review, triage

# A short status subject can dominate the classifier even if the body adds a
# second request. Unfamiliar wording and extra numbers go to a person.
_ROUTINE_WORDS = frozenset(
    """
    a am an and any are at be by can could dear do for from get have hello hi how
    i is it kindly know let me my need of on our please pls tell thank thanks the
    this to what when which who will would you your team support kelvin
    appointment assigned booking booked check come confirm confirmed current date
    details engineer expected happen latest leave progress repair request scheduled
    schedule service share slot status take technician ticket time tomorrow update
    visit window work
    aap aayega ayega batao bataye bhaiya hai hain hoga ji ka kab kal kar ke ki
    liye mera meri namaste rahe se wait fridge
""".split()
)

_EVIDENCE = {
    "scheduled": "The ticket lists a future date and a valid time window.",
    "awaiting_part": "The ticket lists a pending part. No visit date was supplied.",
    "unassigned": "The ticket has no technician or visit date assigned.",
}


def decide(
    text: str,
    match: TicketMatch,
    *,
    prediction: str,
    snapshot: datetime,
    received: datetime,
    repeat: bool,
) -> Outcome:
    blocked = triage(text, has_reference=bool(match.refs) or match.ambiguous)
    if blocked:
        return blocked

    if match.ambiguous:
        return review(
            "Ambiguous reference",
            "Support",
            "Ask for one complete service reference before sharing details.",
        )
    if not match.reference:
        return review(
            "Missing reference",
            "Support",
            "Request the full service reference with five digits. Do not guess a match.",
        )
    if match.duplicate:
        return review(
            "Conflicting records",
            "Support",
            "More than one record matches. Reconcile the service tickets first.",
        )
    ticket = match.ticket
    if not ticket:
        return review(
            "Ticket not found",
            "Support",
            "Check the reference in the live service system. It is missing from this export.",
        )
    if snapshot > received or snapshot.date() != received.date():
        return review(
            "Outdated records", "Support", "Use a same-day snapshot taken before the enquiry."
        )
    if not isinstance(ticket.product, str) or not ticket.product.strip():
        return review(
            "Incomplete ticket",
            "Support",
            "Check the missing appliance information before replying.",
        )

    visit = None
    if ticket.status == "scheduled":
        visit = ticket.scheduled_day()
        if visit is None:
            return review(
                "Invalid schedule",
                "Dispatch",
                "Verify the missing or inconsistent appointment details.",
            )
        if visit <= received.date():
            return review(
                "Check dispatch",
                "Dispatch",
                "The scheduled window cannot establish arrival. Check with dispatch before giving an ETA.",
                "high",
            )
    elif ticket.status not in ("unassigned", "awaiting_part") or ticket.visit_date or ticket.slot:
        return review("Check record", "Support", "Check the current ticket state before replying.")

    if repeat or re.search(r"\bagain\b|follow.?up|still waiting|^re:", text):
        return review(
            "Follow-up",
            "Support",
            "Check the earlier contact and current status before repeating an update.",
            "high",
        )
    words = set(re.findall(r"\w+", match.remaining_text))
    if prediction != "status" or words - _ROUTINE_WORDS:
        return review(
            "Unclear request",
            "Support",
            "The message falls outside the routine status questions covered by this pilot.",
        )
    if "fridge" in words and ticket.product.casefold() != "refrigerator":
        return review(
            "Product mismatch", "Support", "The named appliance does not match this ticket."
        )
    if "tomorrow" in words and visit != received.date() + timedelta(days=1):
        return review(
            "Date mismatch",
            "Dispatch",
            "The ticket does not confirm the requested day. Verify the booking.",
        )

    hinglish = bool(words.intersection({"kab", "hoga", "aayega", "ayega", "batao"}))
    return Outcome(
        action="auto_reply",
        category="Service status",
        queue="Local outbox",
        priority="normal",
        reason="Routine status question with one exact match. " + _EVIDENCE[ticket.status],
        reply=status_reply(ticket, visit, snapshot, hinglish=hinglish),
    )
