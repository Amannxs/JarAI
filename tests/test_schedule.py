import unittest
from datetime import datetime
from unittest.mock import patch

from api.schedule import IST, schedule_status, summary


class ScheduleTest(unittest.TestCase):
    def setUp(self):
        self.workflow = dict(state="active", created_at="2026-12-30T05:04:00Z")
        self.triggers = dict(schedule=[dict(cron="30 2 * * *")])
        self.now = datetime(2026, 12, 30, 11, tzinfo=IST)

    def status(self, *runs):
        return summary(self.workflow, self.triggers, runs, self.now, self.now)

    def test_new_schedule(self):
        result = self.status()
        self.assertEqual(result["today"], "Created after today’s slot")
        self.assertIsNone(result["last"])
        self.assertEqual(result["upcoming"], datetime(2026, 12, 31, 8, tzinfo=IST))

    def test_before_and_after_slot(self):
        self.now = self.now.replace(day=31, hour=1)
        self.assertEqual(self.status()["upcoming"], self.now.replace(hour=8))
        self.now = self.now.replace(hour=8)
        self.assertEqual(self.status()["today"], "No run recorded")
        self.assertEqual(self.status()["upcoming"], datetime(2027, 1, 1, 8, tzinfo=IST))

    def test_disabled(self):
        self.workflow["state"] = "disabled_manually"
        self.assertFalse(self.status()["enabled"])
        self.assertIsNone(self.status()["upcoming"])

    def test_failed(self):
        run = dict(id=42, created_at="2026-12-30T02:39:00Z", conclusion="failure")
        self.assertEqual(self.status(run)["today"], "Failure")
        self.assertTrue(self.status(run)["enabled"])

    @patch("api.schedule.read_status", return_value=None)
    def test_unknown(self, _):
        self.assertIsNone(schedule_status()["enabled"])

    def test_backup_and_next_day(self):
        self.triggers["schedule"].append(dict(cron="17 4 * * *"))
        self.now = datetime(2026, 12, 31, 9, tzinfo=IST)
        status = self.status()
        self.assertEqual(status["daily"].hour, 8)
        self.assertEqual(status["backup"], self.now.replace(minute=47))
        self.assertEqual(status["upcoming"], status["backup"])
        self.assertIn("backup pending", status["today"])
        self.now = status["backup"]
        self.assertEqual(self.status()["upcoming"], datetime(2027, 1, 1, 8, tzinfo=IST))
