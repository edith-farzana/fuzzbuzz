import json
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from datetime import date
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).parents[1]))
import check
import find_more

TODAY = date(2026, 12, 29)
JOB = "29a0206d-6128-41e8-871a-96036f6e795d"


def ad(company, line, posted="2026-12-01"):
    return {"company": company, "job_title": "AR Specialist", "location": "", "posted": posted, "link": f"https://x/{company}", "lines": [line, "Collections"]}


ADS = ([ad(f"Kept {n}", "Upload invoices to customer portals.") for n in range(40)]
       + [ad(f"Close {n}", "Use the employee portal for leave.") for n in range(30)]
       + [ad(f"Other {n}", "Call customers about late invoices.") for n in range(30)])


class Finding(unittest.TestCase):
    def test_reads_the_new_boards(self):
        self.assertEqual(find_more.parse_link("https://apply.workable.com/acme/j/A95/"), ("workable", "acme", "A95"))
        for path in ("acme/jobs/", "en-CA/acme/jobs/"):
            self.assertEqual(find_more.parse_link(f"https://ats.rippling.com/{path}{JOB}"), ("rippling", "acme", JOB))
        self.assertIsNone(find_more.parse_link("https://ats.rippling.com/acme/jobs"))
        self.assertEqual(find_more.parse_link(f"https://jobs.lever.co/acme/{JOB}")[0], "lever")

    def test_a_closed_page_is_not_an_ad(self):
        self.assertIsNone(find_more.rippling_ad("<html>Not found</html>", "acme", "x"))


class Picking(unittest.TestCase):
    def test_fifty_companies_in_fixed_groups(self):
        chosen, sizes = check.pick(ADS, TODAY, 1)
        self.assertEqual(sizes, {"kept": 40, "close": 30, "other": 30})
        self.assertEqual([sum(row[0] == g for row in chosen) for g in ("kept", "close", "other")], [25, 15, 10])
        self.assertEqual(len({row[1]["company"] for row in chosen}), 50)
        self.assertEqual(chosen, check.pick(ADS, TODAY, 1)[0])

    def test_one_place_per_company_and_no_old_ads(self):
        ads = [ad("Acme", "Upload invoices to customer portals."), ad("ACME", "Nothing"), ad("Old", "Nothing", "2025-01-01")]
        self.assertEqual([row[2] for row in check.pick(ads, TODAY, 1)[0]], ["kept"])


class Files(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        (root / "check_ads.json").write_text(json.dumps(ADS), encoding="utf-8")
        for name, value in {"FOLDER": root, "RAW": root, "SHEET": root / "sheet.csv", "KEY": root / "key.json", "RESULT": root / "result.json", "TEXT": root / "text.json", "SECOND": root / "second.json", "AI": root / "ai.json"}.items():
            patch = mock.patch.object(check, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        with mock.patch("builtins.print"):
            check.prepare()

    def test_starts_empty_and_will_not_overwrite_answers(self):
        self.assertFalse(any(row["answer"] for row in check.read_sheet()))
        check.mark(3, "yes", "clear")
        self.assertEqual((check.read_sheet()[2]["answer"], check.read_sheet()[2]["note"]), ("yes", "clear"))
        with self.assertRaises(SystemExit):
            check.prepare()

    def test_only_real_answers_are_saved(self):
        for bad in ((1, "maybe", ""), (99, "yes", ""), (1, "yes", None)):
            with self.assertRaises(ValueError):
                check.mark(*bad)

    def test_no_score_until_everything_is_checked(self):
        check.mark(1, "yes", "")
        with self.assertRaisesRegex(ValueError, "49 of 50"):
            check.compare(check.read_sheet(), json.loads(check.KEY.read_text(encoding="utf-8")))

    def test_the_page_never_receives_the_radars_decision(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), check.Page)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        base = f"http://127.0.0.1:{server.server_port}"
        ads = json.load(urllib.request.urlopen(base + "/ads"))
        self.assertEqual(set(ads[0]), {"number", "company", "job_title", "link", "answer", "note", "checked_on", "location", "posted", "lines"})
        for path in ("/key.json", "/data/check/key.json", "/../data/check/key.json"):
            with self.assertRaises(urllib.error.HTTPError):
                urllib.request.urlopen(base + path)
        body = json.dumps({"number": "2", "answer": "no", "note": ""}).encode()
        with self.assertRaises(urllib.error.HTTPError):
            urllib.request.urlopen(urllib.request.Request(base + "/mark", body, {"Content-Type": "text/plain"}))
        urllib.request.urlopen(urllib.request.Request(base + "/mark", body, {"Content-Type": "application/json"}))
        self.assertEqual(check.read_sheet()[1]["answer"], "no")

    def test_second_look_mixes_doubtful_and_ordinary_ads(self):
        self.assertIsNone(check.second_look())
        key = json.loads(check.KEY.read_text(encoding="utf-8"))
        for n, d in key["decisions"].items():
            right = "yes" if d["radar"] == "kept" else "no"
            check.mark(n, {"yes": "no", "no": "yes"}[right] if n in ("7", "8") else right, "")
        look = check.second_look()
        self.assertTrue({"7", "8"} <= set(look["numbers"]))
        self.assertEqual((len(look["ordinary"]), len(look["numbers"])), (5, 7))
        first = check.SHEET.read_bytes()
        for n in look["numbers"]:
            check.mark_again(n, "not sure" if n == "7" else {r["number"]: r["answer"] for r in check.read_sheet()}[n], "")
        self.assertEqual(check.SHEET.read_bytes(), first)
        self.assertEqual(check.second_look()["numbers"], look["numbers"])
        with self.assertRaises(ValueError):
            check.mark_again(next(n for n in key["decisions"] if n not in look["numbers"]), "yes", "")
        check.score()
        result = json.loads(check.RESULT.read_text(encoding="utf-8"))
        self.assertEqual((result["changed"], result["same_twice"], result["first_answers"]["not_sure"], result["not_sure"]), (1, [5, 5], 0, 1))

    def test_only_fuzzbuzz_on_this_computer_may_use_it(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), check.Page)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        base, name = f"http://127.0.0.1:{server.server_port}", "Access-Control-Allow-Origin"

        def ask(path, origin, body=None):
            return urllib.request.urlopen(urllib.request.Request(base + path, body, {"Content-Type": "application/json", "Origin": origin}))

        body = json.dumps({"number": "3", "answer": "yes", "note": ""}).encode()
        self.assertEqual(ask("/ads", "http://localhost:5210").headers[name], "http://localhost:5210")
        self.assertIsNone(ask("/ads", "https://example.com").headers[name])
        with self.assertRaises(urllib.error.HTTPError):
            ask("/mark", "https://example.com", body)
        self.assertEqual(check.read_sheet()[2]["answer"], "")
        ask("/mark", "http://localhost:5210", body)
        self.assertEqual(check.read_sheet()[2]["answer"], "yes")




class Scoring(unittest.TestCase):
    def test_counts_each_group_and_leaves_out_not_sure(self):
        groups = ["kept", "kept", "kept", "close", "close", "other"]
        answers = ["yes", "no", "not sure", "no", "yes", "no"]
        key = {"decisions": {str(n): {"radar": "kept" if g == "kept" else "rejected", "group": g, "reason": "r"} for n, g in enumerate(groups)}}
        sheet = [{"number": str(n), "company": f"C{n}", "answer": a, "note": "", "link": "x"} for n, a in enumerate(answers)]
        result = check.compare(sheet, key)
        self.assertEqual([(result[g]["right"], result[g]["checked"]) for g in ("kept", "close", "other")], [(1, 2), (1, 2), (1, 1)])
        self.assertEqual((result["not_sure"], [row["company"] for row in result["wrong"]]), (1, ["C1", "C4"]))

    def test_a_small_sample_has_a_wide_range(self):
        self.assertEqual(check.likely_range(20, 25), [61, 91])
        self.assertIsNone(check.likely_range(0, 0))


if __name__ == "__main__":
    unittest.main()
