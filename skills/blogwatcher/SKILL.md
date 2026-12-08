---
id: blogwatcher
name: Blogwatcher
provenance: authored
slug: blogwatcher
description: Monitor a watchlist of blogs and RSS/Atom feeds, detect posts published since the last check, and drop a lightweight clip note per new item into the Second Brain inbox for the next sweep. Use when the user says "check my blogs", "scan my feeds", "any new posts", "what's new from <site>", "add <url> to my blogwatch", or "watch this blog" — or otherwise wants external sources pulled in automatically instead of clipped by hand. The push-side counterpart to distill - it feeds the inbox and never distills items itself.
version: 1.2.0
category: Research
status: active
hitl_gate: none
unattended: allowed
tags: [feeds, rss, atom, monitoring, inbox, capture, sources]
inputs:
  - the watchlist at knowledge/feeds/blogwatch.md (feeds + per-feed last-seen state)
  - optionally a new feed/blog URL to add to the watchlist
outputs:
  - one lightweight clip note per new item in inbox/ (type clip, source blogwatch)
  - one preserved page extract per new item in sources/blogwatch/raw/ (read_article.py, no model in the read path), linked from the clip's raw_extract field
  - a self-contained HTML review report in output/blogwatch/<date>.html (new posts grouped by feed); auto-opened when a browser session is available
  - updated last-seen state in the watchlist
  - a short run summary (feeds checked, new items added, errors)
tools: [Write, Bash, WebFetch, mcp__exa, mcp__claude_ai_Ahrefs]
triggers:
  - check my blogs
  - scan my feeds
  - any new posts
  - what's new from
  - add to blogwatch
  - watch this blog
  - adopt candidates
dependencies: []
composes_with:
  - capture
  - distill
  - web-research
  - intel-scan
  - feed-synthesis
aliases:
  - feed watcher
  - rss watcher
  - blogwatch
owner: the operator
last_updated: 2026-09-28
---

# Blogwatcher

> The *push* side of source gathering: watch feeds you care about and land new
> posts in the inbox, so the next sweep can distill them. You stop hand-clipping.

## Purpose
Capture and distill are pull-based — knowledge only enters the vault when
you clip it. Blogwatcher closes the loop on sources that publish on their own
schedule: it tracks a watchlist, finds what's new since last time, and drops a
thin clip note per item into `inbox/`. It deliberately does **not** distill —
that's ``distill``'s job on the next sweep. This keeps the write path
frictionless and the curation batched (same contract as ``capture``).

## When to use
- "Check my blogs", "scan my feeds", "any new posts since last time".
- "What's new from <site>" for a tracked source.
- "Add <url> to my blogwatch" / "watch this blog" — register a new feed.

## When NOT to use
- A one-off "go read this article and summarize it" → `WebFetch` or ``web-research``.
- Distilling/filing what's already in the inbox → ``distill``.
- An open research question across the web → ``web-research`` (discovery), not a
  fixed watchlist.

## Inputs
- **Watchlist:** `knowledge/feeds/blogwatch.md` — a Markdown table of feeds plus the
  per-feed last-seen marker (latest item date or GUID) and last-checked date. This
  file is the single source of truth and the durable state; it is **outside** the
  skill folder so it stays writable and survives recompiles.
- **Candidate feeds** — a second table in the same watchlist file, append-only from
  ``intel-scan``, holding recurring high-signal domains it nominated (discovery →
  subscription). Blogwatcher **never fetches candidates**; it only surfaces their count
  and promotes them into the active table on your say-so. See *Candidate feeds* below.
- Optionally a new feed/blog URL to append to the watchlist.

## Outputs
- One **clip note** per new item in `inbox/`, named
  `YYYY-MM-DD-blogwatch-<feed-slug>-<title-slug>.md`, using the template below.
- Updated `last seen` / `last checked` cells in the watchlist.
- A short run summary: feeds checked, items added, feeds that errored or were empty.

## Required context
- Network access to fetch each feed URL. Primary path is this skill's
  `scripts/read_feed.py` (Python stdlib only — `py` on Windows; no venv or install);
  when a feed fails there, escalate through the **Fallback chain** below.
- The watchlist file. If `knowledge/feeds/blogwatch.md` does not exist, create it from
  the seed structure shipped in this skill's `templates/blogwatch.md` and tell the
  user it's empty until they add feeds.

## Fallback chain (READ THIS — feeds fail silently otherwise)

> **No LLM in the feed-read path.** Tier 1 is a parser, not a model. Every tier below it
> passes feed content through a summarizer or a search index, and both distort — see
> *The summarizer failure* below for the measured cost.

Escalate in this order, and record the method that succeeded in each clip's
`fetch_method` field:

1. **`scripts/read_feed.py`** — primary, deterministic. One call handles the whole
   watchlist:
   ```bash
   py "<skill>/scripts/read_feed.py" <feed_url> [<feed_url> ...] --max-items 40
   ```
   Emits a JSON array (one object per feed, feed order preserved) with per-item
   `title · link · published` (ISO 8601 UTC) `· guid · excerpt · position`. Uses only the
   Python stdlib — no venv, no install, no API key. It sends a browser User-Agent and
   **decompresses gzip/deflate itself**, so the old compressed-feed failure cannot occur
   here. Handles RSS 2.0, Atom, and RSS 1.0/RDF; normalizes RFC-822 and ISO-8601 dates.
   `fetch_method: feed_parse`, `confidence: high`.
   - **A failed feed is loud, never silent.** Each result carries `ok`, `status`, and a
     specific `error` (`HTTP 404: Not Found`, `URLError: getaddrinfo failed`, `XML parse
     failed …` with the first bytes). **`ok: false` is never "0 new"** — escalate that feed
     to tier 2. Only `ok: true` with an empty/older item list is genuinely "0 new."
   - **Verified 2026-08-01 against all 13 primary watchlist feeds** — 13/13 parsed, and
     every marker recorded in the 07-31 run reproduced exactly. Both arXiv API query-feeds
     returned 200 (their historical 429/503 was transient rate-limiting, not a decode
     failure).
   - Scope: **RSS/Atom/RDF endpoints only.** The two `scrape:`-mode rows (no RSS) still run
     on tier 3 Exa — this script does not scrape HTML.
2. **`WebFetch`** (fallback 1 — *degraded ordering; see the summarizer failure below*).
   Use only when tier 1 reports `ok: false` on a real feed URL. It reads the feed through a
   small summarizer model, which **routinely returns items older than the feed's own marker
   framed as if they were new** — so every item it returns must be date-checked against the
   marker before clipping, and any item you cannot date is not captured. `fetch_method:
   web_fetch`.
3. **`mcp__exa__web_search_exa`** (fallback 2 — *the `scrape:`-mode path and the unattended
   backstop*).
   API-based, no browser, runs on a schedule. Exa connected 2026-06-30. **Validated live that
   day — build to what the MCP tool actually does, NOT the raw Exa API:**
   - **No structured date or domain filter.** The tool takes only a natural-language `query`
     (+ `numResults`). Put the publication, its domain, and the recency window *in the query
     text* — e.g. *"posts and links published on Simon Willison's blog simonwillison.net since
     28 June 2026"*.
   - **`Published` returns `N/A`.** Dates live in the result *content* ("Posted 30th June 2026",
     "30th Jun 2026, 3:10 pm"), not metadata — parse the date from the text, keep only items
     newer than the feed's `last seen`, and dedup by URL against the seen list.
   - **Results mix archive/index pages with real posts.** Keep individual-post URLs; skip
     archive/tag/homepage URLs (`/2026/Jun/30/`, `/Jun/?page=3`, the bare domain).
   - Cap to newest N on a first check, then advance `last seen`. `fetch_method: exa`.
   - **`web_fetch_exa` does NOT work on feed URLs** — returns `CRAWL_UNEXPECTED_CONTENT_TYPE` on
     `.../atom`, `/feed`. Exa can't read the raw XML feed, so *search* is the mechanism, not fetch.
     (`web_fetch_exa` reads individual HTML article pages fine, but article bodies are preserved by
     `read_article.py` in workflow step 4, not through Exa.)
   *Caveat — recall (measured, and worse than it looks):* search indexes lag and under-recall
   vs. the publisher's own feed. On the `scrape:`-mode row **AI+Automation Research**, ~15
   consecutive checks (2026-07-12 → 07-31) reported "still stale, nothing recent" while **7
   genuinely newer items existed** — the gap only surfaced when the 07-31 query was reworded.
   So for a row that has a real feed URL, tier 1 is not merely preferred, it is the only path
   that does not silently under-report. Exa is for `scrape:` rows and for when tier 1 and 2
   have both failed.
   *Rate-limit — treat as a tier failure:* the free Exa tier caps at a handful of queries/run and
   returns a rate-limit/quota error (or 429) once exhausted. That is **not** an empty feed and **not**
   the run's end — cascade the still-unresolved feeds down to the next tier (**WebSearch**, since
   Chrome is interactive-only in an unattended run), tag those `fetch_method: websearch` +
   `confidence: low`, and note the degradation. Never log a rate-limited feed as "0 new."
4. **Chrome** (fallback 3, *interactive only*) — full fidelity. A real browser decompresses
   the feed. `navigate` to the feed URL (top-level nav bypasses CORS), then `javascript_tool`
   to read the loaded XML DOM: `getElementsByTagName('item'|'entry')`, take newest N.
   **Needs the desktop app + Chrome extension + a live browser** — usually unavailable in an
   unattended scheduled run, so this tier is for when the operator runs "check my blogs" himself.
   `fetch_method: chrome-fallback`. Do NOT use the Obsidian Web Clipper here — it clips full
   articles, which is the sweep's job, not blogwatcher's thin-clip contract.
5. **`WebSearch`** (fallback 4, *last resort — DEGRADED*) — use only if 1–4 all fail.
   Returns search snippets, not the feed's own excerpt, and results are **not reliably
   ordered by date** and often lack per-item dates. Capture only items you can confirm are
   recent; leave `last seen` provisional. Mark every such clip `fetch_method: websearch`
   **and** add a `> ⚠️ Degraded capture (WebSearch fallback): excerpt is a search snippet;
   recency/date unverified.` line so the sweep knows not to trust the excerpt verbatim.

If a feed with a real RSS/Atom URL succeeds on any tier **other than tier 1**, say so explicitly
in the run summary — degraded coverage must be visible, never silent. (`scrape:` rows are
expected on tier 3 and are not a degradation.)

### The summarizer failure (why tier 1 exists)
`WebFetch` does not hand you the feed; it hands you a small model's *reading* of the feed. That
model drops dates, reorders items, and returns older posts as though they were new. Measured in
`knowledge/feeds/blogwatch.md` across **≥4 runs (07-23, 07-26, 07-27, 07-31) and ≥7 feeds** — Simon
Willison, Latent Space, Smashing, OpenAI, Pragmatic Engineer, Ahrefs, Semrush. Every one of those
runs caught it only because the run manually re-checked each returned item against the marker;
the cost was real work every single run, and a missed check clips a duplicate or skips a real post.

A second, quieter cost: the watchlist recorded **Vercel** as a "dateless/list-order feed" for
weeks. It is not — `https://vercel.com/atom` carries proper `updated` timestamps. The summarizer
was dropping them, and the *skill's own model of the feed* drifted to match the tool's defect.
Verified 2026-08-01. When a tool's output shapes your description of the source, the description
stops being about the source.

## Confidence flag (verify-a-second-way)
Automated fetches fail *silently* far more often than they error: a snippet mistaken for the
feed's own words, a gated teaser read as the full item, a JS-hydrated page snapshotted before it
loads. So every clip carries a `confidence` field that records **how solid the capture is**, not
just how it was fetched:

- **`confidence: high`** — the item was read from the **source's own content directly**: real feed
  XML via `feed_parse`/`web_fetch`/Chrome, or a genuine per-post URL. `fetch_method` ∈
  {`feed_parse`, `web_fetch`, `exa`, `chrome-fallback`}. This is the normal case for a trusted
  watchlist feed, and `feed_parse` is the strongest of them — the fields are the publisher's own
  bytes, with no model between the feed and the clip.
- **`confidence: low`** — the capture rests on a **single, unconfirmed, thin signal**: a WebSearch
  snippet (`fetch_method: websearch`), a feed that returned a teaser/blocked page, or content that
  may not have hydrated. Not corroborated a second way.

**The checkpoint:** before you mark an item `low`, try **one cheap second-way confirmation** — does
the individual post URL resolve to a real page (a quick `mcp__exa__web_search_exa` for the exact
title/URL, or a Chrome nav if interactive)? If a second independent signal confirms the item exists
and is recent, promote it to `high`. If it can't be confirmed, keep `low`, add the warning line
below, and **leave `last seen` provisional** — don't advance state on an unverified item, or you'll
skip the real post next cycle. Don't burn this on a clean tier-1/2 read; it's only for degraded
captures. Surface the `low` count in the run summary and flag those rows in the HTML report.

## Workflow
1. **Load the watchlist.** Read `knowledge/feeds/blogwatch.md` — both the active feed
   table and the **Candidate feeds** table. If the user gave a URL to add, append a row
   to the *active* table (resolve the site's RSS/Atom URL first; many sites expose
   `/feed`, `/rss`, or `<link rel="alternate" type="application/rss+xml">`), set its
   `last seen` to empty, and confirm.
   - **"Adopt candidates" / "watch <domain>":** promote the named candidate row(s) —
     resolve/confirm the RSS/Atom URL (the suggested URL is a guess), move the row into
     the active table with `last seen` blank, and delete it from the candidate table.
     Then continue a normal fetch so the newly-adopted feed gets its first check. Only
     the *active* table is ever fetched; candidates are inert until promoted.
2. **Fetch every feed in one call (tier 1 — see Fallback chain).** Pass all active rows
   that have a real RSS/Atom URL to `scripts/read_feed.py` in a single invocation; it
   returns parsed entries (title, link, published, GUID, excerpt, position) as JSON.
   Then, **per feed**: `ok: true` → use the items as-is; `ok: false` → read the `error`
   and escalate *that feed* through the Fallback chain (WebFetch → Exa → Chrome →
   WebSearch). Never skip a feed or log an `ok: false` as "0 new."
   `scrape:`-mode rows (no RSS) bypass tier 1 and go straight to Exa, as before.
3. **Diff against state.** Keep only entries newer than that feed's `last seen`
   marker (by date, or by GUID if dates are unreliable). First-ever check: take the
   most recent few (default 3) so you don't backfill the whole archive.
4. **Preserve each new item's page, then write its clip note.** First run the deterministic
   extractor once for all of the run's new item URLs (no model in the read path):
   ```bash
   py library/scripts/read_article.py <item_url> [<item_url> ...] \
      --out-dir sources/blogwatch/raw --date <YYYY-MM-DD>
   ```
   Then write one inbox note per item with the template below — title, source URL, feed, the
   entry's own excerpt, date — and stamp the returned `path` as `raw_extract:`. If an item's
   extraction returns `ok: false`, still write the clip with `raw_extract: none` and the
   extraction-failed line from the template; a failed preservation is a visible caveat, never a
   silent omission, and it does not by itself lower `confidence` (that field records whether the
   *item* is real and recent). Name the preserved/failed counts in the run summary.
   Do **not** distill the article here; the sweep does that. **Why preservation is not optional
   (measured 2026-09-28):** a pre-registered benchmark (test 2, `C:/bench/t2-currency/`) found the
   system knew 11 of 17 sampled developments only as headlines — e.g. OpenAI's GPT-6 prompt-caching
   post was captured, but not its 30-minute reuse window — because this skill kept only the feed
   excerpt and nothing downstream ever fetched the page (0 of 1,371 blogwatch clips had a preserved
   extract). The same defect was fixed for intel-scan and ai-pulse on 2026-08-02 and never here.
5. **Update state.** Set each feed's `last seen` to its newest item and `last
   checked` to today. Write the watchlist back.
6. **Write the review report (HTML).** Write one **self-contained HTML report** to
   `output/blogwatch/<YYYY-MM-DD>.html` using the single-file template-injection
   pattern from `*howto html report template*` (no build toolchain). This is
   the review surface — the day's **new posts grouped by feed**, each row: title (linked
   to `source_url`), the entry's own excerpt, published date, `fetch_method`, and `confidence`
   (visibly flag every `confidence: low` row — see *Confidence flag*). Include a short header line (feeds checked / new items /
   empty / errored) and, if the candidate table is non-empty, a small **"Candidate feeds
   awaiting adoption"** note. A run with **0 new** still writes a minimal report ("0 new
   today") so the artifact is always current.
   - **Surfacing (mirror ``intel-scan``):** always *write* the file. **Interactive run**
     (the operator ran "check my blogs" himself): auto-open it — serve `output/blogwatch/`
     over a localhost HTTP server (background) and navigate a fresh Chrome MCP tab to it
     (the extension blocks `file://`); screenshot to confirm. **Unattended run** (3:45am
     Cowork routine, no browser): skip opening; just record the report path in the run
     entry. Do **not** render the PDF here — the local `Second Brain - Reports to PDF` task
     (Chrome headless, daily 11:00pm) converts this HTML into
     `output/reports/blogwatch/<date>.pdf`, the central review destination. See
     `agent-os/docs/routines.md`.
7. **Report.** Summarize feeds checked / items added / empty / errored / **low-confidence**, and
   name the HTML report path. If any clip is `confidence: low`, name the count so degraded captures
   never hide inside the total. **If the candidate table is non-empty, name the count** ("2 candidate feeds
   nominated by intel-scan awaiting adoption — say 'adopt candidates' to start watching
   them"), so a discovery never dead-ends. Remind the user that `process my inbox` will
   distill and file the new clips.

## Inbox clip note template
```markdown
---
type: clip
source: blogwatch
date: <item published date, else today>
feed: <feed name>
source_url: <item url>
fetch_method: <feed_parse | web_fetch | exa | chrome-fallback | websearch>
raw_extract: <path returned by read_article.py | none>
confidence: <high | low>
tags: [inbox, blogwatch]
---
# <item title>

<the entry's own summary/excerpt — 1–3 sentences, verbatim or lightly trimmed>

**Why captured.** New post from <feed> on your blogwatch list.
**Source.** <item url> · published <date>
```

If `confidence: low` (single unconfirmed signal — see *Confidence flag* above), add this line
right under the excerpt so the sweep doesn't treat the capture as verified:
`> ⚠️ Low-confidence capture: single unverified fetch (<snippet-only | gated/blocked | unhydrated>); excerpt and/or recency not corroborated a second way.`
(For the specific WebSearch case, name it: `… (WebSearch snippet fallback) …`.)

If `raw_extract: none`, add this line right under the excerpt:
`> ⚠️ Page not preserved: read_article.py failed (<its error, first line>). The excerpt is the only record of this item's content.`

## Examples
See `examples/sweep.md` for an annotated run (one new post, one empty feed, one new
feed added).

## Failure modes
- **Backfill flood** on a feed's first check → guard: cap first-run intake to the
  newest N (default 3); only the `last seen` marker matters afterward.
- **Duplicate clips** if state isn't written → always update `last seen` before
  reporting success; ``distill`` also dedupes by URL as a backstop.
- **HTML page instead of a feed URL** → resolve the real RSS/Atom endpoint when
  adding; if none exists, note the feed as "scrape" and use `mcp__exa__web_search_exa` (domain-scoped, date-filtered).
- **Date-less or GUID-less feeds** → fall back to hashing title+link for the marker.
- **Stale items returned as new** (a fetch tier hands back posts *older* than the feed's own
  marker, framed as if they were newer) → this is the **#1 failure** on any LLM-mediated tier.
  Guard: tier 1 (`read_feed.py`) removes the model from the read path entirely. If you are on
  tier 2+ for a feed, date-check **every** returned item against the marker before clipping,
  and drop any item you cannot date. See *The summarizer failure*.
- **Compressed feed returns `[binary data]` / empty** (gzip/brotli) → historical, from the
  Cowork `mcp__workspace__web_fetch` era. Tier 1 decompresses gzip/deflate itself and Claude
  Code's `WebFetch` handles it too, so this has not recurred in the logged runs. If it ever
  does: a binary result is NOT an empty feed — escalate, never log it as "0 new."
- **Feed only recoverable via WebSearch** → coverage is degraded (snippet excerpts, fuzzy
  dates). Tag `fetch_method: websearch`, set `confidence: low` unless a second-way check
  confirms the item (see *Confidence flag*), add the low-confidence warning line, and call it
  out in the run summary. A partial/degraded feed (e.g. only the newest item confirmed) is
  fine to capture — just mark `last checked` with a `(partial)` note.
- **Silent bad capture** (snippet read as full text, gated teaser read as the whole post, page
  snapshotted before JS hydrated) → this is the #1 *invisible* failure: no error, just a
  confidently wrong clip. Guard: the `confidence` flag + one cheap second-way confirmation before
  trusting a single thin signal; when unconfirmed, mark `low` and hold `last seen` provisional.

## Candidate feeds (the intel-scan promote hook)
Blogwatcher watches a **fixed, hand-curated** set — that's its whole value: deterministic,
complete coverage of sources *you* chose. ``intel-scan`` does the opposite — probabilistic
discovery over the open web from the vault's priorities. The two are wired one-way so discovery
can *feed* subscription without ever destabilizing it:

- **intel-scan nominates, never adopts.** When a domain produces high-signal findings across
  multiple intel-scan runs, intel-scan appends it to the **Candidate feeds** table (append-only).
- **Blogwatcher never fetches candidates.** They're inert suggestions; the active table alone is
  swept every run, so coverage stays deterministic. No run's behavior depends on what a lens
  surfaced that morning.
- **You promote.** "Adopt candidates" / "watch <domain>" moves a row into the active table (URL
  resolved/confirmed), or delete it to decline. Human governs automation (operating-principles #5).

This is deliberately **not** a reseed: the watchlist is never regenerated from intel-scan, only
*added to* by explicit promotion. A wholesale reseed would make "check my trusted feeds" depend on
a probabilistic scan and could silently drop feeds — the exact failure blogwatcher exists to avoid.

## Optimization opportunities
- Group feeds by area and tag clips with that area so the sweep files them faster.
- A scheduled `/loop` or cron could run this unattended; today it's Claude-driven.
- Promote a high-signal feed straight to ``web-research`` for a deeper pass.

## Dependencies
- **Python 3 on PATH** (`py` on Windows — verified 3.13.0) for `scripts/read_feed.py`.
  Standard library only: no venv, no pip install, no API key. If Python is genuinely
  unavailable, the skill still runs entirely on the Fallback chain (WebFetch / Exa /
  Chrome / WebSearch) at reduced fidelity — say so in the run summary.
- The watchlist file is created on first run.

## Related skills
- `capture` — same frictionless write-to-inbox contract, for session learnings.
- `distill` — the sweep that distills and files these clips.
- `web-research` — when a tracked source warrants a deeper, cited dig.
- `intel-scan` — the priority-driven discovery side; nominates recurring high-signal
  domains into this watchlist's *Candidate feeds* table (you promote — see above).
