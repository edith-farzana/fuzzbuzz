"""Stage 5, Draft: write a short email for the best companies, then wait for a person to approve it.

This program cannot send anything. There is no sending code in the project, on purpose.
Drafts are samples written as if from YourCompany. They are addressed to a role, never to a named person.

Run after rank.py:
     python drafts.py write              (drafts the top 5, keeps any you already decided on)
     python drafts.py write Acme       (writes this one again)
     python drafts.py show               (read every draft and its status)
     python drafts.py approve Acme     (you approve this exact text)
     python drafts.py reject Acme "too long"
"""
import hashlib
import json
import re
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import date

from check_keys import read_env
from filter_ads import has, signal
from find_ads import RAW, ROOT
from rank import load, rank
from research import MODELS, ModelBusy, ask

FILE = ROOT / "data" / "drafts.json"
TOP = 5
MAX_WORDS = 110
SIGN_OFF = "[Your name]\nYourCompany"

# What the email may say about YourCompany. Each line was read on the seller's own website.
SELLER = {
    "portals": ("What YourCompany does: submit invoices to customer portals, spot rejections, fix them and resubmit them", "https://yourcompany.example"),
    "construction": ("What YourCompany does: submit pay applications to contractor portals such as Textura, Procore and GCPay, and follow them through approval", "https://yourcompany.example/industries/construction-subcontractors"),
    "audit": ("YourCompany offers a free 30-minute review of unpaid invoices", "https://yourcompany.example"),
}
BANNED = r"\b(struggl\w+|guarantee\w*|revolutioni\w+|seamless\w*|unlock\w*|game.chang\w+|cutting.edge|hope this (email )?finds|just checking|synerg\w+|leverag\w+|we know you|losing money)\b"

RULES = f"""Write one short, plain cold email from YourCompany to the finance lead of a company.
- Under 90 words, not counting the greeting and sign-off. Short sentences. Friendly and direct.
- Start with "Hi [first name]," and end with exactly:
{SIGN_OFF}
- First sentence: mention their open job by its title and the "task to mention", in your own words. Do not claim they have a problem. The ad only shows what the job includes.
- Never tell them what their own company does. They know.
- Sound like a person writing to one reader, not a form letter. Do not copy the fact lines word for word, and do not repeat the same portal names twice.
- Subject: about the task, in plain words. Not the job title.
- Use only the facts given. Never add numbers, results, customers or promises.
- Say what YourCompany does using only the lines about YourCompany that are given.
- If the facts include "tool named in the ad", name it politely and ask what is still done by hand. Otherwise do not mention any tool they use.
- End with one easy question about whether a short call would be useful.
- No exclamation marks, no links, no flattery, no buzzwords, no dashes used as punctuation.
Return JSON with "subject" (under 8 words, specific, sentence case) and "body".

This shows the tone. It is about an invented company, so take nothing from it but the style:
Subject: Rejected invoices at Example Foods
Hi [first name],

Your ad for a Credit Analyst says the role includes tracking down invoices that customer portals have rejected. That is the part YourCompany does: we submit the invoice, spot the rejection, fix it and send it again.

How much of that is done by hand at Example Foods today? If it takes up real time, would a short call be useful?

{SIGN_OFF}"""


def problems(company, draft, given):
    """What is wrong with this draft, checked by code. An empty list means it may go to the second check."""
    subject, body = draft.get("subject", ""), draft.get("body", "")
    text, found = f"{subject}\n{body}", []
    if len(body.split()) > MAX_WORDS:
        found.append(f"longer than {MAX_WORDS} words")
    if not 2 <= len(subject.split()) <= 10:
        found.append("the subject must be 2 to 10 words")
    if not body.startswith("Hi [first name],") or not body.rstrip().endswith(SIGN_OFF):
        found.append("greeting or sign-off changed")
    if company.split()[0].lower() not in text.lower():
        found.append("does not name the company")
    invented = [n for n in re.findall(r"\d[\d,.]*\d|\d", text) if n not in given]
    if invented:
        found.append(f"number not in the facts: {invented[0]}")
    if has(BANNED, text):
        found.append(f"banned wording: {has(BANNED, text)[0]}")
    if has(r"\bwe\b[^.?]*\b(submits|spots|fixes|resubmits|follows)\b", body):
        found.append("grammar: with 'we', write submit, spot, fix, resubmit")
    if "Example Foods" in text or "Credit Analyst" in text:
        found.append("copied the example")
    if "!" in text or has(r"https?://|www\.", text) or re.search(r"\s[-–—]\s|—", text):
        found.append("exclamation mark, link or dash")
    if not 1 <= body.count("?") <= 2:
        found.append("must ask one or two questions")
    if "tool named in the ad" not in given and has(r"\b(already use|current(ly)? (use|tool|using)|existing (tool|system)|if you use)\b", body):
        found.append("mentions a tool the ad does not name")
    return found


def brief(item, facts, row, ad):
    """Everything the writer is allowed to use, with where each part came from."""
    task = max(ad["evidence"], key=lambda line: signal([line])[0])  # the line that shows the problem most clearly
    lines = [("job title", ad["job_title"], ad["link"]), ("task to mention", task, ad["link"])]
    if "customers" in facts and not facts["customers"]["caution"]:
        lines.append(("customers", facts["customers"]["claim"], facts["customers"]["source"]))
    if row["ar_tool_named"]:
        lines.append(("tool named in the ad", row["ar_tool_named"], ad["link"]))
    building = "construction" in item["points"]["industry"][2] and item["points"]["industry"][0] == 20
    lines += [("about YourCompany", *SELLER["construction" if building else "portals"]), ("about YourCompany", *SELLER["audit"])]
    return lines


def ask_json(key, models, text):
    body = {"contents": [{"role": "user", "parts": [{"text": text}]}], "generationConfig": {"responseMimeType": "application/json"}}
    for model in models:
        try:
            parts = ask(key, model, body)["parts"]
            return model, json.loads("".join(p.get("text", "") for p in parts if not p.get("thought")))
        except (ModelBusy, ValueError, KeyError):
            continue
    raise ModelBusy("no model is free, run this again later")


def write_one(key, company, lines):
    """Write, check, and send back with reasons, up to four times. Returns a draft or raises."""
    given = "\n".join(f"- {kind}: {text}" for kind, text, _ in lines)
    prompt, notes = f"{RULES}\n\nCompany: {company}\nFacts:\n{given}", []
    for attempt in range(1, 5):
        writer, draft = ask_json(key, MODELS, prompt + "".join(f"\n\nA try was refused: {n}. Avoid that." for n in notes))
        if not isinstance(draft, dict):
            continue
        wrong = problems(company, draft, given)
        checker = ""
        if not wrong:
            checker, verdict = ask_json(key, [m for m in MODELS if m != writer],
                "Check a cold email against the only facts it may use. List every statement that the facts do not support, that claims the company "
                "has a problem, or that promises a result. Questions, greetings and placeholders in [brackets] are fine. "
                f'Return JSON {{"unsupported": ["..."]}}, with an empty list if all is well.\n\nFacts:\n{given}\n\nEmail:\n{draft["subject"]}\n{draft["body"]}')
            listed = verdict.get("unsupported", ["no verdict"]) if isinstance(verdict, dict) else ["no verdict"]
            wrong = [f"not supported: {x}" for x in listed if not str(x).strip().endswith("?")]  # a question claims nothing
        if not wrong:
            return {"subject": draft["subject"].strip(), "body": draft["body"].strip(), "writer": writer, "checker": checker, "tries": attempt, "refused": notes}
        notes.append("; ".join(map(str, wrong)))
    raise ValueError("; ".join(notes[-1:]))


def seal(draft):
    """A fingerprint of the exact words, so an approval cannot cover text that changed later."""
    return hashlib.sha256(f"{draft['subject']}\n{draft['body']}".encode()).hexdigest()[:16]


def status(draft):
    if draft["status"] == "approved" and draft.get("approved_text") != seal(draft):
        return "waiting"  # edited after approval
    return draft["status"]


def read(file=None):
    file = file or FILE
    return json.loads(file.read_text(encoding="utf-8")) if file.exists() else []


def save(drafts, file=None):
    (file or FILE).write_text(json.dumps(drafts, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")


def decide(drafts, company, choice, reason=""):
    draft = next((d for d in drafts if d["company"].lower() == company.lower()), None)
    if not draft:
        raise SystemExit(f"No draft for {company}")
    draft.update(status=choice, decided_on=date.today().isoformat(), reason=reason)
    draft["approved_text"] = seal(draft) if choice == "approved" else ""
    return draft


def write(only=()):
    """Draft the top companies, or only the named ones. A draft you already decided on is never overwritten."""
    key = read_env().get("GEMINI_API_KEY")
    if not key:
        sys.exit("Add GEMINI_API_KEY to .env first. See check_keys.py")
    companies, facts, evidence = load()
    rows = {row["company"]: row for row in companies}
    ads = {ad["link"]: ad for ad in json.loads((RAW / "kept.json").read_text(encoding="utf-8"))}
    lock = threading.Lock()
    decided = {d["company"]: d for d in read() if status(d) != "waiting"}

    def work(item):
        name = item["company"]
        if name in decided or (only and name.lower() not in only):
            return None
        lines = brief(item, facts.get(name, {}), rows[name], ads[rows[name]["link"]])
        try:
            draft = write_one(key, name, lines)
        except (ModelBusy, ValueError) as error:
            print(f"  {name}: no draft, {error}", flush=True)
            return None
        print(f"  {name}: drafted in {draft['tries']} tries", flush=True)
        done = {"company": name, "rank": item["rank"], "to": "Finance lead or accounts receivable manager", **draft,
                "used": [{"kind": k, "text": t, "source": s} for k, t, s in lines],
                "status": "waiting", "written_on": date.today().isoformat(), "decided_on": "", "reason": "", "approved_text": ""}
        with lock:  # save at once, so a stop later loses nothing
            save(sorted([d for d in read() if d["company"] != name] + [done], key=lambda d: d["rank"]))
        return done

    with ThreadPoolExecutor(3) as pool:
        drafts = [d for d in pool.map(work, rank(companies, facts, evidence, date.today())[:TOP]) if d]
    print(f"{len(drafts)} new drafts saved. None are approved until you approve them.")


def show():
    for d in read():
        print(f"\n===== {d['company']}  [{status(d)}]\nTo: {d['to']}\nSubject: {d['subject']}\n\n{d['body']}")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    command, *rest = sys.argv[1:] or ["show"]
    if command == "write":
        write([name.lower() for name in rest])
    elif command == "show":
        show()
    elif command in ("approve", "reject") and rest:
        drafts = read()
        draft = decide(drafts, rest[0], {"approve": "approved", "reject": "rejected"}[command], " ".join(rest[1:]))
        save(drafts)
        print(f"{draft['company']}: {draft['status']}. Nothing was sent, this project cannot send email.")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
