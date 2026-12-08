# Stage 4 — Extract & Normalize

**Goal:** turn candidates into clean, deduplicated, provenance-tagged evidence ready for
synthesis. **Glue, not logic:** use the cleaning skills; pull passages, not whole pages.

## Steps

1. **Extract the load-bearing content** from the top candidates:
   - Web pages → ``defuddle`` (`defuddle parse <url> --md`) for clean markdown; falls back to
     `web-research`'s `get_contents` / `WebFetch` if defuddle is unavailable.
   - Video/audio (YouTube, etc.) → ``transcript-pull`` for a clean transcript.
   - Vault / Notion / Granola hits → already structured; pull the relevant passage.
   Extract only the passages that bear on a finding — not the full document.

2. **Claim-level dedup.** Collapse candidates that assert the same underlying fact. Detect:
   - the same publication under different URLs (alias),
   - commentary/aggregators (e.g. an HN thread *about* an article) — treat as a *signal*, not a
     source; keep the original.

3. **Tag source authority** for each retained passage:
   - `origin`: `primary` (the thing itself — official docs, filings, the product, the author) vs.
     `derivative` (coverage of a primary).
   - `authority` (0–1): a rough, honest judgment from origin + publisher reputation + recency.
     This is triage, not truth (operating principle #15) — keep it coarse.
   - `date`: publication date for the recency component of confidence.

4. Carry provenance forward: each passage keeps `{query_id, outcome, source, url, title}`.

Hold the normalized passages and proceed to Stage 5.
