"""Build the offline reports and optionally start FastAPI with Uvicorn."""

import argparse
from collections import Counter
from pathlib import Path

from reports import ROOT, build, read_input


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, nargs="?", default=ROOT / "sample.json")
    parser.add_argument("--output", type=Path, default=ROOT / "output")
    parser.add_argument("--serve", action="store_true", help="Start the FastAPI dashboard and API")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    data = read_input(args.input)
    report = build(data, args.output)
    rows = report["messages"]
    for row in rows:
        print(f"{row['id']:6} {row['action']:11} {row['category']:22} {row['queue']}")
    counts = Counter(row["action"] for row in rows)
    print(f"\n{len(rows)} emails | {counts['auto_reply']} local replies | "
          f"{counts['review']} for review | {counts['route']} routed | 0 sent externally")
    print(f"Review: {(args.output / 'inbox.html').resolve().as_uri()}")
    if args.serve:
        try:
            import uvicorn
            from api import app
        except ModuleNotFoundError as exc:
            parser.error(f"{exc}. Run: python -m pip install -r requirements.txt")
        app.state.export = data["open_tickets_export"]
        app.state.report = report
        uvicorn.run(app, host="127.0.0.1", port=args.port)


if __name__ == "__main__":
    main()
