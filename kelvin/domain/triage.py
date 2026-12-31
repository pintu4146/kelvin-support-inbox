"""Ordered exceptions take precedence over routine service enquiries."""

import re
from typing import Literal, TypedDict

from .privacy import REDACTED

Priority = Literal["normal", "high", "urgent"]


class Outcome(TypedDict):
    action: Literal["review", "route", "auto_reply"]
    priority: Priority
    category: str
    queue: str
    reason: str
    reply: str | None


def review(category: str, queue: str, reason: str, priority: Priority = "normal") -> Outcome:
    return Outcome(
        action="review",
        priority=priority,
        category=category,
        queue=queue,
        reason=reason,
        reply=None,
    )


def _route(category: str, queue: str, reason: str) -> Outcome:
    return Outcome(
        action="route", priority="normal", category=category, queue=queue, reason=reason, reply=None
    )


def triage(text: str, *, has_reference: bool) -> Outcome | None:
    """Return the first applicable handoff, or continue to status checks."""
    if re.search(
        r"\b(burn\w*|smok\w*|fire|spark\w*|shock\w*|explod\w*|unsafe|safe|gas|hot|overheat\w*|hazard)\b",
        text,
    ):
        return review(
            "Product safety",
            "Safety lead",
            "Possible appliance hazard. Contact the customer now using the approved safety procedure.",
            "urgent",
        )
    if re.search(r"a+dha+r|identity (card|number)|passport", text):
        return review(
            "Sensitive documents",
            "Warranty desk",
            "Identity information detected. Restrict access and verify the document request before responding.",
            "high",
        )
    if re.search(r"rude|cash|misconduct|behaviou?r|bribe", text):
        return review(
            "Conduct complaint",
            "Service manager",
            "Investigate the technician report and any charge. Check the visit history before responding.",
            "high",
        )
    if re.search(r"consumer forum|complaint|leaking|legal action|third visit", text):
        return review(
            "Service complaint",
            "Service manager",
            "Review the repair history and arrange a personal follow-up, even if the ticket is closed.",
            "high",
        )
    if REDACTED in text:
        return review(
            "Sensitive details",
            "Support",
            "Review the masked contact or identity details privately.",
        )
    if re.search(r"cancel|reschedul|postpone|change|move my", text):
        return review(
            "Booking change",
            "Dispatch",
            "Verify the requester and update the booking in the service system before confirming a change.",
            "high",
        )
    if re.search(r"refund|money back|return(ed)?\b|\bkh[- ]?\d+", text):
        return review(
            "Refund",
            "Order support",
            "Check the order and payment records. The service export has no refund information.",
        )
    if re.search(r"invoice|payment|overdue", text):
        if "overdue" in text and "invoice" in text and "spares" in text and not has_reference:
            return _route(
                "Supplier invoice",
                "Accounts payable",
                "Forward the supplier reminder internally for invoice verification.",
            )
        return review(
            "Billing", "Order support", "Check the billing record before discussing a payment."
        )
    if re.search(r"partnership|demo|sales pitch", text) and not has_reference:
        return _route(
            "Sales enquiry", "Partnerships", "Commercial outreach. Skip the customer support reply."
        )
    if re.search(r"install|new booking|book a", text):
        return review(
            "New booking", "Bookings", "Check eligibility and share the current booking process."
        )
    return None
