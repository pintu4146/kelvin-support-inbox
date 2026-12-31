"""Assemble one self-contained dashboard for the API and offline replay."""

import json
from functools import cache
from importlib.resources import files


@cache
def _template() -> str:
    """Cache only the shared page assets, never an inbox or customer data."""
    assets = files(__package__)
    page = assets.joinpath("index.html").read_text(encoding="utf-8")
    styles = assets.joinpath("styles.css").read_text(encoding="utf-8")
    script = assets.joinpath("inbox.js").read_text(encoding="utf-8")
    page = page.replace("/* STYLES */", styles.rstrip("\n"))
    return page.replace("/* SCRIPT */", script.rstrip("\n"))


def render_dashboard(report: dict | None = None) -> str:
    """Embed a replay or a JSON null that instructs the page to fetch the API."""
    # A literal closing script tag in a subject or body must stay inside JSON.
    payload = json.dumps(report, ensure_ascii=False).replace("<", r"\u003c")
    return _template().replace("<!--REPORT-->", payload)
