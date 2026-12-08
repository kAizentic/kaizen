---
id: ai-pulse
name: AI Pulse
provenance: authored
slug: ai-pulse
description: Fast-twitch, significance-gated scan for BREAKING AI developments — frontier-model releases/pricing, the Claude Code/Cowork ecosystem, agent-skill supply-chain incidents, and direct competitor moves. Runs unattended on a recurring daily schedule and most runs surface nothing; when an item crosses a materiality bar it fires a phone/desktop ALERT and writes a grill-ready clip so opening it launches a grill-with-docs pass on what it means for the operator's stack and roadmap. Use when the user says "run ai pulse", "ai pulse", "any big AI news", "what just happened in AI", "did anything significant ship", "brief me on breaking AI", or "grill me on the pulse". The urgent, narrow, alerting complement to intel-scan (priority-lens daily skim) and blogwatcher (fixed watchlist) — it feeds the inbox like they do, but adds a significance gate and an escalation path they deliberately don't have.
version: 1.2.0
category: Research
status: active
hitl_gate: none
unattended: allowed
tags: [intelligence, monitoring, alerting, breaking-news, inbox, capture, sources, web-research, unattended, grill]
inputs:
  - the scope + materiality rubric in references/significance-rubric.md (what counts as ALERT vs LOG vs DROP)
  - the vault stake read-path (*system trajectory* + *projects* + *ai* + competitive-landscape) — what a development would actually move
  - the state file at knowledge/feeds/ai-pulse.md (last-run + rolling seen-URL dedup + a rolling push-budget ledger)
outputs:
  - a phone/desktop PushNotification per ALERT-class item (hard-capped per run; 0 is the healthy default)
  - one appended JSON line per ALERT in output/ai-pulse/alerts.jsonl (machine-readable; the runner toasts new lines as a reliable local fallback, using clip_path to make the toast click open the finding)
  - one grill-ready clip note per surviving finding in inbox/ (type clip, source ai-pulse; ALERT clips carry the grill seed)
  - a self-contained HTML pulse report in output/ai-pulse/<date>.html (ALERTs on top, then LOG items) — appended-to across a day's runs
  - updated last-run/last-checked + appended seen-URLs + push-budget in the state file
  - a heartbeat + one-line run entry in knowledge/log.md
tools: [Write, WebSearch, WebFetch, mcp__exa, PushNotification]
triggers:
  - run ai pulse
  - ai pulse
  - any big AI news
  - what just happened in AI
  - did anything significant ship
  - brief me on breaking AI
  - grill me on the pulse
dependencies: []
composes_with:
  - distill
  - grill-with-docs
  - intel-scan
  - blogwatcher
  - capture
  - apply-insights
aliases:
  - pulse
  - ai-radar
  - breaking-ai
  - significance-scan
owner: the operator
last_updated: 2026-08-19
---

# AI Pulse

> The *fast-twitch, alerting* side of source gathering. ``intel-scan`` skims the
> vault's priorities once a day; ``blogwatcher`` walks a fixed watchlist. Neither
> flags **urgency** — both are thin-clip trickles the sweep files later. AI Pulse runs
> on its own schedule (see `## Cadence`) over a **narrow** breaking-news scope, judges each find against a
> **materiality bar**, and on the rare item that crosses it, **pushes an alert** and
> plants a **grill seed** so the operator can immediately interrogate what it means for his
> stack. Most runs push nothing — that silence is the feature.

## Purpose
There's a class of development the operator wants to know about *now*, not at the next sweep:
a model he'd switch his stack to, a pricing/metering flip that changes his cost model
(the Fable 5 saga), a named agent-skill supply-chain exploit in a class he ships, a
competitor in the second-brain / agentic-memory space launching or raising. AI Pulse is
the only channel with a **significance gate + escalation path**. It still writes thin
clips to `inbox/` (same contract as ``intel-scan``/``blogwatcher``; the sweep
distills), but it adds two things they don't have:
1. a **PushNotification** on ALERT-class items (delivered to phone via Remote Control,
   plus a reliable Windows-toast fallback fired by the runner), and
2. a **grill seed** baked into ALERT clips — the affected vault page(s), the decision the
   development forces, and 2–3 opening questions — so "grill me on the pulse" drops
   straight into a ``grill-with-docs`` pass instead of re-deriving context.

It never distills into the wiki (the sweep does), never starts a project (flag +
recommend only — operating-principles #5), and never auto-changes a stack decision.

## When to use
- The **scheduled unattended runs** (see `## Cadence` below; `agent-os/docs/routines.md` is
  the authority for the live trigger times).
- "Did anything big just ship", "run ai pulse", "any breaking AI news".
- "Grill me on the pulse" — reconcile today's ALERTs into a ``grill-with-docs`` pass.

## When NOT to use
- A daily priority-shaped skim across all of work/ai/projects → ``intel-scan``.
- A fixed list of blogs/feeds → ``blogwatcher``.
- A deep, cited, single-topic report → ``deep-research``.
- One open research question right now → ``web-research``.
- Distilling what's already in the inbox → ``distill``.

## Cadence
**`agent-os/docs/routines.md` is the authority for the live trigger times — this section
records intent, not the schedule.** The task is `Second Brain - AI Pulse`.

**Currently 2×/day (10:40 / 14:40) — set 2026-09-18, closing the cadence test.** It ran
3×/day (10:40 / 14:40 / 18:40) from 2026-07-21, was cut to 1×/day for a measured test
2026-08-18 → 08-24, and settled at 2×. The 18:40 trigger stays **disabled, not deleted**;
restore + full rationale live in `routines.md`.

**What the test settled (scored 2026-09-18 over 32 days, 4.5× the original 7-day window).**
Re-run with `--test 2026-08-18:2026-09-18`, same instrument as the baseline:

| | 3×/day baseline | 1×/day test |
|---|---|---|
| items/day | 4.36 | **2.19** (50% retained) |
| quiet days | 0 of 28 | **4 of 32** |
| same-day capture | 64% | **30%** |
| mean pub→capture lag | 0.90d | **1.49d** |

50% sits in the script's `50–80%` band — *"partial unique coverage; 2×/day is the likely
compromise"* — which is what was chosen. **The decision was 2×/day + fix discovery breadth**, not 3×:
the number that actually moved was **freshness**, not volume, and 70% of items arriving ≥1 day late
defeats the channel's whole premise. A third run buys hours; a deterministic changelog poll (step 2a)
buys the same-day catches that search was missing. Re-score after 30 days at 2× before changing again.

⚠️ **These numbers are the POST-REPAIR reading, and the repair moved them.** Scored before fixing
the preservation gaps the same day, the instrument said **2.09/day, 48% retained, 6 quiet days** —
i.e. it put the verdict in the `<50% restore 3×` bucket. Three clips were missing from
`sources/ai-pulse/` (one alert never preserved, one log never preserved, one misrouted to
`sources/docs/`), and because the script counts by filename it scored their absence as *less
coverage* rather than *less preservation*. Two of the six "quiet days" were not quiet at all.
Measured symmetrically afterwards, the baseline window lost **1 item of 123 (0.8%)** against the
test window's **3 of 70 (4.3%)** — the bias was **asymmetric and suppressed the test window**, so
the pre-repair figure understated retention and would have bought a third daily run the data does
not support. The one baseline loss (2026-08-13) is left unreconstructed on purpose: the 122-item
baseline is the figure the original test was scored against, and silently moving it would make the
two windows incomparable.

**The earlier framing this replaces** ("intra-day cadence buys hours on a pipeline whose tail latency
is days, so the extra runs were justified by a property the channel did not have") was **half right**.
It correctly identified that latency was the justification — and then wrongly concluded cadence
couldn't help it. Cutting to 1× more than *doubled* tail latency (0.90d → 1.54d) and tripled the
proportion arriving late. Cadence was buying freshness after all; the test's own lag columns are
what refute the prior reading.

**What the cadence does NOT change.** Every gate in this file is per-run or per-day and holds at any
cadence: the materiality bar, the second-origin verification rule, "when in doubt, LOG," and the
append-don't-overwrite report rule. One interaction is worth knowing: at 2×/day the **≤2-per-run** cap
and the **≤3-per-day** budget can both bind (2 runs × 2 = 4 > 3), so the daily budget is reachable
again — it was unreachable at 1×/day. Both numbers are left as-is; no run has ever pushed more than
one ALERT, so neither cap has ever bound in practice.

## The two hard risks this skill is built around
This skill lives or dies on **two failure modes**, and every rule below serves one:

- **Alert fatigue** — a push the operator didn't need is costly in a way that compounds; a few
  of them and he stops trusting the channel. So the significance bar is deliberately high,
  **0 alerts is the expected healthy run**, and there's a hard per-run and per-day push
  budget. When in doubt, LOG (clip, no push) — never push.
- **Confident-but-wrong breaking news** — breaking items are exactly where snippets are
  premature, mis-dated, rumor-as-fact, or SEO/AI-spam that reads authoritative. A push is
  the **highest-stakes surface in the vault**, so an ALERT must clear a higher verification
  bar than anything else: **the primary source where one exists, and two genuinely independent
  origins only where one does not**. A single unconfirmed source — or two that restate one
  origin — can LOG at most; neither can **ever** push. This is the
  `*confidence flagged capture*` "verify to the stakes" rule at its sharpest.

## Inputs
- **Rubric:** `references/significance-rubric.md` — the exact scope, the ALERT/LOG/DROP bar,
  and worked examples drawn from the operator's real tracked threads. Read it every run; it is
  the brain of the gate.
- **Stake read-path** (read directly — no MCP dependency, so unattended runs are
  deterministic): *system trajectory* (where he's taking the stack),
  *projects* (what's live), *ai*,
  *competitive landscape* (who the competitors are). These decide
  **whether a true development actually moves anything the operator owns** — the difference
  between ALERT and LOG. Optional enrichment via `mcp__obsidian__search_vault_smart` only
  if the connector is present.
- **State:** `knowledge/feeds/ai-pulse.md` — last-run/last-checked, a rolling ~30-day
  seen-URL list (dedup — never alert twice on the same story), and a **push-budget ledger**
  (per-day count, so the daily cap is enforced across a day's runs). Create from
  `templates/ai-pulse.md` if missing. Outside this folder so it survives recompiles.

## Required context
- Network discovery via `mcp__exa__web_search_exa` (preferred, recency-filtered to the last
  24–48h); falls back to `WebSearch`/`WebFetch` on unavailability **or a mid-run
  rate-limit/quota error** (route remaining queries to the fallback, mark degraded, don't
  abort). On a degraded run, the verification bar for a push is unchanged — if a second
  origin can't be confirmed, it doesn't push, full stop.
- `PushNotification` for the alert (best-effort — see *Delivery*). The stake files + state
  file (created on first run).

## Workflow

### 0. State + budget load (heartbeat first)
Write a `started` marker row to `knowledge/log.md` **before** work (unattended resilience).
Read `knowledge/feeds/ai-pulse.md`: last-run, the rolling seen-URL list, and today's
push-budget count. Create from `templates/ai-pulse.md` if missing. If today's push budget
(default **3/day**) is already spent, you may still clip LOG items but **must not push** —
note "push budget spent" if an ALERT-worthy item appears (it still clips + toasts locally
via the runner, just no phone push).

### 1. Scope queries (narrow, recency-tight)
Read `references/significance-rubric.md`. Turn its scope into **~4–6 recency-filtered
queries** over the last 24–48h — frontier-lab releases/pricing, Claude Code/Cowork ship
notes, agent-skill supply-chain incidents/CVEs, second-brain/agentic-memory competitor
moves. Phrase each in real domain vocabulary. This is a *narrow breaking-news* scan, not a
priority skim — if a query reads like something ``intel-scan`` would run, it's too broad;
tighten it to "what changed in the last day."

### 2a. Deterministic changelog poll (BEFORE search — added 2026-09-18)
Fetch these **fixed endpoints directly** rather than hoping a search query surfaces them:

- `https://github.com/anthropics/claude-code/blob/main/CHANGELOG.md`
- `https://code.claude.com/docs/en/changelog`
- `https://claude.com/blog` (first page only)

**Why this exists.** Measured over 56 run-days: ~35% of everything AI Pulse clips is an Anthropic
release note, and `github.com/anthropics/claude-code/releases` is the single most-duplicated URL
across this channel, ``blogwatcher`` and ``intel-scan`` — three routines were each *searching*
for a page whose address never changes. Search adds latency and misses; a direct poll is same-day by
construction. This is the "fix discovery breadth" half of the 2026-09-18 cadence decision, and it is
what a third daily run was being asked to compensate for.

Treat a changelog entry exactly like any other candidate — it still passes through step 3's
materiality bar, and a version bump with no behavioural change is a **DROP**, not a LOG.

### 2b. Discovery (search)
Run each query via `mcp__exa__web_search_exa` with the tight recency filter. Fall back to
`WebSearch`/`WebFetch` as above. Collect title, URL, publish date/time, source excerpt. Do
**not** deep-fetch full articles yet.

### 3. Dedup + classify against the materiality bar
- **Dedup** against the seen-URL list (normalize URLs first). A story already seen never
  re-alerts, even from a new source.
- **Classify every survivor** ALERT / LOG / DROP using `references/significance-rubric.md`:
  - **DROP** — noise, hype, incremental, off-scope. No clip.
  - **LOG** — real and in-scope but **not** urgent to the operator's stack/roadmap. Clip only,
    **no push**. This is the majority of what survives.
  - **ALERT** — crosses the materiality bar: it forces or invites a **decision the operator would
    want to make now** (switch a model, re-price, patch/guard a shipped skill class, react to
    a competitor). Requires the verification below before it can push.
- **Verify ALERT-class to the stakes (the push gate).** For every candidate ALERT, spend **one**
  extra query — and spend it on the **primary source** (the vendor's own post or changelog, a
  standards doc, a named CVE, the paper) whenever one plausibly exists. **Two secondary origins
  do not substitute for a reachable primary**, and two domains are not independent if either
  cites the other or both run the same wire copy / press release. Stamp the result as
  `corroboration_class:` — `primary` (push-eligible) · `two-secondary` (push-eligible only when
  no primary exists for this claim class, and the clip says which was sought and why it doesn't)
  · `primary-unreached` or `single-origin` (**downgrade to LOG**, `confidence: low`, no push).
  No exceptions — a push never rests on one unconfirmed snippet, and never on two restatements
  of one. Full table: `references/significance-rubric.md` § Verification gate.
- **Preserve both sources for anything that pushes (added 2026-08-02).** Before pushing, run
  the deterministic extractor on the primary URL **and** the corroborating URL:
  ```bash
  py library/scripts/read_article.py "<primary_url>" "<corroborating_url>" \
     --out-dir sources/ai-pulse/raw --date <YYYY-MM-DD>
  ```
  Stamp both returned paths into the clip as `raw_extract:` / `raw_extract_corroborating:`
  and set `fetch_method: deterministic`. If **either** extraction fails, the alert
  **downgrades to LOG and does not push** — same rule as a failed corroboration, for the same
  reason.

  **Why this is scoped to ALERTs only.** Preservation is deliberately not blanket here: the
  bar is ≤2 pushes per run against a daily budget of 3, so this is a handful of pages a day,
  not the whole scan. It buys the thing that matters most — the *only* clip class that
  interrupts the operator on his phone becomes the *only* one with auditable ground truth behind
  it. Today `confidence: high` is stamped with the comment "verified," but the verification
  is two model reads of two search-result excerpts, neither kept. That catches a fabrication
  and misses a shared misreading, and leaves nothing to check afterwards. A preserved extract
  turns "verified" from an assertion into a record.
- **Cap.** Never push more than **2 per run** and never exceed the **daily budget** (default
  3). If more than 2 ALERTs clear the bar in one run, push the 2 most material and demote the
  rest to LOG-with-a-note (they still clip; the operator sees them in the report).

### 4. For each ALERT: push + plant the grill seed
- **Push** via `PushNotification`: one line, <200 chars, lead with the decision, not the
  headline. E.g. `Fable 5 flips to per-token pricing Jul 20 — no auto-fallback. Your unattended-run cost model changes; check the routing decision.` Not `New AI pricing news.`
- **Write a grill-ready clip FIRST** (see *Clip template*): the event + source, `confidence: high`,
  and a **`grill_seed`** block — the affected ``vault page``, the **decision it forces**, and
  **2–3 opening questions** a ``grill-with-docs`` pass would start from. This is what makes
  "grill me on the pulse" drop straight into an interrogation. Write it *before* the alert line
  so its path is known and can be recorded there.
- **Append an alert line** to `output/ai-pulse/alerts.jsonl` (one JSON object:
  `{ts, headline, why, decision, url, vault_page, clip_path, corroboration_class, status,
  closed_ts, status_note}`) — the runner reads new lines and
  fires a Windows toast, the reliable local delivery path when headless push can't reach the phone.
  **A new alert is always written `"status": "open", "closed_ts": null, "status_note": ""`.** Never
  emit an alert without the status trio, and never set anything but `open` at write time — closing
  is the operator's judgment, not the run's. `status` is one of `open` | `actioned` | `dropped`; putting
  the word `OVERDUE` in `status_note` renders the row red in the ledger.
  **Why this exists:** measured 2026-09-18, alerts.jsonl had a `decision` field and no status
  field, so 5 of 7 alerts sat open — two of them past a stated deadline — with nothing in the
  system able to see it. The news always reached the vault; the decision often did not. The nightly
  sweep tail runs `library/scripts/ai-pulse-reconcile.py`, which republishes
  `*ai pulse alerts*` from this file and flags any record missing the trio.
  `clip_path` is the **vault-relative** path of the clip just written
  (e.g. `inbox/2026-07-28-aipulse-alert-claude-code-subagent-caps.md`). It is what makes the
  toast **clickable**: the runner turns it into an `obsidian://` link so clicking the toast body
  opens this finding. Omitting it degrades the click to the concept page, then the report — never
  leave it out.

### 5. For each LOG: thin clip only
One thin clip into `inbox/` (same shape as ``intel-scan``), `confidence` from
discovery, a **"Why captured"** line naming the scope it matched. No push, no grill seed.
Content-based sensitivity still applies (route sensitive finds to `private/`; never write
credentials).

### 6. Pulse report (append across the day)
Write/append `output/ai-pulse/<YYYY-MM-DD>.html` (single-file template-injection per
`*howto html report template*`): **ALERTs on top** (headline, decision, affected
page, confidence, source), then **LOG** items, then a one-line run header (queries / alerts /
logged / dropped / pushes-used-today). **Always append** to that day's file rather than
overwriting — each run adds its block with a timestamp. This holds at *any* cadence and is not
contingent on the scheduled one: an interactive "run ai pulse" can always land on top of a
scheduled run, so overwriting would silently destroy that day's earlier findings. A run
with nothing still logs `0 new` (the artifact stays current). Interactive run → auto-open
(serve `output/ai-pulse/` on a localhost HTTP server, navigate a fresh Chrome MCP tab,
screenshot). Unattended → just write; the local Reports-to-PDF task picks it up.

### 7. Update state + run summary
Set last-run/last-checked to now; append newly clipped URLs (prune >30d); increment today's
push-budget by the number actually pushed. Close the heartbeat with a one-line `log.md` entry
(queries / **N pushed** / logged / dropped / degraded? / budget remaining / report path).
Emit the run summary. **No "run the sweep" reminder** — the nightly ``distill``
distills the clips.

## Grill mode ("grill me on the pulse")
A **read-and-interrogate** pass — no web search. Trigger: "grill me on the pulse", "grill
today's alerts".
1. Read `output/ai-pulse/alerts.jsonl` for today (and any still-open ALERT clips in
   `inbox/` not yet swept).
2. For each ALERT, load its `grill_seed` — the affected vault page(s) and the forced decision —
   and hand off to ``grill-with-docs``: interrogate the decision against the live doc, one
   branch at a time, and (only on the operator's say-so) update `system-trajectory` / the affected
   concept inline. This is the actionability payoff of the alert — the news already came with
   the questions attached.
3. Never auto-act on a decision; grill sharpens it, the operator calls it (operating-principles #5).

## Delivery (the honest caveat)
`PushNotification` reaches the operator's **phone only when Remote Control is connected**, which a
fully headless scheduled `claude -p` run **cannot guarantee**. So delivery is **belt-and-
suspenders**: the skill always (a) calls `PushNotification` (fires to phone/desktop when a
session/Remote Control is live) **and** (b) appends the alert to `alerts.jsonl`. The runner
(`run-ai-pulse.ps1`) diffs `alerts.jsonl` before/after the run and fires a **Windows toast**
(`Show-Toast`, from the shared `library/scripts/toast.ps1`) for each new alert — the reliable
local path. Net: on the PC, an alert always surfaces; to the phone, when Remote Control is up.

The toast is **clickable**, so an alert is one click from the finding rather than a dead end:
- **body click** → the alert's clip in Obsidian, via `obsidian://open?path=…` built from
  `clip_path` (falls back to the `vault_page` concept note, then the day's HTML report)
- **`Source` button** → the `url` of the originating article
- **`Report` button** → `output/ai-pulse/<date>.html`

This needs `activationType="protocol"` on the toast; a bare `<toast>` element renders fine but
its click is a silent no-op, which is how the toasts behaved before 2026-07-28.

## Clip template
See `templates/clip.md`. LOG clips mirror ``intel-scan``'s. ALERT clips add the grill seed:
```markdown
---
type: clip
source: ai-pulse
class: alert            # alert | log
date: <publish date, else today>
area: ai
source_url: <url>
corroborating_url: <the second independent origin / primary source>   # alert-class only
corroboration_class: primary    # primary | two-secondary  (alert-class only; the LOG-only
                                # values primary-unreached / single-origin never reach a push)
fetch_method: deterministic          # alert-class: both pages preserved, no model in the read
raw_extract: <path from read_article.py>                              # alert-class only
raw_extract_corroborating: <path from read_article.py>                # alert-class only
confidence: high        # ALERT = corroborated AND both sources preserved. "verified" now means
                        # there is a stored extract to check, not that a model said so.
tags: [inbox, ai-pulse, alert]
---
# <headline>

<1–3 sentence excerpt — verbatim or lightly trimmed>

**Why it's an ALERT.** <the materiality bar it crossed — the stake it moves>
**Decision it forces.** <the call the operator would make now>
**Corroboration.** `<primary | two-secondary>` — <the URL> (verified <how>).
<If two-secondary: which primary was sought, and why it does not exist for this claim.>

## grill_seed
- **Affected page(s):** *system trajectory* / *projects* / <concept>
- **The decision:** <one line>
- **Opening questions:**
  1. <question a grill-with-docs pass would start from>
  2. <…>
  3. <…>
```

## Failure modes
- **Alert fatigue** (the cardinal sin) → high bar + `0 alerts is healthy` + hard per-run (2)
  and per-day (3) push budget + "when in doubt, LOG." A quiet day must produce a quiet channel.
- **Push on a rumor** → the ALERT verification gate: no second independent origin / primary
  source ⇒ auto-downgrade to LOG, `confidence: low`, no push. A push never rests on one snippet.
- **Re-alerting the same story** → seen-URL dedup before classify; a story seen once can't
  push again even from a new domain.
- **Scope creep into intel-scan's lane** → Stage-1 query bar: anything that reads like a daily
  priority skim ("latest on GEO", "PMM trends") is too broad; tighten to "what *changed* in the
  last 24–48h" or drop it. Overlap with intel-scan/blogwatch clips is fine — the sweep dedups by
  URL.
- **Headless push silently fails** → the runner's `alerts.jsonl` diff + Windows toast is the
  guaranteed local delivery; the phone push is best-effort on top (see *Delivery*). Never assume
  the phone got it.
- **Exa rate-limited mid-run** → route remaining queries to WebSearch/WebFetch, mark degraded;
  the push verification bar does **not** relax on a degraded run.

## Optimization opportunities
- An ALERT worth a deep pass hands off to ``deep-research`` or ``apply-insights``.
- Feed recurring ALERT origins into ``blogwatcher``'s Candidate-feeds table (same
  discovery→subscription seam ``intel-scan`` uses) rather than re-querying them daily.

## Dependencies
- None hard (skill-level). Needs a web-search tool (`mcp__exa__web_search_exa` preferred) and
  `PushNotification`. The stake files ship with the vault; the state file is created on first run.

## Related skills
- `intel-scan` — the daily priority-lens skim; shares the thin-clip→inbox contract but has no
  significance gate or push. AI Pulse is the urgent, narrow, alerting complement.
- `blogwatcher` — the fixed-watchlist push side; AI Pulse can nominate recurring ALERT origins
  into its Candidate feeds.
- `grill-with-docs` — where an ALERT's grill seed hands off; the interrogation the alert pre-loads.
- `distill` — the sweep that distills these clips.
- `capture` — the session-learning push side; same frictionless write.
