# Stage 1 — Expertise Lens (the inferred domain expertise)

**Goal:** build the lens that shapes every downstream query and judgment — a per-topic
subject-matter-expert persona, grounded in what the vault already knows, and (in `pmm` mode only)
fused with the operator's PMM operating doctrine. **Artifact:** `expertise-lens.md`. **This is the
stage that makes the pipeline more than a web search.** Do it properly or the whole run degrades
to generic results.

Read `lens_mode` from `brief.md` first.

## Part A0 — `subject` mode: retrieve prior work, not PMM doctrine (MANDATORY in subject mode)
Retrieve before you reason here too, but aim the vault queries at the **subject**: prior findings,
decisions, constraints, numbers, and settled facts that bear on the question (e.g. the
*work* engagement entry, a relevant concept page, earlier research runs). Same bar: **≥3
vault searches**, read the top hits in full. Record what the vault already settles so the web
search doesn't re-derive it, and what it asserts that the run should *test* rather than inherit.
Skip Part A and its template sections; go to Part B.

## Part A — `pmm` mode only: retrieve the PMM lens from the vault (MANDATORY in pmm mode, do this first)

Borrow the `apply-insights` discipline: **retrieve before you reason. Write nothing in Part B
or C until this is done.**

1. Derive 3–6 queries from the topic + chosen outcomes (not generic). Examples for a
   competitive topic: "positioning differentiated value", "strategy as exclusion wedge",
   "evidence over hype operating principle", "qualified attention vs reach".
2. Issue **≥3 `mcp__obsidian__search_vault_smart` calls**, then `mcp__obsidian__get_vault_file`
   to read the top anchors in full. The canonical anchors and query patterns are in
   `references/expertise-anchors.md` — start there:
   - *operating principles* — the 20 principles (the decision lens)
   - your voice / lexicon page — PMM lexicon + register
   - your about-me page and your work-focus pages
   - *agentic claude code workflows* (for AI/automation topics)
3. **Honest gap:** if the obsidian connector is unavailable this session, say so explicitly,
   fall back to `references/expertise-anchors.md`'s summarized doctrine, and record the
   degradation in the lens and later in `findings.json.gaps[]`.

Extract three things from what you retrieved: the **PMM doctrine to apply** (which operating
principles bear on this topic — e.g. #4 strategy=exclusion, #9 positioning-as-bridge, #11
distribution-is-product, #18 qualified-attention), the **PMM vocabulary** (positioning,
messaging, ICP, buyer journey, differentiated value, GTM, demand gen…), and the **outcomes
emphasis** (which buckets matter most given the goal).

## Part B — Infer the topic SME persona

In both modes (and independently of any PMM lens), infer who the *domain expert* on this specific topic is and how
they'd investigate it. Write a short persona:
- **Who:** the kind of expert (e.g. "a competitive-strategy analyst covering meeting-AI tools").
- **What they'd investigate:** the questions a real expert leads with.
- **Their vocabulary & metrics:** the specialist terms, benchmarks, and data sources that
  signal real expertise in this field (these become query material).
- **Trusted sources:** where this field's signal actually lives (primary docs, specific
  publications, filings, changelogs, expert practitioners) vs. where the noise is.

## Part C — Write `expertise-lens.md`

Combine (A0 or A) + B into one lens the later stages read verbatim. In `subject` mode, drop the
two PMM sections and replace them with **"What the vault already settles / what to test"**
(from A0); the fused stance becomes "search and judge as the <SME>."

```markdown
# Expertise Lens — <topic>
Lens mode: <subject | pmm>

## What the vault already settles / what to test   (subject mode)
- <settled fact> → <source page>
- <vault assertion to verify, not inherit> → <why>

## PMM doctrine to apply (from the vault)   (pmm mode)
- <principle> → <how it shapes what we look for / how we judge findings>
- <principle> → …
(cite the vault pages retrieved; flag [verify] where inferred)

## PMM vocabulary   (pmm mode)
<positioning, messaging, ICP, differentiated value, GTM, …>

## Topic SME persona
- Who: <…>
- Leads with: <questions>
- Vocabulary & metrics: <terms, benchmarks, data sources>
- Trusted sources / known noise: <…>

## Fused query stance
subject mode: "search and judge as <the SME>." pmm mode — how to phrase queries so they carry
BOTH lenses: <e.g. "search as the analyst, judge as the
PMM strategist — favor primary evidence, exclusion-strategy framing, and differentiated-value
signals over hype.">

## Outcomes emphasis (for this run)
<which buckets to weight, given the goal>

## Lens gaps
<e.g. obsidian connector unavailable → doctrine summarized from references, not live vault>
```

Proceed to Stage 2.
