import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from kelvin.config import DEFAULT_INPUT
from kelvin.reports import write_reports
from kelvin.service import InboxService


class OutputTest(unittest.TestCase):
    def test_replay_replaces_outbox_and_keeps_message_text_inert(self):
        data = json.loads(DEFAULT_INPUT.read_text(encoding="utf-8"))
        markup = "</script><script>alert(1)</script>"
        data["inbox"][0]["body"] += markup
        with TemporaryDirectory() as directory:
            folder = Path(directory)
            service = InboxService.from_data(data)
            write_reports(service, folder)
            write_reports(service, folder)
            rows = service.report()["messages"]
            html = (folder / "inbox.html").read_text(encoding="utf-8")
            self.assertNotIn(markup, html)
            outbox = json.loads((folder / "outbox.json").read_text(encoding="utf-8"))
            self.assertEqual(
                [r["in_reply_to"] for r in outbox],
                [r["id"] for r in rows if r["action"] == "auto_reply"],
            )
            self.assertEqual(len(outbox), 8)
