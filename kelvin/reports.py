"""Persist simulated decisions without depending on the web server."""

import json
from pathlib import Path
from tempfile import NamedTemporaryFile

from .service import InboxService
from .web import render_dashboard


def _replace(path: Path, text: str) -> None:
    """Keep readers from observing a partially written report."""
    file = NamedTemporaryFile(
        mode="w", dir=path.parent, encoding="utf-8", newline="\n", delete=False
    )
    temporary = Path(file.name)
    try:
        with file:
            file.write(text)
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def write_reports(service: InboxService, destination: Path) -> None:
    report = service.report()
    html = render_dashboard(report)
    destination.mkdir(parents=True, exist_ok=True)
    for name, value in (("decisions", report), ("outbox", service.outbox())):
        _replace(
            destination / f"{name}.json", json.dumps(value, ensure_ascii=False, indent=2) + "\n"
        )
    _replace(destination / "inbox.html", html)
