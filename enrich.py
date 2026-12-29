"""Check my own staff counts against two lead data tools, Clay and Apollo.

Both were looked up once on 29 December 2026 through their connectors. Company details only: no names, emails or phone numbers.
- data/clay.csv: 15 companies, from a company search, which Clay says is free. Clay does not have Vandelay.
- data/raw/apollo.csv: 15 companies, 15 credits. Example Electronics was skipped, because its web address leads to the worldwide company.
  Kept off the website and out of this repository, because Apollo's
  terms allow internal use only. The website shows only whether Apollo agreed with me.

Neither tool says where a number comes from, so none of this is a proved fact and it does not change the ranking.

Run after rank.py: python enrich.py   (free, works offline)
"""
import csv
import re
import sys
from datetime import date

from find_ads import RAW, ROOT
from rank import load, rank

FILES = {"Clay": ROOT / "data" / "clay.csv", "Apollo": RAW / "apollo.csv"}
CLOSE = 0.2  # staff counts within 20% of each other count as agreeing


def rows(tool):
    """{company: its row}"""
    with FILES[tool].open(encoding="utf-8") as file:
        return {row["company"]: row for row in csv.DictReader(file)}


def staff(claim):
    """The staff numbers in a claim, without years."""
    return [int(n.replace(",", "")) for n in re.findall(r"\d[\d,]*", re.sub(r"\(?\b(19|20)\d\d\b\)?", "", claim))]


def compare(claim, theirs):
    """How a tool's staff count sits next to mine."""
    if not theirs:
        return "not found"
    if not staff(claim):
        return "filled a gap"
    mine = staff(claim)[-1]
    return "close" if abs(int(theirs) - mine) <= CLOSE * max(int(theirs), mine) else "different"


def table():
    """One row per company: my staff count, Clay's, and how both tools compare with mine."""
    companies, facts, _ = load()
    clay, apollo, out = rows("Clay"), rows("Apollo"), []
    for name in (c["company"] for c in companies):
        mine = facts.get(name, {}).get("employees", {}).get("claim", "")
        c, a = clay.get(name, {}).get("employees", ""), apollo.get(name, {}).get("employees", "")
        out.append({"company": name, "mine": mine, "clay": c, "linkedin": clay.get(name, {}).get("linkedin", ""), "clay_result": compare(mine, c), "apollo_result": compare(mine, a) if name in apollo else "skipped"})
    return out


def what_if(tool):
    """(before, after) for each company if this tool's staff counts were used. Nothing is saved."""
    companies, facts, evidence = load()
    with (ROOT / "data" / "ranking.csv").open(encoding="utf-8") as file:
        scored_on = date.fromisoformat(next(csv.DictReader(file))["scored_on"])
    now = {r["company"]: r for r in rank(companies, facts, evidence, scored_on)}
    swapped = {name: dict(f) for name, f in facts.items()}
    for name, row in rows(tool).items():
        swapped.setdefault(name, {})["employees"] = {"claim": row["employees"], "caution": ""}
    return [(now[r["company"]], r) for r in rank(companies, swapped, evidence, scored_on)]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    for r in table():
        print(f"{r['company']:26}Clay {r['clay'] or '-':>5} {r['clay_result']:13} Apollo {r['apollo_result']:13} mine: {r['mine'] or '-'}")
    for tool in FILES:
        print(f"\nIf {tool}'s staff counts were used, these would move to another group:")
        for before, after in what_if(tool):
            if before["band"] != after["band"]:
                print(f"  {after['company']}: {before['score']} -> {after['score']}, {before['band']} -> {after['band']}")


if __name__ == "__main__":
    main()
