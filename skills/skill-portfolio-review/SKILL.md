---
id: skill-portfolio-review
name: skill-portfolio-review
provenance: authored
slug: skill-portfolio-review
description: Standing-stock hygiene for the SKILL portfolio — the wiki-lint analogue for skills. Runs a deterministic structural check (missing/mismatched hitl_gate, duplicate triggers, dangling composes_with/dependencies, orphans) and surfaces composition smells (redundant skills, lossy handoffs, workflow gaps), then routes fixes through a grill gate to skill-builder + skill-pipeline-sync. Use when the user says "review my skills", "skill portfolio review", "audit my skills", "how do my skills fit together", "skill hygiene", or wants the skill system checked as a whole (not one skill). Proposes and routes; never silently rewrites orchestration.
version: 1.5.0
category: Automation
status: active
tags: [skills, meta, hygiene, portfolio]
hitl_gate: grill
inputs:
  - the skill portfolio (agent-os/Skills/**/SKILL.md) + generated Skill Relationships.md
outputs:
  - a findings report; approved changes routed to skill-builder / skill-pipeline-sync
tools: [Read, Bash, Grep, mcp__graphify]
triggers:
  - review my skills
  - skill portfolio review
  - audit my skills
  - how do my skills fit together
dependencies: []
composes_with: [skill-builder, skill-creator, skill-pipeline-sync, wiki-lint, design-system-review, feed-synthesis, graphify, grill-with-docs]
owner: the operator
last_updated: 2026-08-10
---

# Skill Portfolio Review

> Hygiene for how the whole skill *system* fits together — not the quality of any one skill
> (that's `skill-builder` Audit Mode). The `wiki-lint` of the skill portfolio.
>
> Part of the self-maintaining hygiene system documented in `*skill system hygiene*`
> (skill-portfolio-review = the skill side; wiki-lint = the vault side).

## Purpose
Individual skills can each be fine while the *composition* rots: overlapping triggers that
mis-activate, lossy handoffs, workflow gaps, orphaned or redundant skills, and consequential
skills that never declared a HITL gate. This skill finds those, and routes fixes through a
human judgment gate — it proposes; you decide; `skill-builder` implements.

## When to use
- Periodically (monthly is a good cadence — the slow-moving counterpart to weekly `wiki-lint`).
- After a burst of skill authoring, a vendored refresh, or an ADR that changes orchestration.

## When NOT to use
- To fix or author **one** skill → `skill-builder` (Audit/Build mode).
- For vault *content* hygiene (broken wikilinks, index drift) → `wiki-lint`.

## What it checks
**Deterministic (the scripts — prove it, no judgment):**
- `scripts/portfolio_check.py` reports: `hitl_gate` missing/invalid; consequential-verb body with
  no gate; duplicate trigger phrases; dangling `composes_with`/`dependencies`; orphans (no graph
  edges); SKILL.md body over the 500-line budget (the whole body loads on every invocation, so an
  oversized one is a standing token/latency tax — slim via progressive disclosure into
  `references/`, a judgment call the workflow routes through the grill gate like any other fix);
  **stale `*x*` body refs** to deprecated/tombstoned skills (routing text that outlived a
  retire); **example stubs** (an `examples/` file that embeds the skill's own description verbatim
  — a restatement, not a regression fixture).
  **MCP declared-vs-actual drift** (`tools:` declares `mcp__X` but the body never uses it — not a
  permission bug, since `tools:` never compiles to `allowed-tools`, but it *does* feed
  `compiler/build-resource-map.mjs`, so a stale entry silently overstates the vault's real
  connector surface; the *skill supply chain security* BIV lens turned on first-party
  skills). **Conservative by design:** a prose mention of the service suppresses the flag, because
  a skill can use a connector while naming it in words rather than by token —
  `animation-rig`/`mcp__claude-in-chrome` says "browser tab", and a stricter rule would have
  deleted a live dependency. It therefore under-reports: on the 2026-08-19 pre-fix tree it caught
  6 of 9 real cases, missing the three whose bodies happened to contain the service name (a
  `xox[baprs]-` secret regex, a ``wikilinks`` mention). Under-reporting is the intended failure
  direction — the inverse error deletes working wiring.
  **MCP used-but-unguarded** (axis 10) is the complement: the body calls `mcp__X__…` by literal
  token — so the dependency is real, not decorative — yet nothing says what happens when the
  connector is down. Connectors fail *asymmetrically*: the run continues and produces something
  thin rather than erroring, which is worst in an unattended routine. A guard counts if it sits
  in the frontmatter `description` or in the **same bullet** as the tool mention. Scope is the
  load-bearing part — a character window is too coarse, because `notcrawl` and `graincrawl`
  declare their connector and then say *"If missing"* four lines later about a stale **index**;
  every window wide enough to catch a real guard also catches that, and the check reads clean
  while both skills are genuinely unguarded. Calibrated against all 11 literal-token connector
  uses: 9 verified guards pass, the 2 hand-confirmed gaps fire (both since fixed, so it now ships
  green as a ratchet).
  Run from the vault repo against the authoritative **source** tree:
  `py "…/scripts/portfolio_check.py" --skills-root "agent-os/Skills"` (add `--json`). Exit code =
  categories fired. (The default root now resolves to the nearest `Skills`/`skills` ancestor, so the
  runtime copy no longer overshoots to `~/.claude`; still pass `--skills-root` to audit source, not runtime.)
  **Also runs automatically as a non-fatal stage of `compile-skills.mjs all`** (`sync my skills`):
  when categories fire it prints the headers + a nudge to run this skill — so the "monthly cadence"
  is now mechanically prompted instead of remembered (this skill had zero inbound graph edges;
  nothing else ever triggered it).
- `scripts/routine_skill_coupling_check.py` — the **routine↔skill mirror**: does any scheduled
  routine (`library/scripts/*.ps1`, `cowork-routines/*.md`, `dispatch-tasks.md`) invoke a skill
  that no longer resolves? It derives the live-skill set from the same `SKILL.md` authority and
  flags a routine that names a skill (`` `x` skill ``) or trigger phrase (`-p "…"`) that was
  renamed, retired, or tombstoned (deprecated + superseded → not emitted). This closes the gap the
  routine-health watchdog can't see — a broken invocation still exits 0. Report-only; exit code =
  BROKEN count. `py "…/scripts/routine_skill_coupling_check.py"` (add `--json`). **Also runs
  automatically as a non-fatal stage inside the compile pipeline** (`compile-skills.mjs`), so a
  skill rename/retire surfaces the routine it just orphaned at `sync my skills` time — before the
  routine next fires.

- `scripts/skill_usage_collect.py` — the **usage telemetry** leg. A `PostToolUse` hook
  (`~/.claude/hooks/skill-run-log.mjs`) already breadcrumbs every skill invocation into
  `%TEMP%/claude-skill-runs/`, which is evicted on a schedule we don't control and was read by
  nothing but the example-backlog nudge (current session only). This persists it to an
  append-only `agent-os/telemetry/skill-runs.jsonl` and refreshes the rollup at
  *skill usage*. Runs nightly as a tail step of `run-inbox-sweep.ps1`, before the
  integrity checks. Idempotent (dedup by session+line); read-only over `%TEMP%` except a
  conservative prune of fully-ingested sessions older than 7d, so it can never race the nudge.
  Built on the shared `portfolio_lint` engine (`agent-os/lint-engine/`). `--json` / `--dry-run`
  / `--no-prune`. **Read its output as EXPOSURE, not value** — a high count means the skill sits
  in a routine, not that it earns its place; findings are candidates for the judgment layer
  below, never verdicts. `never_fired` stays suppressed until a 30-day window exists, because at
  a short window almost every situational skill looks dead.

**Judgment (the workflow — needs you):**
- **Redundancy** — two skills whose triggers/scope overlap enough to mis-fire (the script flags
  shared triggers; you decide merge vs. differentiate vs. deprecate-with-`supersedes`).
- **Lossy handoffs** — a `composes_with` edge where the upstream output doesn't match the
  downstream input.
- **Workflow gaps** — a described workflow with no skill for a step.
- **Stale / duplicated skills (self-evolving discipline)** — before a new skill is authored, diff it
  against existing ones for overlap; when a skill is genuinely superseded, **version/disable it**
  (`supersedes` + `status: deprecated`) rather than delete, so the change stays reversible. This is
  the cheap, proven half of CODESKILL's `capture → extract → diff → version/disable` loop — see
  *agentic claude code workflows* §7 (the full RL trajectory-extraction loop is NO-GO as
  a build; only this discipline is folded in here).
- **Vendored leaf tools** (docx/pdf/pptx/xlsx, art generators) are *expected* orphans — not a defect.
- **Bottleneck check (LOOPS.md Rule IX — "the bottleneck always moves")** — name the system's
  current binding constraint in one sentence, and say whether it moved since the last review
  (each review's report records the previous review's named bottleneck for comparison). Then ask:
  do the portfolio's *recent additions* attack the named bottleneck, or the previous one? Building
  against a bottleneck that already moved is the finding — see
  *distribution as the binding constraint* for the worked example (five product kills
  aimed at monetization while the real constraint was distribution). Not a script check; one
  question, answered fresh each run.

## Acknowledged findings (settled judgments — do not re-flag)
From the 2026-07-12 review; remove an entry only when its facts change.
- **Semantic-overlap pairs that are kin, not redundancy:** meeting-debrief↔wisdom (transcript→insight
  at different scales), docx↔pdf (vendored siblings), site-synth↔softdev-workflows (shared
  pull-orchestrator pattern, documented in ADRs), meeting-sync↔distill (both incremental
  ingest, distinct sources). Mirrored in `graph_pair_gaps.py` `ACK_PAIRS`.
- **The three web-scan→inbox-clip channels are deliberately differentiated, not redundant** (added
  2026-07-21): ai-pulse↔intel-scan and ai-pulse↔blogwatcher will surface as `semantically_similar_to`
  once graphify includes ai-pulse — they share the thin-clip→`inbox` contract but split on cadence
  and gate: **ai-pulse** = fast-twitch, narrow, significance-gated, *pushes* (the only one with a
  push/grill escalation); **intel-scan** = daily, broad priority-lens (+ its weekday focus-mode deep
  scan), no push; **blogwatcher** = fixed hand-curated watchlist. Intentional (like
  meeting-debrief↔wisdom); do not flag for merge. Both pairs are also now declared via composes_with,
  so `graph_pair_gaps.py` won't flag them either.
- **Zero-inbound by design:** remotion-video (direct-invoke leaf), claude-api (auto-trigger
  reference skill), consulting-proposal-template (edge-direction artifact — the intake→proposal
  seam IS declared). skill-portfolio-review itself was fixed 2026-07-12 via the compile-time nudge.
- **Body-budget acks — both now RESOLVED, kept only so neither gets re-added.** graphify's 648-line
  body was C of the 2026-07-12 review and is **done** (256 lines as of 2026-08-02). *Vendored docx
  over budget (587 lines)* was accepted from 2026-07-12 on the reasoning that slimming would diverge
  from upstream — **that fact changed 2026-08-20**: the `anthropics/skills` re-sync
  (`35414756` → `0a64e398`) took docx to **93 lines** because upstream itself moved the body into
  `scripts/`. The ack was removed rather than carried, per this section's own rule. Note the shape,
  since it will recur: an "accepted, would diverge from upstream" ack on a **vendored** skill is
  only true until the next re-sync, so it is a *stale-by-default* entry — re-check any such ack
  against the vendor rather than trusting it.
- **`Path` as top graph bridge (0.13):** stdlib-identifier AST noise, not architecture — candidate
  for graphify's ignore list next time that skill is touched.
- **`graincrawl`↔`notcrawl` are siblings, not redundancy** (added 2026-08-02): neither is a web
  crawler — the names mislead. Both implement the *same* pattern (local index cached in the vault,
  refreshed from an MCP only when stale, serving counts/rankings/recency the live connector can't)
  over two different sources, Granola and Notion. Same class as docx↔pdf.
- **`notcrawl`↔`web-research` is a graph FALSE POSITIVE** (added 2026-08-02): the embedding is fooled
  by shared search vocabulary ("search, query, find"), but the sources are disjoint — Notion vs. the
  open web. Surfaced as a redundancy candidate on 2026-07-12, left unresolved, and re-surfaced on
  2026-08-02; now in `ACK_PAIRS` so it stops costing a review cycle. **Generalisable:** a
  `semantically_similar_to` edge between two skills tracks description prose, so check the *data
  source / input contract* before believing it.
- **The web fetch tier is already differentiated, by design** (added 2026-08-02): defuddle (one page)
  → site-crawl (many pages, one domain) → web-research (discovery across sites). site-crawl's own
  description states the fork; not a cluster to consolidate.
- **Vendored frontmatter IS locally augmented** (added 2026-08-02): `hitl_gate` / `composes_with` on
  a vendored skill are the local orchestration layer and do **not** count as upstream divergence
  (the body does). Precedent: webapp-testing. So a vendored skill in a real handoff should declare
  it — settled while resolving web-artifacts-builder↔webapp-testing.

## Workflow
1. **Run the script.** Capture the deterministic findings.
2. **Add composition smells — including the graph-evidence pass.** Read `Skill Relationships.md`
   (generated) and the flagged trigger/edge sets; note redundancy / lossy-handoff / gap candidates.
   Then, when the vault knowledge graph is current (`graphify-out/graph.json`), run three
   *repeatable* graph checks via the `graphify` MCP tools (each proven in the 2026-07-12 review):
   - **`composes_with` under-declaration — PAIR-level, not per-skill** — run
     `scripts/graph_pair_gaps.py`: for every skill↔skill graph edge, a declaration by EITHER side
     (composes_with / dependencies / supersedes) suffices, since the field is directional. Only
     pairs undeclared by BOTH sides are real gaps (2026-07-12: the naive per-skill diff flagged 13
     skills; the pair view collapsed that to 2 genuine gaps + acknowledged kinship). Acknowledged
     non-composition pairs live in the script's `ACK_PAIRS`.
   - **Semantic-overlap redundancy** — `semantically_similar_to` INFERRED edges *between two
     skills* are merge/differentiate candidates the trigger-phrase check cannot see (caught:
     site-synth Prior-Art Sweep ↔ apply-insights; Notcrawl ↔ web-research).
   - **Bridge watch** — list the top-betweenness skills from GRAPH_REPORT.md's suggested
     questions; each is a single point of failure whose health matters disproportionately, and a
     bridge with **zero inbound edges** is a workflow nothing ever triggers (caught: this skill).
3. **Report.** Present findings grouped, most-consequential first. Recommend a concrete action
   per finding (set gate X; merge A→B; deprecate C with `supersedes`; add skill for step D).
   End the report with the **bottleneck check**: current binding constraint, whether it moved
   since the previous review's named bottleneck, and whether recent portfolio additions aim at it.
4. **Grill gate (HITL — required).** For each *change*, run `grill-with-docs` (or a focused
   grill) against the recommendation before touching anything. Load-bearing skills are not
   silently rewritten. A non-answer is not approval.
5. **Route approved changes.** New/edited spec → `skill-builder`; then `skill-pipeline-sync`
   to recompile + regenerate the graph. Re-run the script to confirm the finding cleared.
   **Route a TRIGGERING finding to `skill-creator` instead** — `listing_over_budget`,
   `listing_desc_over_max`, a skill that should have fired and didn't, or a `never_fired` entry you
   have graded as invisible rather than unwanted. `skill-builder` audits how a skill is *written*;
   only `skill-creator` optimizes whether it *fires* (`improve_description.py`, a train/test-split
   description optimizer). This is the loop this skill left open for a year: it is the instrument
   that **detects** listing/triggering failures and it had no route to the one tool that repairs
   them, which is why `skill-creator` had never fired. Closed 2026-09-22. Full three-tier split in
   `skill-builder` → "Scope boundary".

## HITL gate
`hitl_gate: grill` — this skill drives changes to load-bearing skills, so it embeds the grill
gate itself (step 4). It reports and routes; it never edits a skill without explicit approval.

## Cost and token efficiency
**Cost Class: Moderate** — two standalone scripts + this spec + a worked example, and it fans
out to other skills. (Re-classed from Heavy 2026-07-12: it carries no templates/tests/references,
and the old text pointed at a `references/` dir that never existed.)

## Backlog — NOT implemented; do not report these as checks
Mined 2026-08-19 from ECC's `skill-stocktake` (*eval ecc repo* §3). Three upgrades,
none wired. State them as proposals if a run surfaces them; never as findings.

1. **Incremental re-audit.** Cache results with an `evaluated_at` stamp, then diff each skill's
   mtime against it so only new/changed skills get re-evaluated. Full audit cost is paid once.
   Match whole-line, not substring — `python-patterns` must not match `python-patterns-v2`.
2. **Usage telemetry as a retire input.** 7-day and 30-day invocation counts turn "nobody uses
   this" from intuition into evidence. Local sources already exist:
   `scripts/skill_usage_collect.py` and the `skill-run-tracker` PostToolUseFailure channel.
   **Caveat, and it is why this is a backlog item rather than a check:** invocation frequency is
   also what Claude Code uses to decide which skill descriptions to *drop* from the listing, so a
   low count can be an artifact of the skill being invisible rather than unwanted — the ratchet in
   *eval ecc repo* §1. Grade the two apart before retiring anything on this signal.
3. **Verdict-reason exemplars.** Require every verdict to restate its evidence; ship bad/good
   pairs in the prompt so the grader has a target. Bad: `"Superseded"`. Good: `"superseded by
   continuous-learning-v2, which covers the same patterns plus confidence scoring; no unique
   content remains."` Bad: `"Too long"`. Good: `"276 lines; section 'Framework Comparison'
   (L80-140) duplicates ai-era-architecture-principles; delete to reach ~150."`

**The always-loaded cost IS checked now** — `check_skill_listing_budget` measures the skill-listing
description budget alongside `BODY_LINE_BUDGET` (the *invocation* cost), deriving the budget from
the live `SKILL_LISTING_FRACTION` × context window rather than a hardcoded figure, and firing
`listing_over_budget` per window. Corrected 2026-09-21: this paragraph still claimed the check did
not exist while the check was firing twice per sync — a recorded-state claim that rotted, the exact
class described in *named instrument is not coverage*. Since 1.5.0 it also counts enabled
plugin skills (synced + marketplace), which share the budget; account-level and built-in skills
are not on disk and stay unmeasured. Read the script, not this note,
for what is covered. Original gap: *eval ecc repo* §1 (saturation found 2026-08-19).

## Composes with
- `wiki-lint` — sibling; owns vault-content + the source↔compiled-skills mirror check.
- `skill-builder` — implements approved spec changes (Audit/Build mode).
- `skill-creator` — the TRIGGERING tier: repairs a skill that should fire and doesn't
  (`improve_description.py`). Where `listing_over_budget` / `listing_desc_over_max` / a graded-
  invisible `never_fired` finding goes; `skill-builder` cannot fix those.
- `skill-pipeline-sync` — recompiles and regenerates `Skill Relationships.md`.
- `graphify` / `grill-with-docs` — graph reasoning and the judgment gate.
