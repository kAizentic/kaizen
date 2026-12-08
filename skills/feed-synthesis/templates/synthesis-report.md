---
type: feed
tags: [feed-synthesis, synthesis, corpus-review, state]
status: active
last run: <date>
window: <start> to <end>
---
# Feed synthesis — rolling report

> Cross-run review of what ``blogwatcher`` and ``intel-scan`` already harvested.
> **Rolling page** — each run overwrites the body and prepends a line to Run history.
> Dated HTML briefings: `output/feed-synthesis/<date>.html`.
>
> **No web calls.** Everything here is derived from material already in the vault.
> **Ranked by stakes, never by recurrence** — a topic appearing often reflects how the
> scan was aimed, not that it matters (`references/stakes-rubric.md`).
> Corrections are flagged to *intel opportunities*; nothing here auto-starts.

- **window:** <N> days (<start> → <end>) · **digests read:** <n> · **ledger rows:** <n>
- **conflicts:** <n> (high <n> / medium <n>) · **staleness:** <n> · **direction candidates:** <n>
- **caps hit:** <none | which, and what was dropped>

## 1. Deterministic checks

| Check | Result |
|---|---|
| D1 digest-hub drift | <pass \| n items> |
| D2 ledger tie integrity | <pass \| n dangling> |
| D3 fold verification | <pass \| n rows claiming a fold not present on the page> |
| D4 orphan clips | <pass \| n> |
| D5 stale ledger rows | <pass \| n proposed stale> |
| D6 feeder liveness | <pass \| which feeder, last run, expected cadence> |
| D7 unresolved-caveat aging | <pass \| n caveats older than the window> |

<!-- D3 is the highest-value catch here: a row asserting "folded into page P" where P
     does not contain the claim. D6 exists because the direction surface went stale for
     ten days in July 2026 while the nightly feeds kept running and nothing noticed. -->

## 2. Conflicts (ranked by stakes)

<!-- One block per conflict. Stakes = actionability + fan-out + reversal cost +
     evidential asymmetry (references/stakes-rubric.md). State the score basis inline.
     SKIP anything already annotated inline on the page — that's D7's to age, not this
     stage's to re-open. Scope: CROSS-RUN accumulation only; distill already
     handles the same-day case. -->

### <band> · <the standing claim, in one line>
- **Page:** <page link> — asserts "<claim>", citing <source> (<date>)
- **Contradicted by:** <item(s)> — <source(s)>, <date(s)>; origins <independent | shared>
- **Stakes:** <n>/10 — actionability <n>, fan-out <n>, reversal cost <n>, asymmetry <n>
- **Route:** <verify → intel-scan/web-research | fold → inbox clip | watch>
- **Why not a flip:** <when asymmetry is low, say so plainly>

## 3. Evidence staleness

<!-- No contradiction, but the corpus holds a NEWER measurement of the same quantity
     than the page cites. Report the age delta, not a verdict. -->

- <page link> — "<claim>" cites <date>; corpus has <newer source> (<date>), Δ <n> days

## 4. Aim diagnostics + coverage gaps

**Distribution is a property of how the scan was aimed, not a signal of importance.**

| Priority axis | Items in window |
|---|---|
| <axis> | <n> |

- **Zero coverage this window:** <axes with no items — the actionable half>

## 5. Direction candidates (cap 3)

<!-- Only findings NOT reducible to a fix on any single page
     (references/conflict-vs-correction.md). provenance is always `inferred`.
     These go to the walled bucket and reach *system trajectory* ONLY through
     an explicit approval at Review. -->

### <candidate title>
- **The shift:** <what moved, at the level of basis/schema/constraint — not a page fix>
- **Why irreducible:** <what remains unaddressed after fixing every affected page>
- **Evidence:** <items, origins, span across runs>
- **Flags:** confidence <high|low> · provenance inferred
- **Status:** pending review

## Run history

<!-- newest first; one line per run -->
- <date> — <n> conflicts (<n> high), <n> corrections opened, <n> candidates parked, checks <pass|n failed>
