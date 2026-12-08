---
type: feed
tags: [ai-pulse, feed, state]
status: active
---
# AI Pulse — state

> Live durable state for the ``ai-pulse`` skill. Tracks the several-times-a-day cadence, a
> rolling ~30-day list of already-seen URLs (so a story never alerts twice), and a per-day
> **push-budget** ledger (so the ≤3/day cap holds across the day's runs). AI Pulse writes this
> file; you don't normally edit it by hand.
>
> Say **"run ai pulse"** to run it, or **"grill me on the pulse"** for the interrogation pass
> over today's ALERTs. Sibling channels: `intel-scan` (daily priority skim), `blogwatch`
> (fixed watchlist).

- **last run:** <YYYY-MM-DD HH:MM>
- **last checked:** <YYYY-MM-DD HH:MM>

## Push-budget ledger (rolling — anti-fatigue cap ≤3/day)

| Day | Pushes used | Headlines |
|---|---|---|
| <YYYY-MM-DD> | 0 | — |

## Seen URLs (rolling ~30 days)

| First seen | Class | URL | Headline |
|---|---|---|---|
