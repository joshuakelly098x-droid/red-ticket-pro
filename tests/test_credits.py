"""Credit requirements are read from the line under each sale title."""
import datetime as dt
import importlib.util
import pathlib
import unittest

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "alerts" / "check.py"
SPEC = importlib.util.spec_from_file_location("checker_credits", SCRIPT)
checker = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(checker)

PAGE = (
    '<section aria-label="Season Ticket Holders and All Red Members" class="x">'
    '<time class="a__saleDate__b" dateTime="2027-01-04T13:00" data-testid="x__sale-date">Mon</time>'
    '<span data-testid="ticketing-accordion-list-item__title">Season Ticket Holders and All Red Members</span>'
    '<span class="a__assistiveText__b" data-testid="ticketing-accordion-list-item__assistive-text">'
    'with a FA Cup Away Match Credit Balance of 4</span>'
    '<article class="z"><p>Buy online from 1pm.</p></article></section>')


class CreditsTest(unittest.TestCase):
    def setUp(self):
        self.sales = checker.sale_conditions(PAGE, dt.datetime(2027, 1, 1))
        self.entry = {"sales": self.sales, "competition": "FA Cup", "home": False}

    def status(self, credits):
        profile = {"type": "member", "credits": credits}
        return checker.own_rule({"status": "no"}, self.entry, profile).get("status")

    def test_requirement_is_part_of_the_title(self):
        self.assertEqual(self.sales["2027-01-04 13:00"][0]["title"],
                         "Season Ticket Holders and All Red Members with a FA Cup Away Match Credit Balance of 4")

    def test_too_few_credits_stays_no(self):
        self.assertEqual(self.status({"FA Cup away": "0"}), "no")

    def test_blank_credits_stays_no(self):
        self.assertEqual(self.status({}), "no")

    def test_enough_credits_lifts_no(self):
        self.assertIsNone(self.status({"FA Cup away": "4"}))
