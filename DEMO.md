# Demo script (60 seconds) + submission text

## Demo flow

1. Open the Sprite demo URL — ugly-sweater UI loads, daily briefing shows
   live deadlines with countdowns and honest expected values.
2. Click "🐙 Search GitHub bounties" — real GitHub issues returned through
   the Sprites connector. Point out: no token on the Sprite, the gateway
   attached it.
3. Ask the Elf "how much will we earn?" — it answers with the EV math and
   admits the median is $0. Ask "when are the deadlines?" for the board.
4. (Optional) Show `sprite-env connectors find github` inside the Sprite.

## Social post draft (X / Bluesky / LinkedIn / Reddit, tag @flydotio)

> 🎄 Meet the Bounty Company Elf: a personal bounty-hunting agent living on
> a @flydotio Sprite for Hack-mas. It watches hackathon deadlines, prices
> expected value honestly (median: $0, it says so), and searches GitHub
> through a Sprites connector — the token never enters the snow globe.
> Ugly sweater included. Demo: <SPRITE_URL> Code: <REPO_URL>

## Submission description (1–2 sentences for the form)

> Bounty Company Elf is a personal agent on a Fly.io Sprite that runs a
> one-elf bounty company: it tracks hackathon deadlines, computes honest
> expected values, briefs daily, and searches GitHub for fresh bounty
> issues via a Sprites connector, all behind a gloriously tacky
> ugly-sweater interface.

## Pre-submit checklist

- [ ] Fly.io account registered (Free plan, no card, $1/7-day credit)
- [ ] Sprite `bounty-elf` created, service on 8080, public URL works
- [ ] GitHub connector added + access granted to the Sprite
- [ ] `<demo>/api/github` returns real issues (screenshot for evidence)
- [ ] Code pushed to a public GitHub repo (link for the form)
- [ ] Social post published tagging @flydotio (link for the form)
- [ ] Form submitted before Jan 1, 2027 midnight PST (Jan 2 16:00 Beijing)
