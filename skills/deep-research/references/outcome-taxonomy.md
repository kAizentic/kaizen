# Reference — Outcome Taxonomy

The organizing spine of a run. Findings, queries, and report sections are all keyed to these
buckets. Default below; **overridable per run** in Stage 0.

## Subject mode — decision-derived buckets (`lens_mode: subject`)
When the research isn't a marketing question, don't borrow the PMM buckets. Derive 3–6 buckets
from the decision the research informs: each bucket is a sub-question whose answer would move that
decision, phrased in the SME's terms. Example — *pricing a custom AI build*: Effort & scope ·
Market day rates · Published comparables · Buy-vs-build ceiling (SaaS alternatives) · Pricing
structure & risk. **Economics/Cost-to-Adopt stays standing** in subject mode under the same rule
below. The override rules at the end apply unchanged.

## Default PMM outcomes (`lens_mode: pmm`)

| Bucket | The question it answers | Typical evidence |
|---|---|---|
| **Positioning** | How is this category/player positioned? What's the differentiated value and the wedge? | category narratives, homepages, analyst framing, founder messaging |
| **Competitive** | Who competes, on what, and how are they moving? | competitor sites, launches, pricing, changelogs, teardown coverage |
| **ICP / Audience** | Who buys, what jobs-to-be-done, what pains, what segments? | case studies, reviews, community threads, user research |
| **Messaging** | What language/claims/proof are used? What resonates? | copy, taglines, ad/landing language, social proof |
| **GTM / Channel** | How does it reach market — motion, pricing, partners, distribution? | pricing pages, partner pages, GTM commentary, hiring signals |
| **Market signals** | Where is the market heading — trends, funding, demand, SEO/search? | trend reports, funding news, search/keyword data, filings |
| **Economics / Cost-to-Adopt** *(standing)* | What must the buyer spend on the vendor's substrate to adopt this, what's the minimum to prove it, and how much of the outlay is a vendor toll vs. value we capture? | vendor pricing pages (first-party), licensing/SKU terms, unit-economics/metering docs, per-seat/usage calculators, pilot-cost breakdowns |

## The standing Economics bucket
**Economics / Cost-to-Adopt is a *standing* bucket, not an optional one** — whenever the research
informs a **buy / adopt / build** decision, it is included by default and drives its own discovery
(Stage 2 auto-generates cost sub-queries; Stage 6 frames them). It is the only bucket with a
dedicated downstream stage (**Stage 6 — Cost Framing**). Drop it **only** for research that informs
no spend decision at all (e.g. a pure market-trends scan) — and when you drop it, say so in `brief.md`
(honest gap), never silently. See `workflows/06-cost-frame.md` for the three deliverables it produces.

## Override rules
- The user may **drop** buckets (e.g. a pure competitive scan = Competitive + Positioning only,
  Economics dropped with a stated reason), **add** buckets (e.g. "Regulatory"), or **replace** the
  taxonomy entirely.
- Whatever set is chosen is written into `brief.md` and used verbatim as the keys in
  `query-plan.json` (`outcomes`) and `findings.json` (`outcomes[].name`), and as the report
  sections.
- Keep buckets mutually distinct and decision-relevant — each should map to a move the user
  could make. If a bucket wouldn't change a decision, drop it (strategy = exclusion).
