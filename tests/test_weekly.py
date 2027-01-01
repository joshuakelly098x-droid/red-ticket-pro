"""The Monday summary lists only what the owner can act on that week."""
import datetime as dt
import importlib.util
import pathlib
import unittest
from unittest import mock

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "alerts" / "check.py"
SPEC = importlib.util.spec_from_file_location("checker_weekly", SCRIPT)
checker = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(checker)

ISSUE = {"state": "open", "body": "- 2027-01-04 11:00 register\n- 2027-01-05 13:00 sale\n- 2027-01-11 11:00 sale\n"
         "https://www.liverpoolfc.com/tickets/match/a-v-b"}
RULES = {"a-v-b": {"status": "yes", "name": "A v B", "skip": ["2027-01-05 13:00"], "closes": "2027-01-05 10:00"}}


class WeeklyTest(unittest.TestCase):
    def test_lists_this_week_without_skipped_times(self):
        now = dt.datetime(2027, 1, 3, 8)
        self.assertEqual(checker.week_lines([ISSUE], RULES, dt.datetime(2027, 1, 4), now),
                         ["Mon 04 Jan 11:00 Registration opens: A v B", "Tue 05 Jan 10:00 Registration CLOSES: A v B"])

    def test_scheduled_once_and_not_too_early(self):
        saved, sent = [], []

        def api(method, path, body=None):
            if method == "POST":
                saved.append(dict(body, number=1))
            return list(saved)

        with mock.patch.object(checker, "api", api), \
                mock.patch.object(checker, "all_issues", return_value=[ISSUE]), \
                mock.patch.object(checker, "notify", side_effect=lambda *a: sent.append(a) or True):
            checker.weekly_summary(RULES, dt.datetime(2027, 1, 1, 12))
            self.assertEqual(sent, [])
            checker.weekly_summary(RULES, dt.datetime(2027, 1, 3, 8))
            checker.weekly_summary(RULES, dt.datetime(2027, 1, 4, 8))
        self.assertEqual(len(sent), 1)




class RegisteredTest(unittest.TestCase):
    def test_only_the_owner_can_mark_registered(self):
        issues = [{"title": "registered: a-v-b", "author_association": "OWNER"},
                  {"title": "registered: c-v-d", "author_association": "NONE"}]
        with mock.patch.object(checker, "api", return_value=issues), \
                mock.patch.dict(checker.os.environ, {"GITHUB_REPOSITORY_OWNER": "me"}):
            self.assertEqual(checker.registered_slugs(), {"a-v-b"})

    def test_registered_match_drops_registration_lines(self):
        rules = {"a-v-b": dict(RULES["a-v-b"], done=True)}
        self.assertEqual(checker.week_lines([ISSUE], rules, dt.datetime(2027, 1, 4), dt.datetime(2027, 1, 3)), [])


if __name__ == "__main__":
    unittest.main()
