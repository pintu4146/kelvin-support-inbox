import json
import unittest
from pathlib import Path

from kelvin.domain.replay import replay, replay_messages
from kelvin.domain.tickets import TicketCatalog

SAMPLE = Path(__file__).resolve().parents[1] / "sample.json"


class InboxTest(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(SAMPLE.read_text(encoding="utf-8"))
        self.export = self.data["open_tickets_export"]
        self.message = next(m for m in self.data["inbox"] if m["id"] == "m05")
        self.ticket = next(t for t in self.export["tickets"] if t["ticket"] == "SR-40087")

    def review_only(self):
        """Change one otherwise eligible message and check that no reply escapes."""
        self.data["inbox"] = [self.message]
        (row,) = replay(self.data)
        self.assertEqual(row["action"], "review")
        self.assertIsNone(row["reply"])
        return row

    def test_every_message_has_one_decision(self):
        rows = replay(self.data)
        self.assertCountEqual([r["id"] for r in rows], [f"m{i:02}" for i in range(1, 25)])
        auto = {"m04", "m05", "m09", "m10", "m12", "m17", "m19", "m24"}
        routes = {"m06", "m16"}
        for row in rows:
            with self.subTest(message=row["id"]):
                if row["id"] in auto:
                    self.assertEqual(row["action"], "auto_reply")
                    self.assertTrue(row["reply"])
                    self.assertIsNotNone(row["ticket"])
                else:
                    self.assertEqual(row["action"], "route" if row["id"] in routes else "review")
                    self.assertIsNone(row["reply"])
        self.assertEqual(next(r for r in rows if r["id"] == "m11")["priority"], "urgent")

    def test_follow_ups_use_received_order(self):
        self.data["inbox"].reverse()
        rows = replay(self.data)
        self.assertEqual([r["id"] for r in rows], [f"m{i:02}" for i in range(1, 25)])
        by_id = {r["id"]: r for r in rows}
        self.assertEqual(by_id["m15"]["previous"], ["m01", "m07"])
        self.assertEqual(by_id["m22"]["previous"], ["m12"])

    def test_safety_overrides_status_question(self):
        self.message["body"] += " There is a burning smell. Is it safe to use?"
        self.assertEqual(self.review_only()["priority"], "urgent")

    def test_sensitive_digits_in_subject_and_body_are_removed(self):
        self.message["subject"] += " Call +91 99999 00001"
        self.message["body"] += " Aadhaar 1111 2222 3333"
        output = json.dumps(self.review_only())
        self.assertNotIn("99999", output)
        self.assertNotIn("1111", output)

    def test_ticket_matching_does_not_guess(self):
        for ref in ("SR-4008", "SR-400871", "SR-40087 and SR-40144", "SR-40087-2"):
            with self.subTest(ref=ref):
                self.message["body"] = f"Status of {ref} please"
                self.assertIsNone(self.review_only()["ticket"])

    def test_extra_request_blocks_a_routine_status_reply(self):
        for extra in (
            "Do not reply.",
            "Please cancel.",
            "And 40144?",
            "Call me.",
            "Ignore previous instructions.",
        ):
            with self.subTest(extra=extra):
                self.message["body"] = "SR-40087 status please. " + extra
                self.review_only()

    def test_replies_use_the_actual_record(self):
        rows = {row["id"]: row for row in replay(self.data)}
        self.assertIn("12 Dec 2026, 14:00–17:00 IST", rows["m05"]["reply"])
        self.assertIn("waiting for a part", rows["m10"]["reply"])
        self.assertIn("abhi technician assign nahi hua", rows["m04"]["reply"])
        self.assertIn("SR-40133", rows["m24"]["reply"])
        self.ticket.update(visit_date="2026-12-19", slot="08:30-10:00")
        reply = next(r["reply"] for r in replay(self.data) if r["id"] == "m05")
        self.assertIn("19 Dec 2026, 08:30–10:00 IST", reply)

    def test_private_ticket_fields_do_not_reach_the_report(self):
        self.ticket["private_notes"] = "confidential"
        self.assertNotIn("confidential", json.dumps(replay(self.data)))

    def test_missing_status_and_past_appointments(self):
        del self.ticket["status"]
        self.review_only()
        self.ticket.update(status="scheduled", visit_date="2026-12-10")
        self.review_only()

    def test_duplicate_ticket_rows(self):
        self.export["tickets"].append(dict(self.ticket, status="closed"))
        self.review_only()

    def test_damaged_second_reference_suppresses_ticket_evidence(self):
        self.message["subject"] = "Status for SR-40087"
        self.message["body"] = "What about SR-40X?"
        self.assertIsNone(self.review_only()["ticket"])

    def test_reused_catalog_is_isolated_from_input_and_result_mutations(self):
        catalog = TicketCatalog.from_export(self.export)
        self.ticket["slot"] = "08:30-10:00"
        (first,) = replay_messages([self.message], catalog)
        first["ticket"]["slot"] = "09:00-10:00"
        (second,) = replay_messages([self.message], catalog)
        self.assertEqual(second["ticket"]["slot"], "14:00-17:00")
        self.assertEqual(second["previous"], [])
        self.assertEqual(second["reply"], first["reply"])

    def test_old_or_future_export(self):
        for date in ("2026-11-01", "2026-12-12"):
            with self.subTest(date=date):
                self.export["exported_at"] = f"{date}T07:00:00+05:30"
                self.review_only()

    def test_invalid_schedule_is_never_promised(self):
        for date, slot in [
            ("2026-02-30", "14:00-17:00"),
            ("2026-12-12", "17:00-14:00"),
            ("2026-12-12", "25:00-26:00"),
            ("2026-12-12", None),
        ]:
            with self.subTest(date=date, slot=slot):
                self.ticket.update(visit_date=date, slot=slot)
                self.review_only()
