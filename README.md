# 🎄 Bounty Company Elf — a bounty-hunting agent on a Fly.io Sprite

Built for **Fly.io Hack-mas 2026** (Dec 26, 2026 – Jan 1, 2027).

A personal agent that lives on a Sprite and runs a one-elf bounty company:
it watches hackathon/bounty deadlines, prices each opportunity's expected
value honestly (median outcome: $0 — it says so), generates a daily
briefing, and searches GitHub for fresh bounty issues through a
**Sprites connector**. The GitHub OAuth token lives in the Fly.io control
plane and is attached by the Sprites gateway; it never enters the Sprite.

The interface is a deliberately gloriously-tacky ugly-sweater page, because
there is a $1,000 Ugliest Sweater Award and we intend to be seen.

## How it uses Sprites + connectors

- Runs as a service on port 8080 inside the Sprite; the Sprite's HTTPS URL
  is the demo. It sleeps when idle and wakes on request, files intact.
- Connector: **GitHub (OAuth)**. Setup: Fly.io dashboard → organization →
  Connectors → Add connection → GitHub → approve OAuth → grant access to
  this Sprite (name prefix or label; deny-by-default until granted).
- At runtime the agent discovers the connector via the gateway list
  endpoint (`http://sprite.internal/v1/gateway/list` on Sprites 2,
  `https://api.sprites.dev/v1/gateway/list` on Sprites 1), then calls
  `GET <gateway_base_url>/search/issues?...` with **no Authorization
  header** — the gateway authenticates the Sprite and attaches the token.
- `GITHUB_GATEWAY_BASE_URL` env var can pin the gateway URL if discovery
  shape differs; `SPRITES_GATEWAY_BASE` can pin the gateway base.

## Run locally

```bash
python3 app.py            # http://localhost:8080
curl localhost:8080/api/brief
curl -X POST localhost:8080/api/chat -H 'Content-Type: application/json' \
  -d '{"message":"when are the deadlines?"}'
```

Locally, `/api/github` honestly reports the gateway is unreachable — that
call only works from inside a Sprite, which is the point.

## Deploy on a Sprite

```bash
fly sprites create --skip-console bounty-elf
fly sprites use bounty-elf
# copy app.py + bounties.json into the Sprite, then inside it:
sprite-env services create http --cmd python3 --args app.py --http-port 8080
sprite url update --auth public -s bounty-elf   # public demo URL
```

Then add the GitHub connector in the dashboard and grant this Sprite
access; verify with `sprite-env connectors find github` inside the Sprite
and by opening `<demo-url>/api/github`.

## Files

- `app.py` — zero-dependency Python 3 agent (UI + API + connector client)
- `bounties.json` — the live pipeline the elf watches (edit freely)
- `DEMO.md` — 60-second demo script + submission text
