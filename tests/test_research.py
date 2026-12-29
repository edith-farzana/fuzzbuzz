import sys
import io
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).parent.parent))
import research
from research import Agent, caution, plain, refuse

PAGE = "# About **Umbrella**\nUmbrella has [over 400 employees](https://x.test/team) and is based in Boston. We’re growing."
AD = {"link": "https://jobs.test/1", "lines": ["We use NetSuite every day.", "Tools such as NetSuite or SAP."]}


class FakeWeb:
    def search(self, query):
        return [{"title": "t", "url": "https://umbrella.test/about/", "description": ""}, {"title": "l", "url": "https://www.linkedin.com/company/umbrella", "description": ""}]

    def read(self, url):
        return PAGE


def agent():
    return Agent("Umbrella", AD, "key", FakeWeb(), "model")


class Refuse(unittest.TestCase):
    def test_real_quote_is_accepted_through_markdown_and_fancy_quotes(self):
        self.assertEqual(refuse("Umbrella", "employees", "over 400", "Umbrella has over 400 employees", PAGE), "")
        self.assertIn("we're growing", plain(PAGE))

    def test_invented_quote(self):
        self.assertIn("exact words", refuse("Umbrella", "employees", "900", "Umbrella has 900 employees", PAGE))

    def test_two_pieces_joined(self):
        self.assertIn("exact words", refuse("Umbrella", "headquarters", "Boston", "Umbrella is based in Boston", PAGE))

    def test_number_not_in_quote(self):
        self.assertIn("450", refuse("Umbrella", "employees", "450", "over 400 employees", PAGE))

    def test_page_about_someone_else(self):
        self.assertIn("name the company", refuse("Acme", "headquarters", "Boston", "is based in Boston", PAGE))

    def test_page_never_opened(self):
        self.assertIn("not opened", refuse("Umbrella", "headquarters", "Boston", "is based in Boston", None))

    def test_unknown_fact(self):
        self.assertTrue(refuse("Umbrella", "ceo_phone", "Boston", "is based in Boston", PAGE))

    def test_software_examples_do_not_count(self):
        self.assertIn("examples", refuse("Umbrella", "accounting_software", "NetSuite", "Tools such as NetSuite", "Umbrella. Tools such as NetSuite"))

    def test_asking_for_experience_gets_a_caution(self):
        self.assertTrue(caution("accounting_software", "Experience with NetSuite", True))
        self.assertFalse(caution("accounting_software", "We use NetSuite", True))


    def test_faults_found_in_the_first_full_run(self):
        page = "Fabrikam and Contoso. 5001-10000. Working knowledge of an ERP. No single owner controls it. We use NetSuite and Everest."
        self.assertIn("counts staff", refuse("Contoso", "employees", "5001-10000", "5001-10000", page))
        self.assertIn("name a product", refuse("Fabrikam", "accounting_software", "Fabrikam does not say", "Working knowledge of an ERP", page))
        self.assertIn("owner", refuse("Fabrikam", "parent_company", "Independent company", "No single owner controls it", page))
        self.assertEqual(refuse("Fabrikam", "accounting_software", "Uses Everest", "We use NetSuite and Everest", page), "")
        self.assertFalse(caution("headquarters", "Founded in 2024, headquartered in Huntington Beach", False))
        for site in ("www.crunchbase.com", "bbb.org", "linkedin.com", "x.com"):
            self.assertRegex(site, research.BLOCKED)
        for site in ("umbrella.com", "netflix.com", "en.wikipedia.org"):
            self.assertNotRegex(site, research.BLOCKED)

    def test_faults_found_in_the_second_run(self):
        page = "Northwind. Bigfund will acquire a large stake in Northwind. Our team of 75+ licensed experts. Team size ~180"
        self.assertIn("planned", refuse("Northwind", "parent_company", "Bigfund owns Northwind", "Bigfund will acquire a large stake", page))
        self.assertEqual(refuse("Northwind", "parent_company", "Bigfund agreed to buy a majority", "Bigfund will acquire a large stake", page), "")
        self.assertIn("counts staff", refuse("Northwind", "employees", "75+", "Our team of 75+ licensed experts", page))
        self.assertEqual(refuse("Northwind", "employees", "~180", "Team size ~180", page), "")
        self.assertIn("name a product", refuse("Northwind", "accounting_software", "Uses Stripe", "Become our Stripe expert", "Northwind. Become our Stripe expert"))
        self.assertEqual(research.tidy("https://us.example.com/?srsltid=abc"), "https://us.example.com")

    def test_recheck_moves_failed_claims_to_rejected(self):
        claim = {"fact": "accounting_software", "claim": "NetSuite", "quote": "We use NetSuite every day", "source": AD["link"]}
        fake = {**claim, "quote": "We love NetSuite"}
        result = research.recheck({"company": "Umbrella", "claims": [claim, fake], "rejected": []}, AD, {})
        self.assertEqual((len(result["claims"]), len(result["rejected"])), (1, 1))

    def test_old_facts_get_a_warning(self):
        self.assertIn("2017", caution("employees", "Number of employees 450 (2017)", False))
        self.assertFalse(caution("employees", "over 400 employees", False))

    def test_asking_for_software_is_not_written_as_using_it(self):
        a = Agent("Umbrella", {"link": "https://j.test/1", "lines": ["Knowledge of Salesforce and NetSuite"]}, "k", FakeWeb(), "m")
        a.record("accounting_software", "Umbrella uses NetSuite", "Knowledge of Salesforce and NetSuite", "https://j.test/1")
        self.assertEqual(a.claims["accounting_software"]["claim"], "Job ad asks for NetSuite")


class Tools(unittest.TestCase):
    def test_only_links_it_has_seen(self):
        a = agent()
        self.assertIn("refused", a.read_page("https://evil.test/?steal=1"))
        a.search_web("umbrella")
        self.assertIn("Boston", a.read_page("https://umbrella.test/about"))
        self.assertIn("refused", a.read_page("https://www.linkedin.com/company/umbrella"))

    def test_ad_counts_as_opened_and_slash_does_not_matter(self):
        a = agent()
        self.assertEqual(a.record("accounting_software", "NetSuite", "We use NetSuite every day", "https://jobs.test/1/")[:5], "saved")

    def test_limits(self):
        a = agent()
        for _ in range(research.MAX_SEARCHES):
            a.search_web("umbrella")
        self.assertEqual(a.search_web("umbrella"), "no searches left")

    def test_nudge_names_what_is_missing_then_stops(self):
        a = agent()
        a.claims = {fact: {} for fact in research.FACTS if fact != "employees"}
        self.assertIn("Still missing: employees.", a.nudge())
        a.claims["employees"] = {}
        self.assertEqual(a.nudge(), "")

    def test_bad_tool_calls_do_not_crash(self):
        self.assertIn("unknown", str(agent().use({"name": "run", "args": {}})))
        self.assertIn("wrong inputs", str(agent().use({"name": "read_page", "args": {"link": "x"}})))


class Run(unittest.TestCase):
    def test_second_opinion_removes_unsupported_and_unchecked_claims(self):
        a = agent()
        call = lambda fact, claim, quote: {"functionCall": {"name": "record", "args": {"fact": fact, "claim": claim, "quote": quote, "url": AD["link"]}}}
        replies = [
            {"role": "model", "parts": [call("accounting_software", "NetSuite", "We use NetSuite every day"), call("industry", "Banking", "We use NetSuite every day"), call("customers", "Banks", "We use NetSuite every day")]},
            *[{"role": "model", "parts": [{"text": "DONE"}]}] * (research.MAX_NUDGES + 1),
            {"role": "model", "parts": [{"text": '[{"number":0,"supported":true,"reason":""},{"number":1,"supported":false,"reason":"no"},{"number":2,"supported":false,"reason":"no"}]'}]},
            {"role": "model", "parts": [call("industry", "Software user", "We use NetSuite every day")]},
            {"role": "model", "parts": [{"text": "DONE"}]},
            {"role": "model", "parts": [{"text": '[{"number":0,"supported":true,"reason":""}]'}]},
        ]
        with mock.patch.object(research, "ask", side_effect=replies):
            good, bad = a.run()
        self.assertEqual([c["fact"] for c in good], ["accounting_software", "industry"])  # the second was reworded
        self.assertEqual([c["fact"] for c in bad], ["customers"])

    def test_checker_is_never_the_researcher(self):
        a = Agent("Umbrella", AD, "key", FakeWeb(), research.CHECKERS[0])
        with mock.patch.object(research, "ask", return_value={"parts": [{"text": "[]"}]}) as ask:
            a.judge({}, 0)
        self.assertEqual(ask.call_args.args[1], research.CHECKERS[1])

    def test_incomplete_check_goes_to_another_model(self):
        a = Agent("Umbrella", AD, "key", FakeWeb(), "m")
        full = {"parts": [{"text": '[{"number":0,"supported":true,"reason":""}]'}]}
        with mock.patch.object(research, "ask", side_effect=[{"parts": [{"text": "[]"}]}, full]):
            self.assertTrue(a.judge({}, 1)[0]["supported"])
        self.assertEqual(a.checker, research.CHECKERS[1])

    def test_busy_model_moves_to_the_next(self):
        with mock.patch.object(research, "ask", side_effect=[research.ModelBusy("x")] + [{"role": "model", "parts": []}] * 20), mock.patch("builtins.print"):
            self.assertEqual(research.research("Umbrella", AD, "key", FakeWeb())["model"].split(" + ")[0], research.MODELS[1])

    def test_second_model_only_fills_gaps(self):
        first, second = [{"fact": "industry", "claim": "A"}], [{"fact": "industry", "claim": "B"}, {"fact": "employees", "claim": "9"}]
        with mock.patch.object(Agent, "run", side_effect=[(first, []), (second, [])]):
            result = research.research("Umbrella", AD, "key", FakeWeb())
        self.assertEqual([c["claim"] for c in result["claims"]], ["A", "9"])

    def test_waits_for_a_minute_limit_but_not_for_a_day_limit(self):
        def limit(seconds):
            text = '{"error": {"details": [{"retryDelay": "%ss"}]}}' % seconds
            return urllib.error.HTTPError("u", 429, "", {}, io.BytesIO(text.encode()))
        answer = {"candidates": [{"content": {"parts": []}}]}
        with mock.patch.object(research, "post", side_effect=[limit(30), answer]), mock.patch.object(research.time, "sleep") as sleep:
            research.ask("key", "m", {})
            sleep.assert_called_once_with(31)
        with mock.patch.object(research, "post", side_effect=[limit(6207)]), self.assertRaises(research.ModelBusy):
            research.ask("key", "m", {})

    def test_long_page_keeps_useful_lines_from_the_end(self):
        page = "[Menu](https://a.test/m) [Shop](https://a.test/s)\n" + "filler text here\n" * 2000 + "Acme has 250 employees\n[About](https://a.test/about)"
        short = research.shorten(page)
        self.assertIn("250 employees", short)
        self.assertNotIn("Shop", short)
        self.assertIn("https://a.test/about", short)
        self.assertLess(len(short), research.PAGE_CHARS + 500)

    def test_pages_are_read_once(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(research, "post", return_value={"data": {"markdown": "hi"}}) as post:
            web = research.Web("key", Path(folder))
            self.assertEqual((web.read("https://a.test"), web.read("https://a.test")), ("hi", "hi"))
            self.assertEqual((post.call_count, web.credits), (1, 1))


if __name__ == "__main__":
    unittest.main()
