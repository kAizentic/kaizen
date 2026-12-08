# Dual-flag rubric — confidence × provenance

Every finding carries **two independent flags**. They guard two different failure classes.
A finding is load-bearing (safe to graduate as fact) only when it passes **both**.

## Flag 1 — `confidence` (guards FACTUAL falsity: the data is wrong)
Inherited from ``intel-scan``'s verify-a-second-way machinery.
- **`high`** — corroborated by a **second independent origin** (different domain, same
  claim/number/date) or from a primary/authoritative source (vendor post, standards doc,
  named author).
- **`low`** — a single source, snippet-only, undated/fuzzy, or a domain you can't vouch for,
  and not cross-checked.

**Verification budget:** for any finding tied to an **`inferred`** intent (the load-bearing
guesses), run **one** extra corroboration query before quarantining. Corroborated → `high`;
nothing → keep `low` and mark it unverified in the briefing. Findings under an already-`stated`
intent skip the extra query (cost > value).

## Flag 2 — `provenance` (guards DIRECTIONAL falsity: true data, wrong intent)
The flag this skill exists for. It sits on the **intent**, and every finding inherits its
intent's provenance.
- **`stated`** — the operator said the direction outright (a capture, ADR, or design conversation).
  Ratified by being stated. Flows through Populate gate-free; at Review it can promote to
  `system-trajectory.md` with a light confirm.
- **`inferred`** — the sense step pattern-matched it. A **hypothesis, not a direction.** Its
  findings stay quarantined and cannot graduate until the operator approves the intent at Review.

## Why fact-checking can't cover directional falsity
A second source will happily confirm a *true* fact that serves the wrong intent. Verify-a-
second-way raises `confidence`; it does nothing for `provenance`. Only the human graduation
gate at Review resolves an `inferred` provenance. That is why the wall (quarantine, not
`inbox/`) is the guard — not more sources.

## Graduation truth table
| confidence | provenance | Populate destination | Can graduate at Review? |
|---|---|---|---|
| high | stated | quarantine | yes → trajectory/inbox on confirm |
| low | stated | quarantine (flagged unverified) | yes, but carries the ⚠️ note |
| high | inferred | quarantine | only after intent is approved |
| low | inferred | quarantine (flagged unverified) | only after intent is approved |
