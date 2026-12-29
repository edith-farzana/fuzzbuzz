"""Checks that the keys in .env work, without ever printing them. Run: python check_keys.py"""
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

ENV = Path(__file__).with_name(".env")


def read_env(path=ENV):
    """Return the KEY=value pairs in a .env file."""
    if not path.exists():
        return {}
    pairs = {}
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            name, value = line.split("=", 1)
            pairs[name.strip()] = value.strip().strip("\"'")
    return pairs


def get(url, headers=None):
    request = urllib.request.Request(url, headers={"User-Agent": "stuck-invoice-radar", **(headers or {})})
    with urllib.request.urlopen(request, timeout=20) as response:
        return json.load(response)


def firecrawl(key):
    data = get("https://api.firecrawl.dev/v2/team/credit-usage", {"Authorization": f"Bearer {key}"})["data"]
    return f"{data['remainingCredits']} credits left"


def gemini(key):
    models = get("https://generativelanguage.googleapis.com/v1beta/models?pageSize=200", {"x-goog-api-key": key})["models"]
    return f"{len(models)} models listed"


def job_boards():
    jobs = get("https://boards-api.greenhouse.io/v1/boards/stripe/jobs")["jobs"]
    return f"no key needed, {len(jobs)} jobs read from a test board"


def check(name, run):
    try:
        print(f"OK       {name}: {run()}")
        return True
    except urllib.error.HTTPError as error:
        reason = "the key was refused, copy it again" if error.code in (400, 401, 403) else "the service had a problem, try later"
        print(f"FAILED   {name}: {reason} (code {error.code})")
    except (urllib.error.URLError, TimeoutError):
        print(f"FAILED   {name}: could not connect, check your internet")
    except (KeyError, ValueError):
        print(f"FAILED   {name}: the service sent an unexpected answer")
    return False


def main():
    env, results = read_env(), [check("Job boards", job_boards)]
    for name, variable, run in [("Firecrawl", "FIRECRAWL_API_KEY", firecrawl), ("Gemini", "GEMINI_API_KEY", gemini)]:
        key = env.get(variable)
        if key:
            results.append(check(name, lambda: run(key)))
        else:
            print(f"MISSING  {name}: add {variable} to .env")
            results.append(False)
    print("\nAll set." if all(results) else "\nNot ready yet. Fix the lines above and run this again.")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
