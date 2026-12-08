---
name: wiki-lint
provenance: authored
description: Deterministic standing-stock hygiene for the Second Brain vault — broken wikilinks, orphan/unreachable pages, index drift, frontmatter-schema violations, and drift across the four mirror pairs (index↔files, MEMORY.md↔memory, source-skills↔compiled-skills, promotion-candidates↔CLAUDE.md). Use when the user says "lint the wiki", "check the vault", "find broken links", "what's rotting", "reconcile the mirrors", or wants vault integrity checked. Report-only by default; fixes are curator decisions. The standing-stock counterpart to distill's inbound-flow hygiene.
version: 1.11.0
category: Automation
type: automation
tags: [maintenance, vault, integrity, drift, lint]
status: active
tools: [Read, Bash, Grep]
hitl_gate: none
unattended: allowed
composes_with: [distill, skill-pipeline-sync, intent-scout, intel-scan]
filed: 2026-07-02
last_updated: 2026-09-21
---

<!-- Changelog
  Started 2026-09-21. Versions before 1.10.0 are narrated inline in the prose below, dated at the
  point each check is described — this block is NOT a complete history and must not be read as one.
  1.11.0 (2026-09-21) - **New check `contested_flag_missing` (SOFT, check 10) + `--emit-contested`.**
    Sibling to check 9 and sharing its marker detection and exclusion set entirely; only the
    assertion differs. 9 asks whether a contradiction was annotated on BOTH pages; 10 asks whether
    the page says so in FRONT MATTER, because a marker in the body protects nothing at decision
    time: both always-on representations of this vault (index.md's router hooks,
    vault-retrieval.mjs's per-hit line) emit ONE LINE per page, so a contested page reads
    identically to a settled one exactly when a decision is made. Measured: positioning-notes
    carried an open contradiction for 32 days and surfaced to every session as "its headline recommendation"; a retrieval probe on the very question it is about returned it unflagged.
    --emit-contested writes knowledge/.cache/contested.json (page -> oldest marker date), which the
    retrieval hook reads to tag a hit [CONTESTED Nd]; regenerated nightly by wiki-lint-weekly.ps1
    from the sweep tail, because a derived flag left to drift decays into a lie. SOFT and NOT
    baselined; backfilled onto the 7 marker-bearing pages, verified firing on all 7 first.
    DOCUMENTED LATE: the check shipped in wiki_lint.py earlier the same day and this SKILL.md never
    mentioned it - caught by skill-pipeline-sync comparing the runtime copy against the source,
    which is the mirror-pair check this skill performs on the vault, applied to itself.
  1.10.0 (2026-09-21) - **New check `contradiction_unreciprocated` (SOFT, check 9).** distill
    Step 4's contradiction branch works; the residual defect is WHERE the marker lands - on the
    page that DISCOVERED the conflict, never on the page it QUALIFIES, which is verbatim
    *vault page schema*'s "a qualifier writes back to the page it qualifies" and the same
    miss `scope_overturn_unrepaired` guards one level up. Measured fixture, 2026-09-21:
    *positioning notes* has said since 2026-08-20 that a G2 finding banked on
    *market research notes* (2026-07-23) contradicts its own headline claim -
    "the two pages have quietly disagreed for a month" - and a month later market-research-notes
    still linked back only as a generic "see also" plus a `Related:` footer. One live pair
    vault-wide; 10 pages carry markers, 7 in scope and 3 correctly excluded as bookkeeping.
    SOFT and deliberately NOT baselined, following external_provenance_untraceable's precedent
    rather than applies_when_missing's: writing the other half of a contradiction is a curation
    judgment, not a mechanical one-right-answer fix, so it fails the HARD set's entry test - and
    baselining the single pair the check exists to raise would silence it on day one. `sig()`
    keys on the PAIR only, excluding the mutable `marker_dated`
    (*signature key must exclude self drifting fields*). Two design decisions were forced
    by measurement, not assumed: blank-line-only block splitting produced 7 findings of which 6
    were manufactured by a bullet run being read as one 3583-char paragraph, and a pair-level
    reciprocity test read a method/lens citation as a second contradiction - both traces are in
    check 9's body. Writer-side half: distill v1.18.0. Ships with 8 matched trip/pass fixtures
    (`tests/test_contradiction_reciprocity.py`) pinning both measurements plus the
    backtick-immunity, resolved-tension and out-of-scope-target silent branches.
-->

# wiki-lint

Inbound-flow hygiene (distill, blogwatcher, retention pruning) keeps the *stream*
clean. This keeps the *standing stock* clean — the vault you've already built. It is the
backing implementation for the `lint the wiki` and (partly) `improve the schema` commands.
Together with **skill-portfolio-review** it forms the self-maintaining hygiene system
documented in `*skill system hygiene*` (wiki-lint = the vault side; skill-portfolio-review = the skill side).

## When to use
- "lint the wiki" · "check the vault" · "find broken links" · "what's rotting"
- "reconcile the mirrors" · before/after a big graph-driven unify or schema change
- On a schedule (weekly) as a standing hygiene routine

## What it checks (all deterministic — no LLM, no network)
1. **Broken wikilinks** — ``target`` resolving to no file. Path-accurate: a *slashed*
   target (`skills/index`) is an explicit path and never falls back to a bare-basename
   match, so a missing path can't be masked by an unrelated `index.md`. Bare slugs
   (``jordan-hand``) resolve Obsidian-style by basename.
2. **Orphans** — `knowledge` pages nothing links to. **Exempt:** walled quarantine namespaces
   (`QUARANTINE_DIRS`, currently `feeds/inferred-intent/`) — those pages are *by design*
   unlinked (intent-scout's directional-falsity wall); never "fix" them by linking to them.
3. **Index drift** — `index.md` links that don't resolve, plus pages **unreachable from
   `index.md`** via the transitive link closure (BFS), so pages surfaced indirectly
   (e.g. via `people/index`) are correctly counted as reachable. Quarantine namespaces exempt.
4. **Frontmatter schema** — content pages missing required keys (`type`). Hub pages
   (`index`, `about-me`, `log`, `tags`, `voice-profile`, `inbox-report`) and `README.md`
   namespace docs are exempt. The human-readable schema contract (canonical type registry,
   optional-key glossary, namespace + linking conventions) is
   `*vault page schema*` — change it and this script's constants together.
5. **Mirror drift** — the four places the same fact lives in two spots and can silently diverge:
   - `knowledge/index.md` ↔ `knowledge/*.md`
   - `memory/MEMORY.md` ↔ `memory/*.md`
   - `agent-os/Skills/*` (source) ↔ `~/.claude/skills/*` (compiled) — catches retired-but-still-compiled and authored-but-never-compiled skills. **Exempt:** a `status: deprecated` skill that some other skill supersedes is intentionally *not* compiled (the compiler retires it; source stays a tombstone) — see *skill system hygiene* §4.
   - CLAUDE.md-promotion candidates flagged in memory but not yet in `~/.claude/CLAUDE.md`
6. **Promotion gate — Layer A** (epistemic integrity, the at-rest half of the promotion gate;
   *ai os vs traditional os* optimization #1). The deterministic checks a script can
   make over already-filed pages; the LLM half — "does each asserted fact trace to a source?" —
   is **Layer B**, at distill time in `distill` Step 4.6, not here:
   - `promotion_confidence_uncaveated` — a page whose frontmatter self-declares `confidence:
     low`/`medium` but whose **body carries no caveat** (evidence-note / "unverified" / "confirm
     before" / "single-source" / ⚠). Catches a low-confidence capture laundered into settled prose.
   - `promotion_unverified` — a page still carrying the fail-closed `promotion: unverified` stamp
     (Layer B skipped or failed on it). Zero today (Layer B not yet shipped) — forward-compatible.
   - `promotion_provenance_missing` — a `type: summary` page with **no** provenance key
     (`source`/`source_url`/`clipped`/`filed`/`provenance`): nothing to trace a claim back to.
7. **Lens-input staleness** (`lens_input_stale`, **SOFT**) — a page whose frontmatter carries
   `lens_input: true` and whose `last_verified:` is more than **30 days** old (or unparseable).
   `*index#intel scan*` rebuilds the operator's priorities from six vault files every run;
   three (*ai*, *projects*, *linkedin*) are rewritten nightly by the sweep and
   can't rot, but *work* and *operating principles* are **hand-maintained and
   nothing writes to them** — they keep steering every scan while going quietly out of date. On
   2026-07-20 both were 18 days stale and *work* still described vault-installer through
   its pre-pivot M365 frame. Opt-in by frontmatter, not a hardcoded path list, so tagging a new
   hand-maintained lens input is all it takes to cover it. Bump `last_verified` when you re-read
   and confirm the page, not on a typo fix.

8. **Intel-opportunity fold drift** (`opp_fold_drift` / `opp_fold_unclassified`, both **SOFT**) —
   the backstop for the scan→fold→close loop (`intel-scan` Stage 4b opens the row and stamps the
   clip; `distill` Step 4.7 closes it when it folds that clip). If a clip ever misses its
   `opp_id` stamp, the sweep folds the content and **nothing retires the row**, so `open` inflates
   by roughly one row per fold — the exact drift two consecutive triages found (2026-07-15, and
   2026-07-26 which found **12 of 24 `open` rows already folded**).
   - `opp_fold_drift` — an `open` row classified `Close-on-fold: true` whose fold has already
     landed on a knowledge page. This one is real drift: the row should be `actioned`.
   - `opp_fold_unclassified` — content landed but the row carries no `Close-on-fold` field, so the
     move type is unknown. Reported separately and **never as a closure call**.

   **Why the classification is load-bearing, not ceremony.** Measured against the real ledger on
   2026-07-26: "a knowledge page back-references OPP-x" has **perfect recall** (12/12 folded rows)
   and **zero precision** (11/11 genuinely-open rows had one too) — because a residue-bearing row's
   *content half* gets folded as well. A back-reference alone would therefore flag every open row,
   including `OPP-skillfortify-…`, whose content folded 2026-07-16 while the actual move (trialling
   the scanner) is still undone. The discriminator lives only in the ledger, in `Close-on-fold`.
   **Bookkeeping surfaces don't count as a fold** (`log.md`, `inbox-report.md`, `index.md`,
   `tags.md`, `feeds/`): they name every id they touch as a run record. Omitting that exclusion made
   three rows read as folded on the first live run when nothing had been. Matched trip/pass
   fixtures — including the silent `false` branch and the log.md-only case — live in
   `tests/test_opp_fold_drift.py`.

   All three promotion-gate checks above are **SOFT** (report-only) at rollout step 1; graduate a check to HARD once its
   false-positive rate is measured against a clean floor. Regression fixtures (matched trip/pass
   pairs) live in `tests/test_promotion_gate_checks.py` — run it after touching the check regexes.

9. **Unreciprocated contradiction markers** (`contradiction_unreciprocated`, **SOFT**) — a
   contradiction marker that names another `knowledge` page which carries **no marker referencing
   back**. `distill` Step 4 already requires surfacing a conflict instead of silently picking a
   winner ("recency is not authority") and it works — 7 in-scope pages carry markers. The residual
   defect is *where* the marker lands: on the page that **discovered** the conflict, never on the
   page it **qualifies**. That is the vault's own scope rule (*vault page schema*, *a
   qualifier writes back to the page it qualifies*) and the same miss `scope_overturn_unrepaired`
   guards one level up, where a limb was filed onto the page that discovered it.
   - **The fixture, measured 2026-09-21:** *positioning notes* has stated since
     **2026-08-20** that a G2 finding banked on *market research notes* (2026-07-23,
     review sites 38% vs. AI chatbots 37%) contradicts its own headline framing — *"the
     two pages have quietly disagreed for a month."* `market-research-notes` links back only as a
     generic "see also" and a `Related:` footer, and a month on still carried no reciprocal
     marker. Output names both pages and the **marker's stamped date**, so age is visible.
   - **Conservative by construction** — a false positive burns a marker nobody should write, and a
     gate that cries wolf gets bypassed by reflex. Only paragraph blocks carrying an **explicit
     marker phrase** are scanned (`⚠ …contradiction`, "contradiction, not resolved", "genuine /
     open contradiction", "flagged, not yet resolved", "contested, not confirmed", "held, not
     resolved") — a passing use of the word, and the *resolution* phrasing "not a contradiction",
     never trip it. Only wikilinks to in-scope `knowledge` **pages** count as the other side
     (`sources/` clips, `output/` artifacts and self-links are skipped), and reciprocation is
     accepted from a wikilink back **or** a bare stem mention inside the target's own marker block.
     Code is stripped first, so a marker quoted in backticks is immune *by construction*
     (*detector rules in the scanned corpus flag themselves*).
   - **Block granularity is load-bearing, measured not assumed.** Splitting on blank lines alone is
     wrong: a vault entry is a bullet and a run of bullets has no blank line between them, so one
     4-line / 3583-char "paragraph" in *ai* handed a single marker every wikilink in its
     three unrelated siblings — **7 findings on the first run, 6 of them manufactured that way**.
     Blocks now break at any block-level element (list item, heading, blockquote line).
   - **Excluded surfaces**, same reason `OPP_BOOKKEEPING` exists: `log.md`, `inbox-report.md`,
     `tags.md`, `index.md` **and every `*/index.md` router**, `feeds/` ledgers, and
     `summaries/*-feed-digest.md`. Those *name* every contradiction a run touched as a run record
     or a one-line hook; none is the page a qualifier should write back to. Three of the ten
     marker-bearing pages in the vault fall in this set (`log.md`, `feeds/intel-opportunities.md`,
     *2026 08 30 feed digest*), so the exclusion is doing real work rather than
     passing vacuously (*empty set passes every check*).
   - **What it cannot prove, stated not hidden.** (a) *Presence, not sameness* — the two markers
     may describe different disputes; settling that needs a paired contradiction id, a schema
     change deliberately not built (*price the measurement before building it*).
     (b) *Page-level exemption* — a marker block cites pages for two jobs, the other side of the
     conflict and the **method/lens** being applied, and nothing deterministic separates them.
     Measured: *ai search geo* reciprocates properly with *linkedin*, then a
     later block says filing a third study on that axis "would be the
     *proxy signal collapses the two states* error" — a pattern citation a pair-level
     check read as a second, unreciprocated contradiction. So if **any** page a page's markers name
     reciprocates, the page is quiet. The cost: a page carrying two contradictions, one
     reciprocated and one not, hides the second. That is the deliberate direction to err.
   - **Writer-side half:** `distill` v1.18.0, which requires the marker on both pages with both
     provenances and dates, and routes each write through the mutation ledger. Shipped together,
     for the reason the HARD set's notes give — a detector can see a one-sided marker but can never
     author the other half (*gate enforced in the writer*). Matched trip/pass
     fixtures — including every silent branch — live in `tests/test_contradiction_reciprocity.py`;
     run it after touching the marker regex, the block splitter or the exclusion set.
10. **Contested pages with no `contested:` front matter** (`contested_flag_missing`, **SOFT**) — a
   page whose body carries an open contradiction marker but whose front matter does not say so.
   Shares check 9's marker detection and exclusion set entirely; only the assertion differs.
   - **Why a derived flag is worth a check.** A marker in the *body* protects nothing at decision
     time. Both always-on representations of this vault emit **one line per page** — `index.md`'s
     router hooks and `vault-retrieval.mjs`'s `- <path> - <heading>` — so a page whose central
     claim is contested reads *identically* to a settled one at the moment a decision is made.
     Measured 2026-09-21: *positioning notes* had carried an open contradiction
     for 32 days and still surfaced to every session as *"its headline recommendation"*; a
     retrieval probe on the exact question that contradiction is about returned it unflagged, and
     returns it tagged `[CONTESTED 72d]` after the repair. This is
     *vault page schema*'s *a retrieved page's SCOPE is the part retrieval hides*,
     applied to contestedness rather than scope.
   - **The channel, not just the check.** `--emit-contested <path>` writes
     `knowledge/.cache/contested.json` (page → oldest open marker date), which the retrieval hook
     reads to tag a surfaced page. Regenerated nightly by `wiki-lint-weekly.ps1`, which the
     inbox-sweep tail invokes — **on the same cadence the markers change, or the flag decays into
     a lie** and a flag that cries wolf gets ignored by reflex. The hook reads that **one cached
     file, never per-hit front matter**: `MAX_HITS` the cloud-sync folder cold reads at ~2s each
     (*cloud-sync cold read io tax*) could exceed its 8s timeout, which discards the
     entire hook output. Absent, stale or corrupt cache → silently no flags.
   - **SOFT, and not baselined.** The flag is *derived* state, so a lag is a stale artefact rather
     than referential drift and must never block the sweep's own commit. Backfilled onto the 7
     marker-bearing pages on rollout, so it reports 0 today — which per
     *prove the check fires before trusting a zero* is a ratchet holding, not proof of
     correctness; it was verified firing on all 7 before the backfill.
   - **Writer-side half:** `distill` v1.20.0, which stamps `contested:` when a marker is written
     and clears it when the last marker on a page resolves.

## Run
```
py "agent-os/Skills/Automation/wiki-lint/scripts/wiki_lint.py"          # human report
py "agent-os/Skills/Automation/wiki-lint/scripts/wiki_lint.py" --json   # machine-readable
```
Flags: `--vault PATH`, `--skills-compiled PATH`, `--memory PATH`.
Exit code = number of problem categories that fired (0 = clean). Windows: use `py`, not `python`.

## Operating rule — report, don't auto-fix
This skill **reports**; it does not rewrite the vault. Fixes are curator judgment calls
(create a missing page vs. rewrite the link; exempt a hub vs. add frontmatter). Triage the
report, decide per finding, then edit. The one safe bulk action is deleting a memory line
whose file is gone. Cross-namespace pointers to non-`.md` assets (`.ps1`, `.html`, raw dirs)
show as broken because wikilinks assume `.md` — prefer a real markdown link there.

## Active drift PREVENTION — the pre-commit gate
The checks above run nightly and **report**. `scripts/wikilint_gate.py` is the flip side:
it **prevents** net-new drift from being committed, installed as a git `pre-commit` hook
(`.githooks/pre-commit`, wired via `git config core.hooksPath .githooks` — versioned, so one
command reinstalls it on any device). It wraps `wiki_lint.py --json` (single source of truth
for the checks) and adds a **ratchet baseline + hard/soft severity split**:
- **HARD → blocks the commit** (referential integrity, ~never intentional): `broken_links`,
  `index_unresolved`, all three `mirror_*` checks, `applies_when_missing`, and
  `scope_overturn_unrepaired`.
- **`scope_overturn_unrepaired` (HARD from 2026-08-17, deliberately NOT baselined).** Reads
  `agent-os/telemetry/citations.jsonl` and blocks when a `concepts/` page a human overturned on
  **class `scope`** still carries no `applies_when`. Closes the second open loop in the same family
  as the fold seam: the ledger's `repair:` field named what must change on the page and **nothing
  read it**, so repairs ran by hand — measured 1 of 2 on 2026-08-17, three days stale. Un-baselined
  because a page here has been *measured* wrong by a human at the point of use, which is the
  scarcest signal the vault collects; volume is self-limiting (5 overturns in the ledger's first
  3 days), so it can't mass-block. **Known limit, stated not hidden:** it proves *presence*, not
  *narrowing* — same trade the admission gate accepts. Tightening it needs a `repaired` event
  appended to the ledger (append-only by design, so a confirmation must be a new record); designed,
  deliberately not built — see *price the measurement before building it*.
- **SOFT → warns, never blocks** (legitimately transient across a multi-commit edit, or a pending
  human judgment call rather than a mechanical mismatch): `orphans`, `unreachable_from_index`,
  `fm_missing`, the promotion-gate Layer A trio (`promotion_confidence_uncaveated`,
  `promotion_unverified`, `promotion_provenance_missing`), `external_provenance_untraceable`, the
  ledger-hygiene advisories (`opp_fold_drift`, `opp_fold_unclassified`), `mirror_promotion`, and
  `contradiction_unreciprocated`.
- **`contradiction_unreciprocated` (SOFT from 2026-09-21, deliberately NOT baselined).** It follows
  `external_provenance_untraceable`'s precedent, **not** `applies_when_missing`'s: that one
  grandfathers 47 pages because a bulk HARD check would block every commit on day one; this one
  returns exactly **one** live pair — the measured fixture — and baselining it would silence the
  only signal the check exists to raise, the same trap the `lens_input_stale` note below records.
  It stays SOFT rather than HARD because it fails the HARD set's entry test: writing the other half
  of a contradiction requires judging what the qualified page's claim actually is, which is a
  curation call, not a one-right-answer mechanical fix. `sig()` keys on the **pair** only —
  `marker_dated` is mutable and belongs nowhere near the key.
- **Ratchet baseline** (`gate-baseline.json`): the gate blocks only on HARD issues **not** in
  the baseline, so pre-existing drift can't block unrelated commits. The baseline only shrinks
  — a fixed issue drops out on `--update-baseline` and re-fires as net-new if it returns.
- **Baseline signatures must be page-stable** (`sig()`). A signature that embeds a *mutable*
  field lets an issue erase itself by worsening: measured 2026-08-21, `lens_input_stale` had no
  dedicated `sig()` case, so it fell through to the generic join-all-values fallback, and
  *operating principles* appeared in the gate's "baselined issue now fixed" list
  while being **six days more stale** than when it was baselined (44d → 50d). `--update-baseline`
  would then have accepted the staler reading as the new normal. Fixed by keying on `page` alone,
  like `fm_missing` and `verifiability_missing` already did. Note the baseline suppresses **SOFT**
  issues too, so the orphaned old-format entry was *removed* rather than migrated — baselining a
  staleness check silences the signal it exists to raise. Matched fixtures — including the silent
  branch where a genuinely-fixed page must still count as resolved — live in
  `tests/test_gate_signature_stability.py`; **changing `sig()` is a key-space migration**
  (*keyed extractor widening is a migration*) and orphans existing baseline entries.
- **Fail-open on infra, fail-closed on drift.** Missing python/script → loud warning, commit
  allowed (blocking every commit because a launcher moved is the worse failure; never silent —
  see `*fail closed guard silent degradation*`). Detected HARD drift → hard block.
- Relevance-scoped: only runs when `knowledge/`, `agent-os/Skills/`, or `CLAUDE.md` are staged.
- The hook also runs the **skill-reload advisory** (below) as a non-blocking step — the gate's exit
  code stays final; the advisory only prints which skills depend on the pages you changed.
- Bypass one commit: `git commit --no-verify`. Accept new issues into the baseline:
  `py "agent-os/Skills/Automation/wiki-lint/scripts/wikilint_gate.py" --update-baseline`.
```
py "…/scripts/wikilint_gate.py"            # gate: exit 1 iff net-new HARD drift
py "…/scripts/wikilint_gate.py" --check    # report only, always exit 0
py "…/scripts/wikilint_gate.py" --update-baseline
```

## Sibling report — page-skill coupling advisory (report-only, exit 0 always)
`scripts/page_skill_coupling_advisory.py` (run: `py "agent-os/Skills/Automation/wiki-lint/scripts/page_skill_coupling_advisory.py" [--json]`) is the narrow, skill-**derived** "does the vault compile outward?" report. It parses skill sources for *explicit* references to specific `knowledge` pages and lists which `concepts/` + `summaries/` pages are **not named as an explicit dependency by any skill** — candidates to wire into a skill *or* confirm as human-reference knowledge.
- **Advisory, never a defect.** It **cannot** see semantic/retrieval reads or whole-dir reads (reported separately), so *"not named" ≠ "unused" ≠ "delete me"* — it's a prompt to look. Exit code is always 0.
- **Why not a page-side `consumed_by:` field?** That would add a hand-maintained mirror (the exact drift wiki-lint exists to catch) and invert authority — a skill knows its inputs; a page shouldn't assert about a skill. Coupling is derived from the skills (the authoritative side), with no page-side field. (Design record: 2026-07-06 capture on the substrate/advisory decision.)

## Sibling report — skill-reload advisory (the "linker / hot-reload", report-only, exit 0 always)
`scripts/skill_reload_advisory.py` is the **reverse** of the coupling advisory and the linker for
*ai os vs traditional os* opt. #2: given the vault pages a commit changes, it names the
skills that **compile against them** so "one edit → N behaviors" gets a dependency check instead of
a blind `skill-pipeline-sync`. It **reuses `page_skill_coupling_advisory.py --json`** as the single
source of the skill→page parse (no duplicated extraction → no drift), then inverts it.
- Leads with **named** dependencies (a skill references that exact page — the high-signal case);
  whole-dir readers (e.g. `distill` dedups against every summary) are demoted to a footnote
  count so the advisory doesn't fire meaningfully on every vault commit. Kernel-config pages
  (voice-profile, personas, deslop checklist, schema) are tagged `(config)` for their wide blast radius.
- **Wired into the pre-commit hook** as a *non-blocking* step after the gate (advisory, never blocks —
  editing your own voice profile is legitimate). Same blind spot as the coupling advisory: static
  named refs only, not semantic/retrieval reads.
```
py "…/scripts/skill_reload_advisory.py" --staged            # pages in git diff --cached (hook use)
py "…/scripts/skill_reload_advisory.py" --changed <path…>   # explicit page list
py "…/scripts/skill_reload_advisory.py" --staged --json
```

## Sibling report — cluster audit (report-only, exit 0 always)
`scripts/cluster_audit.py` (run: `py "agent-os/Skills/Automation/wiki-lint/scripts/cluster_audit.py" [--json]`)
is the **semantic** side of `improve the schema`: it finds `concepts/` + `summaries/` pages
reachable *only* through the flat routers (no area/persona/people/skills/meetings hub links
them) and groups them into interlinked components. A multi-page component = knowledge
converging on an intent with **no hub page owning it** — a reorganization candidate, never a
defect (singletons are usually fine). Tracer-bulleted manually 2026-07-12: surfaced the
motion/animation, creator-playbook, and feed-digest clusters that became
`*design engineering*`, `*content engine*`, and `*feed digests*`.
- **Fix pattern (the hub SOP):** ① author the hub page (an `areas/` page for an intent
  domain, or a topical hub like *feed digests*) linking the cluster; ② if a feeder
  skill produces the page class, add a one-line append-to-hub step to that skill (as done in
  `meeting-sync` 4e / `distill` 7) so the class stays owned; ③ link the hub from
  `index.md`; ④ rerun `wiki_lint.py` + this audit to verify. Conventions:
  `*vault page schema*`.
- Deliberately heuristic: "router-only" is a proxy for "unowned", not proof — curator
  judgment decides which components deserve hubs.

## Sibling report — vault health scorecard
`scripts/vault_health.py` (run: `py "agent-os/Skills/Automation/wiki-lint/scripts/vault_health.py" [--html] [--json]`) rolls the deterministic signals into one board: **hygiene** (wiki_lint categories), **flywheel** (inbox backlog size + oldest-capture age + days-since-last-sweep from `log.md`), and **compiles-outward** (% of concept/summary pages named as a skill dep, from the coupling advisory). Each metric gets an OK/WARN/RISK band; `--html` writes a self-contained, theme-aware dashboard to `output/vault-health/` (`<date>.html` + a rolling `latest.html`; open with `Start-Process`). Report-only, exit 0. Reuses the sibling scripts via `--json` — no re-implemented checks. The "is the vault actually running?" view; doubles as a product-line demo artifact.
- **Fail-closed on its own inputs (2026-09-22).** The board aggregates two subprocesses, and
  `run_json` collapses a crash, non-JSON stdout and the 180s timeout into `{"_error": …}`. That
  value used to be read as *"0 findings"*, so a dead `wiki_lint.py` rendered a **perfect all-green
  board** — measured on the real vault: nine metrics OK, `OVERALL: OK`, nothing naming the failure
  (*fail closed guard silent degradation*). Note the *same* `wiki_lint.py` wrapped by
  `wikilint_gate.py` fails open but **loud** by deliberate design; this consumer had inverted that
  posture by accident, which is the worse direction — the sibling freeze below failed loud and
  still took 11 days to catch, whereas an all-green board is never investigated at all. Now any
  metric whose input did not run reports **`?` / RISK** with an `UNMEASURABLE - <reason>` detail.
  A **missing** `inbox/` is unmeasurable; an **empty** one is still healthy (0 is the goal).
  Reported as RISK rather than a new band label on purpose: `print_console` and `write_html`
  subscript `icon[b]` / `colors[b]` directly, so an unrecognised band would KeyError and take the
  nightly PDF task down with it. Fixtures: `tests/test_vault_health_unmeasurable.py`.
- **`Days since last sweep` has frozen twice; it is now keyed on sweep NUMBERS.** Both freezes
  returned a valid-looking older date while newer rows went unseen, and a frozen max date reads
  exactly like a dead sweep — RISK on a false signal
  (*red gate is as untested as a green one*). 2026-08-09: the date *cell* gained an
  annotation (115 rows unseen, RISK for 11 days). 2026-09-22: the *row delimiter* changed — newer
  rows are appended at the bottom of `log.md` as bullets, not pipe-table rows (18 dates unseen; the
  board said "5 days" on the day sweep #251 ran). The first fix advised widening the cell pattern
  again, which was the wrong axis. The parse is now delimiter-agnostic on `sweep #N` (monotonic),
  unioned with the legacy pattern so coverage can only widen, plus a monotonicity cross-check that
  reports **PARSER SUSPECT** if the highest-numbered sweep is not the latest-dated. Fixtures:
  `tests/test_vault_health_sweep_parse.py`.
- **Scheduled + PDF review copy.** A daily local Windows task **`Second Brain - Vault Health Scorecard`** (10:45pm) regenerates the HTML, and the **`Second Brain - Reports to PDF`** task (11:00pm, `library/scripts/reports-to-pdf.ps1`) converts it to a one-click PDF at `output/reports/vault-health/<date>.pdf` (plus a never-pruned `latest.pdf`). Dated PDFs + their HTML sources roll off at 30 days like the other non-evergreen dailies; see `output/reports/README.md`. The 10:45→11:00 ordering exists so the PDF always reflects the freshest board.

## Composes with
- **distill** — inbound-flow hygiene; wiki-lint is the standing-stock side.
- ~~graphify~~ — **removed 2026-07-28.** Was named for the *compression* pass (near-duplicate
  concept-node merge candidates). That depends on concept pages being graph nodes; they largely
  are not, so the coupling was aspirational. Compression still needs model judgment and is still
  deliberately out of scope here.
- **skill-pipeline-sync** — the source↔compiled mirror check flags when a recompile is due.
