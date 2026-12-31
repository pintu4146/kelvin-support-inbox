"""Mask sample contact details before classification, matching and display."""

import re

_PERSONAL = re.compile(r"(?<!\d)\+?\d(?:[ .()-]*\d){9,}(?!\d)|[\w.+-]+@[\w.-]+\.\w+")
REDACTED = "[redacted]"


def mask(text: str) -> str:
    return _PERSONAL.sub(REDACTED, text)
