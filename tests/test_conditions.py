"""Sale conditions are read from the club's dated page sections."""
import datetime as dt
import importlib.util
import pathlib
import unittest
from unittest import mock

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "alerts" / "check 3.py"
SPEC = importlib.util.spec_from_file_location("checker_conditions", SCRIPT)
checker = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(checker)


def section(title, when, body):
    # Same shape as the club's match pages.
    return (f'<section aria-label="{title}" class="x"><time class="y" dateTime="{when}" '
            'data-testid="ticketing-accordion-list-item__sale-date">d</time>'
            f'<div><article class="z">{body}</article></div></section>')


class ConditionsTest(unittest.TestCase):
    def test_reads_each_dated_section(self):
        page = (section("Balance of 2", "2027-01-05T15:00",
                        "<p>Buy online from 3pm Tuesday until 7.30am Wednesday.</p><p>Non- guaranteed sale - one ticket.</p>")
                + section("Wheelchair bay", "2027-01-05T15:00", "<p>Only members who registered.</p>")
                + section("Old sale", "2026-12-01T10:00", "<p>Gone.</p>"))
        found = checker.sale_conditions(page, dt.datetime(2027, 1, 1))
        self.assertEqual(list(found), ["2027-01-05 15:00"])
        first, second = found["2027-01-05 15:00"]
        self.assertEqual(first["title"], "Balance of 2")
        self.assertEqual(first["summary"], "Buy online from 3pm Tuesday until 7.30am Wednesday. Not guaranteed.")
        self.assertEqual(second["summary"], "Only members who registered.")

    def test_unknown_layout_reads_nothing(self):
        self.assertEqual(checker.sale_conditions("<p>Sale Tue 5 Jan</p>", dt.datetime(2027, 1, 1)), {})




class RetryTest(unittest.TestCase):
    def test_failed_pages_are_tried_again(self):
        calls = []

        def get(url):
            calls.append(url)
            if len(calls) <= 3:
                raise OSError("timed out")
            return "ok"

        paths = ["/a", "/b", "/c", "/d"]
        with mock.patch.object(checker, "get", get), mock.patch.object(checker.time, "sleep"):
            self.assertEqual(checker.fetch_pages(paths), dict.fromkeys(paths, "ok"))
        self.assertEqual(len(calls), 7)




class PageEntryTest(unittest.TestCase):
    def test_reads_kickoff_and_competition_from_the_header(self):
        page = "Back 20:00 / WED 13 JAN Liverpool Crystal Palace Anfield Carabao Cup USEFUL INFORMATION"
        self.assertEqual(checker.page_entry(page, {}), {"kickoff": "13 JAN 20:00", "competition": "Carabao Cup", "home": True})




class MembershipTest(unittest.TestCase):
    ENTRY = {"competition": "Carabao Cup", "home": True, "sales": {
        "2027-01-05 15:00": [{"title": "Members with a League Cup Home Match Credit Balance of 2"}],
        "2027-01-07 11:00": [{"title": "All Red Members who have registered"}]}}

    def test_skips_only_what_is_clearly_not_for_the_owner(self):
        profile = {"type": "member", "credits": {"League Cup home": "0"}}
        self.assertEqual(checker.own_rule({}, self.ENTRY, profile)["skip"], ["2027-01-05 15:00"])

    def test_unknown_credits_keep_the_alert(self):
        self.assertEqual(checker.own_rule({}, self.ENTRY, {"type": "member"})["skip"], [])

    def test_without_membership_the_hand_rule_stands(self):
        self.assertEqual(checker.own_rule({"status": "no"}, self.ENTRY, {}), {"status": "no"})


if __name__ == "__main__":
    unittest.main()
