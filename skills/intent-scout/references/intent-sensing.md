# Intent-sensing read-path

The operating layer — how the operator uses, and seeks to use, Claude + Obsidian + agent-os.
This is the **only** source of intent signal. Content intake (distilled articles, meetings,
transcripts) is substrate, never an intent signal — do not read it here.

## Read these streams (recency-weighted)
1. **Captures about the system** — `inbox/` items and recent `knowledge/` captures whose
   *subject is the operating stack* (a skill, a workflow, a Claude/Obsidian/AI-Systems
   decision), not an external topic being distilled. Distinguish by subject, not folder.
2. **Captured design conversations** — vault captures of design/architecture discussions
   about the system itself (this file's own skill was born in one). Highest-signal for
   *seek-to-use* intent because intent is usually **stated** before it's enacted. Treat an
   explicit "I want the system to X" here as `stated` provenance (gate-free at Review).
3. **ADRs** — `agent-os/docs/adr/*.md`. Recorded decisions = ratified direction.
4. **Recent operating-layer git commits** — `git log` touching `agent-os/Skills/**`,
   `~/.claude/**` (skill specs, hooks, settings). A burst of commits on one axis is an
   enacted-direction signal. (Ignore content-only commits under `sources`, `private`.)
5. ***claude code practice*** — the rolling "how I work" page. Read for the
   *enacted* baseline, then find the **directional delta** (where it's heading), NOT a restatement.
6. **`knowledge/log.md` tail** (~10 rows) — recency weighting only.
7. **Closure dynamics** — the *cluster table only* of `knowledge/feeds/open-loops.md`: per-theme
   live / closed / stale counts and closure rate. This is the one **quantitative** stream, and the
   only one that can see a direction nobody wrote down.

   **Read the aggregate, not the loops.** Streams 1–6 are prose you interpret. This one is a
   statistic. Do **not** descend into the individual `Next / open` text of content-subject loops to
   sense intent — that is exactly the content-intake leakage the boundary below forbids. The counts
   are derived metadata about *how work is moving*, which is operating-layer; the loop bodies are
   substrate, which is not. Taking the table and stopping is what keeps the wall intact.

   **How to read it.** Loop *count alone is survivorship* — a big cluster means either heavy
   investment or heavy friction, and those are opposite conclusions from identical data. The
   closure *rate* separates them:
   - **Many loops, healthy closure rate** → an active build front. Weak intent signal; it's already
     visible in streams 1–4, and it'll re-state what you already know.
   - **Many loops, near-zero closure** → a thread that keeps generating questions and resolving
     none. That is a **blockage**, and the directional hypothesis is about the blocker, not the
     topic. Check whether the live loops share one dependency before proposing anything — five
     loops on one missing prerequisite is one intent, not five.
   - **A cluster shrinking to zero live loops** → a direction being *completed or abandoned*.
     Distinguishing those two needs stream 1–3 evidence; don't guess from the count.

   Always `inferred` provenance, never `stated` — a statistic is not a statement of intent, and the
   hypothesis it supports is a guess about *why* the numbers look that way. Carry the counts as the
   evidence trail so Review can check the arithmetic rather than take the reading on faith.

Optional enrichment: `mcp__obsidian__search_vault_smart` **only if the connector is present**
(unattended runs must not depend on it).

## Synthesis rule
Produce 3–6 **directional hypotheses**, each: a forward-framed statement ("the operator is moving
toward X"), a `stated`/`inferred` provenance tag, and the evidence trail (which stream(s),
which lines). A hypothesis that merely describes current practice is not an intent — rewrite
it as the direction that practice is *pointing toward*, or drop it.

## The content/operating boundary (the failure to avoid)
If a candidate intent could have been written from the day's distilled article intake, it's
not an operating intent — cut it. The test: does it describe **what the operator wants the system
to become or do**, or just **what he read**? Only the former passes.
