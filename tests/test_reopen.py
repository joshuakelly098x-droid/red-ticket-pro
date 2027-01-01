"""An alert closed for having no dates must reopen when the same date returns."""
import importlib.util
import os
import pathlib
import unittest
from unittest import mock

PATH = pathlib.Path(__file__).resolve().parents[1] / "alerts" / "check 3.py"
spec = importlib.util.spec_from_file_location("checker_reopen", PATH)
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)


class ReopenTest(unittest.TestCase):
    def test_close_then_reopen(self):
        issues, patches, page = {}, [], {"text": ""}

        def api(method, path, body=None):
            if method == "GET":
                return [dict(i) for i in issues.values()] if "ticket-alert" in path else []
            if method == "POST" and path == "/issues" and "ticket-alert" in body["labels"]:
                issues[1] = dict(body, number=1, state="open")
            elif method == "PATCH":
                patches.append(body)
                issues[1].update(body)
            return {}

        def get(url):
            if url.endswith(("/tickets", "/tickets-availability")):
                return "/tickets/match/a-v-b"
            return page["text"]

        def run(text):
            page["text"] = text
            checker.main()

        dated = "On sale Fri 1 Jan 2100, 11:00am"
        # Everything that would reach the network is replaced, so nothing real is sent.
        with mock.patch.object(checker, "api", api), \
                mock.patch.object(checker, "get", get), \
                mock.patch.object(checker, "notify", return_value=True), \
                mock.patch.object(checker, "load_rules", return_value={}), \
                mock.patch.object(checker.time, "sleep"), \
                mock.patch.dict(os.environ, {"GITHUB_REPOSITORY_OWNER": "test", "GITHUB_EVENT_NAME": "push"}):
            run(dated)
            self.assertEqual(issues[1]["state"], "open")
            run("")
            self.assertEqual(issues[1]["state"], "closed")
            count = len(patches)
            run("")
            self.assertEqual(len(patches), count, "a closed alert was closed again")
            run(dated)
            self.assertEqual(issues[1]["state"], "open")


if __name__ == "__main__":
    unittest.main()
