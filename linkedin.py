"""LinkedIn messages to go with the emails: a short note to connect, then one follow-up message.

It uses the same facts, checks and approval step as drafts.py. It cannot post or send anything:
LinkedIn does not allow automated messages, so a person would copy the text across by hand.

Run after drafts.py:
     python linkedin.py write            (one note and one message for each company with an email draft)
     python linkedin.py show
     python linkedin.py approve Acme   (or: reject Acme "too long")
"""
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import date

import drafts
from check_keys import read_env
from drafts import BANNED, decide, seal, status  # noqa: F401  the same approval rules as the emails
from filter_ads import has
from find_ads import ROOT
from research import MODELS, ModelBusy

FILE = ROOT / "data" / "linkedin.json"
NOTE_LIMIT = 200  # characters LinkedIn allows in a note on a free account
MAX_WORDS = 70

RULES = """Write two LinkedIn messages from someone at YourCompany to the finance lead of a company.
1. "note": the note sent with a connection request. Under 180 characters in total. Start with "Hi [first name]," and mention the job ad's task. End by saying you would like to connect. Do not sell and do not ask for a call.
2. "message": sent only after they accept. 30 to 60 words. Start with "Thanks for connecting, [first name]." Then one plain sentence that starts "At YourCompany we" and says what YourCompany does about that task, then one easy question about how their team handles it today.
Rules for both:
- Use only the facts given. Never add numbers, results, customers or promises.
- The ad only shows what the job includes. Never say or hint that the company has a problem.
- Name the company at least once across the two.
- Sound like a person. Do not repeat the note in the message. No links, exclamation marks, flattery, buzzwords, hashtags or dashes used as punctuation.
- Mention a tool the company uses only if the facts include "tool named in the ad".
Return JSON with "note" and "message".

This shows the tone. The company is invented, so take nothing from it but the style:
note: Hi [first name], I saw Example Foods is hiring a Credit Analyst to chase rejected portal invoices. I work on that same job at YourCompany and would like to connect.
message: Thanks for connecting, [first name]. At YourCompany we submit invoices to customer portals, spot the rejected ones, fix them and send them again. How does your team handle that today?"""


def problems(company, draft, given):
    note, message = str(draft.get("note", "")), str(draft.get("message", ""))
    text, found = f"{note}\n{message}", []
    if not note.startswith("Hi [first name],") or not message.startswith("Thanks for connecting, [first name]."):
        found.append("greeting changed")
    if len(note) > NOTE_LIMIT:
        found.append(f"the note has {len(note)} characters, the limit is {NOTE_LIMIT}")
    if "connect" not in note:
        found.append("the note must say you would like to connect")
    if has(r"\bwhat we do is\b", message):
        found.append("stiff wording, say it plainly")
    if has(r"\bcall\b|\?", note):
        found.append("the note must not ask for anything")
    if len(message.split()) > MAX_WORDS:
        found.append(f"the message is longer than {MAX_WORDS} words")
    if message.count("?") != 1:
        found.append("the message must ask one question")
    if company.split()[0].lower() not in text.lower():
        found.append("does not name the company")
    # the checks that do not depend on the shape of an email
    shape = ("longer than", "the subject", "greeting", "does not name", "must ask")
    found += [p for p in drafts.problems(company, {"subject": note, "body": message}, given) if not p.startswith(shape)]
    return found


def write_one(key, company, lines):
    given = "\n".join(f"- {kind}: {text}" for kind, text, _ in lines)
    prompt, notes = f"{RULES}\n\nCompany: {company}\nFacts:\n{given}", []
    for attempt in range(1, 6):
        writer, draft = drafts.ask_json(key, MODELS, prompt + "".join(f"\n\nA try was refused: {n}. Avoid that." for n in notes))
        if not isinstance(draft, dict):
            continue
        wrong, checker = problems(company, draft, given), ""
        if not wrong:
            checker, verdict = drafts.ask_json(key, [m for m in MODELS if m != writer],
                "Check two LinkedIn messages against the only facts they may use. List every statement the facts do not support, that claims the company has a "
                "problem, or that promises a result. The sender works at YourCompany. Questions, greetings, wanting to connect and [brackets] are fine. "
                f'Return JSON {{"unsupported": ["..."]}}, with an empty list if all is well.\n\nFacts:\n{given}\n\nNote:\n{draft["note"]}\n\nMessage:\n{draft["message"]}')
            listed = verdict.get("unsupported", ["no verdict"]) if isinstance(verdict, dict) else ["no verdict"]
            wrong = [f"not supported: {x}" for x in listed if not str(x).strip().endswith("?")]
        if not wrong:
            return {"subject": draft["note"].strip(), "body": draft["message"].strip(), "writer": writer, "checker": checker, "tries": attempt, "refused": notes}
        notes.append("; ".join(wrong))
    raise ValueError(notes[-1])


def read():
    return drafts.read(FILE)


def save(items):
    drafts.save(items, FILE)


def write(only=()):
    key = read_env().get("GEMINI_API_KEY") or sys.exit("Add GEMINI_API_KEY to .env first. See check_keys.py")
    decided, lock = {d["company"] for d in read() if status(d) != "waiting"}, threading.Lock()

    def work(email):
        name = email["company"]
        if name in decided or (only and name.lower() not in only):
            return
        lines = [(u["kind"], u["text"], u["source"]) for u in email["used"] if u["kind"] != "customers" and "free 30-minute" not in u["text"]]
        try:
            draft = write_one(key, name, lines)
        except (ModelBusy, ValueError) as error:
            print(f"  {name}: no draft, {error}", flush=True)
            return
        done = {"company": name, "rank": email["rank"], **draft, "used": [{"kind": k, "text": t, "source": s} for k, t, s in lines],
                "status": "waiting", "written_on": date.today().isoformat(), "decided_on": "", "reason": "", "approved_text": ""}
        with lock:
            save(sorted([d for d in read() if d["company"] != name] + [done], key=lambda d: d["rank"]))
        print(f"  {name}: drafted in {draft['tries']} tries", flush=True)

    with ThreadPoolExecutor(3) as pool:
        list(pool.map(work, drafts.read()))


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    command, *rest = sys.argv[1:] or ["show"]
    if command == "write":
        write([name.lower() for name in rest])
    elif command == "show":
        for d in read():
            print(f"\n===== {d['company']}  [{status(d)}]\nNote ({len(d['subject'])} characters): {d['subject']}\nAfter they accept: {d['body']}")
    elif command in ("approve", "reject") and rest:
        items = read()
        done = decide(items, rest[0], {"approve": "approved", "reject": "rejected"}[command], " ".join(rest[1:]))
        save(items)
        print(f"{done['company']}: {done['status']}. Nothing was sent.")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
