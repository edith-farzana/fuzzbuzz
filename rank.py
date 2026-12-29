"""Stage 4, Rank: score each company out of 100, and give the reason for every point.

Points use only the job ad and the proved facts from stage 3. An unknown earns nothing, it is never guessed.
Industries, accounting systems and portals are the ones YourCompany names on its own website.
YourCompany says "mid-market" there but gives no number, so the size range is my own reading of it. stress.py tests it.

Run after research.py: python rank.py   (free, works offline)
"""
import csv
import re
from datetime import date

from filter_ads import has, write
from find_ads import ROOT

SIGNAL = {3: 40, 2: 25, 1: 10}
INDUSTRIES = {  # https://yourcompany.example, "Industries"
    "logistics and freight": r"\b(logistics|freight|brokerage|transportation)\b",
    "construction": r"\b(construction|roofing|contractor)\b",
    "manufacturing": r"\b(manufactur\w+|robot workcells)\b",
    "wholesale distribution": r"\b(wholesale|distributor|distribution)\b",
    "IT services": r"\b(it services|managed service)\b",
    "oil and gas": r"\b(oil and gas|oilfield)\b",
}
SELLS_SOFTWARE = r"\b(platform|saas|development system|software company)\b"
RETAIL = r"\bretailer\b.*\b(deductions?|claims)\b"
SYSTEMS = ["NetSuite", "Sage", "QuickBooks", "SAP", "Dynamics", "Epicor", "Acumatica"]  # https://yourcompany.example/integrations
PORTALS = ["Coupa", "SAP Ariba", "OpenInvoice", "Jaggaer", "Textura"]
SIZE = (50, 2500)  # my reading of "mid-market", kept wide on purpose
BANDS = [(70, "Contact first"), (50, "Contact next"), (-100, "Wait")]
FIELDS = ["rank", "company", "score", "band", "reason", "watch_out", "signal", "industry", "software", "portals", "size", "recent", "scored_on"]


def score(row, facts, evidence, today):
    """Return (points, watch-outs). Points are {name: (points, most possible, reason)}."""
    claim = {name: fact["claim"] for name, fact in facts.items()}
    points = {"signal": (SIGNAL.get(int(row["signal"]), 0), 40, row["why"])}

    about = f"{claim.get('industry', '')} {claim.get('what_it_does', '')}"
    match = next((name for name, pattern in INDUSTRIES.items() if has(pattern, about)), "")
    if match and has(SELLS_SOFTWARE, about):
        points["industry"] = (10, 20, f"sells software for {match}, close to an industry YourCompany names")
    elif match:
        points["industry"] = (20, 20, f"{match}, an industry YourCompany names")
    elif any(has(RETAIL, line) for line in evidence):
        points["industry"] = (10, 20, "sells through retailers, and YourCompany handles retailer deductions")
    else:
        points["industry"] = (0, 20, "not an industry YourCompany names" if about.strip() else "industry not proved")

    books = facts.get("accounting_software", {})
    system = next((name for name in SYSTEMS if name.lower() in books.get("claim", "").lower()), "")
    if system and books.get("caution"):
        points["software"] = (5, 10, f"the ad asks for {system}, which YourCompany connects to")
    elif system:
        points["software"] = (10, 10, f"uses {system}, which YourCompany connects to")
    else:
        points["software"] = (0, 10, "software YourCompany does not list" if books else "software not proved")

    named = [p for p in PORTALS if p in row["portals"]]
    points["portals"] = (10, 10, "names " + " and ".join([", ".join(named[:-1])] * (len(named) > 1) + named[-1:])) if named else (0, 10, "no portal named")

    staff = facts.get("employees", {})
    numbers = [int(n.replace(",", "")) for n in re.findall(r"\d[\d,]*", re.sub(r"\(?\b(19|20)\d\d\b\)?", "", staff.get("claim", "")))]
    where = " in the US" if has(r"\bu\.s\.-based", staff.get("claim", "")) else ""
    if not numbers:
        points["size"] = (0, 10, "size not proved")
    elif max(numbers) < SIZE[0]:
        points["size"] = (-20, 10, f"about {max(numbers)} staff, probably too small to need this yet")
    elif max(numbers) > SIZE[1]:
        points["size"] = (0, 10, f"about {max(numbers):,} staff, larger than my range")
    elif staff.get("caution"):
        points["size"] = (5, 10, f"about {max(numbers):,} staff{where}, but the number is old")
    else:
        points["size"] = (10, 10, f"about {max(numbers):,} staff{where}, inside my range")

    days = (today - date.fromisoformat(row["newest_ad"])).days
    points["recent"] = (10 if days <= 30 else 5 if days <= 60 else 0, 10, f"ad is {days} days old")

    watch = []
    if row["ar_tool_named"]:
        watch.append(f"already uses {row['ar_tool_named']}, a competitor of YourCompany")
    if "parent_company" in facts:
        watch.append(f"part of a larger group: {facts['parent_company']['claim'].rstrip('.')}")
    return points, watch


def rank(companies, facts, evidence, today):
    ranked = []
    for row in companies:
        points, watch = score(row, facts.get(row["company"], {}), evidence.get(row["company"], []), today)
        total = sum(p[0] for p in points.values())
        best = sorted((p for name, p in points.items() if p[0] > 0 and name != "recent"), key=lambda p: -p[0] / p[1])
        against = [p[2] for p in points.values() if p[0] < 0]
        reason = "; ".join([points["signal"][2]] + [p[2] for p in best if p is not points["signal"]][:2] + against)
        ranked.append({"company": row["company"], "score": total, "band": next(name for least, name in BANDS if total >= least),
                       "reason": reason[0].upper() + reason[1:], "watch_out": "; ".join(watch), "points": points, "newest": row["newest_ad"]})
    ranked.sort(key=lambda r: (r["score"], r["points"]["signal"][0], r["newest"]), reverse=True)
    for place, item in enumerate(ranked, 1):
        item["rank"] = place
    return ranked


def load():
    """(companies, facts by company, ad lines by company) from the saved files."""
    import json
    from find_ads import RAW

    def read(name):
        with (ROOT / "data" / name).open(encoding="utf-8") as file:
            return list(csv.DictReader(file))

    companies, facts = read("companies.csv"), {}
    for fact in read("research.csv"):
        facts.setdefault(fact["company"], {})[fact["fact"]] = fact
    ads = {ad["link"]: ad for ad in json.loads((RAW / "kept.json").read_text(encoding="utf-8"))}
    return companies, facts, {row["company"]: ads[row["link"]]["evidence"] for row in companies}


def main():
    today = date.today()
    ranked = rank(*load(), today)
    rows = [{**{k: item[k] for k in ("rank", "company", "score", "band", "reason", "watch_out")},
             **{name: p[0] for name, p in item["points"].items()}, "scored_on": today.isoformat()} for item in ranked]
    write(ROOT / "data" / "ranking.csv", FIELDS, rows)
    for row in rows:
        print(f"{row['rank']:2}. {row['score']:3}  {row['company']}: {row['reason']}" + (f"  [watch out: {row['watch_out']}]" if row["watch_out"] else ""))


if __name__ == "__main__":
    main()
