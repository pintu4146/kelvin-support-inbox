"""Render replies exclusively from validated ticket fields and snapshot time."""

from datetime import date, datetime

from .tickets import Ticket


def status_reply(ticket: Ticket, visit: date | None, snapshot: datetime, *, hinglish: bool) -> str:
    ref = ticket.ticket
    as_of = snapshot.strftime("%d %b %Y, %H:%M IST")
    if ticket.status == "scheduled" and visit and ticket.slot:
        day = visit.strftime("%d %b %Y")
        slot = ticket.slot.replace("-", "–")
        english = f"Your service visit for {ref} is scheduled for {day}, {slot} IST."
        hindi = f"aapki service visit {day} ko {slot} IST ke beech scheduled hai."
    elif ticket.status == "awaiting_part":
        english = f"We’re waiting for a part for {ref}. There’s no visit date on the ticket yet."
        hindi = "abhi ek part ka intezaar hai. Visit ki date abhi tay nahi hui hai."
    elif ticket.status == "unassigned":
        english = (
            f"A technician hasn’t been assigned to {ref} yet. There’s no visit time on the ticket."
        )
        hindi = "abhi technician assign nahi hua hai. Visit ka time abhi tay nahi hua hai."
    else:
        raise ValueError("Cannot render an unsupported ticket state.")
    if hinglish:
        return f"Namaste,\n\n{ref} ke liye {hindi}\n\nAakhri update: {as_of}\nKelvin Support"
    return f"Hello,\n\n{english}\n\nLast update: {as_of}\nKelvin Support"
