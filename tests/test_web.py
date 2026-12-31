import json
import unittest

from kelvin.web import render_dashboard


class DashboardTest(unittest.TestCase):
    def test_offline_data_round_trips_without_closing_the_script(self):
        body = "₹500 </ScRiPt><script>alert(1)</script> <!--REPORT-->"
        report = {"messages": [{"body": body}]}
        html = render_dashboard(report)
        payload = html.split('<script type="application/json" id="data">')[1].split("</script>")[0]
        self.assertNotIn("<", payload)
        self.assertEqual(json.loads(payload), report)

    def test_api_page_does_not_reuse_previous_replay_data(self):
        render_dashboard({"messages": [{"body": "offline-only message"}]})
        page = render_dashboard()
        self.assertNotIn("offline-only message", page)
        self.assertIn('<script type="application/json" id="data">null</script>', page)
        self.assertIn('fetch("/api/inbox"', page)
        self.assertIn('fetch("/api/trial"', page)
