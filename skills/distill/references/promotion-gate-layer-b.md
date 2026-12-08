# Promotion gate — Layer B (distill-time claim-tracing)

The **judgment half** of the promotion gate. Layer A (*ai os vs traditional os* opt.
#1, in `wiki-lint`) is deterministic and runs *at rest / at commit* — it checks that the stamps
below are internally consistent (a `confidence: low` page carries a caveat; a `promotion:
unverified` stamp gets resurfaced; a summary has provenance). Layer B is the LLM step that runs
*at distill time* inside this sweep and **writes** those stamps in the first place. Same division
of labor as the near-dup prefilter: **determinism triages and verifies structure; the LLM makes
the call determinism can't** — here, "does this asserted fact actually trace to a source?"

This is the "page-fault handler for truth": nothing graduates from a capture into settled vault
knowledge without either provenance or an explicit caveat. It generalizes the Step-4 "honor the
capture's `confidence` flag" bullet — that bullet honors *declared input* uncertainty; Layer B
adjudicates the *distilled output's* assertions, catching claims the distiller itself over-stated
even from a nominally-confident source.

## Procedure (per new/updated page, after it's distilled)

1. **Identify load-bearing assertions.** The sentences a downstream reader or agent would treat
   as *settled fact* — not the page's own hedged/attributed claims ("X argues…", "the vendor
   claims…"), not opinion or framing. Only the statements that would be *relied on*.
2. **Trace each to a source.** A claim is *traceable* if it's supported by: an original preserved
   into `sources/` this run, the clip's own `source_url`, or an already-cited existing vault
   page. Lexical echo isn't required — a faithful paraphrase traces; an unsupported extrapolation
   does not.
3. **Calibrate to stakes** (reuse *confidence flagged capture*'s verify-to-stakes). Do
   **not** spend equal scrutiny on everything:
   - *Low stakes* (descriptive, non-cited background): plausibly-sourced is enough.
   - *High stakes* (decision-driving, a named person, a number that will be cited onward, a
     security / legal / financial / health fact): must trace, or be caveated, or be cut.
4. **Verdict + stamp** (frontmatter key `promotion:`):

   | Verdict | When | What you write |
   |---|---|---|
   | **verified** *(implicit — no stamp)* | every load-bearing assertion traces | nothing; a clean page is the default state (don't retro-stamp) |
   | **caveated** | a kept assertion is single-source / unverified | `confidence: low` (or `medium`) **and** a caveat in the evidence note ("single-source, unverified — confirm before relying on it") |
   | **unverified** *(fail-closed)* | you could not finish adjudicating this page (budget, ambiguity, batch too large) | `promotion: unverified` — do **not** leave it unmarked |
   | *(drop the claim)* | an untraceable **high-stakes** claim not worth keeping | remove that sentence (keep the rest); if the whole page rests on it, route to holding and log why |

5. **Log the tally** in the sweep report: `verified N / caveated C / unverified U / claims-cut K`,
   so gate drift is visible over time (the *observational vs causal promotion* discipline
   — the consuming stage's own numbers, not a vibe).

## Fail-closed is the load-bearing rule

If the step can't complete for a page, it must **stamp `promotion: unverified`, never pass by
omission.** A silent skip is the exact failure the gate exists to prevent: an un-adjudicated page
that *looks* clean. The stamp makes the gap loud — Layer A's `promotion_unverified` check resurfaces
it in the nightly report and (once graduated) at commit time. See
*fail closed guard silent degradation*: the guard that breaks keeps flagging; what's
lost is its discrimination, and that stays visible.

## How B and A interlock (the whole gate)

- **B writes** `promotion: unverified` and `confidence: low` + caveat at distill time.
- **A verifies** at rest/commit: `promotion_unverified` (resurface the stamp), `promotion_confidence_uncaveated`
  (a low/medium page whose body lost its caveat), `promotion_provenance_missing` (a summary with
  nothing to trace to). All SOFT/report-only at rollout step 1.
- A page B marks **caveated** should *pass* A (it has the caveat A looks for). A page B marks
  **unverified** should *fire* A's resurface check by design. That's the loop closing, not a bug.

## Illustrative decisions (hypothetical, not a run log)

*Not real captures — a contract illustration; real worked traces come only from actual runs
(example-backlog convention).*

- *"Kimi K3 scores 82.1 on SWE-bench Verified"* from a single blog clip, no primary link →
  **high-stakes number that will be cited** → `caveated`: keep it, `confidence: low`, evidence
  note "single blog source, no primary benchmark link — confirm before citing."
- *"The author prefers small models for agentic loops"* attributed to the clip's author →
  hedged/attributed, not asserted as settled fact → **verified** (no action).
- A page whose central claim is *"Vendor X had a breach in June"* with no traceable source and
  reputational stakes → **cut the claim** (or hold the page), log it; do not let it settle.
- Sweep hit its usage cap after distilling 6 of 14 pages → the remaining 8 are stamped
  `promotion: unverified` on the next pass rather than passing unmarked.

## What Layer B is NOT
- Not a script. Traceability is semantic; a git hook / regex can't make this call (that's why A
  is the deterministic half and B is the LLM half).
- Not a second distillation. It adjudicates the page you already wrote; it doesn't rewrite voice
  or re-summarize.
- Not a blanket `promotion: verified` stamp on every page — absence of a stamp *is* the verified
  state, so pre-gate pages aren't retro-flagged as missing.
