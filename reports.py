"""Shared data preparation for the FastAPI service and offline reports."""

import json
from pathlib import Path

from inbox import replay

ROOT = Path(__file__).resolve().parent


def read_input(path=ROOT / "sample.json"):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def decisions(data):
    return {
        "mode": "simulation",
        "snapshot": data["open_tickets_export"]["exported_at"],
        "messages": replay(data),
    }


def outbox(report):
    return [
        {"in_reply_to": row["id"], "ticket": row["ticket"]["ticket"],
         "subject": "Re: " + row["subject"], "body": row["reply"]}
        for row in report["messages"] if row["action"] == "auto_reply"
    ]


def dashboard(report=None):
    # A null payload makes the served dashboard request data from FastAPI.
    # Escape HTML delimiters in the embedded offline copy.
    payload = json.dumps(report, ensure_ascii=False).replace("<", r"\u003c")
    return (ROOT / "review.html").read_text(encoding="utf-8").replace("<!--REPORT-->", payload)


def build(data, destination):
    report = decisions(data)
    destination.mkdir(parents=True, exist_ok=True)
    for name, value in (("decisions", report), ("outbox", outbox(report))):
        (destination / f"{name}.json").write_text(
            json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
        )
    page = dashboard(report)
    (destination / "inbox.html").write_text(page, encoding="utf-8", newline="\n")
    return report
