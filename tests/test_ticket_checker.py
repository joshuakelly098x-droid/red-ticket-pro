"""Regression tests for the ticket-alert checker."""
import datetime as dt
import importlib.util
import pathlib
import unittest

SCRIPT = pathlib.Path(__file__).parents[1] / "alerts" / "check 3.py"
SPEC = importlib.util.spec_from_file_location("ticket_checker", SCRIPT)
checker = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(checker)


class SaleDateTests(unittest.TestCase):
    def test_parses_am_pm_and_classifies_registration(self):
        now = dt.datetime(2027, 1, 1, 0, 0)
        text = "Registration opens Mon 4 Jan 2027 10:00am"
        self.assertEqual(
            checker.sale_dates(text, now),
            ["2027-01-04 10:00 register"],
        )

    def test_converts_noon_and_midnight(self):
        now = dt.datetime(2027, 1, 1)
        text = "Sale Mon 4 Jan 2027 12:00pm and sale Tue 5 Jan 2027 12:00am"
        self.assertEqual(
            checker.sale_dates(text, now),
            ["2027-01-04 12:00 sale", "2027-01-05 00:00 sale"],
        )

    def test_excludes_past_dates(self):
        now = dt.datetime(2027, 1, 5, 12, 0)
        self.assertEqual(checker.sale_dates("Sale Mon 4 Jan 2027 10:00am", now), [])

    def test_empty_fixture_has_no_upcoming_alert(self):
        self.assertFalse(checker.has_upcoming_alert([], ""))

    def test_upcoming_date_keeps_alert_active(self):
        self.assertTrue(checker.has_upcoming_alert(["2027-01-06 10:00 sale"], ""))

    def test_upcoming_registration_keeps_alert_active(self):
        self.assertTrue(checker.has_upcoming_alert([], "2027-01-06 10:00"))


if __name__ == "__main__":
    unittest.main()
