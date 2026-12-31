import unittest

from kelvin.domain.intent import predict


class IntentTests(unittest.TestCase):
    def test_status_in_english_and_hinglish(self):
        for message in (
            "Can you tell me when the technician will come?",
            "STATUS update for SR-96583",
            "What is the status of SR-96583?",
            "Can I get an update on SR-96583?",
            "When is my appointment?",
            "What is my ticket status?",
            "SR-96583 ki date kab hai?",
            "Kal technician kab aayega?",
            "Visit kab hoga?",
        ):
            with self.subTest(message=message):
                self.assertEqual(predict(message), "status")

    def test_abstains_on_ambiguous_and_non_service_messages(self):
        for message in (
            "",
            "SR-96583",
            "Technician",
            "When?",
            "What is my warranty status?",
            "Can I get an update on my payment?",
            "What is my refund status?",
            "My refund status please",
            "Payment status update",
            "Cancel my service request",
            "I need to change the visit date",
            "Check ticket status. My AC is on fire.",
        ):
            with self.subTest(message=message):
                self.assertEqual(predict(message), "other")
