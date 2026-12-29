import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
from filter_ads import filter_ads

TODAY = date(2026, 12, 29)
DUTY = "Upload invoices to customer portals."


def ad(company="Acme", evidence=DUTY, posted="2026-12-01", *, extra=()):
    return {"company": company, "job_title": "AR Specialist", "posted": posted, "link": "x",
            "portals": ["Customer portals"], "evidence": [evidence], "lines": [evidence, *extra]}


def reasons(*ads):
    return [row["reason"] for row in filter_ads(list(ads), TODAY)[1]]


class Removing(unittest.TestCase):
    def test_recruiter(self):
        self.assertEqual(len(reasons(ad(extra=["Our client builds software for defense."]))), 1)
        self.assertEqual(len(reasons(ad("jobgether"))), 1)

    def test_not_a_recruiter(self):
        for line in ("Fabrikam does not accept resumes from staffing agencies.", "We support our clients.", "Work with our client success team."):
            self.assertEqual(reasons(ad(extra=[line])), [], line)

    def test_portal_company(self):
        self.assertEqual(len(reasons(ad("coupa"))), 1)

    def test_old_ad(self):
        self.assertEqual(len(reasons(ad(posted="2025-08-28"))), 1)
        self.assertEqual(reasons(ad(posted="2026-08-10")), [])

    def test_portal_only_used_to_contact_customers(self):
        self.assertEqual(len(reasons(ad(evidence="Contact customers by phone and customer portals about payment."))), 1)


class Keeping(unittest.TestCase):
    def test_signal_levels(self):
        for line, level in (("Upload portal invoices and fix rejected items.", 3), (DUTY, 2), ("Experience with Ariba preferred.", 1)):
            self.assertEqual(filter_ads([ad(evidence=line)], TODAY)[0][0]["signal"], level, line)

    def test_one_row_per_company(self):
        kept, _ = filter_ads([ad("hooli"), ad("hooli", posted="2026-12-20")], TODAY)
        self.assertEqual([(r["company"], r["open_ads"], r["newest_ad"]) for r in kept], [("Hooli", 2, "2026-12-20")])

    def test_reads_software_and_tools(self):
        row = filter_ads([ad(extra=["We use NetSuite and Tesorio. SAP Ariba helps."])], TODAY)[0][0]
        self.assertEqual((row["accounting_software"], row["ar_tool_named"]), ("NetSuite", "Tesorio"))

    def test_a_list_of_examples_is_not_what_they_use(self):
        row = filter_ads([ad(extra=["Experience with SAP, NetSuite or similar.", "An AR tool (Upflow or similar)."])], TODAY)[0][0]
        self.assertEqual((row["accounting_software"], row["ar_tool_named"]), ("not named", ""))


if __name__ == "__main__":
    unittest.main()
