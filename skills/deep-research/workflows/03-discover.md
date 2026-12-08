# Stage 3 — Discovery

**Goal:** run the active queries against their sources and collect candidate items with
provenance. **Glue, not logic:** route to existing skills; do not reimplement search.

## Routing table

| `source` in query-plan | Invoke | Notes |
|---|---|---|
| `web` | ``web-research`` (Exa `mcp__exa__*`; WebSearch/WebFetch fallback) | semantic search + find-similar; dedupe, drop SEO-spam |
| `vault` | `mcp__obsidian__search_vault_smart` + `get_vault_file` | what we already know/own |
| `notion` | ``notcrawl`` | local index first; live `notion-search` fallback |
| `granola` | ``graincrawl`` | local index first; transcript on demand |
| `feeds` | ``blogwatcher`` | recent items from watched feeds |
| `ahrefs` | Ahrefs MCP (`mcp__claude_ai_Ahrefs__*`) | **optional** — keyword volume, competitor pages, domain authority, brand-radar |

## Steps

1. For each `active` query, invoke its source. Collect candidates as
   `{query_id, outcome, source, title, url, date, snippet}`.
2. **Detect-and-skip unavailable sources.** Before invoking, confirm the connector/tool is
   present this session. If not (e.g. Ahrefs revoked, Granola not connected): mark the query
   `skipped`, append a gap (`{outcome, missing_source, impact}`) for `findings.json.gaps[]`, and
   continue. Never fail the run over a missing optional source (invariant #4).
3. **Track provenance per candidate** — which query and source produced it. This drives the
   "primary vs. derivative" tagging in Stage 4 and the source cards in the report.
4. **Guard the echo chamber** (from `web-research`): when many hits trace to one origin, keep the
   primary and note the derivatives; count distinct *origins*, not URLs.
5. Cap per query to the strongest ~5–8 candidates; quality over volume.

Hold the candidate list (in-context or a scratch `candidates.json` in the run folder) and
proceed to Stage 4.
