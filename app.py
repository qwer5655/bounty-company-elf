#!/usr/bin/env python3
"""Bounty Company Elf — a personal bounty-hunting agent that lives on a Fly.io Sprite.

Runs on a Sprite (Sprites 1 or 2) and uses a Sprites connector (GitHub OAuth by
default) through the Sprites gateway. The Sprite never holds a provider token:
the gateway attaches the credential, per https://docs.fly.io/sprites/concepts/connectors

Zero dependencies: Python 3 standard library only, so it runs on the stock
Sprites base image with no installs.

Endpoints:
  GET  /            Ugly-sweater web UI
  GET  /api/brief   Daily briefing: deadlines, expected values, next actions
  GET  /api/github  Live GitHub connector probe (searches bounty issues)
  POST /api/chat    {"message": "..."} rule-based agent chat, grounded in the pipeline
  GET  /healthz     liveness
"""
import json
import os
import urllib.request
import urllib.error
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
PORT = int(os.environ.get("PORT", "8080"))

# Sprites gateway list endpoints (docs.fly.io/sprites/concepts/connectors).
# Sprites 2: http://sprite.internal/v1/gateway ; Sprites 1: https://api.sprites.dev/v1/gateway
GATEWAY_BASES = [
    os.environ.get("SPRITES_GATEWAY_BASE", "").rstrip("/"),
    "http://sprite.internal/v1/gateway",
    "https://api.sprites.dev/v1/gateway",
]


def load_bounties():
    try:
        return json.loads((HERE / "bounties.json").read_text(encoding="utf-8"))
    except Exception:
        return []


def http_json(url, timeout=8):
    req = urllib.request.Request(url, headers={"Accept": "application/json",
                                                "User-Agent": "bounty-company-elf/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", "replace"))


def discover_github_gateway():
    """Find the GitHub connector's gateway_base_url from inside the Sprite.

    Returns (gateway_base_url, detail). Outside a Sprite (local dev) both
    gateway hosts are unreachable and we report that honestly.
    """
    override = os.environ.get("GITHUB_GATEWAY_BASE_URL", "").rstrip("/")
    if override:
        return override, "from GITHUB_GATEWAY_BASE_URL"
    errors = []
    for base in GATEWAY_BASES:
        if not base:
            continue
        try:
            data = http_json(f"{base}/list")
        except Exception as exc:  # not on a Sprite, or gateway not reachable
            errors.append(f"{base}: {exc.__class__.__name__}")
            continue
        connections = []
        if isinstance(data, dict):
            connections = data.get("connections") or data.get("data") or []
        elif isinstance(data, list):
            connections = data
        for conn in connections:
            if not isinstance(conn, dict):
                continue
            provider = str(conn.get("provider") or conn.get("name") or "").lower()
            if "github" in provider and conn.get("gateway_base_url"):
                return str(conn["gateway_base_url"]).rstrip("/"), f"discovered via {base}/list"
        return None, f"gateway reachable at {base} but no GitHub connector granted to this Sprite yet"
    return None, "gateway unreachable (not running on a Sprite?): " + "; ".join(errors)


def github_bounty_search():
    """Real connector call: search GitHub issues mentioning bounties.

    No Authorization header — the Sprites gateway attaches the OAuth token.
    """
    gateway, detail = discover_github_gateway()
    if not gateway:
        return {"ok": False, "connector": "github", "detail": detail, "results": []}
    query = quote("bounty hackathon prize in:title,body state:open")
    try:
        data = http_json(f"{gateway}/search/issues?q={query}&per_page=5&sort=created&order=desc")
    except urllib.error.HTTPError as exc:
        return {"ok": False, "connector": "github", "detail": f"gateway returned HTTP {exc.code}",
                "results": []}
    except Exception as exc:
        return {"ok": False, "connector": "github", "detail": str(exc), "results": []}
    items = data.get("items", []) if isinstance(data, dict) else []
    results = [{"title": i.get("title"), "url": i.get("html_url"),
                "repo": (i.get("repository_url") or "").rsplit("/repos/", 1)[-1],
                "created_at": i.get("created_at")} for i in items[:5]]
    return {"ok": True, "connector": "github", "detail": detail,
            "total_count": data.get("total_count"), "results": results}


def briefing():
    now = datetime.now(timezone.utc)
    rows = []
    total_ev = 0.0
    for b in load_bounties():
        deadline = datetime.fromisoformat(b["deadline"])
        days = (deadline - now).total_seconds() / 86400
        # Expected value: prize share if won (pool/winners for pool prizes is
        # already folded into prize_usd for single-winner tracks) x win prob.
        ev = b["prize_usd"] * b["win_probability"]
        if b["winners"] > 1 and b["prize_usd"] >= 500:
            ev = (b["prize_usd"] / b["winners"]) * min(1.0, b["win_probability"] * b["winners"] / 10)
        total_ev += ev
        rows.append({**b, "days_left": round(days, 1), "expected_value_usd": round(ev, 2),
                     "urgency": "🔥" if days < 3 else ("⏰" if days < 10 else "🧊")})
    rows.sort(key=lambda r: r["days_left"])
    return {"generated_at": now.isoformat(), "agent": "Bounty Company Elf",
            "total_expected_value_usd": round(total_ev, 2), "bounties": rows,
            "next_action": (f"Ship {rows[0]['name']} first — {rows[0]['days_left']} days left."
                            if rows else "No bounties tracked.")}


def chat(message):
    msg = (message or "").lower()
    brief = briefing()
    if any(k in msg for k in ("deadline", "when", "due", "截止")):
        lines = [f"{b['urgency']} {b['name']}: {b['days_left']} days left ({b['status']})"
                 for b in brief["bounties"]]
        return "Deadline board:\n" + "\n".join(lines)
    if any(k in msg for k in ("money", "earn", "ev", "expected", "赚", "期望")):
        return (f"Honest math, no hype: total expected value across "
                f"{len(brief['bounties'])} live bounties is about "
                f"${brief['total_expected_value_usd']}. Median outcome is $0 — "
                f"bounties are a volume game, so I keep the pipeline full and "
                f"the deadlines unmissed.")
    if any(k in msg for k in ("github", "search", "find", "找", "搜")):
        probe = github_bounty_search()
        if probe["ok"] and probe["results"]:
            lines = [f"- {r['title']} ({r['repo']}) {r['url']}" for r in probe["results"]]
            return "Fresh bounty-flavoured GitHub issues via my connector:\n" + "\n".join(lines)
        return f"GitHub connector probe: {probe['detail']}"
    return (f"I'm the Bounty Company Elf. I live on this Sprite, watch "
            f"{len(brief['bounties'])} bounty deadlines, price their expected "
            f"value (~${brief['total_expected_value_usd']} total), and search "
            f"GitHub for fresh bounty issues through a Sprites connector — "
            f"the token never touches my snow globe. Ask me about deadlines, "
            f"money, or tell me to search GitHub. Next: {brief['next_action']}")


PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>🎄 Bounty Company Elf — Ugly Sweater Edition</title>
<style>
body{font-family:ui-rounded,system-ui,sans-serif;margin:0;padding:24px;color:#fff7e6;
background:repeating-linear-gradient(45deg,#b3001b 0 60px,#0b6e4f 60px 120px,#f4d35e 120px 140px)}
.card{max-width:760px;margin:0 auto;background:rgba(20,20,40,.88);border:6px dashed #f4d35e;
border-radius:24px;padding:28px;box-shadow:0 20px 60px rgba(0,0,0,.5)}
h1{font-size:2.2rem;margin:.2em 0;text-shadow:3px 3px 0 #b3001b}
button{background:#0b6e4f;color:#fff;border:3px solid #f4d35e;border-radius:999px;
padding:10px 18px;font-size:1rem;cursor:pointer;margin:4px}
pre{white-space:pre-wrap;background:rgba(255,255,255,.08);padding:16px;border-radius:12px}
input{width:70%;padding:10px;border-radius:999px;border:3px solid #b3001b;font-size:1rem}
</style></head><body><div class="card">
<h1>🎄🧝 Bounty Company Elf 🧦💸</h1>
<p>A personal bounty-hunting agent living on a Fly.io Sprite, wearing the
gloriously tacky sweater it deserves. It watches deadlines, prices expected
value honestly, and searches GitHub through a Sprites connector — the token
never enters the snow globe.</p>
<button onclick="go('/api/brief')">📋 Daily briefing</button>
<button onclick="go('/api/github')">🐙 Search GitHub bounties</button>
<p><input id="m" placeholder="Ask about deadlines, money, or GitHub…">
<button onclick="ask()">Ask the Elf</button></p>
<pre id="out">Loading briefing…</pre></div>
<script>
async function go(u){out.textContent='…';const r=await fetch(u);out.textContent=JSON.stringify(await r.json(),null,2)}
async function ask(){out.textContent='…';const r=await fetch('/api/chat',{method:'POST',
headers:{'Content-Type':'application/json'},body:JSON.stringify({message:m.value})});
out.textContent=(await r.json()).reply}
go('/api/brief');
</script></body></html>"""


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, body, ctype="application/json"):
        data = body if isinstance(body, bytes) else body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/" or self.path.startswith("/?"):
            self._send(200, PAGE, "text/html; charset=utf-8")
        elif self.path == "/api/brief":
            self._send(200, json.dumps(briefing(), ensure_ascii=False, indent=2))
        elif self.path == "/api/github":
            self._send(200, json.dumps(github_bounty_search(), ensure_ascii=False, indent=2))
        elif self.path == "/healthz":
            self._send(200, json.dumps({"ok": True}))
        else:
            self._send(404, json.dumps({"error": "not found"}))

    def do_POST(self):
        if self.path != "/api/chat":
            self._send(404, json.dumps({"error": "not found"}))
            return
        length = int(self.headers.get("Content-Length") or 0)
        try:
            payload = json.loads(self.rfile.read(length) or b"{}")
        except Exception:
            payload = {}
        self._send(200, json.dumps({"reply": chat(payload.get("message", ""))},
                                   ensure_ascii=False))

    def log_message(self, fmt, *args):
        print(f"{self.address_string()} {fmt % args}", flush=True)


if __name__ == "__main__":
    print(f"Bounty Company Elf listening on :{PORT}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
