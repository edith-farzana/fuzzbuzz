"""What the job ads say about YourCompany's possible customers: which jobs people are hired to do by hand, in the companies' own words.

Only code reads the ads here, no AI. Every count keeps its quotes and links, so it can be checked.

Run after filter_ads.py: python customers.py   (free, works offline)
"""
import csv
import json
import sys

from filter_ads import has
from find_ads import RAW, ROOT

OUT = ROOT / "data" / "customers.csv"
TASKS = [  # the task, and the words in an ad that show it
    ("Send invoices through portals", r"\b(submit|submitting|upload|distribute|transmission)\b"),
    ("Follow the invoice until it is paid", r"\b(status|track|monitor)\b"),
    ("Fix rejections and disputes", r"\b(reject\w*|dispute\w*|issue resolution)\b"),
    ("Register on customer portals", r"\b(register us|registrations?|supplier onboarding)\b"),
    ("Chase missing purchase orders", r"\b(missing a PO|request POs|purchase order)\b"),
]


def tasks(ads, companies):
    """For each task, the companies whose ads mention it, with the line that shows it. A company counts once."""
    names, found = {row["link"]: row["company"] for row in companies}, []
    for task, words in TASKS:
        seen = set()
        for ad in ads:
            company = names.get(ad["link"])
            line = next((line for line in ad["evidence"] if has(words, line)), None)
            if company and line and company not in seen:
                seen.add(company)
                found.append({"task": task, "company": company, "quote": line, "link": ad["link"]})
    return found


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ads = json.loads((RAW / "kept.json").read_text(encoding="utf-8"))
    with (ROOT / "data" / "companies.csv").open(encoding="utf-8") as file:
        companies = list(csv.DictReader(file))
    found = tasks(ads, companies)
    with OUT.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, ["task", "company", "quote", "link"], lineterminator="\n")
        writer.writeheader()
        writer.writerows(found)
    for task, _ in TASKS:
        rows = [r for r in found if r["task"] == task]
        print(f"\n{len(rows)} of {len(companies)}  {task}")
        for r in rows:
            print(f"    {r['company']}: {r['quote'][:150]}")


if __name__ == "__main__":
    main()
