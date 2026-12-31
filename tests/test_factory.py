import json
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fastapi.testclient import TestClient

from kelvin.config import DEFAULT_INPUT, Settings
from kelvin.main import create_app
from kelvin.source import DatasetError, load_service


class FactoryTest(unittest.TestCase):
    def setUp(self):
        self.input_path = Path(self.enterContext(TemporaryDirectory())) / "alternate.json"
        data = json.loads(DEFAULT_INPUT.read_text(encoding="utf-8"))
        data["inbox"] = [m for m in data["inbox"] if m["id"] == "m05"]
        tickets = data["open_tickets_export"]["tickets"]
        next(t for t in tickets if t["ticket"] == "SR-40087")["slot"] = "08:30-10:00"
        self.input_path.write_text(json.dumps(data), encoding="utf-8")

    def test_running_apps_do_not_share_reports_or_ticket_indexes(self):
        self.enterContext(patch.dict(os.environ))
        os.environ.pop("KELVIN_INPUT", None)
        default = self.enterContext(TestClient(create_app()))
        alternate = create_app(Settings(input_path=self.input_path))
        custom = self.enterContext(TestClient(alternate))
        email = {"subject": "Service status", "body": "When is my visit for SR-40087?"}

        for client, count, window in ((default, 24, "14:00–17:00"), (custom, 1, "08:30–10:00")):
            with self.subTest(window=window):
                inbox = client.get("/api/inbox")
                self.assertIn("no-store", inbox.headers["cache-control"])
                rows = inbox.json()["messages"]
                self.assertEqual(len(rows), count)
                self.assertIn(window, next(m["reply"] for m in rows if m["id"] == "m05"))
                trial = client.post("/api/trial", json=email)
                self.assertIn("no-store", trial.headers["cache-control"])
                self.assertIn(window, trial.json()["reply"])
                self.assertEqual(client.post("/trial", json=email).json(), trial.json())

    def test_factory_reads_environment_at_creation(self):
        with patch.dict(os.environ, KELVIN_INPUT=str(self.input_path)):
            with TestClient(create_app()) as client:
                self.assertEqual(client.get("/healthz").json(), {"status": "ok"})
                rows = client.get("/api/inbox").json()["messages"]
                self.assertEqual([row["id"] for row in rows], ["m05"])

    def test_service_injection_skips_file_io_and_can_disable_docs(self):
        service = load_service(self.input_path)
        config = Settings(input_path=self.input_path.with_name("missing.json"), docs_enabled=False)
        with TestClient(create_app(config, service=service)) as client:
            self.assertEqual(client.get("/docs").status_code, 404)
            self.assertEqual(client.get("/openapi.json").status_code, 404)
            self.assertEqual(client.get("/api/inbox").json(), service.report())

    def test_invalid_dataset_stops_startup_without_echoing_data(self):
        data = json.loads(self.input_path.read_text(encoding="utf-8"))
        data["inbox"][0]["received"] = "private-value"
        self.input_path.write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaises(DatasetError) as error:
            with TestClient(create_app(Settings(input_path=self.input_path))):
                self.fail("Invalid input should stop startup")
        self.assertIn("inbox[0].received", str(error.exception))
        self.assertNotIn("private-value", str(error.exception))
