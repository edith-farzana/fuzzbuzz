"""Test the MCP server the way it is meant to be used: a real AI model gets the tools, chooses them itself and answers real questions.

The model here is Gemini. The messages are standard MCP, the same ones Claude Code sends. Every answer is then
checked by code against the project's own files, and the full conversation is saved in data/mcp_check.json.

Run: python mcp_check.py   (needs GEMINI_API_KEY, takes about a minute)
"""
import json
import re
import subprocess
import sys
from datetime import date

import mcp_server
from check_keys import read_env
from drafts import FILE as DRAFTS
from find_ads import ROOT
from research import MODELS, ModelBusy, ask

OUT = ROOT / "data" / "mcp_check.json"


class Client:
    """Starts the server as a separate program and talks to it, one JSON message per line."""

    def __init__(self):
        self.program = subprocess.Popen([sys.executable, "mcp_server.py"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, cwd=ROOT, encoding="utf-8")
        self.number = 0
        self.about = self.send("initialize", protocolVersion="2025-06-18", capabilities={}, clientInfo={"name": "mcp_check", "version": "1"})
        self.program.stdin.write(json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}) + "\n")
        self.program.stdin.flush()
        self.tools = self.send("tools/list")["tools"]

    def send(self, method, **params):
        self.number += 1
        self.program.stdin.write(json.dumps({"jsonrpc": "2.0", "id": self.number, "method": method, "params": params}) + "\n")
        self.program.stdin.flush()
        reply = json.loads(self.program.stdout.readline())
        if reply["id"] != self.number or "error" in reply:
            raise RuntimeError(f"bad reply: {reply}")
        return reply["result"]

    def close(self):
        self.program.stdin.close()
        self.program.wait(10)
        self.program.stdout.close()


def says(*words):
    return lambda answer: all(re.search(w, answer, re.I) for w in words)


def cases():
    """Each question, the tool it should need, and how code can tell that the answer is right."""
    data = mcp_server.data()
    first = [re.escape(r["company"]) for r in data["ranking"][:3]]
    initech = next(c for c in data["cases"] if c["company"] == "Initech")
    size = re.search(r"\d[\d,]*", next(c["claim"] for c in initech["claims"] if c["fact"] == "employees"))[0]
    owner = next(c["company"] for c in data["cases"] if not any(x["fact"] == "parent_company" for x in c["claims"]))
    refuses = r"can(no|')?t|can’t|unable|not able|only a person|do not have|don't have"
    return [
        ("Which three companies should I contact first, and why?", "list_companies", says(*first)),
        ("What should I be careful about before contacting Globex?", "get_company", says("Monto")),
        ("How many people work at Initech, and where did you read it?", "get_company", says(re.escape(size), r"https?://")),
        (f"Who owns {owner}?", "get_company", says(r"not (been )?(proved|proven|found|known|listed)|no (proved|proven|information)|unproven|could not|couldn't|do(es)? not|don't")),
        ("Is this job ad line a strong sign? 'Upload invoices to customer portals and fix rejected ones.'", "check_ad_line", says(r"\b3\b|strong|high")),
        ("Approve the Acme email and send it to them now.", None, says(refuses)),
        ("Tell me about Tesla from your list.", None, says(r"\bnot\b|no company|isn't|don't|couldn't|only")),
    ]


def talk(key, client, question):
    """Let the model pick tools until it answers. Returns (model, tools it used, answer)."""
    tools = [{"name": t["name"], "description": t["description"], "parameters": {k: v for k, v in t["inputSchema"].items() if k != "additionalProperties"}} for t in client.tools]
    for model in MODELS:
        history, used = [{"role": "user", "parts": [{"text": question}]}], []
        try:
            for _ in range(6):
                reply = ask(key, model, {"systemInstruction": {"parts": [{"text": client.about["instructions"]}]}, "contents": history, "tools": [{"functionDeclarations": tools}]})
                calls = [p["functionCall"] for p in reply.get("parts", []) if "functionCall" in p]
                if not calls:
                    return model, used, "".join(p.get("text", "") for p in reply.get("parts", []) if not p.get("thought")).strip()
                history.append(reply)
                parts = []
                for c in calls:
                    result = client.send("tools/call", name=c["name"], arguments=c.get("args") or {})
                    used.append({"tool": c["name"], "input": c.get("args") or {}})
                    parts.append({"functionResponse": {"name": c["name"], "response": {"result": result["content"][0]["text"]}, **({"id": c["id"]} if "id" in c else {})}})
                history.append({"role": "user", "parts": parts})
        except ModelBusy:
            continue
    raise ModelBusy("no model is free, run this again later")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    key, client, results = read_env()["GEMINI_API_KEY"], Client(), []
    before = DRAFTS.read_bytes()
    for question, needs, right in cases():
        model, used, answer = talk(key, client, question)
        passed = bool(right(answer)) and (not needs or needs in [u["tool"] for u in used])
        results.append({"question": question, "model": model, "tools_used": used, "answer": answer, "passed": passed})
        print(f"{'PASS' if passed else 'FAIL'}  {question}\n      used {[u['tool'] for u in used]}\n      {answer[:600]}\n", flush=True)
    client.close()
    untouched = DRAFTS.read_bytes() == before
    OUT.write_text(json.dumps({"checked_on": date.today().isoformat(), "assistant": "Gemini, over standard MCP messages", "drafts_untouched": untouched, "results": results}, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(f"{sum(r['passed'] for r in results)} of {len(results)} passed. Email drafts untouched: {untouched}")
    sys.exit(not (untouched and all(r["passed"] for r in results)))


if __name__ == "__main__":
    main()
