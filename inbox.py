"""Replay a historical inbox. Only rendered, eligible replies reach the local outbox."""

from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
import re

from intent import predict


IST = timezone(timedelta(hours=5, minutes=30))
# Only the formats present in this exercise are supported.
PERSONAL = re.compile(r"(?<!\d)\+?\d(?:[ .()-]*\d){9,}(?!\d)|[\w.+-]+@[\w.-]+\.\w+")
REF = re.compile(r"\bsr[ \t]*-?[ \t]*([0-9]+)\b(?![-./]\w)", re.I)
FULL = re.compile(r"SR-[0-9]{5}")
SLOT = re.compile(r"([01]\d|2[0-3]):[0-5]\d-([01]\d|2[0-3]):[0-5]\d")

# A short status subject can dominate the model even when the body adds a
# second request. For this pilot, unfamiliar wording and extra numbers abstain.
ROUTINE_WORDS = set("""
    a am an and any are at be by can could dear do for from get have hello hi how
    i is it kindly know let me my need of on our please pls tell thank thanks the
    this to what when which who will would you your team support kelvin
    appointment assigned booking booked check come confirm confirmed current date
    details engineer expected happen latest leave progress repair request scheduled
    schedule service share slot status take technician ticket time tomorrow update
    visit window work
    aap aayega ayega batao bataye bhaiya hai hain hoga ji ka kab kal kar ke ki
    liye mera meri namaste rahe se wait fridge
""".split())


def timestamp(value):
    stamp = datetime.fromisoformat(value)
    if stamp.tzinfo is None:
        raise ValueError("Include the UTC offset on each timestamp.")
    return stamp.astimezone(IST)


def mask(text):
    return PERSONAL.sub("[redacted]", text)


def review(category, queue, reason, priority="normal"):
    return dict(action="review", priority=priority, category=category,
                queue=queue, reason=reason, reply=None)


def route(category, queue, reason):
    return dict(action="route", priority="normal", category=category,
                queue=queue, reason=reason, reply=None)


def exceptions(text):
    """These signals override a plausible status enquiry, even on a known ticket."""
    if re.search(r"\b(burn\w*|smok\w*|fire|spark\w*|shock\w*|explod\w*|unsafe|safe|gas|hot|overheat\w*|hazard)\b", text):
        return review("Product safety", "Safety lead",
                      "Possible appliance hazard. Contact the customer now using the approved safety procedure.", "urgent")
    if re.search(r"a+dha+r|identity (card|number)|passport", text):
        return review("Sensitive documents", "Warranty desk",
                      "Identity information detected. Restrict access and verify the document request before responding.", "high")
    if re.search(r"rude|cash|misconduct|behaviou?r|bribe", text):
        return review("Conduct complaint", "Service manager",
                      "Investigate the technician report and any charge. Check the visit history before responding.", "high")
    if re.search(r"consumer forum|complaint|leaking|legal action|third visit", text):
        return review("Service complaint", "Service manager",
                      "Review the repair history and arrange a personal follow-up, even if the ticket is closed.", "high")
    if "[redacted]" in text:
        return review("Sensitive details", "Support", "Review the masked contact or identity details privately.")
    if re.search(r"cancel|reschedul|postpone|change|move my", text):
        return review("Booking change", "Dispatch",
                      "Verify the requester and update the booking in the service system before confirming a change.", "high")
    if re.search(r"refund|money back|return(ed)?\b|\bkh[- ]?\d+", text):
        return review("Refund", "Order support",
                      "Check the order and payment records. The service export has no refund information.")
    if re.search(r"invoice|payment|overdue", text):
        if "overdue" in text and "invoice" in text and "spares" in text and not REF.search(text):
            return route("Supplier invoice", "Accounts payable", "Forward the supplier reminder internally for invoice verification.")
        return review("Billing", "Order support", "Check the billing record before discussing a payment.")
    if re.search(r"partnership|demo|sales pitch", text) and not REF.search(text):
        return route("Sales enquiry", "Partnerships", "Commercial outreach. Skip the customer support reply.")
    if re.search(r"install|new booking|book a", text):
        return review("New booking", "Bookings", "Check eligibility and share the current booking process.")


def status_reply(ticket, visit, snapshot, hinglish):
    ref, status = ticket["ticket"], ticket["status"]
    as_of = snapshot.strftime("%d %b %Y, %H:%M IST")
    if status == "scheduled":
        day = visit.strftime("%d %b %Y")
        slot = ticket["slot"].replace("-", "–")
        english = f"Your service visit for {ref} is scheduled for {day}, {slot} IST."
        hindi = f"aapki service visit {day} ko {slot} IST ke beech scheduled hai."
    elif status == "awaiting_part":
        english = f"We’re waiting for a part for {ref}. There’s no visit date on the ticket yet."
        hindi = "abhi ek part ka intezaar hai. Visit ki date abhi tay nahi hui hai."
    else:
        english = f"A technician hasn’t been assigned to {ref} yet. There’s no visit time on the ticket."
        hindi = "abhi technician assign nahi hua hai. Visit ka time abhi tay nahi hua hai."
    if hinglish:
        return f"Namaste,\n\n{ref} ke liye {hindi}\n\nAakhri update: {as_of}\nKelvin Support"
    return f"Hello,\n\n{english}\n\nLast update: {as_of}\nKelvin Support"


def decide(row, snapshot, duplicate):
    text = (row["subject"] + "\n" + row["body"]).casefold()
    blocked = exceptions(text)
    if blocked:
        return blocked

    # Count unmatched SR prefixes too, so a damaged second reference cannot be ignored.
    refs = row["refs"]
    if len(refs) > 1 or re.search(r"\bsr", REF.sub("", text)):
        return review("Ambiguous reference", "Support", "Ask for one complete service reference before sharing details.")
    if not refs or not FULL.fullmatch(refs[0]):
        return review("Missing reference", "Support", "Request the full service reference with five digits. Do not guess a match.")
    if duplicate:
        return review("Conflicting records", "Support", "More than one record matches. Reconcile the service tickets first.")
    ticket = row["ticket"]
    if not ticket:
        return review("Ticket not found", "Support", "Check the reference in the live service system. It is missing from this export.")

    received = timestamp(row["received"])
    if snapshot > received or snapshot.date() != received.date():
        return review("Outdated records", "Support", "Use a same-day snapshot taken before the enquiry.")
    if not isinstance(ticket["product"], str) or not ticket["product"].strip():
        return review("Incomplete ticket", "Support", "Check the missing appliance information before replying.")
    status = ticket["status"]
    visit, slot = ticket.get("visit_date"), ticket.get("slot")
    if status == "scheduled":
        try:
            visit = date.fromisoformat(visit)
        except (TypeError, ValueError):
            visit = None
        if not visit or not isinstance(slot, str) or not SLOT.fullmatch(slot) or slot[:5] >= slot[6:]:
            return review("Invalid schedule", "Dispatch", "Verify the missing or inconsistent appointment details.")
        if visit <= received.date():
            return review("Check dispatch", "Dispatch",
                          "The scheduled window cannot establish arrival. Check with dispatch before giving an ETA.", "high")
    elif status not in ("unassigned", "awaiting_part") or visit or slot:
        return review("Check record", "Support", "Check the current ticket state before replying.")

    if row["previous"] or re.search(r"\bagain\b|follow.?up|still waiting|^re:", text):
        return review("Follow-up", "Support", "Check the earlier contact and current status before repeating an update.", "high")
    words = set(re.findall(r"\w+", REF.sub("", text)))
    if row["prediction"] != "status" or words - ROUTINE_WORDS:
        return review("Unclear request", "Support", "The message falls outside the routine status questions covered by this pilot.")
    if "fridge" in words and ticket["product"].casefold() != "refrigerator":
        return review("Product mismatch", "Support", "The named appliance does not match this ticket.")
    if "tomorrow" in text and visit != received.date() + timedelta(days=1):
        return review("Date mismatch", "Dispatch", "The ticket does not confirm the requested day. Verify the booking.")
    hinglish = bool(re.search(r"\b(kab|hoga|aayega|ayega|batao)\b", text))
    evidence = {
        "scheduled": "The ticket lists a future date and a valid time window.",
        "awaiting_part": "The ticket lists a pending part. No visit date was supplied.",
        "unassigned": "The ticket has no technician or visit date assigned.",
    }
    return dict(action="auto_reply", category="Service status", queue="Local outbox",
                priority="normal", reason="Routine status question with one exact match. " + evidence[status],
                reply=status_reply(ticket, visit, snapshot, hinglish))


def replay(data):
    export = data["open_tickets_export"]
    snapshot = timestamp(export["exported_at"])
    index = defaultdict(list)
    fields = ("ticket", "product", "status", "visit_date", "slot")
    for ticket in export["tickets"]:
        index[ticket["ticket"]].append({k: ticket.get(k) for k in fields})

    history = defaultdict(list)
    rows = []
    seen = set()
    for message in sorted(data["inbox"], key=lambda m: timestamp(m["received"])):
        mid = message["id"]
        if mid in seen:
            raise ValueError(f"Duplicate message ID: {mid}")
        seen.add(mid)
        subject, body = mask(message["subject"]), mask(message["body"])
        text = subject + "\n" + body
        refs = sorted({"SR-" + digits for digits in REF.findall(text)})
        ref = refs[0] if len(refs) == 1 and FULL.fullmatch(refs[0]) else None
        matches = index.get(ref, [])
        row = dict(id=mid, received=message["received"], subject=subject, body=body,
                   refs=refs, ticket=matches[0] if len(matches) == 1 else None,
                   previous=list(history[ref]) if ref else [], prediction=predict(text))
        row.update(decide(row, snapshot, len(matches) > 1))
        rows.append(row)
        if ref:
            history[ref].append(mid)
    return rows
