"""The accuracy check: a person marks 50 job ads without seeing what the radar decided, then the two are compared.

Only a person can fill in the answers. This program picks the ads, saves the marks and does the counting.

Run: python check.py prepare   (once, after find_more.py: picks the 50)
     python check.py           (opens the checking page in your browser)
     python check.py score     (only works when all 50 are marked)
"""
import csv
import hashlib
import json
import random
import re
import sys
import threading
import webbrowser
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from math import sqrt

import filter_ads
from filter_ads import has
from find_ads import NAMED, RAW, ROOT, judge

FOLDER = ROOT / "data" / "check"
SHEET, KEY, RESULT = FOLDER / "sheet.csv", FOLDER / "key.json", FOLDER / "result.json"
SECOND = FOLDER / "second.json"  # the second look
AI = RAW / "check_ai.json"
TEXT = RAW / "check_text.json"  # the full ads stay on this computer
FIELDS = ["number", "company", "job_title", "link", "answer", "note", "checked_on"]
ANSWERS = ["yes", "no", "not sure"]
TOTAL, KEPT, CLOSE = 50, 25, 15
PORT = 5211
FUZZBUZZ = ("http://localhost:5210", "http://127.0.0.1:5210")  # the main page on this computer may use this program too
OWN = (f"http://localhost:{PORT}", f"http://127.0.0.1:{PORT}")
SAVING = threading.Lock()


def decide(ad, today):
    """What the radar says about one ad: (kept or rejected, reason). Uses the stage 1 and 2 rules unchanged."""
    portals, evidence, reason = judge(ad)
    if not reason:
        ad = {**ad, "portals": portals, "evidence": evidence}
        reason = filter_ads.reason_to_remove(ad, today)
        if not reason:
            return "kept", filter_ads.signal(evidence)[1]
    return "rejected", reason


def is_old(ad, today):
    return bool(ad["posted"]) and (today - date.fromisoformat(ad["posted"])).days > filter_ads.MAX_AGE_DAYS


def pick(ads, today, seed):
    """Choose 50 companies at random from three groups, one ad each: kept, rejected though it names a portal, and other rejected."""
    companies = {}
    for ad in ads:
        if ad["lines"] and not is_old(ad, today):
            companies.setdefault(re.sub(r"[^a-z0-9]", "", ad["company"].lower()), []).append(ad)
    dice, groups = random.Random(seed), {"kept": [], "close": [], "other": []}
    for name in sorted(companies):
        judged = [(ad, *decide(ad, today)) for ad in sorted(companies[name], key=lambda ad: ad["link"])]
        kept = [row for row in judged if row[1] == "kept"]
        close = [row for row in judged if has("|".join([r"\bportals?\b", *NAMED.values()]), "\n".join(row[0]["lines"]))]
        group, rows = ("kept", kept) if kept else ("close", close) if close else ("other", judged)
        groups[group].append((group, *dice.choice(rows)))
    sizes = {name: len(rows) for name, rows in groups.items()}
    chosen = dice.sample(groups["kept"], min(KEPT, sizes["kept"]))
    chosen += dice.sample(groups["close"], min(CLOSE, sizes["close"]))
    chosen += dice.sample(groups["other"], min(TOTAL - len(chosen), sizes["other"]))
    dice.shuffle(chosen)
    return chosen, sizes


def tidy(name):
    """Some boards give only a web name, such as acme-inc."""
    return re.sub(r"[-_]+", " ", name).title() if name == name.lower() else name


def read_sheet():
    with SHEET.open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def write_sheet(rows):
    with SHEET.open("w", encoding="utf-8-sig", newline="") as file:  # this encoding opens correctly in Excel
        writer = csv.DictWriter(file, FIELDS)
        writer.writeheader()
        writer.writerows(rows)


def prepare(seed=2026):
    if SHEET.exists() and any(row["answer"] for row in read_sheet()):
        sys.exit("Some ads are already marked. Move data/check/sheet.csv away first if you really want to start again.")
    today = date.today()
    chosen, sizes = pick(json.loads((RAW / "check_ads.json").read_text(encoding="utf-8")), today, seed)
    if len(chosen) < TOTAL:
        sys.exit(f"Only {len(chosen)} companies found. Add searches to find_more.py.")
    FOLDER.mkdir(parents=True, exist_ok=True)
    rules = hashlib.sha256(b"".join((ROOT / name).read_bytes().replace(b"\r\n", b"\n") for name in ("find_ads.py", "filter_ads.py"))).hexdigest()
    key = {"made_on": today.isoformat(), "seed": seed, "rules": rules, "companies_available": sizes, "decisions": {}}
    sheet, text = [], []
    for number, (group, ad, decision, reason) in enumerate(chosen, 1):
        key["decisions"][number] = {"radar": decision, "group": group, "reason": reason}
        sheet.append({"number": number, "company": tidy(ad["company"]), "job_title": ad["job_title"], "link": ad["link"]})
        text.append({"number": number, "location": ad["location"], "posted": ad["posted"], "lines": ad["lines"]})
    write_sheet(sheet)
    KEY.write_text(json.dumps(key, indent=1, ensure_ascii=False), encoding="utf-8")
    TEXT.write_text(json.dumps(text, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"{len(sheet)} companies ready. Start with: python check.py")


def mark(number, answer, note):
    """Save one answer. An empty answer clears it."""
    if answer not in ["", *ANSWERS] or not isinstance(note, str) or len(note) > 500:
        raise ValueError("not a valid answer")
    rows = read_sheet()
    row = next((row for row in rows if row["number"] == str(number)), None)
    if not row:
        raise ValueError("no such ad")
    row.update(answer=answer, note=note.strip(), checked_on=date.today().isoformat() if answer else "")
    write_sheet(rows)


def doubtful(sheet, key, ai):
    """Ads worth reading twice: the person disagrees with the radar, or with either AI model."""
    return [r["number"] for r in sheet if r["answer"] != ("yes" if key["decisions"][r["number"]]["radar"] == "kept" else "no")
            or any(marks.get(r["number"], r)["answer"] != r["answer"] for marks in ai.values())]


def second_look():
    """The ads to read again, chosen once when all 50 are marked. Doubtful ads are mixed with as many ordinary ones,
    and nobody is told which is which, so a second look cannot simply mean "change your answer"."""
    if SECOND.exists():
        return json.loads(SECOND.read_text(encoding="utf-8"))
    sheet = read_sheet()
    if any(row["answer"] not in ANSWERS for row in sheet):
        return None
    key = json.loads(KEY.read_text(encoding="utf-8"))
    doubts = doubtful(sheet, key, json.loads(AI.read_text(encoding="utf-8")) if AI.exists() else {})
    rest, dice = [r["number"] for r in sheet if r["number"] not in doubts], random.Random(key["seed"])
    extra = dice.sample(rest, min(len(rest), max(5, len(doubts))))
    numbers = doubts + extra
    dice.shuffle(numbers)
    look = {"numbers": numbers, "ordinary": extra, "answers": {}}
    SECOND.write_text(json.dumps(look, indent=1), encoding="utf-8")
    return look


def mark_again(number, answer, note):
    look = second_look()
    if not look or str(number) not in look["numbers"] or answer not in ANSWERS or not isinstance(note, str) or len(note) > 500:
        raise ValueError("not a valid answer")
    look["answers"][str(number)] = {"answer": answer, "note": note.strip()}
    SECOND.write_text(json.dumps(look, indent=1, ensure_ascii=False), encoding="utf-8")


def likely_range(right, total):
    """The range the true percentage probably falls in (95% Wilson interval). A small sample gives a wide one."""
    if not total:
        return None
    z, p = 1.96, right / total
    middle, spread = p + z * z / (2 * total), z * sqrt(p * (1 - p) / total + z * z / (4 * total * total))
    return [max(0, round(100 * (middle - spread) / (1 + z * z / total))), min(100, round(100 * (middle + spread) / (1 + z * z / total)))]


def compare(sheet, key):
    marks = {row["number"]: row["answer"].strip().lower() for row in sheet}
    left = [number for number in key["decisions"] if marks.get(number) not in ANSWERS]
    if left:
        raise ValueError(f"{len(left)} of {len(key['decisions'])} still need an answer: number {', '.join(left[:10])}")
    result = {"checked": len(marks), "not_sure": sum(answer == "not sure" for answer in marks.values())}
    for group in ("kept", "close", "other"):
        answers = [marks[n] for n, d in key["decisions"].items() if d["group"] == group and marks[n] != "not sure"]
        right = answers.count("yes" if group == "kept" else "no")
        result[group] = {"right": right, "checked": len(answers), "likely_range": likely_range(right, len(answers))}
    result["wrong"] = [{"company": row["company"], "radar": key["decisions"][row["number"]]["radar"], "reason": key["decisions"][row["number"]]["reason"],
                        "you_said": marks[row["number"]], "note": row["note"], "link": row["link"]} for row in sheet
                       if marks[row["number"]] != "not sure" and (marks[row["number"]] == "yes") != (key["decisions"][row["number"]]["radar"] == "kept")]
    return result


def score():
    try:
        result = compare(read_sheet(), json.loads(KEY.read_text(encoding="utf-8")))
    except ValueError as problem:
        sys.exit(str(problem))
    look = second_look()
    if len(look["answers"]) < len(look["numbers"]):
        print(f"First answers only. {len(look['numbers']) - len(look['answers'])} ads are waiting for a second look, in the Mark 50 ads section of FuzzBuzz.")
    else:
        first = {row["number"]: row["answer"] for row in read_sheet()}
        final = [{**row, **look["answers"].get(row["number"], {})} for row in read_sheet()]
        same = sum(look["answers"][n]["answer"] == first[n] for n in look["ordinary"])
        # Both counts are kept: the first answers, and the answers after reading the doubtful ads again.
        result = {**compare(final, json.loads(KEY.read_text(encoding="utf-8"))), "first_answers": {k: v for k, v in result.items() if k != "wrong"},
                  "changed": sum(a["answer"] != first[n] for n, a in look["answers"].items()), "same_twice": [same, len(look["ordinary"])]}
        print(f"After the second look you changed {result['changed']} answers. On ordinary ads you gave the same answer twice {same} of {len(look['ordinary'])} times.")
    RESULT.write_text(json.dumps(result, indent=1, ensure_ascii=False), encoding="utf-8")
    for group, words in (("kept", "Companies the radar kept: you agreed with"), ("close", "Rejected although the ad names a portal: you agreed with"), ("other", "Other rejected companies: you agreed with")):
        r = result[group]
        if r["checked"]:
            print(f"{words} {r['right']} of {r['checked']} (the true rate is probably between {r['likely_range'][0]}% and {r['likely_range'][1]}%)")
    print(f"Not sure, left out of the count: {result['not_sure']}")
    for row in result["wrong"]:
        print(f"  {row['company']}: radar {row['radar']} it ({row['reason']}), you said {row['you_said']}. {row['note']}")


class Page(BaseHTTPRequestHandler):
    """A small page that runs only on this computer. It never sends the browser what the radar decided."""

    def reply(self, status, body, kind="application/json"):
        body = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", f"{kind}; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.share()
        self.end_headers()
        self.wfile.write(body)

    def share(self):
        if self.headers.get("Origin") in FUZZBUZZ:
            self.send_header("Access-Control-Allow-Origin", self.headers["Origin"])
            self.send_header("Vary", "Origin")

    def do_OPTIONS(self):
        """The browser asks this before FuzzBuzz may save. Other websites get no permission."""
        self.send_response(204)
        self.share()
        if self.headers.get("Origin") in FUZZBUZZ:
            self.send_header("Access-Control-Allow-Methods", "POST")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def local(self):
        return self.headers.get("Host", "").split(":")[0] in ("localhost", "127.0.0.1")

    def do_GET(self):
        if self.path == "/" and self.local():
            self.reply(200, (ROOT / "check" / "index.html").read_bytes(), "text/html")
        elif self.path == "/ads" and self.local():
            text = {str(row["number"]): row for row in json.loads(TEXT.read_text(encoding="utf-8"))}
            self.reply(200, [{**text[row["number"]], **row} for row in read_sheet()])
        elif self.path == "/again" and self.local():
            look = second_look()
            self.reply(200, {"numbers": look["numbers"], "answers": look["answers"]} if look else {"numbers": [], "answers": {}})
        else:
            self.reply(404, {"error": "not found"})

    def do_POST(self):
        # Only this page and FuzzBuzz on this computer may save.
        if self.headers.get("Origin") not in (None, *OWN, *FUZZBUZZ):
            return self.reply(403, {"error": "not allowed"})
        if self.path not in ("/mark", "/again") or not self.local() or self.headers.get("Content-Type") != "application/json":
            return self.reply(404, {"error": "not found"})
        try:
            given = json.loads(self.rfile.read(min(int(self.headers.get("Content-Length", 0)), 10_000)))
            with SAVING:
                (mark if self.path == "/mark" else mark_again)(given["number"], given["answer"], given["note"])
        except PermissionError:
            self.reply(409, {"error": "Not saved. Close sheet.csv in Excel, then try again."})
        except (ValueError, KeyError, TypeError):
            self.reply(400, {"error": "Not saved. Reload the page and try again."})
        else:
            self.reply(200, {"saved": True})

    def log_message(self, *_):
        pass


def serve(show=True):
    if not SHEET.exists() or not TEXT.exists():
        sys.exit("Run python find_more.py and python check.py prepare first.")
    server = ThreadingHTTPServer(("127.0.0.1", PORT), Page)
    print(f"Checking page: http://localhost:{PORT}  (Ctrl+C to stop, your answers are saved as you go)", flush=True)
    if show:
        webbrowser.open(f"http://localhost:{PORT}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    {"prepare": prepare, "score": score, "": serve, "--quiet": lambda: serve(False)}.get(" ".join(sys.argv[1:]), lambda: sys.exit(__doc__))()
