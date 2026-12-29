"""Stage 2, Filter: turn job ads into a short list of companies, and say why each one was removed.

It uses only what the ad itself says. Company size and industry need a lookup, so they wait for stage 3.

Run find_ads.py first, then: python filter_ads.py   (free, works offline)
"""
import csv
import json
import re
from datetime import date

from find_ads import RAW, ROOT

MAX_AGE_DAYS = 180
KEPT_FIELDS = ["company", "signal", "why", "portals", "accounting_software", "ar_tool_named", "open_ads", "newest_ad", "link"]
REMOVED_FIELDS = ["company", "job_title", "reason", "link"]

# Some boards give only a web name, not the real one.
NAMES = {"hooli": "Hooli"}  # the real list is private

# "Our client builds..." means a recruiter. "Our client success team" does not, and neither does a notice telling agencies to stay away.
AGENCY = r"\bour client,? (is|has|builds|seeks|needs|provides|makes|operates|offers|develops|specializ\w+)\b|\bclient name\b|\bon behalf of (a|an|our|one of our) (\w+ )?(client|partner|company)\b|\bwe are a (staffing|recruit\w+)"
AGENCY_NAMES = r"^(jobgether)$"
SELLS_THIS = r"^(coupa|sap|ariba|taulia|tungsten.*|tradeshift|jaggaer|basware|ivalua|highradius|monto|monk|stuut|gaviti|tesorio|upflow|chaser|billtrust)$"

AR_TOOLS = ["HighRadius", "Monto", "Stuut", "Gaviti", "Tesorio", "Upflow", "Billtrust"]
SOFTWARE = {"NetSuite": r"\bnetsuite\b", "Sage Intacct": r"\bsage intacct\b", "QuickBooks": r"\bquickbooks\b",
            "SAP": r"\bsap\b(?! (ariba|taulia))", "Microsoft Dynamics": r"\b(microsoft dynamics|d365)\b"}

REJECTIONS = r"\b(reject\w*|disput\w*|deduction\w*)\b"
SENDING = r"\b(invoic\w+|billing|pay applications?|purchase orders?|registr\w+|register|onboarding)\b"
WANTED = r"\b(experience|familiarity|familiar|knowledge|preferred|exposure)\b"


EXAMPLES = r"\b(or similar|or equivalent|such as|similar platforms|e\.g)\b"  # a list of examples, not what they use


def has(pattern, text):
    return re.search(pattern, text, re.I)


def signal(evidence):
    """How clearly the ad shows portal work: (level, reason). Level 0 means it does not."""
    duties = [line for line in evidence if has(SENDING, line) and not has(WANTED, line)]
    if any(has(REJECTIONS, line) for line in duties):
        return 3, "staff handle rejected or disputed portal invoices"
    if duties:
        return 2, "invoice portals are part of the job"
    if any(has(WANTED, line) for line in evidence):
        return 1, "asks for portal experience"
    return 0, ""


def reason_to_remove(ad, today):
    text = "\n".join(ad["lines"])
    if has(AGENCY_NAMES, ad["company"]) or has(AGENCY, text):
        return "recruiter hiring for an unnamed company"
    if has(SELLS_THIS, ad["company"]):
        return "sells portals or a competing product"
    if ad["posted"] and (today - date.fromisoformat(ad["posted"])).days > MAX_AGE_DAYS:
        return f"ad is older than {MAX_AGE_DAYS} days"
    if signal(ad["evidence"])[0] == 0:
        return "mentions portals, but not for sending invoices"
    return ""


def summarise(ads):
    """Merge all the ads of one company into one row."""
    text = "\n".join(line for ad in ads for line in ad["lines"])
    used = "\n".join(line for line in text.split("\n") if not has(EXAMPLES, line))
    best = max(ads, key=lambda ad: (signal(ad["evidence"])[0], ad["posted"]))
    level, why = signal(best["evidence"])
    portals = sorted({name for ad in ads for name in ad["portals"]} - {"Customer portals"})
    return {"company": best["company"], "signal": level, "why": why,
            "portals": "; ".join(portals) or "not named",
            "accounting_software": "; ".join(n for n, p in SOFTWARE.items() if has(p, used)) or "not named",
            "ar_tool_named": "; ".join(t for t in AR_TOOLS if re.search(rf"\b{t}\b", used)),
            "open_ads": len(ads), "newest_ad": max(ad["posted"] for ad in ads), "link": best["link"]}


def filter_ads(ads, today):
    companies, removed = {}, []
    for ad in ads:
        ad = {**ad, "company": NAMES.get(ad["company"], ad["company"])}
        reason = reason_to_remove(ad, today)
        if reason:
            removed.append({**{k: ad.get(k, "") for k in REMOVED_FIELDS}, "reason": reason})
        else:
            companies.setdefault(ad["company"].lower(), []).append(ad)
    kept = sorted(map(summarise, companies.values()), key=lambda row: (row["signal"], row["newest_ad"]), reverse=True)
    return kept, removed


def write(path, fields, rows):
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fields)
        writer.writeheader()
        writer.writerows(rows)


def main():
    source = RAW / "kept.json"
    if not source.exists():
        raise SystemExit("Run find_ads.py first")
    ads = json.loads(source.read_text(encoding="utf-8"))
    kept, removed = filter_ads(ads, date.today())
    write(ROOT / "data" / "companies.csv", KEPT_FIELDS, kept)
    write(ROOT / "data" / "removed.csv", REMOVED_FIELDS, removed)
    print(f"{len(ads)} ads in, {len(kept)} companies kept, {len(removed)} ads removed")
    for row in removed:
        print(f"  removed {row['company']}: {row['reason']}")


if __name__ == "__main__":
    main()
