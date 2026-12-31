"""The replay and file boundary have no dependency on a web server."""

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from kelvin.config import DEFAULT_INPUT
from kelvin.source import DatasetError, load_service


class ServiceTest(unittest.TestCase):
    def test_callers_cannot_change_the_shared_snapshot(self):
        service = load_service(DEFAULT_INPUT)
        initial = service.report()
        service.report()["messages"].clear()
        service.outbox()[0]["body"] = "changed"
        self.assertEqual(service.report(), initial)
        self.assertNotEqual(service.outbox()[0]["body"], "changed")

    def test_invalid_files_fail_before_replay(self):
        folder = Path(self.enterContext(TemporaryDirectory()))
        source = folder / "bad.json"
        with self.assertRaises(DatasetError):
            load_service(source)
        for raw in ("{", "null", "{}", '{"inbox": []}'):
            with self.subTest(raw=raw):
                source.write_text(raw, encoding="utf-8")
                with self.assertRaises(DatasetError):
                    load_service(source)

    def test_duplicate_message_id_is_rejected_without_exposing_it(self):
        data = json.loads(DEFAULT_INPUT.read_text(encoding="utf-8"))
        data["inbox"][0]["id"] = data["inbox"][1]["id"] = "sensitive-id"
        folder = Path(self.enterContext(TemporaryDirectory()))
        source = folder / "duplicate.json"
        source.write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaises(DatasetError) as error:
            load_service(source)
        self.assertNotIn("sensitive-id", str(error.exception))
