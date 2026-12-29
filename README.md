# FuzzBuzz

Fuzzy job ads go in. Customers worth a buzz come out.

**See it live: https://fuzzbuzz-omega.vercel.app**

When a company's invoices keep getting stuck in customer portals, it hires someone to chase them, and says so in the job ad. FuzzBuzz reads public job ads, finds those companies, researches them, ranks them and drafts a first email. A person approves every email. Nothing here can send one.

I'm Shaik Farzana, a computer science engineering student specialising in AI and machine learning. I built this with Claude Code as my coding assistant.

## How it works

| Step | File | What it does |
|---|---|---|
| Find | `find_ads.py` | Searches public job boards for ads about invoice portals |
| Filter | `filter_ads.py` | Removes recruiters, old ads and wrong matches, then sets a signal level from 1 to 3 |
| Research | `research.py` | An AI agent looks up each company. Code and a second AI check every fact against its quote |
| Rank | `rank.py` | Scores each company out of 100, with the reason for every point |
| Draft | `drafts.py`, `linkedin.py` | Writes an email and LinkedIn messages, then waits for a person |
| Ask | `mcp_server.py` | A read-only MCP server, so an AI assistant can look things up |
| Test | `check.py`, `ai_check.py`, `stress.py` | Marking 50 ads by hand, a second opinion from two AI models, and a test of the scoring |

## What is not here

Company names, quotes and links are left out, because nobody asked to be on a list of stuck invoices. The website shows them as Company A to Company P. Names in the code examples and tests are made up. The code is the same as in my private project, except for those names and the seller's details.

## Run it

You need Python 3.13. There is nothing to install.

1. Copy `.env.example` to `.env` and add your own Firecrawl and Gemini keys.
2. Run `python find_ads.py`, then `python filter_ads.py`, `python research.py`, `python rank.py` and `python drafts.py`.
3. For the tests, run `python -m unittest discover tests`.

To see the website, open `site/index.html`.

## What is still open

- I haven't contacted any company, so I can't show that it wins customers yet.
- Two AI models agreed with most of its choices on 50 new ads. I'm still marking the same 50 by hand.
- A job ad is a clue, not proof, that invoices are stuck.
