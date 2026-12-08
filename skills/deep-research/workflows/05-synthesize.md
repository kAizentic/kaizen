# Stage 5 — Synthesize & Score → Refine

**Goal:** turn normalized passages into outcome-organized, scored findings and **refine the synthesis
quality via a bounded loop**. **Artifact:** `findings.json` (conforms to
`references/findings-schema.json`). *(The human **Gate** that ratifies this synthesis now runs at
Stage 7, after Stage 6 — Cost Framing — so one review covers both the findings and the cost framing
before the irreversible report build.)*

Synthesis quality is *subjective* (analytical sharpness, decision-usefulness) and has **no objective
oracle** — so it uses the **Bounded Pairwise-Refinement Loop** ([ADR-0006](0006-bounded-pairwise-refinement-loop.md)):
pass 1 drafts the findings, then a bounded loop refines them against grounded checks + a pairwise
quality judgment, and the existing human **Gate** is the pattern's invariant-7 "human ratifies the
ceiling." Free/local (reasoning over already-gathered evidence; **no new searches enter the loop** —
that's Stage 3).

## Synthesize (pass 1 — draft the findings)

1. **Bucket by outcome.** Every finding belongs to exactly one outcome bucket from the brief.
   This is requirement #3 — do not produce a flat list.
2. **Form each finding as claim → evidence.** State the claim crisply; attach its sources.
   Prefer claims corroborated by **≥2 independent origins**; keep single-source claims but flag
   them.
3. **Score confidence (0–1)** as a coarse blend of: corroboration (distinct origins), recency
   (vs. the scope window), and source authority. Show the number; never hide it behind a symbol.
4. **Add the lens take** (stored in the `pmm_take` field in both modes, for schema
   compatibility). For each finding, one line on *why it matters for this outcome*.
   - `pmm` mode: judged through the lens's operating principles — classify as `reinforces` /
     `challenges` / `flags` relative to the operator's doctrine (e.g. "reinforces #4
     strategy-as-exclusion: the wedge is X").
   - `subject` mode: the SME's judgment of what the finding means for the decision — classify
     relative to the working hypothesis or the vault's settled position from the lens
     (`reinforces` / `challenges` / `flags`). No operating-principle citations.
5. **Surface contradictions.** Where sources conflict, record both sides and (if possible) the
   resolution path (go to primary, note as contested). Honest gaps, never smoothed over.
6. **Roll up `gaps[]`** from skipped sources/queries (Stage 3) and any thin buckets.
7. Write an **executive summary**: the 3–5 highest-confidence, most decision-relevant takeaways.

Write `findings.json` per the schema. Validate the shape before continuing. This is the **best-so-far**
baseline for the refine loop.

## Refine — Bounded Pairwise-Refinement Loop (ADR-0006)

Refine the *synthesis of the evidence you already have* toward sharper, more decision-useful
intelligence. **Hard cap 3 iterations.** Record the loop in `findings.json.synthesis_refinement`.

**Each iteration:**

1. **Grounded checks (the floor — fix these first, they're near-deterministic):**
   - **Schema + shape:** every finding has claim → evidence, a shown confidence, a bucket, and a
     `pmm_take`; exec summary lists every decision-relevant item the evidence supports, ranked, and nothing else (no preset count).
   - **Coverage:** every brief outcome bucket is substantively populated. A thin bucket is **not**
     fixed by inventing findings — record it in `gaps[]` (honest gaps, invariant 4). *This is the
     anti-reward-hacking guard: the loop may not raise a coverage score by fabricating evidence.*
   - **Corroboration hygiene (echo-chamber guard):** `single_source` flagged; distinct origins
     counted; derivative sources tagged `derivative`, primaries preferred.
   - **Contradiction handling:** genuine conflicts recorded with both sides + a resolution path, not
     smoothed.
   - **Confidence calibration:** scores track corroboration × recency × authority, not vibes.
2. **Pairwise quality judgment (the subjective part — invariant 1, pairwise over absolute):**
   Compare the current synthesis **against an anchor**, never absolute-self-score:
   - **prior-best** (this run's kept baseline) — always available, drives convergence; and
   - an **exemplar report** if one exists — a prior run in `output/research/` judged strong (a
     quality yardstick, not a template to copy). If none exists, use prior-best only.
   Judge which is the sharper *decision-useful intelligence*: does the exec summary drive a
   decision; does each `pmm_take` actually *apply* the lens — an operating principle in `pmm`
   mode, the SME's judgment against the decision in `subject` mode — rather than restate the claim;
   is it non-obvious; are contradictions handled with nuance. **Debias:** position-swap the two
   versions (discard order-flips); optional small odd ensemble, drop the outlier.
3. **Fix** the top *grounded* gaps only (tighten claims, sharpen takes, fix coverage/corroboration,
   resolve contradictions) — never free-form "make it smarter." Re-judge.

**Best-so-far / regression guard:** keep the highest-judged `findings.json`; never keep a version the
judgment rates below a prior.

**Stop** when any holds: the synthesis **matches/beats the exemplar** and grounded checks pass, OR an
iteration **fails to improve** on the prior, OR the **3-iteration cap** is reached.

**`synthesis_refinement` record:** `{ exemplar, iterations: [{verdict, grounded_gaps_fixed}],
best_iteration, stop_reason }`.

On completion, proceed to **Stage 6 — Cost Framing** (`workflows/06-cost-frame.md`). The human Gate
that ratifies this synthesis runs at Stage 7, after cost framing.
