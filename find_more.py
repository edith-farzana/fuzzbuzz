"""Find new companies for the accuracy check, using the rules from stages 1 and 2 exactly as they are.

The rules were adjusted while looking at the first batch, so testing on those companies would flatter the radar.
This script skips every company seen in that batch, and adds two job boards that list more ordinary businesses.

Run: python find_more.py            (new search, about 300 Firecrawl credits)
     python find_more.py --cached   (reuse the last search, no credits)
"""
import json
import re
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache

import find_ads
from check_keys import read_env
from find_ads import RAW, fetch, to_lines

LINKS, ADS = RAW / "check_links.json", RAW / "check_ads.json"
NEW_BOARDS = ["apply.workable.com", "ats.rippling.com"]
SEARCHES = [
    "accounts receivable specialist upload invoices customer portals",
    "billing coordinator customer portals invoice submission",
    "accounts receivable clerk vendor portals invoices",
    "AR analyst customer portal disputes deductions",
    "billing specialist pay applications Textura Procore",
    "invoicing specialist Coupa Ariba Jaggaer portal",
    "accounts receivable coordinator freight logistics customer portals",
    "accounts receivable manufacturing distribution customer portals",
    "field ticket billing OpenInvoice oil gas",
    "IT services billing specialist client portals Fieldglass invoices",
    "credit controller customer portals invoices",
    "accounts receivable lead rejected invoices portals cash application",
]
UUID = r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}"
PAUSE = {"lever": 1, "workable": 1, "rippling": 0.5}  # seconds between requests. Lever asks for 1
LOCKS = {board: threading.Lock() for board in PAUSE}


def search(key):
    """Search every board, saving as it goes so that a failure loses nothing."""
    queries = [f"site:{b} {w}" for b in [*find_ads.BOARDS, *NEW_BOARDS] for w in SEARCHES]
    queries += [f"site:{b} {w}" for b in NEW_BOARDS for w in find_ads.SEARCHES]
    done = json.loads(LINKS.read_text(encoding="utf-8")) if LINKS.exists() else {}
    lock, credits = threading.Lock(), 0

    def one(query):
        nonlocal credits
        answer = fetch("https://api.firecrawl.dev/v2/search", {"query": query, "limit": 20}, {"Authorization": f"Bearer {key}"})
        with lock:
            credits += answer.get("creditsUsed", 0)
            done[query] = [hit["url"] for hit in answer["data"].get("web", [])]
            LINKS.write_text(json.dumps(done, indent=1), encoding="utf-8")

    def safe(query):
        try:
            one(query)
        except (urllib.error.URLError, TimeoutError) as error:
            print(f"  search failed, run again to retry: {query} ({error})")

    with ThreadPoolExecutor(2) as pool:
        list(pool.map(safe, [q for q in queries if q not in done]))
    return done, credits


def parse_link(url):
    parts = urllib.parse.urlsplit(url)
    path = [urllib.parse.unquote(p) for p in parts.path.split("/") if p]
    if parts.netloc == "apply.workable.com" and len(path) >= 3 and path[1] == "j":
        return "workable", path[0], path[2]
    if parts.netloc == "ats.rippling.com" and "jobs" in path[1:]:
        place = path.index("jobs", 1)
        if len(path) > place + 1 and re.fullmatch(UUID, path[place + 1]):
            return "rippling", path[place - 1], path[place + 1]
    return find_ads.parse_link(url)


@lru_cache(maxsize=None)
def workable_name(account):
    return fetch(f"https://apply.workable.com/api/v1/widget/accounts/{account}").get("name") or account


def read_page(url):
    request = urllib.request.Request(url, headers={"User-Agent": "stuck-invoice-radar"})
    with urllib.request.urlopen(request, timeout=45) as response:
        return response.read().decode("utf-8", "replace")


def rippling_ad(page, company, link):
    """Rippling puts the whole ad in the page as JSON. A closed ad has no job in it."""
    found = re.search(r'id="__NEXT_DATA__"[^>]*>(.*?)</script>', page, re.S)
    job = found and json.loads(found[1])["props"]["pageProps"].get("apiData", {}).get("jobPost")
    if not job:
        return None
    text = job.get("description") or {}
    text = "\n".join(filter(None, text.values())) if isinstance(text, dict) else text
    return {"company": (job.get("companyName") or company).strip(), "job_title": job["name"].strip(), "location": "; ".join(job.get("workLocations") or []),
            "posted": (job.get("createdOn") or "")[:10], "link": link, "lines": to_lines(text)}


def read_ad(board, company, job_id):
    if board in PAUSE:
        with LOCKS[board]:
            time.sleep(PAUSE[board])
    name = urllib.parse.quote(company)
    try:
        if board == "workable":
            job = fetch(f"https://apply.workable.com/api/v2/accounts/{name}/jobs/{job_id}")
            text = "\n".join(job.get(part) or "" for part in ("description", "requirements", "benefits"))
            return job.get("state") == "published" and {
                "company": workable_name(name).strip(), "job_title": job["title"].strip(), "location": (job.get("location") or {}).get("display", ""),
                "posted": (job.get("published") or "")[:10], "link": f"https://apply.workable.com/{name}/j/{job_id}/", "lines": to_lines(text)} or None
        if board == "rippling":
            link = f"https://ats.rippling.com/{name}/jobs/{job_id}"
            return rippling_ad(read_page(link), company, link)
    except urllib.error.HTTPError as error:
        if error.code in (404, 410):
            return None
        raise
    return find_ads.read_ad(board, company, job_id)


def plain(name):
    return re.sub(r"[^a-z0-9]", "", str(name).lower())


def seen_before():
    """Every company in the first batch, kept or not, by its name and by its name in the link."""
    names = {plain(row.get("company", "")) for row in json.loads((RAW / "review.json").read_text(encoding="utf-8"))}
    links = json.loads((RAW / "links.json").read_text(encoding="utf-8"))
    return (names | {plain(job[1]) for job in map(find_ads.parse_link, links) if job}) - {""}


def main():
    if "--cached" in sys.argv:
        found, credits = json.loads(LINKS.read_text(encoding="utf-8")), 0
    else:
        found, credits = search(read_env()["FIRECRAWL_API_KEY"])
    old = seen_before()
    jobs = {job for links in found.values() for job in map(parse_link, links) if job}
    new = sorted(job for job in jobs if plain(job[1]) not in old)
    print(f"{credits} credits used, {len(jobs)} separate jobs, {len(new)} from companies not seen before", flush=True)

    def read(job):
        try:
            return read_ad(*job), ""
        except (urllib.error.URLError, TimeoutError, KeyError, ValueError) as error:
            return None, f"{'/'.join(job)}: {error}"

    with ThreadPoolExecutor(8) as pool:
        results = list(pool.map(read, new))
    ads = [ad for ad, _ in results if ad and plain(ad["company"]) not in old]
    problems = [problem for _, problem in results if problem]
    ADS.write_text(json.dumps(ads, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"{len(ads)} open ads from {len({plain(ad['company']) for ad in ads})} new companies, {len(problems)} could not be read")
    for problem in problems[:10]:
        print("  ", problem)


if __name__ == "__main__":
    main()
