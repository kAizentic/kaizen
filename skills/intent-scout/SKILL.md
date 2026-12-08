---
id: intent-scout
name: Intent Scout
provenance: authored
slug: intent-scout
description: Senses the operator's operating intent — how he uses, and seeks to use, Claude + Obsidian + agent-os — from the operating layer (captures about the system, ADRs, recent skill commits, claude-code-practice), searches the web for data that adds value to each inferred intent, and quarantines everything in a walled bucket that the auto-sweep can never feed to the vault. A separate, on-demand review mode gates graduation by explicit approval. Guards DIRECTIONAL falsity (true data serving a mis-inferred intent) — the error class intel-scan's fact-check cannot catch. Use when the user says "sweep the quarantine", "review my inferred intents", "intent scout", "run intent scout", "what's the system sensing I want", or wants sensed operating-intent findings reviewed and approved.
version: 1.2.0
category: Research
status: active
hitl_gate: confirm
unattended: restricted
unattended_note: "The scheduled run only populates the walled quarantine (knowledge/feeds/inferred-intent/). Graduation to *system trajectory* requires explicit approval in the on-demand review mode and can never happen unattended — that gate is the whole point of the skill."
tags: [intent, operating-layer, quarantine, directional-falsity, inbox, unattended, review-gate, trajectory]
inputs:
  - the operating-layer read-path (captures-about-the-system + captured design conversations + agent-os/docs/adr + recent skill/~/.claude git commits + *claude code practice* + log tail + the closure-dynamics cluster table of knowledge/feeds/open-loops.md) — see references/intent-sensing.md
  - the state file at knowledge/feeds/intent-scout.md (last-run + rolling seen-URL dedup + the inferred-intent ledger)
  - the walled quarantine bucket knowledge/feeds/inferred-intent/ (read at review time)
  - optional scope overrides (recency window, cap, which streams to weight)
outputs:
  - one quarantine clip per finding in knowledge/feeds/inferred-intent/, grouped by inferred intent (never inbox)
  - a self-contained HTML briefing in output/intent-scout/<date>.html (inferred intents + findings + pending review)
  - a PDF at output/reports/intent-scout/<date>.pdf (rendered by the local Reports-to-PDF task)
  - appended/updated rows in the inferred-intent ledger inside the state file (open / approved / dismissed, dedup by stable ID)
  - on approval only — a promoted intent in *system trajectory* and/or a graduated finding clip in inbox/
  - a heartbeat + one-line run entry in knowledge/log.md
tools: [Write, WebSearch, WebFetch, mcp__exa]
triggers:
  - sweep the quarantine
  - review my inferred intents
  - intent scout
  - run intent scout
  - what's the system sensing I want
dependencies: []
composes_with:
  - intel-scan
  - distill
  - capture
  - apply-insights
---

# Intent Scout

> The **inward, intent-aware** counterpart to ``intel-scan``. intel-scan fetches the
> external version of your *declared* priorities. This scans your *operating layer* to
> infer where you're taking Claude + Obsidian + agent-os, fetches data that would serve
> that direction — and **quarantines it**, because a mis-read of your intent must never
> reach the vault as fact.

## Purpose
The value directions of this system don't come from the content you feed it — they come
from how you use, and seek to use, the operating stack itself. Those emerge as *intent*,
scattered across captures about the system, ADRs, skill commits, and design conversations.
Nothing tracks them. Intent Scout senses them, searches outward for value-adding data, and
holds the result in a **walled bucket** until you approve — closing the gap without letting
a wrong guess pollute the vault.

## The two error classes (why the wall exists)
- **Factual falsity** — the fetched data is wrong. Already guarded by the `confidence` +
  verify-a-second-way machinery inherited from ``intel-scan``.
- **Directional falsity** — the data is *true* but serves an intent you don't hold, because
  the sense step **mis-inferred** what you're doing. This passes the fact-check cleanly and
  is the dangerous one. The guard is **not** stronger fact-checking; it is the wall + the
  human graduation gate. See `references/dual-flags.md`.

## Two phases, one workflow
1. **Populate** — unattended, runs as a **local Windows task** (Exa is user-scope, so a
   headless `claude -p` has web). Sense → fetch → quarantine. Writes the briefing HTML.
   **Never touches `inbox/` or any vault page.**
2. **Review** — on-demand ("sweep the quarantine"). Walk the bucket grouped by intent, and
   graduate only what you approve. **This is the gate.**

## Rules

**MUST:**
- Sense intent from the **operating layer only** (`references/intent-sensing.md`) — never
  from distilled content intake.
- Write every finding into `knowledge/feeds/inferred-intent/`, **grouped by the inferred
  intent** (hypothesis + the evidence it was inferred from + the findings).
- Tag every finding with **both** flags: `confidence` (high/low) × `provenance`
  (stated/inferred) — `references/dual-flags.md`.
- In Populate, write the seen-URL state **before** reporting success (dedup durability).
- In Review, present each intent group and take an explicit **approve / reject** per item
  before anything leaves the bucket.
- Cap intake (default 6 intents, ≤3 findings each) every run, first or not.

**MUST NEVER:**
- Write a Populate finding to `inbox/`, *system trajectory*, or any
  vault page. The quarantine is the only Populate destination.
- Graduate anything without an explicit approval in Review (operating-principles #5).
- Let the nightly ``distill`` sweep see the bucket — it lives in `feeds/`,
  outside `inbox/`, by design.
- Silently re-open a `dismissed` intent, or run an un-sensed keyword scan if the
  operating-layer read-path can't be read (say so and stop).

## Populate phase (unattended, local)

### 0. Heartbeat + state load
Write a `started` row to `knowledge/log.md` first. Read `knowledge/feeds/intent-scout.md`
(create from `templates/state.md` if missing): last-run, seen-URL list, and the ledger's
**closed rows** (`approved` / `dismissed`) into a suppression set.

### 1. Sense intent (ephemeral)
Read the operating-layer read-path in `references/intent-sensing.md`. Synthesize **3–6
candidate operating intents** — each a directional hypothesis ("the operator is moving toward
X"), tagged `stated` (explicit in a capture/ADR/conversation) or `inferred` (pattern-matched),
each with its evidence trail. Drop any that map to a suppressed (closed) ledger thread.

### 2. Query plan (bounded)
Turn each *surviving* intent into 1–3 recency-filtered sub-queries phrased in that
direction's real vocabulary. A query that reads the same without the sensed intent gets
rewritten.

### 3. Fetch + verify
Run queries via `mcp__exa__web_search_exa` (recency-filtered). **Fall back to `WebSearch`/`WebFetch`
whenever Exa is unavailable — and "unavailable" includes a mid-run rate-limit/quota error** (the
free-tier `hit Exa's ... rate limit` message or a 429): on that error do **not** abort the run —
switch the **remaining** queries to `WebSearch`/`WebFetch`, and mark the run *degraded* (name which
queries used the fallback). A rate-limited query is a gap only if the fallback also fails. Dedup
against seen-URLs. Assign `confidence` per the
verify-a-second-way rubric (`references/dual-flags.md`) — one extra corroboration query for
any finding tied to an `inferred` intent, since those are the load-bearing guesses.

### 4. Quarantine
Write findings into `knowledge/feeds/inferred-intent/`, grouped by intent, using
`templates/quarantine-clip.md`. Append/update the ledger **section of the state file**
(`templates/state.md`): new intent → `open` row with a stable `INT-<slug>` ID; recurring →
bump `Last flagged` / `Hits`. Update seen-URLs; prune >30 days.

### 5. Briefing + PDF
Write `output/intent-scout/<date>.html` (single-file template-injection,
`*howto html report template*`; use `templates/briefing.html`): sensed intents
(ranked, stated vs inferred, evidence + confidence), findings per intent, pending-review
count. Unattended: don't auto-open; record the path in `log.md`. The local
**Reports-to-PDF** task renders `output/reports/intent-scout/<date>.pdf`. Close the
heartbeat with a one-line `log.md` summary.

## Review phase (on-demand — the gate)
Triggered by "sweep the quarantine" / "review my inferred intents". No web, no fetch.

1. Read `knowledge/feeds/inferred-intent/` + the ledger. Present each `open` intent group:
   the hypothesis, its evidence, its findings (with both flags). Rank by conviction.
2. For each, take an explicit call:
   - **Approve intent** → promote to *system trajectory* (create from
     `templates/system-trajectory.md` if absent). It becomes a `stated` direction — future
     Populate runs treat it gate-free, and ``intel-scan`` can later read it as a priority axis.
   - **Approve finding** → move it to `inbox/` as a normal clip so the next
     ``distill`` sweep distills it.
   - **Reject** → set the ledger row `dismissed`, keep provenance, clear its clips.
3. **Route the next-units (added 2026-08-06).** When a direction is approved into — or
   updated in — `system-trajectory`, any *concrete, bounded action* its block names (a
   "natural next unit", an open gap-check, a scoped revisit) gets an `open` row in
   `*intel opportunities*` (`OPP-<slug>`, origin noted as trajectory next-unit),
   deduped by ID against existing rows. Trajectory is a direction surface, not a task
   queue — "triage my intel opportunities" is where next-units become actionable, and a
   next-unit that lives only as inline prose in a direction block is invisible to triage.
   Watch-class directions with no committed action get **no** row. This grant is
   open-rows-only, mirroring `intel-scan`'s authority in that file's writer contract.
4. Never graduate on your own initiative — the operator's call closes the loop. Update
   `last reconciled` in the ledger.

## Failure modes
- **Directional pollution** (a wrong intent's true data lands as fact) → prevented by the
  wall: no Populate output reaches a vault page; only Review graduates.
- **Sense-step drift** (restating `claude-code-practice` instead of finding the *directional*
  delta) → Step 1 demands a forward-framed hypothesis, not a description of current work.
- **Bucket bloat** → intake cap every run; Review closes threads; ledger dedups by intent.
- **Exa unavailable OR rate-limited mid-run** → both trigger the `WebSearch`/`WebFetch` fallback for
  the remaining queries (don't abort); mark the run degraded and note which queries fell back. The
  free Exa tier caps at a handful of queries per run — a rate-limit is expected, not a failure.
- **Content-intake leakage into sensing** → the read-path is operating-layer only; a distilled
  external summary is never an intent signal. **Stream 7 is the one that could breach this** — the
  open-loop ledger indexes *every* capture, content-subject ones included. The rule holds because
  stream 7 takes the **aggregate cluster table only**: counts are derived metadata about how work
  moves (operating-layer), loop bodies are substrate (not). Reading an individual content-capture's
  `Next / open` to sense intent is the breach, and it will look reasonable at the time.
- **Density mistaken for direction** (stream 7) → the loudest cluster is not the centre of gravity;
  a high loop count with near-zero closure is a **blockage**, and reading it as a direction points
  the whole run at a thread the operator is stuck on rather than heading toward. Always pair the count
  with the closure rate, and check whether the live loops share one dependency before proposing
  five hypotheses for what is really one blocker.

## Related skills
- `intel-scan` — the declared-priority outward scan; shares the Exa discovery + verify
  engine. Sibling: it fetches *known* priorities, this senses *unknown* direction.
- `distill` — where an **approved finding** graduates for distillation.
- `capture` — a session learning about the system is a prime intent signal it reads.
- `apply-insights` — the project-scoped consumer; this is the vault-scoped intent sensor.
- Extends `*confidence flagged capture*` one level up: trust-flagged at the edge,
  but on *intent provenance*, not just the fetched fact.

## Cost Class
Heavy — `references/` (intent-sensing read-path, dual-flag rubric), `templates/`
(quarantine clip, ledger, state, briefing HTML, system-trajectory seed), `examples/`, and
durable state/bucket outside the skill folder.
