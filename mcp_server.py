"""An MCP server, so an AI assistant such as Claude Code can use the radar directly.

MCP is a shared way for AI assistants to call tools. The assistant starts this program and the two talk in JSON,
one message per line. It needs no packages, no keys and no internet.

It can only read. It cannot approve or send an email, because those decisions belong to a person.

Claude Code finds it through .mcp.json when started in this folder. To check it by hand: python -m unittest tests.test_mcp_server
"""
import json
import sys
from pathlib import Path

import drafts
from filter_ads import signal

ROOT = Path(__file__).parent
VERSIONS = ["2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05"]
INSTRUCTIONS = (
    "Stuck Invoice Radar finds companies whose job ads suggest their invoices get stuck in customer payment portals. "
    "Answer only from these tools and give the source link for each fact. A job ad is a hint, not proof, so never say a company has a problem. "
    "Pass on any caution or watch-out. If a fact is missing, say it was not proved. You cannot approve or send emails: only a person can."
)


class BadInput(Exception):
    """The assistant asked for something that does not exist. The message tells it what to do instead."""


def data():
    text = (ROOT / "site" / "data.js").read_text(encoding="utf-8")
    return json.loads(text[text.index("const DATA =") + 12:].strip().rstrip(";"))


def find(items, name):
    wanted = str(name).strip().lower()
    match = [i for i in items if i["company"].lower() == wanted] or [i for i in items if wanted and wanted in i["company"].lower()]
    if len(match) != 1:
        raise BadInput(f"{'More than one company matches' if match else 'No company called'} '{name}'. Choose one of: " + ", ".join(i["company"] for i in items))
    return match[0]


def list_companies(minimum_score=0):
    everything = data()
    return {"scored_on": everything["scored_on"], "companies": [
        {"rank": place, "company": r["company"], "score": r["score"], "band": r["band"], "reason": r["reason"], "watch_out": r["watch"]}
        for place, r in enumerate(everything["ranking"], 1) if r["score"] >= minimum_score]}


def get_company(company):
    everything = data()
    case, ranked = find(everything["cases"], company), find(everything["ranking"], company)
    proved = {c["fact"] for c in case["claims"]}
    return {
        "company": case["company"], "rank": everything["ranking"].index(ranked) + 1, "score": ranked["score"], "watch_out": ranked["watch"],
        "points": [{"for": name, "points": got, "most": most, "reason": why} for name, got, most, why in ranked["points"]],
        "job_ad": {"title": case["job"], "posted": case["posted"], "link": case["link"], "lines_about_portals": case["evidence"]},
        "facts": [{k: c[k] for k in ("fact", "claim", "quote", "source", "caution")} for c in case["claims"]],
        "not_proved": [name for name in everything["facts"] if name not in proved]}


def check_ad_line(line):
    level, why = signal([line])
    return {"signal": level, "out_of": 3, "why": why or "no sign of sending invoices", "note": "This reads the wording of one line. It should be a line about customer portals."}


def get_draft(company):
    draft = find(drafts.read(), company)
    return {**{k: draft[k] for k in ("company", "to", "subject", "body")}, "status": drafts.status(draft),
            "note": f"Only a person can decide, by running: python drafts.py approve \"{draft['company']}\""}


def tool(run, description, **inputs):
    required = [name for name, spec in inputs.items() if not spec.pop("optional", False)]
    return {"run": run, "inputs": inputs, "required": required, "public": {
        "name": run.__name__, "description": description, "annotations": {"readOnlyHint": True, "openWorldHint": False},
        "inputSchema": {"type": "object", "properties": inputs, "required": required, "additionalProperties": False}}}


NAME = {"type": "string", "description": "Company name, such as Acme"}
TOOLS = {t["public"]["name"]: t for t in [
    tool(list_companies, "List the companies in order of score, with the reason and any watch-out.",
         minimum_score={"type": "integer", "description": "Only companies with at least this score, 0 to 100", "optional": True}),
    tool(get_company, "Everything known about one company: each point of its score, its job ad, and each proved fact with its quote and source link.", company=dict(NAME)),
    tool(check_ad_line, "Work out the signal level, 0 to 3, of one line from any job ad.", line={"type": "string", "description": "One line from a job ad"}),
    tool(get_draft, "Read the email draft for a company and whether a person has approved it. Only the top companies have one.", company=dict(NAME)),
]}
TYPES = {"string": str, "integer": int}


def call(name, given):
    """Run one tool. Mistakes in the request come back as a message the assistant can act on."""
    try:
        if name not in TOOLS:
            raise BadInput(f"No tool called {name}. Choose one of: {', '.join(TOOLS)}")
        chosen = TOOLS[name]
        for key in chosen["required"]:
            if key not in given:
                raise BadInput(f"{key} is missing")
        for key, value in given.items():
            if key not in chosen["inputs"]:
                raise BadInput(f"{key} is not an input of {name}")
            if not isinstance(value, TYPES[chosen["inputs"][key]["type"]]) or isinstance(value, bool):
                raise BadInput(f"{key} must be a {chosen['inputs'][key]['type']}")
        return {"content": [{"type": "text", "text": json.dumps(chosen["run"](**given), ensure_ascii=False, indent=1)}]}
    except BadInput as problem:
        return {"content": [{"type": "text", "text": str(problem)}], "isError": True}


def answer(message):
    """Reply to one message, or None when no reply is expected."""
    if not isinstance(message, dict) or "method" not in message:
        return {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "Not a valid request"}}
    if "id" not in message:
        return None  # a notification
    method, given = message["method"], message.get("params") or {}
    if method == "initialize":
        asked = given.get("protocolVersion")
        result = {"protocolVersion": asked if asked in VERSIONS else VERSIONS[0], "capabilities": {"tools": {}},
                  "serverInfo": {"name": "stuck-invoice-radar", "version": "1.0.0"}, "instructions": INSTRUCTIONS}
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": [t["public"] for t in TOOLS.values()]}
    elif method == "tools/call":
        result = call(given.get("name"), given.get("arguments") or {})
    else:
        return {"jsonrpc": "2.0", "id": message["id"], "error": {"code": -32601, "message": f"Unknown method {method}"}}
    return {"jsonrpc": "2.0", "id": message["id"], "result": result}


def main():
    sys.stdin.reconfigure(encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8", newline="\n")
    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            reply = answer(json.loads(line))
        except json.JSONDecodeError:
            reply = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Not valid JSON"}}
        except Exception as problem:  # stay alive, and keep the details out of the conversation
            print(f"{type(problem).__name__}: {problem}", file=sys.stderr)
            reply = {"jsonrpc": "2.0", "id": json.loads(line).get("id"), "error": {"code": -32603, "message": "The server had a problem"}}
        if reply is not None:
            print(json.dumps(reply, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
