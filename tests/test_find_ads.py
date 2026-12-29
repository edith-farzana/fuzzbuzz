"""Run: python -m unittest discover tests"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
from find_ads import judge, parse_link, to_lines


def result(title, *lines):
    return judge({"job_title": title, "lines": list(lines)})


class Links(unittest.TestCase):
    def test_reads_each_board(self):
        job = "29a0206d-6128-41e8-871a-96036f6e795d"
        self.assertEqual(parse_link("http://job-boards.greenhouse.io/umbrella/jobs/843-4"), ("greenhouse", "umbrella", "843"))
        self.assertEqual(parse_link(f"https://jobs.lever.co/acme/{job}/apply"), ("lever", "acme", job))
        self.assertEqual(parse_link(f"https://jobs.ashbyhq.com/Acme%20Inc/{job}?x=1"), ("ashby", "Acme Inc", job))

    def test_ignores_company_pages(self):
        for url in ("https://jobs.lever.co/coupa", "https://job-boards.greenhouse.io/x?error=true", "https://example.com/a/b"):
            self.assertIsNone(parse_link(url))


class Judging(unittest.TestCase):
    def test_keeps_a_seller_using_a_named_portal(self):
        portals, _, reason = result("AR Specialist", "Submit customer invoices through Coupa and Ariba.")
        self.assertEqual((portals, reason), (["Coupa", "SAP Ariba"], ""))

    def test_keeps_a_seller_using_unnamed_portals(self):
        portals, _, reason = result("Billing Specialist", "Upload invoices to customer portals.")
        self.assertEqual((portals, reason), (["Customer portals"], ""))

    def test_drops_a_company_that_only_buys_through_the_portal(self):
        self.assertTrue(result("Accounts Payable Specialist", "Process invoices in Coupa.")[2])
        self.assertTrue(result("Senior Accountant", "Process vendor invoices in Coupa.", "Help with billing.")[2])

    def test_drops_other_jobs(self):
        self.assertTrue(result("Sales Director", "Sell to customers who send invoices through Ariba. Billing.")[2])
        self.assertTrue(result("AR Specialist", "Call customers about late invoices.")[2])

    def test_keeps_an_unusual_title_that_sends_invoices(self):
        self.assertEqual(result("Customer Relations Clerk", "Upload invoices to customer portals.", "Billing team.")[2], "")

    def test_keeps_portal_invoices_wording(self):
        self.assertEqual(result("Billing Analyst", "Upload all portal invoices and act on rejected items.")[2], "")

    def test_keeps_a_named_portal_in_a_billing_job(self):
        self.assertEqual(result("Billing Coordinator", "Experience of client portals (Coupa, Ariba) preferred.")[2], "")

    def test_drops_the_portal_company_itself(self):
        ad = {"company": "coupa", "job_title": "AR Specialist", "lines": ["What you will bring to Coupa: invoices."]}
        self.assertTrue(judge(ad)[2])

    def test_ignores_the_privacy_notice(self):
        self.assertTrue(result("AR Specialist", "By submitting your application, Coupa collects your data.")[2])

    def test_drops_when_portal_and_invoices_are_on_different_lines(self):
        self.assertTrue(result("AR Specialist", "Send invoices.", "Apply through our customer portal.")[2])


class Text(unittest.TestCase):
    def test_one_bullet_is_one_line(self):
        self.assertEqual(to_lines("&lt;ul&gt;&lt;li&gt;A &amp;amp; B&lt;/li&gt;&lt;li&gt;<b>C</b>&lt;/li&gt;&lt;/ul&gt;"), ["A & B", "C"])


if __name__ == "__main__":
    unittest.main()
