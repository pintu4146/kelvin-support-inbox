"""Build the local outbox and a self-contained inbox reviewer."""

import argparse
from collections import Counter
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path

from inbox import replay

ROOT = Path(__file__).resolve().parent


def build(data, destination):
    rows = replay(data)
    outbox = [
        {"in_reply_to": row["id"], "ticket": row["ticket"]["ticket"],
         "subject": "Re: " + row["subject"], "body": row["reply"]}
        for row in rows if row["action"] == "auto_reply"
    ]
    report = {"mode": "simulation", "snapshot": data["open_tickets_export"]["exported_at"],
              "messages": rows}
    destination.mkdir(parents=True, exist_ok=True)
    for name, value in (("decisions", report), ("outbox", outbox)):
        (destination / f"{name}.json").write_text(
            json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
        )
    # Never interpolate message contents into markup or executable JS.
    payload = json.dumps(report, ensure_ascii=False).replace("<", r"\u003c")
    page = (ROOT / "review.html").read_text(encoding="utf-8").replace("<!--REPORT-->", payload)
    (destination / "inbox.html").write_text(page, encoding="utf-8", newline="\n")
    return rows, page


def serve(data, page, port):
    """Optional, loopback-only playground. Each test email starts with no history."""
    export = data["open_tickets_export"]

    class Handler(BaseHTTPRequestHandler):
        def respond(self, content, mime):
            encoded = content.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", mime + "; charset=utf-8")
            self.send_header("Content-Length", str(len(encoded)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(encoded)

        def do_GET(self):
            if self.path == "/":
                self.respond(page, "text/html")
            else:
                self.send_error(404)

        def do_POST(self):
            if self.path != "/trial" or self.headers.get("Content-Type") != "application/json":
                return self.send_error(400)
            try:
                size = int(self.headers["Content-Length"])
                if not 0 < size <= 8192:
                    return self.send_error(413)
                fields = json.loads(self.rfile.read(size))
                message = {"id": "trial", "received": export["exported_at"],
                           "body": fields["body"], "subject": fields["subject"]}
                if not all(isinstance(message[k], str) for k in ("body", "subject")):
                    return self.send_error(400)
            except (TypeError, ValueError, KeyError):
                return self.send_error(400)
            row, = replay({"inbox": [message], "open_tickets_export": export})
            self.respond(json.dumps(row), "application/json")

    with ThreadingHTTPServer(("127.0.0.1", port), Handler) as server:
        print(f"Open http://127.0.0.1:{server.server_port}/  (Ctrl+C to stop)", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, nargs="?", default=ROOT / "sample.json")
    parser.add_argument("--output", type=Path, default=ROOT / "output")
    parser.add_argument("--serve", action="store_true", help="Enable the optional test email form")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    data = json.loads(args.input.read_text(encoding="utf-8-sig"))
    rows, page = build(data, args.output)
    for row in rows:
        print(f"{row['id']:6} {row['action']:11} {row['category']:22} {row['queue']}")
    counts = Counter(row["action"] for row in rows)
    print(f"\n{len(rows)} emails | {counts['auto_reply']} local replies | "
          f"{counts['review']} for review | {counts['route']} routed | 0 sent externally")
    print(f"Review: {(args.output / 'inbox.html').resolve().as_uri()}")
    if args.serve:
        serve(data, page, args.port)


if __name__ == "__main__":
    main()
