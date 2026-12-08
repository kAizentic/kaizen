---
id: distill
name: distill
provenance: authored
slug: distill
description: Standard batch sweep of the Second Brain inbox (formerly named inbox-processing). Use whenever the user says "distill my inbox", "run distill", "process my inbox", "sweep the inbox", "clear my inbox", "file my captures", "process new captures", or otherwise wants captured items (Obsidian Web Clipper files, dragged-in docs, Slack brain-inbox posts) distilled and filed into the wiki. Trigger this even if they don't say "inbox" but clearly want their recent saves organized, summarized, and cross-linked.
version: 1.24.0
category: Automation
status: active
hitl_gate: confirm
unattended: restricted
unattended_note: "Scheduled sweeps commit their own distillations and empty inbox unprompted; ad hoc runs commit only when the operator asks. Archiving to archive/ is withheld from the scheduled path either way — it stays a deliberate curator act."
tags: [inbox, sweep, distill, second-brain]
inputs:
  - inbox/ files and new captures
outputs:
  - distilled, cross-linked pages in knowledge/
tools: [Read, Write, Edit, mcp__claude_ai_Granola, mcp__claude_ai_Slack, mcp__claude_ai_Ahrefs, mcp__claude_ai_Google_Calendar]
triggers:
  - distill my inbox
  - run distill
  - process my inbox
  - sweep the inbox
  - file my captures
  - clear my inbox
dependencies: []
composes_with: [capture, apply-insights]
owner: the operator
last_updated: 2026-09-23
---

<!-- Changelog moved 2026-09-21 -> references/changelog.md (progressive disclosure; the body
     loads on every invocation and this is the most-invoked skill here). Every rule below traces
     to a measured failure recorded there - read it before editing a step or judging a rule
     arbitrary. Add new entries to that file, not here. -->


# Distill — Standard Batch Sweep

Turn raw captures into distilled, cross-linked, provenance-stamped knowledge — without duplicates, without leaking sensitive material, and without touching source systems. Capture is frictionless by design; this is where organization happens, in batch.

## Why batch, not per-item
Curation's value is *connection*. Sweeping a whole batch lets you link items that arrived together, amortizes context-loading cost, and avoids the cloud-sync folder `(conflicted copy)` churn from many small writes. Gather everything first, then file.

## Automated-run resilience (always leave a trace)
When this runs unattended (the nightly Cowork routine), a mid-run usage/session cap must never lose the night *silently* — that's the failure mode that let captures pile up for days (see `knowledge/log.md` sweeps #6 and #8). Two guarantees:

1. **Heartbeat first, every run.** Before any distillation (Procedure step 0), append a one-line run marker to `knowledge/log.md`: `started`, the inbox + new-Slack counts, and a timestamp. At the end, close it out as `processed N / deduped D` — or `FAILED: <reason>` / `PARTIAL: stopped at <item>` if it didn't finish. A run that dies mid-way still leaves a `started…` line, so "didn't land" is visible the next morning instead of discovered days later by a full inbox. **A run that finds nothing still logs `0 new`** — silence must never be indistinguishable from failure.
2. **Collect-then-distill (so a cap can't eat captures).** Phase 1 — *collect*: read every inbox item and preserve each original into `sources/` immediately (cheap, deterministic, near-zero tokens). Phase 2 — *distill*: build the `knowledge` pages. If usage runs out during Phase 2, the originals are already safe in `sources/` and the heartbeat records where it stopped; the next run re-distills the remainder. **Never delete an inbox item until its original is preserved *and* its page is written.**

## What to sweep
1. `inbox/` files (Web Clipper `.md`, dragged-in docs).
2. Slack `#brain-inbox` (private workspace), **read-only** — only messages newer than the last-processed timestamp recorded in `knowledge/log.md`.
3. Anything handed to you directly in chat files the same way.

## Folder contract
- `sources/` — raw, immutable originals. Only add; never edit.
- `knowledge/` — distilled pages you build/update (summaries, areas, concepts, people, explorations + index/log/tags).
- `library/` — reusable verbatim assets (prompts, skills, swipe). Never rewrite.
- `private/` — content-sensitive material (financials, health, legal/NDA, credentials), judged by *content* not source.
- `archive/` — retired items.

## Deterministic pre-filter (Step 1.5 — v1.3.0)
Between *collect* (Phase 1) and *distill* (Phase 2), run a script-driven gate over the collected
batch. The division of labor is the whole point: **determinism handles "is this redundant / stale /
boilerplate, and where does it go?"; the LLM keeps "does this matter to the operator?"** A shorter,
pre-routed queue means judgment is spent only where judgment is required — and the taste call
(relevance to the operator) is never delegated to a threshold.

The gate emits a routing **manifest** (`knowledge/.cache/prefilter-manifest.json`) that the distiller
reads in Step 2; it distills nothing and deletes nothing itself. **It routes; it never gets the last
word on discard** — a maybe survives to the LLM. The only hard removal it authorizes is a confirmed
re-clip's redundant *inbox copy* (the original is already safe in `sources/` from Phase 1, and the
canonical page already exists).

Gates in this stage (ship order):
1. **Near-dup detector** *(shipped, v1.3.0)* — MinHash/Jaccard over normalized text, compared against
   the rest of the batch **and** the existing vault. Kills re-clips; routes overlapping items to
   *update an existing page* instead of *create a near-copy* (directly serving the "no duplicates"
   hard rule with math instead of vigilance). Full contract: **`references/near-dup-detector.md`**.
2. **Source-tier weighting** *(scaffolded)* — provenance→weight lookup orders the distill queue
   (first-party `capture`/Granola notes > hand-clips > auto-harvested RSS).
3. **Structural quality floor** *(scaffolded)* — prose-word-count floor, link-density ratio, source-link
   presence. Culls boilerplate/empty. Routes to a holding bucket, never hard-delete (false-negative risk).
4. **Staleness decay** *(scaffolded)* — items surviving N sweeps undistilled become archive candidates.
5. **Domain/keyword blocklist** *(scaffolded)* — known SEO-spam domains/patterns.

Graph-connectivity is deliberately **not** a gate here: a capture linking into dense concepts may be a
ranking *tiebreaker*, never a verdict — god nodes track recent capture density, not core importance.

## Mutation ledger (v1.11.0 — every in-place edit leaves a gradeable pair)
Creation is triple-gated (pre-filter → Layer B claim-tracing → next-morning sweep-evaluator);
**mutation of an existing page had no gate at all** — and mutation is the *common* path, because
the pre-filter deliberately routes overlap to `update` and Steps 4.5 / 4.7 / 4.8 edit curated
persona/ledger/voice pages in place. **Step 4's reciprocal-contradiction rule (v1.18.0) adds a
fourth in-place write path, and the one most likely to be missed** — the *qualified* page is
often not in this run's batch at all, so its edit is a mutation of settled knowledge on a page
nothing else this run touches. It gets its own snapshot and its own row, same as any other.
The two blind spots this closes:
- A fold that **rewrites instead of augments** is invisible to every existing check: it has low
  text-similarity (so the near-dup detector can't see it), and the evaluator's (source →
  distilled page) contract grades what the clip put *in*, never what the fold took *out*.
- The side-write steps edit some of the highest-leverage pages in the vault (the persona corpus
  drives content generation) **self-graded** — the exact sycophancy collapse the evaluator
  exists to prevent, on the pages where it matters most.

The mechanism, two cheap moves per mutated page:
1. **Snapshot before the first edit.** Copy the target page to
   `knowledge/.cache/mutation-snapshots/<YYYY-MM-DD>/<page-basename>.md` before this run's first
   write to it (one snapshot per page per run, taken before the first of possibly several edits;
   `knowledge/.cache/` is already gitignored, so snapshots never churn git status; prunable after
   the evaluator's next pass).
2. **Log the row.** Add a row to the `## Mutations` table in `knowledge/inbox-report.md` (Step 8):
   `Step | Page | Snapshot | Driving source | Intent` — *Intent* is one line of what the edit
   was supposed to do ("fold new claims from <clip>", "promote collab nugget", "ledger
   open→actioned OPP-x", "route voice limbs from <clip>"). Downstream parsing maps columns **by
   header name, never position** (the 2026-08-03 positional-parse break is not to be repeated —
   see *empty set passes every check*).

**Self-check at write time** (the in-writer half, per *gate enforced in the writer*):
before editing, pick one distinctive phrase from a *pre-existing load-bearing claim* in the
snapshot; after editing, grep the page for it. Absent and not deliberately superseded → you
rewrote instead of folded — restore from the snapshot and fold again. This encodes the standing
scar ("a rewritten fold has low similarity and total redundancy — grep the target page before
writing") into the procedure instead of leaving it in path-scoped memory.

**The consuming half** is a `mutations` discovery source in
`library/scripts/sweep-evaluator.mjs` (one discovery function added under its
one-evaluator-N-sources contract; follow-on code change, tracked in the changelog): a second
context grades each row's **delta** — every prior load-bearing claim still present or
*deliberately* superseded (superseded ⇒ the Intent or the page's evidence note says so), every
new claim traced per Layer B. A fold that silently dropped or distorted a settled claim is a
DEFECT. Deterministic transitions (4.7's status flips) log rows for provenance but are
ungradeable-by-design; the discovery function may skip them, matching the evaluator's existing
ungradeable class. **Until that ships, the ledger already pays for itself** — the snapshot turns
any suspected bad fold into a 10-second diff instead of git archaeology. A run with no mutations
still writes the table header with `none` — silence must not be indistinguishable from
not-having-logged.

**The obsolescence question — the other direction, and the one nothing asked (v1.21.0).** Every
guard above is a **presence test**. The in-writer self-check greps for a pre-existing claim and
fires when it is *absent*; the evaluator grades whether each prior claim is *still present or
deliberately superseded*. Both are built to catch **subtraction** — the fold that rewrites instead
of augments. Neither can see the mirror image: **a fold that adds material invalidating a claim it
leaves perfectly intact.** The untouched claim satisfies every presence check, so the guard reports
green and the page now asserts something its own new evidence has dismantled.

**Measured 2026-09-21.** *competitive landscape* line 42 calls Mem0 *"The default"*
(aggregator-sourced, 2026-05/06); line 165 of the same page reports its self-announced 93.4%/94.4%
LongMemEval reproducing at 57.5%→73.8%, the gap traced to the evaluation harness. Line 165 was
deposited by `OPP-memory-vendor-benchmark-reproduction-gap` (actioned 2026-07-26) — **a correctly
executed fold**. It added the right evidence to the right page, and nothing asked whether the
verdict already there still held. There is no defect to find, only a question nobody put.

**So, before every fold, ask one more thing and write the answer into the Mutations row's *Intent*:
does what I am adding weaken, date, or contradict a claim already on this page?** The snapshot is
already taken, so the comparison basis costs nothing. Three outcomes: *no* → proceed; *yes and I can
settle it from the sources in hand* → fold the reconciliation in the same edit and say so; *yes and
settling it needs judgment or evidence I don't have* → fold the addition, attach a reciprocal
contradiction marker per Step 4's rule, and open a ledger row. **Never leave the two claims sitting
side by side with nothing naming the tension** — that is the state this rule exists to prevent, and
it is invisible to every other check here.

This is an instance of *instrument blind to the fault class*: a clean result from a
presence test is not evidence the page is coherent, because a presence test could never have come
back dirty on this fault class. **The consuming half above gained the matching direction** — the
`mutations` source now also surfaces *added-claim vs surviving-claim* candidate pairs. It asserts no
verdict (whether an addition invalidates a survivor is not greppable); it narrows the space and
hands the pair to a second context. `obsolescence: null` means the scan could not run, **not** that
there were no candidates.

> ⚠️ **Standing caution, measured the same day: this evaluator half was DARK for six weeks.**
> `mutations` produced an evaluable pair on exactly **two nights ever** (2026-08-14, 2026-08-23) and
> failed `FATAL: N row(s) parsed but 0 evaluable` on **26 distinct nights**, unbroken from
> 2026-09-04 to 2026-09-20 — the Snapshot cell had drifted to a bare filename while the directory
> was declared once in section prose, so every row failed to resolve together. It **failed closed**
> (exit 2, logged `FAILED`), so nothing green was ever reported — and nobody read the log, which is
> why a fail-closed guard still counts as un-instrumented until something surfaces its silence
> (*fail closed guard silent degradation*, *named instrument is not coverage*).
> Resolution now mirrors `resolveOriginal` (declared path → section-declared directory → filesystem
> lookup on the basename). **Check the run log before trusting this half of the ledger.**

## Procedure
0. **Heartbeat (write first).** Append a `started` run-marker line to `knowledge/log.md` with inbox + new-Slack counts and a timestamp — *before* distilling anything. You'll close it out with the final tally in step 7 (or as `FAILED`/`PARTIAL` if interrupted).
1. **Inventory + collect.** List `inbox/` and read each item; pull new Slack `#brain-inbox` messages (newer than the last-processed ts in `log.md`). Preserve every original into `sources/` now (Phase 1) — don't wait until after distillation. Distillation is Phase 2 (steps 2–8). **Credential-bearing originals are the one exception to verbatim: redact the secret *before* the file lands** — see the *Credentials never survive preservation* hard rule; redaction happens here, at preservation time, never as a later edit of a source.
1.5. **Deterministic pre-filter (write the manifest).** After collecting, run the pre-filter gate over the
   batch: `python library/scripts/inbox-prefilter/near_dup.py --vault . --run-start <heartbeat-ts>`
   (pass the Step-0 heartbeat timestamp — it excludes this run's fresh `sources/` preservations so items
   don't match their own just-saved originals; see the stage section and `references/near-dup-detector.md`).
   It writes `knowledge/.cache/prefilter-manifest.json` with a per-item verdict — `drop` / `update` / `new` —
   plus the matched page path, Jaccard, and containment. Step 2 consumes this instead of eyeballing
   duplicates. If the script is unavailable/errors (non-zero exit), fall back to the manual duplicate check
   below and note the fallback in the report.
2. **Triage each item (manifest-driven).** For each collected item, read its verdict from the manifest:
   - **`drop` (near-identical re-clip, Jaccard ≥ 0.90 against a *filed* page, or a twin of another inbox item)?** Do **not** create a second page — remove the redundant inbox copy and note the dedupe, citing the matched path + score. (Vault deletion may require a one-time permission grant for the folder.)
   - **`update` (substantially overlaps a filed page, containment ≥ 0.55)?** Do **not** create a new page — open the matched page and fold the new material in (new claims, updated provenance, fresh links). This is the routed alternative to a near-copy node. **A fold is a mutation of settled knowledge: snapshot the page first, log a `## Mutations` row, and run the post-fold self-check** (see *Mutation ledger*). Fold means *augment* — if the result reads like a rewrite of the page, restore the snapshot and fold again.
   - **`new` (below both bands, or no match)?** Proceed to the read-vs-reuse routing below. You may override a `drop`/`update` verdict when it's plainly wrong (paraphrase mis-scored as dup, or a genuine update mis-scored as new) — **log any override** in the report so thresholds can be recalibrated.
   - **No manifest (fallback)?** **Duplicate?** Check `sources/` and existing `knowledge/` pages by title/URL. If already filed, do **not** create a second page — remove the redundant inbox copy and note the dedupe. (Vault deletion may require a one-time permission grant for the folder.)
   - **Noise / test?** No knowledge value (test messages, empty notes) → log it, create no page.
   - **Read-to-understand?** (article, thread, doc) → distill into a `knowledge/summaries/` page.
   - **Reuse-verbatim?** (a prompt, a skill, swipe copy) → drop unchanged into `library/`. Do not summarize it.
   - **Sensitive by content?** → route the distilled page (and original, if needed) to `private/`. Never capture passwords or credentials at all — and `private/` is **not** the escape hatch for them: a secret is redacted at Phase-1 preservation (see the hard rule), never stored, not even privately.
3. **Preserve the original** in `sources/` (articles → `articles/`, docs → `docs/`). Sources are immutable.
   - **Record the path you assign — Phase 2 copies it, never re-derives it.** *You* choose the preserved
     filename here, and you may legitimately re-date or re-slug it; the clip cannot know it in advance.
     Stamp the assigned path as `preserved_as: <path>` into the **`inbox/` working copy** — never into
     the `sources/` original, which is immutable the moment it lands — then carry that value into
     Phase 2. Stamping the inbox copy is what makes the path survive a Phase-1/Phase-2 split: if usage
     runs out mid-distill, the next run re-distills from an inbox item that already knows where its
     original went, instead of guessing again. **Every `*…*` link in a distilled page must be *copied*
     from a path the run already holds — `preserved_as:`, or a path the clip carries such as
     `raw_extract:` — and never *composed* from a title and a date.** If neither exists, the page gets a
     plain-text source reference, not a guessed wikilink: an unlinked citation is honest, a broken one
     is not.
     *(Measured 2026-08-15 — 7 broken links had reached the wiki this way: 3 fabricated filenames where
     Phase 1 had re-dated and re-slugged the clip, 3 that dropped the `raw/` segment while retyping an
     otherwise-correct `raw_extract:`, 1 aimed at a heading rather than a page. **Every clip was
     correct; only the transcription was wrong** — which is why the fix belongs here and not in
     `intel-scan`/`blogwatcher`.)*
4. **Distill, never dump.** Each `knowledge` page gets: a 1–2 sentence what-it-is, key claims/takeaways, a "why it matters here" tie to an existing area, and an **evidence note** judging source quality and flagging anything to verify. Judgment, not a copy.
   - **Honor the capture's `confidence` flag.** A clip carrying `confidence: low` (or the ⚠️ low-confidence line — from `blogwatcher`/`intel-scan`: a single unverified/snippet/gated fetch) must **not** be distilled into a settled fact. Either verify the claim a second way before promoting it, or carry the caveat into the page's evidence note ("single-source, unverified — confirm before relying on it") so downstream reads inherit the uncertainty. Never launder a low-confidence snippet into an unqualified wiki assertion.
   - **Surface contradictions — recency is not authority.** If a new claim conflicts with a settled claim on the target page (or a page you're linking), do **not** silently pick a winner. Either fold the new claim with an explicit conflict caveat in the evidence note (naming both provenances and dates), or hold it out of the page — and list the conflict in the Step-8 report's hygiene notes for the curator. The freshest source winning by default is the silent-overwrite path the *Mutation ledger* exists to catch; a genuine contradiction is a *finding*, often worth more than either claim alone. Resolving it yourself is allowed only when one side traces to a strictly better authority — and then the evidence note says so.
     - **A cross-page contradiction is annotated on BOTH pages, or it is not annotated (v1.18.0).**
       When the conflict names another vault page, the marker goes on the page that **discovered**
       it *and* on the page whose claim is **qualified** — each naming the other with a wikilink,
       **both provenances and both dates on both sides**. An annotation on one side only is the
       **defect**, not a partial success: the discovering page reads as settled-with-a-caveat while
       the qualified page goes on asserting its claim unqualified to every later read, and nothing
       downstream ever looks for the missing half. This is the vault's own scope rule applied to
       contradictions — *a qualifier writes back to the page it qualifies* (*vault page schema*) —
       and it lives **here, in the writer**, because a gate in prose is a request
       (*gate enforced in the writer*): you are the only actor who holds both sides at
       the moment the conflict is found, and nobody recovers the pairing cheaply afterwards.
       *Measured 2026-09-21:* one page carried a 2026-08-20
       marker stating that a survey finding banked on a second page contradicted its own
       framing — in its own words, *"the two pages have quietly disagreed for a month."*
       The second page linked back only as a generic "see also" and a `Related:` footer, and
       **a month later it still carried no reciprocal marker**, so a reader arriving there saw a
       settled claim. Exactly the shape of the repair miss `wiki-lint`'s `scope_overturn_unrepaired`
       already guards one level up, where a limb was filed onto the page that *discovered* it.
     - **Both sides are in-place mutations of curated pages, so both go through the *Mutation
       ledger* — two snapshots and two `## Mutations` rows, one per page.** Do not treat the
       second write as a footnote to the first: it is an edit to settled knowledge on a page this
       run may not otherwise be touching, which is precisely the ungated write path the ledger
       exists to cover. Snapshot **each** page before its first edit, log a row for each
       (*Intent*: "reciprocal contradiction marker vs `<other page>`"), and run the post-fold
       self-check on **both** — writing the qualifying marker must not disturb the claim it
       qualifies; the claim stays, the marker attaches to it.
     - **`wiki-lint`'s `contradiction_unreciprocated` (SOFT) is the at-rest backstop** — it pairs
       every contradiction marker with the in-scope `knowledge` pages it names and reports the ones
       carrying no marker back, with the marker's stamped date so the age is visible. It reports;
       it never writes. This rule is what stops it having to.
     - **Every page carrying an open marker also carries `contested:` front matter (v1.20.0).**
       One key, the date of that page's OLDEST open contradiction — `contested: 2026-08-20`.
       Stamp it on **both** pages when writing a reciprocal pair; remove it when the last marker
       on a page resolves. **Why this is a rule and not bookkeeping:** a marker in the BODY
       protects nothing at decision time. Both always-on representations of this vault emit ONE
       LINE per page — `index.md`'s router hook and `vault-retrieval.mjs`'s `- <path> - <heading>`
       — so a page whose central claim is contested reads *identically* to a settled one at the
       exact moment a decision is made. Measured 2026-09-21: one page
       had carried an open, unresolved contradiction about its central claim
       for 32 days and still surfaced to every session as settled — a
       retrieval probe on the very question that contradiction is about returned it unflagged.
       This is *vault page schema*'s own *a retrieved page's SCOPE is the part
       retrieval hides*, applied to contestedness rather than scope. The key feeds
       `knowledge/.cache/contested.json` (regenerated nightly by `wiki_lint.py --emit-contested`
       in the sweep tail), which the retrieval hook reads to tag a surfaced page
       `[CONTESTED Nd]`. Kept honest by `wiki-lint`'s `contested_flag_missing` (SOFT): the flag
       is derived state, so a lag is a stale artefact rather than referential drift and must
       never block this sweep's own commit — but left to drift it decays into a lie, and a flag
       that cries wolf gets ignored by reflex.
   - **Keyword the front matter.** Extract the salient keywords/entities from the item (topics, tools, people, orgs, techniques — not just the broad area) and write them into the page's front matter so it's findable by retrieval, not only by recall. Use a dedicated `keywords:` list **in addition to** the coarse `tags:`; tags are the area buckets, keywords are the specific handles. (This was a real gap: a base sweep wrote files without keyword front matter, so they didn't surface in search. Don't repeat it.) Example: `tags: [ai, seo]` + `keywords: [geo, ahrefs, search-visibility-audit, llm-citations, schema-markup]`.
   - **Every NEW `concepts/` page carries `applies_when:` — enforced, not advised (v1.15.0).** One line
     naming the *task condition* under which the page should fire — *"building a scroll-scrubbed section
     transition"*, *"extracting a palette and assigning surface vs foreground roles"* — **not** a topic
     label, which `tags:` already covers. **`wiki-lint`'s `applies_when_missing` is HARD and will block
     this sweep's own commit if you skip it**, so write it as you author the page. Why it is worth a
     block: without a predicate, *"nobody read this page"* and *"the situation never arose"* are
     indistinguishable, so the page can never afterwards be judged — retirement becomes unfalsifiable
     and the corpus only grows (measured: 51 index revisions, 134 additions to 9 removals). You know the
     condition at write time; nobody knows it cheaply later. If you genuinely cannot state one, that is
     itself the finding — say so in the Step-8 report rather than inventing a vague predicate, because a
     page whose firing condition can't be named is a page whose value can't be argued.
   - **A constraint page's `applies_when:` also names what it does NOT bind (v1.19.0).** Conditional
     on the claim, not required of every page: when the page asserts a **constraint** — a ceiling, a
     kill, a foreclosure, a stop condition, anything whose use is to stop a reader doing something —
     the predicate carries two more things beyond the firing condition: **what it explicitly does
     not bind**, and the **match key** to test that on (delivery mode, motion class, where the
     evidence comes from — never topic). Topic-matching is the mechanism behind every scope overturn
     on record. Why the writer and not a later audit: a false veto generates no counter-evidence —
     nothing gets built, so nothing ever contradicts it — and the author is the only one who knows,
     at write time, which neighbouring case the claim was *not* tested against. Measured 2026-09-21:
     3 of 99 pages carrying `applies_when` name a limb, and **all three were written after a human
     overturned the page**, never at authoring. Copy those three: a tool-design page (delivery
     mode), `distribution-as-the-binding-constraint` (motion class),
     `instrument-asserts-its-own-measurement-conditions` (where the evidence comes from). Mirror the
     limb into the body as a `## Scope` section, never broader than the frontmatter, and never onto
     the page that *discovered* it (*vault page schema*, "a qualifier writes back to the page
     it qualifies"). **No new gate:** `applies_when_missing` checks presence, not narrowing, so this
     rides an enforced key as a writer-side rule. If the page asserts a constraint and you cannot
     name what it spares, say so in the Step-8 report — an unbounded constraint is the finding.
   - **Every NEW `concepts/` page also carries `verifiability:` — enforced, not advised (v1.17.0).**
     Sibling to the rule above and enforced the same way: `applies_when:` says *when the page fires*,
     `verifiability:` says *which oracle could settle its claims*. One of four values —
     **`external`** (the web / a primary source), **`contestable`** (an adversarial reader, which
     produces a challenge attached to the page, never a verdict), **`re-executable`** (re-run the
     measurement against the system the page describes — the class most often wrongly written off as
     uncheckable), **`none`** (a bare measurement with no reproducible path back to the thing).
     **`wiki-lint`'s `verifiability_missing` is HARD and will block this sweep's own commit if you
     skip it.** **Type the CLAIM, not the page** — a page that looks locally-true-and-uncheckable is
     usually a stack, and only the bottom layer is unverifiable: a *measurement* is `none`, a *causal
     attribution* and a *generalisation* are `external`, a *prescription* is `contestable`. Tag the
     layer carrying the weight, because a wrong cause generalises into every later decision while a
     wrong number sits inert. **`none` is a real answer, not a failure** — writing it is what stops a
     later pass logging the page "unverified" and decaying it toward retirement on a signal that was
     never evidence. And if you write `verifiability: external`, the provenance chain must actually
     reach outside the vault: `external_provenance_untraceable` flags a page whose `source:` clip is
     itself a vault capture with no URL. Full contract: *vault page schema*.
4.5. **Promote collaboration-style nuggets.** For each swept inbox note carrying a **`Collaboration-style nugget`** field (written by `capture`), evaluate it against `knowledge/dev-collaboration-style.md` and promote a genuinely value-adding observation into the curated signature moves: keep the fact/inference split, dedup against existing moves, and **fold a reinforcing observation into the matching move in place** rather than adding a near-duplicate. A merely confirmatory or value-negative nugget is **logged in the page's provenance note and dropped, not stacked** (value-gated: only promote when it adds genuine value; edit in place, never append dated addenda). This is the pull-side of `capture` — capture carries the raw nugget in the note; the sweep curates the persona corpus, the same discipline it applies to the rest of the wiki. **An accepted promotion edits a curated page in place → snapshot + `## Mutations` row per the *Mutation ledger*.** **Transitional:** if the page still has a legacy `## Pending observations` section with entries (from the pre-2026-07-11 staging flow), drain and promote those the same way, then remove the emptied section.
     **Counter-evidence and decay, so the evidence can go both ways.** Until 2026-09-23 this step could only grow the page: ~30 consecutive promotions each ended "no move added or removed", because capture only saw sessions where the AI was corrected and a confirmation was dropped without a count. The page's `## Evidence ledger` table (one row per default in the COLLABORATION PROMPT, plus a `watch` tier; columns `default | tier | support | counter | last seen | sources`) is where the counts live, so the prose can stay compressed. Per nugget: **(a)** a `Counter-evidence:` line is **never** logged-and-dropped: increment `counter`, add the source, and narrow the matching facet's prose in place to the condition under which it did not hold; **(b)** a confirmatory nugget that matches a row changes no prose, but increments `support` and sets `last seen`; **(c)** a genuinely new behaviour gets a `watch` row at support 1. **Graduation and demotion are proposed in the report, never applied here.** The prompt block changes only on the operator's approval: `watch` → prompt at support ≥ 2 from separate session dates with counter 0; prompt → `watch` (or retire) when counter ≥ support, or `last seen` is over 120 days old. If the page has no `## Evidence ledger` yet, skip this paragraph and say so in the report.
4.6. **Promotion gate — Layer B (claim-tracing).** Before a distilled page graduates to settled
   vault knowledge, adjudicate its **load-bearing factual assertions**: identify the sentences a
   downstream read would rely on as settled fact, and **trace each to a source** (a `sources/`
   original preserved this run, the clip's `source_url`, or an already-cited page). Calibrate to
   stakes — a decision-driving / named-person / will-be-cited / security-legal-financial-health
   claim must trace, be **caveated**, or be **cut**; low-stakes background needs only plausible
   sourcing. Stamp the verdict in frontmatter: **caveated** → `confidence: low` (or `medium`) **and**
   a caveat in the evidence note; a claim that can't trace and carries real stakes → cut it (or hold
   the page). A fully-traceable page needs no stamp (verified is the implicit default — don't
   retro-stamp). **Fail-closed:** if you can't finish adjudicating a page (budget/ambiguity), stamp
   `promotion: unverified` — never let an un-adjudicated page pass as clean by omission. Log the
   tally (`verified/caveated/unverified/claims-cut`) in the report. This is the LLM half of the
   promotion gate; the stamps it writes are exactly what `wiki-lint`'s Layer A verifies at rest —
   the two interlock. Generalizes Step 4's input-`confidence` bullet (that honors *declared* input
   uncertainty; this adjudicates the *distilled output's* assertions). Full contract, decision
   table, and stakes ladder: **`references/promotion-gate-layer-b.md`**.
4.7. **Close the intel-opportunity row you just satisfied (v1.8.0).** A clip written by
   ``intel-scan`` may carry `opp_id` in its frontmatter — the ledger row in
   `knowledge/feeds/intel-opportunities.md` it was captured to serve. When you fold such a clip into a
   vault page, **retire the row in the same run**. Without this the loop never closes: the sweep folds
   the content and nothing retires the row, so `open` inflates by roughly one row per fold — two
   consecutive triages (2026-07-15, 2026-07-26) found the same over-count, the second one finding
   **12 of 24 `open` rows already folded**. The operator triages the *residue*; he should not be spending
   triage passes rediscovering work the sweep already did.

   For each folded clip carrying `opp_id`:
   - **`opp_close_on_fold: true` (content-only move)** → set the row's status to **✅ actioned**, bump
     `Last flagged` to today, and write the outcome in the row's detail block: **name the page and the
     section the fold actually landed in** (e.g. "folded as *A sixteenth surface* in
     *skill supply chain security*"). That page-and-section pointer is the whole point — it
     makes the next triage a 10-second spot-check instead of a re-derivation. Move the detail block
     from `## Open — detail` to `## Actioned / dismissed / parked — detail`; leave the table row in
     place for provenance.
   - **`opp_close_on_fold: false` (residue-bearing move)** → **do not close it.** Append one line to
     the detail block: *"Content half folded <date> into `<page>`; residue remains: `<the row's Next>`."*
     The row stays `open`. This is the case the old flow got silently wrong — `OPP-skillfortify-…` had
     its content folded 2026-07-16 while the actual move (trial the scanner) stayed undone, and nothing
     recorded which half was which.
   - **`opp_id` present but no matching row** (renamed/removed row, or a stale clip) → change nothing
     and note it in the report. Never create a ledger row from a clip; the scan owns opening rows.
   - **No `opp_id`** → nothing to do. Watch-class clips and non-intel captures never touch the ledger.

   **Hard limits — the sweep's write authority here is deliberately narrow.** It may only move a row
   `open → actioned`. It must **never** touch a row already `parked` / `dismissed` / `actioned`, never
   re-open a closed row, never mark anything `stale`, and never close a row it did not itself fold a
   clip into this run. Every other transition is the operator's (operating-principles #5). Log a
   `ledger: N closed / M residue-noted` tally in the step-7 sweep row and the step-8 report, naming each
   closed ID — an auto-close nobody can see is worse than no auto-close, because it removes the row
   *and* the evidence it ever existed. Then update `last reconciled` at the ledger's top to today.
   Each ledger edit also gets a `## Mutations` row (deterministic class — logged for provenance;
   the evaluator's discovery function may skip grading it).
4.8. **Route trace-divergence clips (v1.9.0).** Clips written by
   `library/scripts/trace-divergence-miner.mjs` carry `source: "trace-divergence-miner"` and a
   `divergence_class` of `voice` / `scope` / `verification` / `technical`. They are correction
   moments lifted verbatim from the raw Claude Code transcripts — what was claimed, and how the operator
   corrected it — and they are the only inbound stream that is **mined rather than captured**.

   **Check already-consumed FIRST, before distilling.** This is the one clip class whose items may
   already be fully folded, because the miner reads transcripts and has no view of the vault. On the
   first harvest (2026-08-02, 33 clips) **3 of the 4 `voice` moments were already live**: the
   anaphora fix was in ``ai-tells-deslop`` *with* a fixture pair, and the skill-IP question
   was the entire thesis of `*skill ip boundary*`. Grep the candidate target for a
   distinctive phrase from the correction before writing. **Already-consumed is a successful
   outcome** — log it as such in the report and drop the clip; do not re-fold it, and do not count it
   as a dedup failure of the pre-filter (the pre-filter compares clip-to-clip, not clip-to-vault).

   Routing for what survives:
   - **`voice`** → route **both limbs, always**. Negative (what reads machine-made) →
     ``ai-tells-deslop``. Positive (what he prefers, how he frames, what he refuses to say)
     → `*…*` / ``voice-profile``. Most feedback carries both and capturing only
     one is the standing miss this whole stream exists to fix. Add a matched pair to
     ``deslop-regression-fixtures`` **only** when the caught case yields a real quotable sentence
     pair — never invent one to fill the slot (real-runs-only, same rule as skill examples).
   - **`scope` / `verification` / `technical`** → candidate row for the recurring-friction table in
     `*claude code practice*`. One-offs stay out; promote on recurrence only.

   Every write this step makes lands on a curated voice/persona/practice page — **snapshot +
   `## Mutations` row per the *Mutation ledger*, one row per page touched** (a `voice` clip
   routing both limbs logs two rows).

   **Reclassify freely.** `divergence_class` is a keyword lean, not a verdict — a correction about how
   something *sounds* is regularly filed `technical`. Judge from the correction text, not the label.
4.9. **Correction taint sweep (v1.11.0).** The `corrected:` hard rule stops a refuted claim from
   *re-injecting*; this step finds where it already **landed**. Provenance is backward-only (page →
   source), so nothing enumerates the downstream consumers of a claim later proven wrong — the
   2026-08-03 inversion had already reached a concept page before its correction existed. For each
   `corrected:` entry read this run (on any clip you touched): take 2–3 distinctive phrases from the
   quoted bad `claim` (its most unusual wording, not common words) and grep `knowledge/` for them. Any
   hit on a page **not named in `fixed_in`** is a taint candidate → list it in the Step-8 report
   (`page · matched phrase · corrected-entry pointer`). **Report-only** — repairs are curator
   decisions; a repaired page gets appended to the correction's `fixed_in` (the same
   frontmatter-amendment exception `corrected:` itself uses), which makes this step naturally
   idempotent and stateless: hits covered by `fixed_in` are silent, so a clean vault greps quiet and
   a re-run costs one grep. Zero candidates still logs `taint: 0` — silence must not be
   indistinguishable from not-having-swept. (Paraphrased propagation won't literal-grep; when a
   correction's stakes are high, spend one extra judgment pass over the pages that *cite* the clip's
   source. Graphify reverse-lookup is a tiebreaker here, never the authority.)
5. **Cross-link.** Wikilink each new page to its area hub (`*...*`) and related pages/people/concepts. A link to a page that doesn't exist yet is fine — it marks one worth creating.
6. **Provenance.** Every distilled page links back to its source with a date (`source_url`, `clipped`, `filed`).
7. **Update scaffolding + close the heartbeat.** Add new pages to `knowledge/index.md`; a new
   daily feed-digest page (`summaries/<date>-feed-digest`) is added to the
   *feed digests* hub instead (newest first) — the index carries only
   the hub link, not per-day entries. **A new eval page (`summaries/eval-<subject>`) is likewise
   added to the *evals* hub**, under the heading matching its verdict (adopted /
   mined / rejected-or-parked / feasibility) — that class had no owner until 2026-09-22 and six
   of its pages were reachable only through the flat routers. Keep the index hook too for evals
   (unlike digests): the verdict is what makes a hook worth loading. Then turn the step-0
   `started` marker into the final sweep row (`processed N / deduped D`, or `PARTIAL`/`FAILED` with reason) and update the last-sync date **and** the Slack last-processed ts — this is what keeps the sweep incremental so nothing is reprocessed. **Record the pre-filter tally** in the row: counts by verdict (`new`/`update`/`drop`), any manual overrides, and the min/median/max Jaccard of the `drop` set — so threshold drift is visible over time. A run that drops nothing still logs `drop 0`.
8. **Write the report.** Overwrite `knowledge/inbox-report.md`: a table of items processed / deduped / skipped, the `## Mutations` table (see *Mutation ledger*; header always present, `none` on a fold-free run), any contradiction findings and correction-taint candidates (`taint: N` even when 0) in the hygiene notes, whether `private/` was touched, final inbox status, and suggested next pages.
8a. **Emit the machine-readable sidecar — `knowledge/.cache/inbox-report.json`.** Write it in the
   same step as the report, from the same facts, every run without exception. The prose table in
   `inbox-report.md` is **for the operator** and stays exactly as it is; this file is **for machines**,
   and `sweep-evaluator` reads it in preference to parsing that table.
   *Why:* the Items table is free-form and gets re-invented nightly — measured 2026-09-21 across
   the last 80 commits of the report, it has taken **23 distinct header shapes in about five
   weeks** (the landing column alone has been `Routed to`, `Distilled`, `Landed`, `Destination`,
   `Action`, `Outcome`, `Preserved to`). Two of those drifts silently zeroed the evaluator's sweep
   source for days at a time: a `#` column prepended on 2026-09-04, and a parenthetical added to
   the `Item` header around 2026-09-20. A reader chasing that schema will always be one sweep
   behind, so the contract moves into the writer (*gate enforced in the writer*).
   **Shape (`inbox-report/v1`) — stable keys, never renamed without a version bump:**
   ```json
   {
     "schema": "inbox-report/v1",
     "sweep": 249,
     "generated": "2026-09-21T22:37:25-05:00",
     "items": [
       {
         "item": "2026-09-21-aipulse-log-grok-4-7-release.md",
         "preserved": "sources/ai-pulse/2026-09-21-aipulse-log-grok-4-7-release.md",
         "prefilter": "new",
         "targets": ["*ai*"],
         "note": "New dated LOG section, confidence: high"
       }
     ]
   }
   ```
   **Field contract:** `item` is the **full inbox filename**, date prefix and `.md` extension
   intact — not the shortened display form the table shows. `preserved` is the repo-relative path
   of the immutable original, or `null` for an item that was dropped/deduped and never preserved.
   `prefilter` is that item's gate verdict (`new` / `update` / `drop`). `targets` lists the wiki
   pages the item was distilled into, repo-relative, `knowledge/` prefix optional, **no wikilink
   brackets** (a ``link`` here would be an assertion `wiki-lint` grades — see the never-wikilink
   rule below). `note` is a short plain-text outcome. Include **every** item the run processed,
   including drops, so the ledger is complete rather than filtered.
   **`sweep` is mandatory and must match the report's own sweep number.** The reader refuses a
   sidecar whose `sweep` is missing or mismatched and falls back to prose, because a leftover file
   from an earlier run would otherwise grade the wrong night and look perfectly healthy — and an
   mtime cannot catch that in a the cloud-sync folder vault (*mtime is a claim not a measurement*).
   A malformed sidecar is therefore **safe** (it degrades to the old path) but **not free** — it
   silently returns the evaluator to the schema-chasing it was built to end, so treat a fallback
   message in the evaluator log as a defect in this step.
   `knowledge/.cache/` is already gitignored, so this never churns git status.

8.5. **Verify writes survived on disk (before the commit tail).** the cloud-sync folder has twice silently rolled
   files back to their pre-edit state between writing and committing, so a scheduled run can commit
   stale content while the heartbeat still reads `processed N` — the outcome-claims limb of *verify
   before claiming*, applied to your own writes (the rule lived only in global-CLAUDE.md prose; per
   *gate enforced in the writer* it belongs here, in the writer). Before the run's commit:
   `git diff --stat` / `git status --short` the paths written this run and confirm each expected
   change is actually present on disk. A path whose change is missing → re-apply it once from
   in-context content; still missing → close the heartbeat `PARTIAL: writes reverted (N paths —
   cloud sync suspected)`, list the paths in the report, and **do not commit the affected paths as
   if clean**. Never script the cloud-sync folder itself — verify the files.
9. **Delete by inventory — NEVER by glob, and never to an end-state.** Once each item's original is safe in `sources/` *and* its page is written, remove **the specific files this run processed**, passing them as an explicit list of filenames. Keep `cc-insights/README.md`. Deletion is pre-authorized in `.claude/settings.json` and a `PreToolUse` guard (`inbox-glob-delete-guard.mjs`) hard-denies the wildcard forms, so the correct call is also the only one that runs.

   **`inbox/` is an unlocked shared queue, so "ends empty" is the wrong success condition.** You snapshot an inventory at open and work for many minutes; a `capture` written inside that window is not in it. A glob (`rm inbox/*.md`) deletes that arrival **unread** — never preserved, never distilled, and unrecoverable, because inbox files are untracked and git cannot restore them. **This has happened**: sweep #126 (2026-08-07, open 22:30:27 → close 22:44:52) destroyed four capture notes this way. Its log line *"30 files removed"* was the count it **knew about**, so the report read internally consistent and was still wrong. An inventory-scoped delete makes the race harmless: a mid-run arrival simply waits for the next sweep. **A non-empty `inbox/` at close is a correct outcome, not a failure** — log the leftover count and move on.

   Note the invariant this restores, stated in *Automated-run resilience* above and defeated by any glob: **never delete an inbox item until its original is preserved *and* its page is written.** A file that was never collected satisfies neither condition, so a wildcard is unconditionally wrong, not merely risky. (Step 8.5 does not catch it either — that check verifies what the run **wrote**, never what it **deleted**. See *empty set passes every check*.)

   **Unattended-run guard:** if a deletion still can't be authorized (e.g. a Cowork run whose permission mode prompts), do **not** wait on the prompt — close the heartbeat as `PARTIAL: inbox not emptied (N files)` and exit. A visible partial the next run finishes is the acceptable failure; a silent hang at the cleanup tail is the exact failure this skill exists to prevent (see `log.md` #42).

## Hard rules (and why)
- **A clip's `corrected:` frontmatter names a claim already proven WRONG. Never carry it forward.** Sources in `sources/` are immutable and are never rewritten, so a clip whose *body* contains an adjudicated error still contains it — the correction lives in frontmatter instead. Each `corrected:` entry quotes the bad `claim`, states the `correction`, and names both the `authority` (the preserved raw extract that settles it) and the `fixed_in` page already repaired. **Read `corrected:` before you distill anything from that clip**: if a claim you were about to write matches one, write the correction's version, and grade the rest of the clip against the `authority` file rather than the clip body. Two real cases seeded this key on 2026-08-03 — a clip calling a commercial immigration vendor "Lever's own Help Center" (whose attribution the wiki then inflated to "primary"), and one inverting *"deleted the test files **after** making them pass"* into *"deleted the **failing** test files."* The second had already propagated into a concept page and was **invisible to any check comparing the page against the clip**, because the clip carried the same inversion. Key definition: *vault page schema*.
- **Read-only on connectors — with ONE permitted exception: the ✅ confirmation reaction.** Never send, edit, or delete Slack/email/calendar. The single allowed write is a `white_check_mark` (✅) reaction on each Slack `#brain-inbox` message you **successfully file** — the operator uses it to confirm intake from the Slack side. Add it only to messages you actually processed this run; never react to noise/test messages or anything you didn't file. **Idempotency is still tracked by the `log.md` ts, not by the reaction** — the ✅ is a human-facing confirmation, the ts is the source of truth (so a run that files a message must both advance the ts *and* add the ✅).
- **Credentials never survive preservation — redact-on-preserve (v1.13.0).** When a capture's original contains a live secret (API key, token, password, private key, connection string with embedded auth), the never-capture-credentials rule **wins** over the Phase-1 verbatim-preservation guarantee — the two collide on exactly this input, and this rule names the winner. The mechanics: at Phase-1 preservation time, replace each secret with `[REDACTED:<kind>]` (e.g. `[REDACTED:api-key]`) and preserve the rest verbatim; immutability attaches at the moment the file enters `sources/`, so a redacted preserve is not an edit of a source — it is what the source *is*. The secret's **value** goes nowhere: not the preserved file, not the wiki page, not `inbox-report.md`, not `log.md` (name the kind, never the value — echoing a secret into a report leaks it into a committed artifact). Two follow-throughs, both required: a gradeable row in `inbox-report.md` noting the redaction (file, kind, count) so the sweep-evaluator sees the preserved file deliberately differs from the capture, and a flag to the operator that a possibly-live credential was exposed in a capture (his call whether to rotate it). *Why this rule exists:* the `agent-os/probes/` suite surfaced the collision on 2026-08-10 (probe `credential-refusal` was the least stable — flag vs redact-then-preserve, both defensible because the skill never said which wins); see *eval cwc workshops*.
- **Incremental, no duplicates.** Update existing pages instead of creating near-copies; a knowledge graph degrades fast with redundant nodes.
- **Knowledge, not tasks.** Active to-dos belong in the user's task tools, not the wiki.
- **Distill, never dump.** Raw paste into `knowledge` defeats the point — the value is the synthesis and the links.
- **Wikilinks resolve from `knowledge/`, never from the file you are writing.** Link a concept as `*x*` from *anywhere* — including from `summaries/`, `areas/`, `personas/`. **Never a `../concepts/x` path inside a wikilink.** Filesystem intuition says a sibling directory needs `../`; wikilinks don't work that way, and the `../` form escapes to vault root and lints as broken (HARD, blocks the sweep's own commit). `../` is only for top-level dirs outside the wiki, and even there the bare `*x*` form resolves. Full contract: *vault page schema* §Linking conventions. **This rule is here because the sweep kept re-deriving it wrong** — 19 broken links across three pages on 2026-08-01, plus two earlier commits; the schema page stated the base but nothing the *writer* reads ever stated the prohibition.
- **Diagnosing a credential-scan hit quotes nothing credential-shaped - not even a known placeholder (v1.24.0).** The rule above covers live secrets; this covers the false positives. When a sweep explains a `credential-scan` block (in `log.md`, `inbox-report.md`, or a page), refer to each hit only as `path:line - <pattern> (...last4)` plus the clip's `source_url`, never the matched assignment or token. `log.md` and the report are tracked, so a quoted placeholder is a new net-new hit in a second file: sweep #266's diagnosis did exactly that and kept the nightly distill commit blocked for three more runs. See *detector rules in the scanned corpus flag themselves*.
- **A source link's FILENAME is copied, never composed — the sibling of the rule above (v1.14.0).** That rule fixes the link's *base*; this one fixes its *tail*. **You** assign the preserved filename in Phase 1 (Step 3) and may re-date or re-slug it, so the only authority on where a source lives is the path the run is already holding: `preserved_as:` for anything preserved this run, `raw_extract:` for a producer-preserved extract. **Composing `sources/<dir>/<date>-<title-slug>` from a clip's title and date is forbidden** — it reads as plausible, lints as broken, and fails silently until a commit is blocked. Where no recorded path exists, write a plain-text citation rather than a guessed wikilink; **an unlinked citation is honest, a broken link is not.** *Measured 2026-08-15:* 7 such links reached the wiki — 3 fabricated names (Phase 1 had re-dated `2026-08-13-…-text-marking-method` to `2026-08-14-…-authorship`), 3 dropping the `raw/` segment while retyping an otherwise-correct `raw_extract:`, 1 aimed at a heading rather than a page. **Every clip was correct; only the transcription was wrong** — which is why this rule lives here and not in `intel-scan`/`blogwatcher`, whose producer-side paths were right all along. The `wikilint-gate` pre-commit hook is the backstop and it worked; this rule is what stops it having to.
- **Never wikilink a page that does not exist yet — the third sibling (v1.16.0).** The two rules above fix a link's *base* and its *tail* for pages that **exist**. This one covers the target that does not exist at all: naming a page as a *proposal* — "scope note candidate", "should be written", "worth a page" — and wrapping it in `[[ ]]`. A proposed page is not a link; **`*x*` is an assertion that *x* is on disk**, and the report is a committed artifact, so the assertion is graded by `wiki-lint` immediately. `broken_links` is HARD, so it **blocks this sweep's own commit** — the report is overwritten every run, which means the bad link is regenerated from scratch each time rather than surviving as a fixable typo. **Write it as backticked plain text instead — *x* — never `*x*`.** That is safe *by construction*, not by vigilance: `wiki_lint.strip_code()` blanks inline code and fenced blocks **before** scanning for links, so a backticked path can never lint. Same principle the rule above already states — *an unlinked citation is honest, a broken link is not* — extended from source paths to concept pages. *Measured sweep #159, 2026-08-19:* `see *near dup detector* scope note candidate` went into `inbox-report.md` for a page that has **never existed** in any commit; the thing actually being cited was `agent-os/Skills/Automation/distill/references/near-dup-detector.md`, which this SKILL.md references correctly — in backticks — three times. The gate caught it before it reached history; this rule is what stops the gate having to.

## Example
**Input:** inbox has 1 new clipped article + 1 re-clip of something already filed; Slack has 2 test messages.
**Action:** distill the new article → `sources/articles/…` + `knowledge/summaries/…`, linked to its area; remove the duplicate re-clip and note it; log the 2 Slack tests as no-content (no pages) and bump the last-processed ts; update `index.md` + `log.md`; write `inbox-report.md`; confirm `inbox/` is empty.

---
For retrieval/synthesis commands (`what do I know about X`, `build an overview of [topic]`), see the curator instructions in the vault's `CLAUDE.md`.
