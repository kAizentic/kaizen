---
id: feed-synthesis
name: Feed Synthesis
provenance: authored
slug: feed-synthesis
description: Weekly cross-run review of the harvested feed corpus — the standing-stock hygiene pass for what blogwatcher and intel-scan have already pulled in. Reads across the daily digests, the opportunity ledger, and the intent-scout ledger (no web) to find where the corpus CONTRADICTS or has AGED OUT a standing vault claim, where the scan's aim has drifted from declared priorities, and the rare sustained landscape shift that is a direction candidate rather than a page fix. Routes corrections to the opportunity ledger and direction candidates to a walled bucket for human graduation. Ranks by stakes (how load-bearing the contradicted claim is), never by recurrence. Use when the user says "synthesize my feeds", "what's the arc", "review the feed corpus", "what have my feeds been telling me", "review the synthesis", or wants the accumulated feed corpus read as a whole instead of one day at a time.
version: 1.1.0
category: Research
status: active
hitl_gate: confirm
unattended: restricted
unattended_note: "Scheduled weekly (`Second Brain - Feed Synthesis`, Mondays 11:05, run-feed-synthesis.ps1). The DETECTION half runs unattended - deterministic checks D1-D7, standing-claim extraction, conflict/staleness detection, the rolling report, the dated briefing, and `open` correction rows on the opportunity ledger marked `via: feed-synthesis`, which are flag-only and start nothing. REVIEW MODE IS WITHHELD from the unattended path entirely: graduating a direction candidate to *system trajectory*, folding a correction, handing a conflict to intel-scan/web-research for external verification, and dismissing a row are all explicit human calls, same gate as intent-scout. The skill also never edits the page whose claim it contradicts, unattended or not. Added 2026-09-21: the timer was registered while this axis was absent, which portfolio-check correctly flagged as GATE FICTION - a declared human gate on a scheduled skill with nothing saying which half the timer may run."
tags: [feeds, synthesis, standing-stock, corpus-review, contradiction, drift, quarantine, review-gate, unattended]
inputs:
  - the daily digest corpus (knowledge/summaries/<date>-feed-digest.md, via the *feed digests* hub)
  - the opportunity ledger knowledge/feeds/intel-opportunities.md (rows + open-detail blocks)
  - the intent-scout ledger + state knowledge/feeds/intent-scout.md
  - the run state knowledge/feeds/intel-scan.md and knowledge/feeds/blogwatch.md (cadence + seen-URL windows)
  - the standing-claim read-path — the vault pages the digests/ledger actually tie to (concepts/*, areas/*), resolved from the ties, not enumerated by hand
  - the declared-priority read-path (*operating principles* + areas/* + *projects*) for the coverage check
  - optional scope overrides (window length, stakes floor, which check families to run)
outputs:
  - a rolling synthesis report at knowledge/feeds/synthesis.md (conflicts, staleness, aim diagnostics, direction candidates, run-history tail)
  - a self-contained HTML briefing in output/feed-synthesis/<date>.html
  - appended `open` rows in knowledge/feeds/intel-opportunities.md for CORRECTIONS only, marked `via: feed-synthesis` (flag-only; nothing auto-starts)
  - on approval only — a direction promoted to *system trajectory*, or a finding graduated to inbox/ for the next sweep
  - a deterministic-check section (digest-hub drift, dangling ties, stale rows, orphan clips, feeder liveness)
  - a heartbeat + one-line run entry in knowledge/log.md
tools: [Read, Grep, Glob, Write]
triggers:
  - synthesize my feeds
  - what's the arc
  - review the feed corpus
  - what have my feeds been telling me
  - review the synthesis
  - feed synthesis
dependencies: []
composes_with:
  - intel-scan
  - blogwatcher
  - intent-scout
  - distill
  - wiki-lint
aliases:
  - corpus-review
  - feed-corpus-review
owner: the operator
last_updated: 2026-08-19
---

# Feed Synthesis

> The **cross-run** read of material the feeds already harvested. `blogwatcher` and
> `intel-scan` reason one day at a time; each digest closes and nothing ever reads the
> corpus as a corpus. This is that pass — and it is deliberately built so that reading
> across runs **cannot** turn into "this topic keeps coming up, so it must matter."

## Purpose
The feeds are excellent at refreshing *what the vault knows about a topic* and structurally
blind to anything that only becomes visible **across** runs.

Be precise about the gap, because the obvious version of it isn't real: the nightly sweep
already handles the same-day conflict well — when a clip is itself about a standing claim,
``distill`` folds the contradiction onto the page as an inline caveat, both
evidence bases named. What no stage does is (a) notice the claim that gets eroded by three
weeks of items **none of which is individually about it**, (b) ever revisit a caveat once
written — a contested default keeps reading as the recommendation indefinitely, (c) compare
the scan's actual aim against declared priorities, or (d) audit whether a ledger row's
claimed fold really landed.

This pass covers those four, **without a web call and without ever ranking by recurrence**.

Standing-stock counterpart to the inbound-flow hygiene of ``distill``; the feed
sibling of ``wiki-lint`` (pages), ``skill-portfolio-review`` (skills), and
`design-system-review` (components). Same four-layer shape: deterministic checks →
judgment layer → graduation-candidate scan → route through a gate, never a silent rewrite.

## The doctrine: recurrence is not evidence
``intel-scan`` forbids its own ledger from boosting a thread for recurring — the `Hits`
column steers the scan *away* from closed threads and never *toward* an open one, because
a recurrence count is largely a function of how the scan was aimed. ``intent-scout``
forbids sensing intent from distilled content intake for the same reason. Both rules exist
to stop an echo loop, and this skill must not become the loophole that reintroduces it.

So the pass is built on signals whose significance **does not depend on how often the scan
looked**:

| Signal | Why it's causally clean |
|---|---|
| **Claim conflict** — the corpus asserts not-X; a vault page asserts X | A falsifiable contradiction between two specific claims. One counter-source is enough; a hundred hits on an uncontested topic is still nothing. |
| **Evidence staleness** — a page's load-bearing claim cites evidence from date D; the corpus holds a newer measurement of the same quantity | An age comparison against a named citation, not a popularity count. |
| **Coverage gap** — a declared priority axis with zero corpus coverage in the window | Measures the scan's *aim* against stated priorities. Absence, not abundance. |
| **Structural drift** — dangling ties, hub drift, stale rows, dead feeders | Deterministic; no inference at all. |

**Aim diagnostics** (what share of the corpus went to which axis) are reported so the operator
can see the scan's shape — and are explicitly labelled *a property of the scan, not of the
world*. They never rank anything.

**Ranking is by stakes, never by volume.** A conflict's rank = how load-bearing the
contradicted claim is: inbound wikilink count to the page, whether the claim is cited in a
skill spec or a `output/` deliverable, and whether it drives a default someone acts on
(e.g. a "carousel-first" content rule). A contradiction to a rule that changes behaviour
outranks a contradiction to a passing mention, regardless of source count.

## When to use
- Weekly, unattended, chained off a sweep completion — the standing cadence.
- On demand: "synthesize my feeds", "what's the arc", "review the feed corpus".
- Before acting on a standing default that the feeds have been quietly eroding.
- Review mode ("review the synthesis") to graduate what the last run found.

## When NOT to use
- To decide *what to scan next* — that's ``intel-scan``'s priority lens, and this skill
  is forbidden from writing to it.
- To distill a single day's clips — that's ``distill``.
- To sense operating direction from commits/ADRs — that's ``intent-scout``; this reads
  the external corpus, that reads the internal operating layer, and they must stay apart.
- To verify a conflict externally — this pass has no web. A confirmed conflict *routes* to
  ``intel-scan`` / `web-research` on approval.

## Rules

**MUST:**
- Run **read-only over already-harvested material**. No web call, ever.
- Rank every conflict by **stakes** (dependency load on the contradicted claim), and state
  the stakes basis inline on each row.
- Cite both sides of a conflict concretely: the vault page + the exact claim + its cited
  source, against the corpus item(s) + their sources and dates.
- Route each finding to exactly one of three destinations — **correction** (OPP ledger row),
  **direction candidate** (the report's pending-review section), or **structural fix**
  (report only). `references/conflict-vs-correction.md` is the routing test.
- Write corrections to the ledger as `open`, marked `via: feed-synthesis`, tied to the named
  page — flag-only, nothing auto-starts (operating-principles #5).
- Cap intake per run (default: 12 conflicts, 6 staleness, 3 direction candidates) and say
  what was dropped at the cap.
- Report a conflict even when the corpus side is thin — with the thinness stated. A
  single credible counter-source to a load-bearing default is worth surfacing.

**MUST NEVER:**
- Rank, promote, or open anything **because it recurred**. Hit counts and topic volume are
  descriptive output only.
- Write to ``intel-scan``'s priority lens, its seen-URL state, or any steering field.
- Edit a vault page to resolve a conflict, or amend the claim it contradicts. Report and
  route; the fold is a curator decision made downstream.
- Write to *system trajectory* directly. Direction candidates reach it only
  through an explicit approval in Review, same gate as ``intent-scout``.
- Write a direction candidate anywhere but the report's own pending-review section.
  `knowledge/feeds/synthesis.md` sits outside `inbox/` by design, so the nightly
  ``distill`` sweep never ingests it — that placement *is* the wall.
- Infer operating intent from the corpus. A landscape shift is a fact about the world; what
  the operator wants to *do* about it is ``intent-scout``'s question and the operator's answer.

## Workflow

### 0. Heartbeat + scope load
Write a `started` row to `knowledge/log.md`. Resolve the window (default: since the last
synthesis run, floor 7 days / ceiling 30). Load the digest hub, both ledgers, and the two
feeder state files.

### 1. Deterministic checks (no judgment)
Run and report as a pass/fail block; these are the cheap half and catch real rot:
- **D1 Digest-hub drift** — every `summaries/*-feed-digest.md` on disk is listed in
  *feed digests*, and every listed page exists. (Mirror-pair check, `wiki-lint`
  family.) **Exclude the hub file itself from the disk-side glob** — `feed-digests.md` matches
  a naive `*feed-digest*` pattern and self-reports as missing.
- **D2 Tie integrity** — every ledger row's ``vault page`` tie resolves.
- **D3 Fold verification** — every `actioned` row claiming "folded into page P" is checked
  against P for the claim actually being present. A row asserting a fold that isn't there is
  the highest-value deterministic catch in the set.
- **D4 Orphan clips** — `sources/blogwatch/*` and `sources/intel/*` files with no
  inbound link from anywhere in `knowledge/`: harvested, never triaged. **Search scope is all of
  `knowledge/`, not the digests** — a clip that was *folded* is linked from the target concept or
  area page and never appears in a digest, so a summaries-only search reports the entire fold
  path as orphaned. (Measured 2026-07-20: summaries-only scope reported 22 orphans out of 25
  clips; the correct scope reports 0.)
- **D5 Stale rows** — `open` rows with `Last flagged` older than ~30 days and no new hits →
  propose `stale`; the operator confirms (never auto-close).
- **D6 Feeder liveness** — `last run` age on `intel-scan.md`, `blogwatch.md`, and
  `intent-scout.md` against each one's expected cadence. A direction surface that has gone
  quiet because its feeder stopped running is invisible otherwise.
- **D7 Unresolved-caveat aging** — inline "⚠️ flagged, not yet resolved" / "superseded" /
  "don't silently flip" markers on vault pages, aged against their stamp date. The sweep is
  good at *writing* these caveats and nothing ever revisits them, so a standing default can sit
  contested indefinitely while still reading as the page's recommendation. Report any caveat
  older than the window with the default it contests.

### 2. Standing-claim extraction
From the ties in the digests and ledger, resolve the set of vault pages the corpus has been
feeding. For each, extract its **load-bearing claims** — the assertions that drive a default,
a score, or a recommendation — each with its cited source and date. This is the comparison
basis; a claim with no citation is itself flagged (unsourced default).

### 3. Conflict + staleness detection
**Scope: cross-run accumulation only.** ``distill`` already catches the *same-day*
case well — when a day's clip is itself about a standing claim, the sweep folds the conflict
onto the page as an inline caveat (verified 2026-07-20: the carousel-reach reversal was flagged
on `*social-content*` the same day it arrived, with both evidence bases named). Re-reporting
those is noise. What nothing catches, and what this stage is for, is the conflict **no single
day's clip is about** — where three weeks of items collectively erode a claim that no
individual item names. Skip any conflict already annotated inline on the page (that's D7's
job to age, not this stage's to re-open).

Walk the window's corpus items against that claim set:
- **Conflict** — a corpus item asserts the negation, a materially different number, or a
  reversal of direction. Record: page · claim · its source/date · counter-item(s) ·
  their sources/dates · independence (distinct origins?) · **stakes**.
- **Staleness** — no contradiction, but the corpus holds a newer measurement of the same
  quantity than the page cites. Record the delta in age.
- Skip anything already captured as an `open` ledger row (dedup by tied page + claim), and
  **bump** the existing row instead of opening a second.

### 4. Aim diagnostics + coverage gaps
Tabulate corpus distribution across the declared priority axes, then invert it: name the
axes with **zero** coverage in the window. Label the distribution table explicitly as *a
property of how the scan was aimed, not a signal of importance*.

### 5. Direction candidates (rare, capped at 3)
A finding qualifies **only** when it is not reducible to a fix on any single page — a
sustained shift in the landscape's basis (e.g. the measurement substrate for a whole
practice area moving). Everything reducible to "page P is wrong / stale" is a correction,
not a direction. Each candidate carries the same dual flags as ``intent-scout``
(`confidence` × `provenance`), and `provenance` is always `inferred` here — the corpus
cannot state the operator's direction.

### 6. Write + route
- Report → `knowledge/feeds/synthesis.md`, a **rolling** page (`templates/synthesis-report.md`):
  overwrite the body, prepend one line to Run history. Deliberately NOT one page per date —
  `wiki-lint`'s quarantine exemption covers only `feeds/inferred-intent`, so a dated
  `feeds/synthesis/<date>.md` would flag as an orphan every night. One rolling state page
  per feed + dated artifacts in `output/` is the convention every sibling already follows
  (`intel-scan.md`, `blogwatch.md`, `skill-usage.md`).
- Briefing → `output/feed-synthesis/<date>.html`, single-file template-injection per
  `*howto html report template*`. Unattended: don't auto-open; log the path.
- Corrections → appended `open` rows on the opportunity ledger, `via: feed-synthesis`.
- Direction candidates → the report's pending-review section only, never
  *system trajectory* (`templates/ledger-row.md` covers the correction path;
  `references/conflict-vs-correction.md` covers which is which).
- Close the heartbeat with a one-line `log.md` summary (checks run, conflicts found by
  stakes band, corrections opened, candidates parked, caps hit).

## Review mode ("review the synthesis")
No web, no fetch. The gate.

1. Present the deterministic failures first — they're decidable in seconds.
2. Present conflicts **ranked by stakes**, each as: the standing claim, what contradicts it,
   both sides' sourcing, and the one recommended next step.
3. Take an explicit call per item:
   - **Verify** → hand to ``intel-scan`` / `web-research` for external corroboration.
   - **Fold** → graduate a clip to `inbox/` so the next ``distill`` sweep
     distills the correction into the named page.
   - **Accept as direction** → promote to `*system trajectory*` (direction candidates
     only, and only here).
   - **Dismiss** → mark the ledger row, keep provenance.
4. Never graduate on your own initiative. Update `last reconciled`.

## Failure modes
- **Echo loop reintroduced** (ranking by how often something recurred) → the stakes-ranking
  rule + the MUST NEVER; if a row's justification reads "seen N times", it's malformed.
- **Conflict inflation** (every mild disagreement reported) → the stakes floor and the cap;
  a conflict that changes no default is noise.
- **Correction/direction confusion** (a page fix dressed as a trajectory entry) → Stage 5's
  irreducibility test; when in doubt it's a correction.
- **Claim extraction drift** (summarizing a page instead of extracting its falsifiable
  claims) → Stage 2 demands claim + citation + date, or the page is flagged unsourced.
- **Feeder stall invisible** → D6 exists because the direction surface went stale for ten
  days in July 2026 while the nightly feeds kept running, and nothing noticed.
- **Bucket bloat** → per-run caps; Review closes threads; dedup against the ledger.

## Related skills
- `intel-scan` — harvests the corpus this reads; receives approved conflicts for external
  verification. Strictly one-way: this never writes its lens.
- `blogwatcher` — the other corpus feeder; its fixed feed list is *not* aimed by the
  ledger, so a finding arriving via both feeders has genuinely independent provenance.
- `intent-scout` — the internal-operating-layer direction sensor. This is its external
  mirror; they share the dual-flag rubric and the same graduation gate, and must not share
  a read-path.
- `distill` — where an approved fold graduates.
- `wiki-lint` — the page-level standing-stock sibling; D1/D2 are deliberately the same
  mirror-pair shape.

## Cost Class
Medium — no web, no model-heavy discovery; the expense is claim extraction across the tied
page set. `references/` (stakes rubric, conflict-vs-correction test), `templates/`
(synthesis report, briefing HTML, ledger row); durable rolling state page lives outside the
skill folder at `knowledge/feeds/synthesis.md`, so it survives recompiles.
