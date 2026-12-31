import json
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from kelvin.config import Settings
from kelvin.main import create_app

OUTPUT = Path(__file__).resolve().parents[1] / "output"
EMAIL = {"subject": "Service status", "body": "When is my visit for SR-40087?"}


class ApiTest(unittest.TestCase):
    def setUp(self):
        self.client = self.enterContext(TestClient(create_app(Settings())))

    def test_dashboard_and_openapi(self):
        dashboard = self.client.get("/")
        self.assertEqual(dashboard.status_code, 200)
        self.assertIn("Support inbox", dashboard.text)
        paths = self.client.get("/openapi.json").json()["paths"]
        self.assertIn("post", paths["/api/trial"])
        for path in ("/api/inbox", "/api/outbox"):
            self.assertIn("get", paths[path])

    def test_api_matches_replay_files(self):
        for path, filename in (("/api/inbox", "decisions.json"), ("/api/outbox", "outbox.json")):
            with self.subTest(path=path):
                expected = json.loads((OUTPUT / filename).read_text(encoding="utf-8"))
                self.assertEqual(self.client.get(path).json(), expected)

    def test_trial_is_isolated_and_safety_overrides_status(self):
        before = self.client.get("/api/outbox").json()
        trial = self.client.post("/api/trial", json=EMAIL).json()
        self.assertEqual(trial["id"], "trial")
        self.assertEqual(trial["action"], "auto_reply")
        self.assertIn("12 Dec 2026, 14:00–17:00 IST", trial["reply"])
        hazard = dict(EMAIL, body=EMAIL["body"] + " I smell burning plastic.")
        held = self.client.post("/api/trial", json=hazard).json()
        self.assertEqual(held["action"], "review")
        self.assertEqual(held["priority"], "urgent")
        self.assertIsNone(held["reply"])
        self.assertEqual(self.client.post("/api/trial", json=EMAIL).json(), trial)
        self.assertEqual(self.client.get("/api/outbox").json(), before)

    def test_trial_rejects_invalid_input_without_echoing_it(self):
        for payload in (
            {},
            dict(EMAIL, subject="  "),
            dict(EMAIL, body=""),
            dict(EMAIL, subject="private" + "x" * 154),
            dict(EMAIL, body="private" + "x" * 1394),
            dict(EMAIL, sender="private@example.com"),
        ):
            with self.subTest(fields=list(payload)):
                response = self.client.post("/api/trial", json=payload)
                self.assertEqual(response.status_code, 422)
                self.assertNotIn("private", response.text)
