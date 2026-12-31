"""Build the offline reports and optionally serve the same replay with FastAPI."""

import argparse
from collections import Counter
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path

from .config import DEFAULT_OUTPUT, Settings
from .reports import write_reports
from .source import DatasetError, load_service


def _summary(rows: list[dict], destination: Path) -> None:
    for row in rows:
        print(f"{row['id']:6} {row['action']:11} {row['category']:22} {row['queue']}")
    counts = Counter(row["action"] for row in rows)
    print(
        f"\n{len(rows)} emails | {counts['auto_reply']} local replies | "
        f"{counts['review']} for review | {counts['route']} routed | 0 sent externally"
    )
    print(f"Review: {(destination / 'inbox.html').resolve().as_uri()}")


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "input", type=Path, nargs="?", help="Inbox JSON file (default: sample.json)"
    )
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument(
        "--serve", action="store_true", help="Start FastAPI on the loopback interface"
    )
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args(argv)
    if not 1 <= args.port <= 65535:
        parser.error("--port must be between 1 and 65535")

    try:
        settings = Settings.from_env()
    except ValueError as exc:
        parser.error(str(exc))
    if args.input is not None:
        settings = replace(settings, input_path=args.input)
    try:
        service = load_service(settings.input_path)
        write_reports(service, args.output)
    except (DatasetError, OSError) as exc:
        parser.error(str(exc))
    _summary(service.report()["messages"], args.output)

    if args.serve:
        # The offline replay remains usable without third-party packages.
        try:
            import uvicorn

            from .main import create_app
        except ModuleNotFoundError as exc:
            parser.error(f"{exc}. Run: python -m pip install -r requirements.txt")
        app = create_app(settings, service=service)
        uvicorn.run(app, host="127.0.0.1", port=args.port)
