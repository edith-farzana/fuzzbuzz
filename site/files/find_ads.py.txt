"""Stage 1, Find: collect live job ads from companies that send invoices through customer portals.

1. Firecrawl searches three public job boards.
2. Each ad is read from the board's own public feed, which also proves it is still open.
3. An ad is kept only if one line of it links a portal to getting the company's own invoices paid.

Run: python find_ads.py            (new search, about 100 Firecrawl credits)
     python find_ads.py --cached   (reuse the last search, no credits)
"""
import csv
import html
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone
from functools import lru_cache
from pathlib import Path

from check_keys import read_env

ROOT = Path(__file__).parent
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "ads.csv"
FIELDS = ["company", "job_title", "location", "posted", "portals", "link", "checked_on"]

BOARDS = ["job-boards.greenhouse.io", "jobs.lever.co", "jobs.ashbyhq.com"]
SEARCHES = [
    "accounts receivable Coupa Ariba customer portals invoices",
    "billing specialist submit invoices customer portals Ariba",
    "collections specialist upload invoices vendor portals",
    "accounts receivable specialist customer billing portals rejected invoices",
    "billing analyst Coupa Ariba Tungsten invoice submission",
    "AR specialist construction manufacturing customer payment portals",
    "credit and collections analyst customer portals disputes short pays",
    "order to cash specialist Coupa Ariba customer invoices",
]

NAMED = {
    "Coupa": r"\bcoupa\b", "SAP Ariba": r"\bariba\b", "OpenInvoice": r"\bopen ?invoice\b",
    "Tungsten": r"\btungsten\b", "Taulia": r"\btaulia\b", "Tradeshift": r"\btradeshift\b",
    "Jaggaer": r"\bjaggaer\b", "Textura": r"\btextura\b",
}
GENERIC = r"\b(customers?|clients?|vendors?|suppliers?|billing|invoic\w+|payments?|ap|procurement|third[- ]party|external)['’]?s?[ -]+(\w+[ -]+){0,2}portals?\b|\bportals? invoic\w+|\binvoic\w+ (\w+ ){0,4}portals?\b"
INVOICE = r"\b(invoic\w*|billing|bills?|collect\w*|payments?|receivables?|remittances?)\b"
ROLE = r"\b(receivables?|ar|a/r|billing|collections?|credit|account(ant|ing)|invoic\w+|revenue|finance|financial|controller|cash)\b"
SELLER = r"\b(accounts receivable|receivables|a/r|ar|collections|customer invoic\w+|client invoic\w+|billing)\b"
BUYER_TITLE = r"\b(payables?|ap|procurement|purchasing|sourcing|buyer)\b"
BUYER_LINE = r"\b(vendor invoic\w+|supplier invoic\w+|accounts payable|pay (our )?(vendors|suppliers)|purchase requisitions?)\b"

SELLER_TITLE = r"\b(receivables?|ar|a/r|billing|collections?)\b"
SENDS = r"\b(submit|upload|enter|send)\w*( \w+){0,3} invoic\w+"  # strong enough to keep any job title
SMALL_PRINT = r"privacy (policy|notice)|by submitting your application"


def fetch(url, body=None, headers=None):
    data = json.dumps(body).encode() if body else None
    head = {"User-Agent": "stuck-invoice-radar", "Content-Type": "application/json", **(headers or {})}
    for attempt in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, data, head), timeout=45) as response:
                return json.load(response)
        except urllib.error.HTTPError as error:
            if error.code != 429 or attempt == 2:
                raise
            time.sleep(10 * (attempt + 1))


def search(key):
    """Return (links, credits used)."""
    def one(query):
        return fetch("https://api.firecrawl.dev/v2/search", {"query": query, "limit": 20}, {"Authorization": f"Bearer {key}"})

    queries = [f"site:{board} {words}" for board in BOARDS for words in SEARCHES]
    with ThreadPoolExecutor(2) as pool:
        answers = list(pool.map(one, queries))
    links = [hit["url"] for answer in answers for hit in answer["data"].get("web", [])]
    return links, sum(answer.get("creditsUsed", 0) for answer in answers)


def parse_link(url):
    """Turn a job link into (board, company, job id), or None if it is not a single job."""
    parts = urllib.parse.urlsplit(url)
    path = [urllib.parse.unquote(p) for p in parts.path.split("/") if p]
    host = parts.netloc.lower()
    if host.endswith("greenhouse.io") and len(path) >= 3 and path[1] == "jobs":
        number = re.match(r"\d+", path[2])
        return ("greenhouse", path[0].lower(), number[0]) if number else None
    uuid = r"[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}"
    if len(path) >= 2 and re.fullmatch(uuid, path[1]):
        if host == "jobs.lever.co":
            return "lever", path[0], path[1]
        if host == "jobs.ashbyhq.com":
            return "ashby", path[0], path[1]
    return None


def to_lines(text):
    """Plain lines from HTML, so that one bullet point is one line."""
    text = html.unescape(html.unescape(text or ""))
    text = re.sub(r"</?(p|li|ul|ol|div|br|h\d)\b[^>]*>", "\n", text)
    text = re.sub(r"<[^>]+>", "", text).replace("\xa0", " ")
    return [re.sub(r"\s+", " ", line).strip() for line in text.split("\n") if line.strip()]


@lru_cache(maxsize=None)
def ashby_jobs(name):
    """All open jobs of one company, read once even if we need several of them."""
    return fetch(f"https://api.ashbyhq.com/posting-api/job-board/{name}")["jobs"]


def read_ad(board, company, job_id):
    """Read one ad from the board's public feed. Returns None if it has closed."""
    name = urllib.parse.quote(company)
    try:
        if board == "greenhouse":
            job = fetch(f"https://boards-api.greenhouse.io/v1/boards/{name}/jobs/{job_id}")
            return {"company": (job.get("company_name") or company).strip(), "job_title": job["title"],
                    "location": job["location"]["name"], "posted": (job.get("first_published") or "")[:10],
                    "link": f"https://job-boards.greenhouse.io/{name}/jobs/{job_id}", "lines": to_lines(job["content"])}
        if board == "lever":
            job = fetch(f"https://api.lever.co/v0/postings/{name}/{job_id}")
            text = "\n".join([job.get("description", ""), *(f"{x['text']}\n{x['content']}" for x in job.get("lists", [])), job.get("additional", "")])
            posted = datetime.fromtimestamp(job["createdAt"] / 1000, timezone.utc).date().isoformat()
            return {"company": company, "job_title": job["text"], "location": job["categories"].get("location", ""),
                    "posted": posted, "link": job["hostedUrl"], "lines": to_lines(text)}
        job = next((j for j in ashby_jobs(name) if j["id"] == job_id), None)
        return job and {"company": company, "job_title": job["title"], "location": job.get("location", ""),
                        "posted": job.get("publishedAt", "")[:10], "link": job["jobUrl"], "lines": to_lines(job["descriptionHtml"])}
    except urllib.error.HTTPError as error:
        if error.code in (404, 410):
            return None
        raise


def judge(ad):
    """Return (portal names, matching lines, reason for dropping). The reason is empty if the ad is kept."""
    def has(pattern, text):
        return re.search(pattern, text, re.I)

    title, everything = ad["job_title"], "\n".join([ad["job_title"], *ad["lines"]])
    # A portal company names itself all over its own ads, so that does not count.
    named = {name: p for name, p in NAMED.items() if not has(p, ad.get("company", ""))}
    # In a billing or collections job, naming a portal is enough. Elsewhere the line must mention invoices too.
    evidence = [line for line in ad["lines"]
                if (any(has(p, line) for p in named.values()) and (has(INVOICE, line) or has(SELLER_TITLE, title))
                    or has(GENERIC, line) and has(INVOICE, line)) and not has(BUYER_LINE, line) and not has(SMALL_PRINT, line)]
    portals = [name for name, pattern in named.items() if any(has(pattern, line) for line in evidence)]
    sends = any(has(SENDS, line) and has(GENERIC, line) for line in evidence)
    if not has(ROLE, title) and not sends:
        return portals, evidence, "not a finance role"
    if has(BUYER_TITLE, title) and not has(r"receivable|\bar\b|billing", title):
        return portals, evidence, "pays bills, does not collect"
    if not evidence:
        return portals, evidence, "no line about invoices and portals"
    if not has(SELLER, everything):
        return portals, evidence, "no sign of collecting money"
    return portals or ["Customer portals"], evidence, ""


def main():
    cache = RAW / "links.json"
    RAW.mkdir(parents=True, exist_ok=True)
    if "--cached" in sys.argv and cache.exists():
        links, credits = json.loads(cache.read_text(encoding="utf-8")), 0
    else:
        key = read_env().get("FIRECRAWL_API_KEY")
        if not key:
            sys.exit("Add FIRECRAWL_API_KEY to .env first. See check_keys.py")
        links, credits = search(key)
        cache.write_text(json.dumps(links, indent=1), encoding="utf-8")

    jobs = sorted({job for job in map(parse_link, links) if job})

    def read(job):
        try:
            return job, read_ad(*job), ""
        except (urllib.error.URLError, TimeoutError, KeyError, ValueError) as error:
            return job, None, f"could not read: {error}"

    with ThreadPoolExecutor(6) as pool:
        ads = list(pool.map(read, jobs))

    kept, full, review = [], [], []
    for job, ad, problem in ads:
        if not ad:
            review.append({"job": "/".join(job), "result": problem or "closed"})
            continue
        portals, evidence, reason = judge(ad)
        review.append({"job": ad["link"], "company": ad["company"], "title": ad["job_title"], "result": reason or "KEPT", "evidence": evidence})
        if not reason:
            kept.append({**{k: ad.get(k, "") for k in FIELDS}, "portals": "; ".join(portals), "checked_on": date.today().isoformat()})
            full.append({**ad, "portals": portals, "evidence": evidence})

    kept.sort(key=lambda row: row["posted"], reverse=True)
    with OUT.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, FIELDS)
        writer.writeheader()
        writer.writerows(kept)
    (RAW / "review.json").write_text(json.dumps(review, indent=1, ensure_ascii=False), encoding="utf-8")

    (RAW / "kept.json").write_text(json.dumps(full, indent=1, ensure_ascii=False), encoding="utf-8")  # for stage 2

    counts = {}
    for row in review:
        result = row["result"].split(":")[0]
        counts[result] = counts.get(result, 0) + 1
    print(f"{len(links)} links, {len(jobs)} separate jobs, {credits} credits used")
    for result, count in sorted(counts.items(), key=lambda pair: -pair[1]):
        print(f"  {count:3}  {result}")
    print(f"{len(kept)} ads from {len({row['company'] for row in kept})} companies saved to data/ads.csv")


if __name__ == "__main__":
    main()
