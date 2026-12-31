import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from reports import ROOT, build


class OutputTest(unittest.TestCase):
    def test_replay_replaces_outbox_and_keeps_message_text_inert(self):
        data = json.loads((ROOT / "sample.json").read_text(encoding="utf-8"))
        markup = "</script><script>alert(1)</script>"
        data["inbox"][0]["body"] += markup
        with TemporaryDirectory() as directory:
            folder = Path(directory)
            build(data, folder)
            rows = build(data, folder)["messages"]
            html = (folder / "inbox.html").read_text(encoding="utf-8")
            self.assertNotIn(markup, html)
            outbox = json.loads((folder / "outbox.json").read_text(encoding="utf-8"))
            self.assertEqual([r["in_reply_to"] for r in outbox],
                             [r["id"] for r in rows if r["action"] == "auto_reply"])
            self.assertEqual(len(outbox), 8)
