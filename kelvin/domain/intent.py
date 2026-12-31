"""Local nearest-example classifier. A status prediction still needs policy checks."""

import re
from collections import Counter
from math import log, sqrt
from typing import Literal

# Hand-written examples, independent of customer records. No API or saved model.
STATUS = (
    "Ticket status",
    "Share ticket status",
    "Ticket status for tomorrow",
    "When will they visit",
    "When is the visit date",
    "Share a progress update",
    "Update on repair status",
    "When is the repair scheduled",
    "When is my appointment time",
    "Confirm my appointment date",
    "What is the visit date",
    "Is tomorrow's visit confirmed",
    "What time will the engineer arrive",
    "When will the technician come",
    "Is the slot booked for tomorrow",
    "Repair kab hoga batao ji",
    "Visit ki date kab hai",
    "Mera technician kab aayega ji",
    "Service ke liye kab ayega technician",
)
OTHER = (
    "Refund status for my order",
    "When do I get my money back",
    "Returned goods refund pending",
    "Please cancel my appointment",
    "Cancel the visit",
    "Cancellation status",
    "Payment status",
    "Fire hazard report",
    "Reschedule my booked slot",
    "Change the visit date",
    "Book a new installation",
    "Repair failed and leaking again",
    "Technician was rude and demanded cash",
    "Nobody called or came today",
    "Another mail and still nobody here",
    "Very disappointed with the technician",
    "Safety issue burning smell",
    "Is this safe to use",
    "Warranty claim status and documents",
    "Invoice payment overdue",
    "Partnership with our support platform",
)

_STOP = set("the and for are can you my please service request ticket will what get".split())


def _terms(text: str) -> set[str]:
    return set(re.findall(r"[a-z]{3,}", text.casefold())) - _STOP


_docs = [_terms(example) for example in STATUS + OTHER]
_df = Counter(word for doc in _docs for word in doc)
_idf = {word: 1 + log((len(_docs) + 1) / (count + 1)) for word, count in _df.items()}


def _vector(words: set[str]) -> dict[str, float]:
    # Binary term frequency prevents repeated words from dominating a message.
    weights = {word: _idf.get(word, 1.0) for word in words}
    norm = sqrt(sum(weight**2 for weight in weights.values())) or 1
    return {word: weight / norm for word, weight in weights.items()}


_vectors = [_vector(doc) for doc in _docs]


def predict(text: str) -> Literal["status", "other"]:
    """Compare cosine similarities. Weak matches and close calls go to review."""
    query = _vector(_terms(text))
    scores = [sum(query.get(w, 0) * v for w, v in doc.items()) for doc in _vectors]
    status = max(scores[: len(STATUS)])
    other = max(scores[len(STATUS) :])
    # Conservative demo heuristics, not calibrated probabilities.
    if status >= 0.60 and status - other >= 0.15:
        return "status"
    return "other"
