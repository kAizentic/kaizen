# Stage 2 — Query Plan

**Goal:** expand the goal into outcome-bucketed, lens-shaped sub-queries. **Artifact:**
`query-plan.json`. This is where the inferred domain expertise becomes concrete: every query is
phrased through the stance from `expertise-lens.md` (search as the topic SME; in `pmm` mode, judge
as the PMM strategist) — never a bare keyword.

## Steps

1. For **each outcome bucket** chosen in Stage 0, generate **2–4 sub-queries**. Each must:
   - target one bucket,
   - use the SME vocabulary from the lens (+ PMM framing in `pmm` mode only), not generic phrasing,
   - name a source to run against (web / vault / notion / granola / feeds / ahrefs),
   - carry a recency window.
2. Prefer a mix of source types per bucket where it helps (e.g. Competitive → web for the
   landscape + internal for what we already know + feeds for recent moves).
3. Mark any query whose source connector is unavailable as `"status": "skipped"` with a reason —
   it flows straight into `findings.json.gaps[]` later. Do not silently drop it.
4. Keep it proportional to the chosen depth: a quick scan might be ~2 queries/bucket; a deep run
   3–4.

## Write `query-plan.json`

Conform to the `queries` block of `references/findings-schema.json`:

```json
{
  "topic": "<topic>",
  "generated": "<date>",
  "outcomes": ["Positioning", "Competitive", "..."],
  "queries": [
    {
      "id": "comp-1",
      "outcome": "Competitive",
      "text": "<lens-shaped query phrased in SME language (+ PMM in pmm mode)>",
      "source": "web",
      "recency": "12mo",
      "status": "active"
    },
    {
      "id": "seo-1",
      "outcome": "Market signals",
      "text": "<keyword volume / SERP query>",
      "source": "ahrefs",
      "recency": "12mo",
      "status": "skipped",
      "skip_reason": "Ahrefs connector not available"
    }
  ]
}
```

**Quality bar before proceeding:** read back the query list — if a query would look identical
without the lens, rewrite it. The point of the pipeline is that the queries are visibly
expert-shaped.

Proceed to Stage 3.
