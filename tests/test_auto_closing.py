import importlib.util, pathlib, unittest

spec = importlib.util.spec_from_file_location("check_auto", pathlib.Path(__file__).parent.parent / "alerts" / "check.py")
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)

def group(title, details=""):
    return {"title": title, "details": details}

class AutoClosingTest(unittest.TestCase):
    def test_reads_closing_time(self):
        sales = {"2027-01-04 11:00": [group("Additional Members Sale Registration",
                 "Registration will open online from 11am Monday 4 January until 10am Tuesday 5 January.")]}
        self.assertEqual(check.registration_closes(sales, {}, {}), "2027-01-05 10:00")

    def test_rolls_into_next_year(self):
        sales = {"2026-12-31 11:00": [group("Members Registration",
                 "Registration: Opens 11am Thursday 31 December until 12.30pm Saturday 2 January.")]}
        self.assertEqual(check.registration_closes(sales, {}, {}), "2027-01-02 12:30")

    def test_ignores_groups_the_owner_cannot_join(self):
        sales = {"2027-01-04 10:00": [group("Young Adult Area Ballot",
                 "Registration: Opens 10am Monday 4 January until 9am Tuesday 5 January."),
                 group("Local General Ballot")]}
        self.assertEqual(check.registration_closes(sales, {}, {}), "")
        self.assertEqual(check.never_for_me(sales), {"2027-01-04 10:00"})

    def test_keeps_a_time_with_any_open_group(self):
        sales = {"2027-01-05 15:00": [group("All Red Members with a Credit Balance of 2"),
                                      group("Members who require a wheelchair bay")]}
        self.assertEqual(check.never_for_me(sales), set())

if __name__ == "__main__":
    unittest.main()
