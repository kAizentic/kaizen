---
id: deep-research
name: Deep Research
provenance: authored
slug: deep-research
description: Run a multi-stage deep-research pipeline on ANY subject that turns a topic into an outcome-organized, scored intelligence report. Every run applies a per-subject subject-matter-expert lens; the operator's PMM operating lens (pulled from the vault) is layered on ONLY when the question is about positioning, competitive intel, messaging, audience, or go-to-market (lens_mode pmm) — otherwise the run is subject-expert only (lens_mode subject) with decision-derived outcome buckets. It then discovers across web/internal/feeds, synthesizes claims with confidence and contradictions, and builds a single self-contained interactive HTML report organized by desired outcomes. Use when the user says "deep research on X", "pmm intel on X", "research X for positioning", "competitive intel on X", or "build an intelligence report on X". Orchestrates existing skills; does not reimplement search, extraction, or UI.
version: 0.4.0
category: Research
status: experimental
hitl_gate: none
tags: [research, pmm, intelligence, orchestrator, synthesis, report, competitive, positioning]
inputs:
  - a research goal/topic
  - lens mode (pmm | subject), decided at intake from the question — not assumed
  - optional desired outcomes (override the default taxonomy for the mode), scope (recency, named competitors/products, geography, depth), and source set
outputs:
  - a resumable run folder under output/deep-research/<topic-slug>-<date>/
  - findings.json (typed, outcome-organized, scored) and a single self-contained interactive report.html
  - a copy of report.html stored in the output/research/ reports library as <topic-slug>-<date>.html (every run)
  - optional distilled research-note.md handed to capture for the vault inbox
tools: [Read, Write, WebSearch, WebFetch, mcp__exa, mcp__claude_ai_Ahrefs, mcp__claude_ai_Granola, mcp__claude_ai_Notion, cli:defuddle]
triggers:
  - deep research on
  - pmm intel on
  - research this for positioning
  - competitive intel on
  - build an intelligence report on
dependencies: []
composes_with:
  - web-research
  - graincrawl
  - notcrawl
  - blogwatcher
  - defuddle
  - transcript-pull
  - apply-insights
  - capture
  - web-artifacts-builder
  - docx
  - pptx
  - frontend-design
aliases:
  - pmm-deep-research
  - deep research pipeline
  - pmm intelligence report
references: [adr-0002, adr-0006]
owner: the operator
last_updated: 2026-09-16
---

# Deep Research

> **Formerly `pmm-deep-research`** (renamed 2026-09-16, v0.4.0). v0.3.0 made the PMM lens
> optional; the rename followed so the name matches what the skill does. Mentions of the old name
> in dated reports, sources and logs are historical and were left as written.

> Turn a topic into an *outcome-organized* intelligence report. Every query is shaped by
> inferred domain expertise for the subject; every finding is scored, sourced, and bucketed by
> the outcome it serves; the result is a single self-contained interactive HTML report. The PMM
> lens is an optional layer, not the default frame.

## Lens mode — decided at intake, never assumed (2026-09-16)
The operator: *"I am not necessarily looking for a pmm lens any time I need deep research on a
subject, though always domain expertise per subject."* So a bare "deep research on X" does **not**
imply PMM framing.
- **`subject` (default for anything that isn't a marketing question)** — the subject-matter-expert
  lens only. Outcome buckets are derived from the decision the research informs
  (`references/outcome-taxonomy.md` → *Subject mode*). Takes are the expert's judgment.
- **`pmm`** — only when the question is *about* positioning, competitive intel, messaging,
  audience/ICP, or go-to-market (e.g. "competitive intel on X", "research X for positioning").
  Adds the operator's PMM doctrine on top of the SME lens and uses the default PMM taxonomy.
The mode is chosen from the observable wording and purpose of the ask, stated in `brief.md`, and
announced to the operator in one line at intake so a wrong call is cheap to correct. 

## Purpose
A web lookup answers "what's the top result." `web-research` answers a question with cited
breadth. This skill goes a layer up: it runs a **disciplined, multi-source, outcome-driven
intelligence pipeline** through a subject-expert lens, and ships a presentation-grade report. Its
jobs — the things nothing else here does:

1. **Inferred domain expertise on every query.** Before searching, it infers a per-topic
   subject-matter-expert persona and phrases every query in that expert's vocabulary. In `pmm`
   mode it also fuses the operator's PMM operating lens pulled from the vault.
2. **Outcome-organized intelligence.** Findings are bucketed, not dumped as a flat link list —
   under decision-derived buckets (`subject` mode) or the default PMM taxonomy (Positioning ·
   Competitive · ICP/Audience · Messaging · GTM/Channel · Market signals ·
   Economics/Cost-to-Adopt) in `pmm` mode. Both are overridable.
3. **Cost of adoption made explicit (standing).** Whenever the research informs a buy/adopt/build
   decision, a dedicated **Cost Framing** stage produces what a bare finding list omits: the buyer's
   substrate TCO (incremental vs. fresh), the minimum cost to *prove* it, and how much of the spend
   is a vendor toll vs. value we capture — the discovery-time cost view, not an afterthought.
4. **Great visual presentation.** The deliverable is a single self-contained interactive HTML
   report (filter by outcome, sort by confidence, expand sources), not a wall of markdown.

## Design doctrine — pull-orchestrator (ADR-0002)
This skill is **glue, not logic.** It honors the seven invariants:
1. **Glue, not logic** — sequencing + lens doctrine only; the atomic work lives in the skills it composes.
2. **Pull, not push** — read the relevant `workflows/NN-*.md` stage doc, invoke the skill, move on. Do not execute this as a monolithic script.
3. **Typed artifact handoffs** — each stage emits a named artifact (`brief.md` → `expertise-lens.md` → `query-plan.json` → `findings.json` → `cost-frame.json` → `report.html`) consumed unchanged by the next.
4. **Honest gaps** — a missing source (e.g. Ahrefs revoked) is recorded in `findings.json.gaps[]` and the report's gaps panel; never fabricated around.
5. **Gate before the irreversible step** — pause for human review of the synthesis **and** the cost framing (Stage 7) before building/sharing the report; never auto-publish.
6. **Idempotent resumption** — on re-run, skip any stage whose artifact already exists on disk.
7. **Durable state out of context** — all state lives in the run folder, so a run is restartable from disk, not from the conversation window.

**Synthesis quality — Bounded Pairwise-Refinement Loop (ADR-0006).** Stage 5 refines the synthesis
(a *subjective* quality with no oracle) via the pattern's seven invariants: pairwise-over-absolute
(judge vs a prior-best + an exemplar report, not a self-score), grounded feedback (schema/coverage/
corroboration/contradiction checks, never "make it smarter"), cap-3, best-so-far, a real stop, judge
debiasing, and **human-ratifies-the-ceiling** — which is exactly this skill's existing Stage-6 gate. The
loop refines *analysis of evidence already gathered*; it never searches (Stage 3's job) and never
invents findings to fill a bucket (that's a recorded gap).

## When to use
- "Deep research on X", "build an intelligence report on X" — any subject (`subject` mode unless
  the question is a marketing one).
- "Competitive intel on X", "research X for positioning / messaging / GTM" (`pmm` mode).
- Any time you want multi-source, scored, outcome-bucketed intelligence with a polished report —
  not a single sourced answer.

## When NOT to use
- A single sourced question with a cited answer → ``web-research`` (this skill composes it).
- A single known-URL read → `WebFetch`, or ``defuddle`` for a clean page.
- Bringing the vault to bear on the *open code project* → ``apply-insights``.
- Library/API docs → `context7`.

## Inputs
- A research goal/topic (required).
- Optional: desired outcomes (override the default taxonomy), scope (recency window, named
  competitors/products, geography, depth), and which sources to use this run.

## Outputs
- A resumable **run folder**: `output/deep-research/<topic-slug>-<YYYY-MM-DD>/` containing
  `brief.md`, `expertise-lens.md`, `query-plan.json`, `findings.json`, `cost-frame.json`,
  `report.html`, and an optional `research-note.md`.
- The **report.html** is the headline deliverable — present it to the user as an artifact.
- Every run also copies `report.html` into the **`output/research/`** reports library as
  `<topic-slug>-<date>.html`, so all reports collect in one browsable folder (Stage 8). The local
  `Second Brain - Reports to PDF` task converts that copy into the review PDF at
  **`output/reports/deep-research/<topic-slug>-<date>.pdf`** (Chrome headless; the run-folder
  `report.html` is *not* converted separately — it's byte-identical, avoids a duplicate PDF).

## Required context
- **obsidian MCP connector** (`search_vault_smart`, `get_vault_file`) for Stage 1 expertise
  loading. If absent, say so and proceed with a reduced lens (honest gap).
- **Exa MCP** for best web discovery (via `web-research`); falls back to WebSearch/WebFetch.
- **Node + the `web-artifacts-builder` skill** for the report build (Stage 8).
- Optional connectors enable optional sources: Granola (`graincrawl`), Notion (`notcrawl`),
  Ahrefs (SEO/competitive — currently unavailable; designed to switch on when connected).

## Workflow
Run the stages in order, pulling each stage doc as you reach it. Each writes its artifact into
the run folder before the next begins.

0. **Intake, lens mode & outcomes** — `workflows/00-intake.md` → `brief.md`
1. **Expertise lens** (mandatory vault retrieval, then the topic SME persona; PMM doctrine fused in `pmm` mode only) — `workflows/01-lens.md` → `expertise-lens.md`
2. **Query plan** (outcome-bucketed, lens-shaped sub-queries) — `workflows/02-query-plan.md` → `query-plan.json`
3. **Discovery** (route each query to its source skill; skip unavailable sources, record gaps) — `workflows/03-discover.md`
4. **Extract & normalize** (clean + dedup + provenance) — `workflows/04-extract.md`
5. **Synthesize & score → refine** (bucket by outcome; confidence + contradictions + lens take; then the **Bounded Pairwise-Refinement Loop**, ADR-0006, ≤3 iterations toward sharper decision-useful intelligence) — `workflows/05-synthesize.md` → `findings.json`
6. **Cost framing** (standing when the research informs a spend decision: buyer substrate TCO · cost-to-prove · toll-vs-value, from the Economics bucket + first-party price verification) — `workflows/06-cost-frame.md` → `cost-frame.json`
7. **Gate** (human review of the synthesis **and** the cost framing; the loop's invariant-7 human-ratifies-the-ceiling step) — `workflows/06-cost-frame.md` (final section)
8. **Visual report** (`web-artifacts-builder` → single self-contained HTML, incl. the Cost panel) — `workflows/07-report.md` → `report.html`

References used across stages: `references/expertise-anchors.md` (where PMM expertise lives +
how to query it), `references/outcome-taxonomy.md` (default buckets incl. the standing
Economics/Cost-to-Adopt bucket + override rules), `references/findings-schema.json` (the typed
artifacts, incl. the `cost_frame` shape), `references/report-spec.md` (what the report must contain,
incl. the Cost panel).

## Examples
See `examples/competitive-positioning-run.md` for a small worked run (topic → query plan →
findings excerpt → report outline).

## Failure modes
- **Defaulting to the PMM lens** because the skill is named for it → positioning vocabulary steers
  queries and buckets on a question that isn't about positioning (e.g. pricing a build, a technical
  survey). Guard: Stage 0 records `lens_mode` with a one-line reason; `pmm` requires the question
  itself to be a marketing one.
- **Skipping the vault retrieval** and reasoning from memory in Stage 1 → the queries become
  generic, defeating the whole point. Guard: Stage 1 requires ≥3 `search_vault_smart` calls
  before writing the lens.
- **Flat-dumping findings** instead of bucketing by outcome → loses requirement #3. Guard: the
  `findings.json` schema is outcome-keyed; synthesis must place every finding in a bucket.
- **Silent source loss** (a connector is down) → Guard: detect and record in `gaps[]`; never
  pretend coverage you didn't get.
- **Skipping cost framing / treating it as optional** on a buy/adopt/build topic → the report tells
  the reader *what a thing is* but not *what saying yes costs them*, the exact gap this stage exists to
  close. Guard: Economics/Cost-to-Adopt is a **standing** bucket and Stage 6 is mandatory unless the
  research informs no spend decision — and a genuine N/A is *recorded* (`cost_frame.applicable=false`
  with a reason), never silently omitted.
- **Laundering a vendor-sourced price into a confident number** → Guard: every cost line carries
  `first_party`; partner/reseller/blog figures are tagged `vendor_sourced` and surfaced at the gate;
  unpriced items go in `cost_frame.gaps[]`, never guessed. Two named checks: entitlement ≠ access
  (a license may be necessary-but-not-sufficient), and annual = committed up front.
- **Echo chamber** — many results tracing to one origin. Guard (inherited from `web-research`):
  count distinct origins, prefer primary sources, tag derivative ones.
- **Report build latency** — don't pre-test the artifact; build, present, then fix only if asked.
- **Refine loop gaming coverage** — the Stage-5 loop must not raise a coverage/quality score by
  inventing findings or over-claiming confidence (reward-hacking). Guard (ADR-0006 invariant 2 +
  honest gaps): fixes tie to grounded checks only; a thin bucket becomes a `gaps[]` entry, not a
  fabricated finding. New *evidence* comes only from re-running Stage 2/3 at the human gate.
- **Over-refining the synthesis** — past ~3 iterations quality degrades (correlated errors). Guard:
  the loop is hard-capped at 3 and keeps best-so-far; never chase a 4th pass.

## Optimization opportunities
- Cache extracted page contents per URL within a run (avoid re-fetch on resume).
- Add an Ahrefs discovery branch (keyword volume, competitor pages, domain authority,
  brand-radar) the moment a connector is available — the stage docs already reserve its slot.
- Later rungs (out of scope now): schedule unattended runs, add a bounded publish surface, and
  feed report engagement back into the next query plan.

## Dependencies
- None hard. All sources and the report builder are soft (`composes_with`) so the pipeline
  degrades gracefully when a connector or skill is missing.

## Related skills
- `web-research` — the web-discovery + cited-synthesis engine this pipeline drives.
- `graincrawl` / `notcrawl` — internal Granola/Notion search folded in as sources.
- `blogwatcher` — recent coverage from watched feeds.
- `defuddle` / `transcript-pull` — clean extraction of pages and video.
- `apply-insights` — the retrieve-before-reason discipline Stage 1 borrows.
- `web-artifacts-builder` / `frontend-design` — build + design the HTML report.
- `capture` — persist a distilled note to the vault inbox (never write vault pages directly).
