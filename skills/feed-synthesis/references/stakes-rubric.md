# Stakes rubric — how conflicts rank when recurrence is banned

Every other feed stage ranks by freshness × hits. This one can't: a recurrence count is
mostly a function of how the scan was aimed, so ranking by it rebuilds the echo loop that
``intel-scan``'s and ``intent-scout``'s core rules exist to prevent. **Stakes replace
volume.** Stakes ask one question: *if this claim is wrong, what breaks?*

## Scoring — dependency load on the contradicted claim

Score each conflict on four axes, sum them, band the result.

**1. Actionability (0–3)** — does the claim drive a behaviour?
- 3 — it *is* a default someone executes ("default to carousel + stat-hook", a scoring
  weight, a routing rule).
- 2 — it's an input to a recommendation, not the recommendation.
- 1 — it's context that shapes judgment.
- 0 — a passing mention.

**2. Dependency fan-out (0–3)** — how much of the vault leans on it?
- 3 — cited in a **skill spec** or a shipped `output/` deliverable (it's compiled into
  the machine's behaviour, not just the operator's reading).
- 2 — the host page has high inbound wikilink count, or it's named in `areas/*`.
- 1 — one or two inbound links.
- 0 — orphan page.

**3. Reversal cost (0–2)** — what does acting on a wrong claim cost?
- 2 — it steers external/client-facing output, or a build already underway.
- 1 — internal-only, cheap to redo.
- 0 — no action pending.

**4. Evidential asymmetry (0–2)** — how much better is the counter-evidence?
- 2 — counter-sources are newer **and** independent-origin **and** larger-N than the cited base.
- 1 — newer, but comparable or weaker sourcing.
- 0 — the standing claim still has the stronger base (report as a watch item, not a conflict).

**Bands:** 8–10 `high` (lead the briefing) · 5–7 `medium` · ≤4 `low` (below the default
stakes floor; report in the tail, don't route).

## The two traps

**Don't let source count in through the back door.** Axis 4 rewards *independence and
recency*, not quantity — four trackers that all resold one dataset score the same as one.
Check origin before counting.

**A conflict against a strong base is a watch item, not a conflict.** If axis 4 scores 0,
the honest output is "newer signal exists, standing evidence still stronger" — say that
rather than manufacturing a contradiction.

## Worked example — the carousel case (2026-07-19)

`*social-content*` asserts *"default to carousel + stat-hook"*, based on Socialinsider
(1.3M posts) and AuthoredUp (3M posts). Four 2026 trackers report carousel reach declining.

- Actionability **3** — it's the content pipeline's default output format.
- Fan-out **3** — the Content Engine spec consumes it.
- Reversal cost **2** — it shapes published content.
- Asymmetry **1** — the counter-set is newer and genuinely distinct-origin (van der Blom
  40k, ShieldIndex 50k, Markana 147 accounts, Waller 6 accounts), but the standing base is
  an order of magnitude larger-N, and cross-tracker methodology noise isn't excluded.

**Total 9 → `high`.** Route: *verify* (hand to ``intel-scan``/`web-research`), not *fold* —
asymmetry 1 means the counter-evidence is strong enough to contest the default but not to
flip it. This matches the call the sweep already made inline on the page ("not a correction,
a caveat — don't silently flip the default"), which is the point: the rubric should reproduce
a good human call, not overturn it.

Note what did *not* enter the score: how many days the topic appeared in the feeds.
