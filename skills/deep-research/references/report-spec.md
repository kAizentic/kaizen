# Reference — Report Spec

What the Stage 8 HTML report must contain. Built with `web-artifacts-builder`, bundled to a
single self-contained `report.html`. Data source: `findings.json` with `cost-frame.json` merged in
as `cost_frame` (both inlined into the bundle).

## Required components

1. **Header** — topic, the decision it informs, generated date, scope chips (recency,
   competitors, sources used).
2. **Executive summary** — the 3–5 takeaways from `findings.json.executive_summary`, prominent
   and scannable, each with its confidence.
3. **Controls** — filter by **outcome** (chips/tabs) and sort by **confidence** (and optionally
   by stance). Filtering is the core interaction; it must be instant and obvious.
4. **One section per outcome** — rendered from `outcomes[]`. Each finding is a card showing:
   - the **claim**;
   - a **confidence badge** (show the raw 0–1 number, color-graded — not a symbol);
   - a **stance tag** (reinforces / challenges / flags) — the lens take;
   - the **`pmm_take`** line, labelled *PMM take* in `pmm` mode and *Expert take* in `subject`
     mode (read from `findings.json.lens_mode`);
   - a **single-source flag** where `single_source` is true;
   - **expandable source cards**: title, **origin badge** (primary/derivative), date, outbound
     link, and `discovered_via` provenance.
5. **Contradiction callouts** — where a finding has `contradictions`, surface both sides and the
   resolution path visibly (don't bury it).
6. **Cost / Economics panel** — render `cost_frame` (from `cost-frame.json`) when
   `cost_frame.applicable` is true; when false, render a one-line "no spend decision — cost framing
   N/A: <reason>". The panel shows the three deliverables:
   - **Substrate TCO** — a compact table with **two columns, incremental vs. fresh**, rows for each
     cost line (label · amount · kind), plus the *entitlement-not-sufficient* note and the
     *annual-committed-up-front* note called out.
   - **Cost-to-prove** — the minimum-pilot budget number **and the recommended hard cap**, fixed vs.
     variable-capped split, and the calibration note.
   - **Toll-vs-value** — the vendor toll, our value share, and the positioning consequence.
   - **Confidence honesty:** any figure with `first_party: false` wears a **"vendor-sourced" tag**;
     `cost_frame.gaps[]` (unpriced items) render like the gaps panel. Emphasize `$` amounts.
7. **Gaps & next research panel** — render `gaps[]`: what wasn't covered, the impact, and the fix
   (e.g. "connect own Ahrefs account"). This is the honest-gaps invariant made visible.

## Design direction
- **Default design is `references/report-template.html`** — an "intelligence dossier" look that is
  the standard unless the user asks otherwise. Its hallmarks (match these on any custom build too):
  - **Dark masthead** (near-black, oxblood rule): brandline, serif headline, dek, the "decision it
    informs" line, a **stat strip** (offerings / findings / outcomes / sources / gaps), scope pills.
  - **Sticky toolbar** with outcome **filter chips showing per-bucket counts** + a confidence sort.
  - **Structured offering cards** for the Recommended-Offerings bucket: rank badge, name + tier, and
    a **labeled spec grid** (Package·land / Managed·expand / Buyer / Delivery) parsed from the
    claim's `PACKAGED:`…`WHY NOW:` labels, plus a gold **"why it wins now"** callout. Biggest
    scannability win — never render an offering as one run-on paragraph.
  - **Confidence as a meter** (bar + 0–1 number + High/Moderate/Low), not just a badge.
  - **Emphasis pass**: bold `$` amounts and `%` figures so numbers pop.
  - Warm-paper body, serif headings + sans micro-labels — **not** centered layouts, purple
    gradients, or the Inter font.
- Confidence and origin readable at a glance (color + number/label) without expanding every card.
- Self-contained: no external network calls at view time; inline the data at the template's
  `__FINDINGS_JSON__` placeholder.
