"""How much does the ranking depend on the marks I chose? Change them all at random, many times, and see who stays on top.

1. Each of the six marks is made up to 50% bigger or smaller, 10,000 times. The facts stay the same.
2. The size range is swapped for a published one: 100 to 1,000 staff, which CRN quotes as Gartner's meaning of midsize.
   https://www.crn.com/events/gartner-7-ways-midsize-enterprises-can-future-proof-their-business

Run after rank.py: python stress.py   (free, works offline)
"""
import csv
import json
import random
import sys
from datetime import date

import rank as scoring
from find_ads import ROOT
from rank import load, rank

RUNS, SWING, OUT = 10_000, 0.5, ROOT / "data" / "stress.json"
PUBLISHED = (100, 1000)


def shake(ranked, runs=RUNS, seed=2026):
    """{company: how many times in 100 it stays in the top three and the top five}"""
    dice, three, five = random.Random(seed), dict.fromkeys((r["company"] for r in ranked), 0), {}
    five = dict(three)
    for _ in range(runs):
        weight = {name: dice.uniform(1 - SWING, 1 + SWING) for name in ranked[0]["points"]}
        order = sorted(ranked, key=lambda r: -sum(p[0] * weight[name] for name, p in r["points"].items()))
        for place, r in enumerate(order[:5]):
            five[r["company"]] += 1
            three[r["company"]] += place < 3
    return {name: {"top_three": round(100 * three[name] / runs), "top_five": round(100 * five[name] / runs)} for name in three}


def other_size(size, scored_on):
    """The ranking with another size range. The normal range is put back afterwards."""
    before, scoring.SIZE = scoring.SIZE, size
    try:
        return [(r["company"], r["score"]) for r in rank(*load(), scored_on)]
    finally:
        scoring.SIZE = before


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    with (ROOT / "data" / "ranking.csv").open(encoding="utf-8") as file:
        scored_on = date.fromisoformat(next(csv.DictReader(file))["scored_on"])
    result = shake(rank(*load(), scored_on))
    narrow = other_size(PUBLISHED, scored_on)
    OUT.write_text(json.dumps({"runs": RUNS, "swing": SWING, "companies": result, "published_size": PUBLISHED, "with_published_size": narrow}, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    for name, r in result.items():
        print(f"{name:26} top three {r['top_three']:3}%   top five {r['top_five']:3}%")
    print("With the published size range:", narrow[:6])


if __name__ == "__main__":
    main()
