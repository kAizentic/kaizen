# Stage 6 — Cost Framing

**Goal:** turn the Economics/Cost-to-Adopt evidence into decision-useful cost intelligence — *what
the buyer must spend to adopt the thing under study, the minimum to prove it, and how much of that
spend is a vendor toll vs. value we capture.* **Artifact:** `cost-frame.json` (shape in
`references/findings-schema.json`, `cost_frame` definition). Free/local reasoning over evidence
already gathered, **plus** targeted first-party price verification (below) — no broad new discovery.

## Why this is a standing stage
Cost framing is exactly the research-and-discovery output that a bare finding list omits: a reader
learns *what a thing is* but not *what saying yes costs them*. This stage makes the cost of adoption
a first-class, never-skipped deliverable whenever the research informs a **buy / adopt / build**
decision.

**Applicability gate (run first):** is there a spend decision here?
- **Yes** → produce the three deliverables below. Mandatory.
- **No** (pure trends/landscape scan, no adoption or purchase in view) → write
  `cost-frame.json` with `{ "applicable": false, "reason": "<one line>" }` and proceed. This is an
  **honest N/A, recorded — never a silent skip** (invariant 4).

## The three deliverables

### 1. Buyer / adoption substrate TCO
What the ICP must pay the **vendor's substrate** to run this at all — not our price, *their* cost of
saying yes.
- **Split incremental vs. fresh:** what's *incremental* to a buyer who already owns the base vs. the
  *fresh-purchase* all-in for one who doesn't. These are very different asks; report both.
- **Decompose** into: base/entry license, required add-ons, and **usage-based / metered** costs
  (per-seat, per-credit, per-call — state the unit and the rate).
- **Two checks that catch the classic misreads (encode both):**
  - **Entitlement ≠ access.** A license/SKU is often *necessary but not sufficient* — a second
    enablement step (admin toggle, usage-based-billing activation, metered-API subscription, provider
    opt-in) can gate actual access. Confirm the *full* path to a working state, not just the line item.
  - **Annual = committed up front.** An annual commitment is the *whole year* obligated the moment
    they sign, not a cancelable monthly. Quote the committed annual figure, not just the /mo teaser.
- **Provenance discipline:** verify prices against **first-party** vendor sources (pricing page,
  licensing guide, official docs). Where only a partner/reseller/blog figure exists, **flag it
  `vendor_sourced` (not first-party)** — never launder it into a confident number.

### 2. Cost-to-prove (minimum feasibility pilot)
The *smallest* spend that reliably answers the question — design the floor, not the ceiling.
- Identify the **one thing the pilot must prove** and the minimum runs/seats/time to see it.
- Sizing heuristic: a real effect shows in a small, sharp test; if it needs a huge N to detect, that
  weak effect is itself a negative signal. Cheapest diagnostic design ≈ most diagnostic.
- Separate **fixed** (committed licenses) from **variable/cappable** (metered usage under a hard cap).
- Give a single **budget number + a recommended hard cap**, and note the live-calibration step
  (measure real unit cost on the first few runs, then re-forecast).

### 3. Vendor-toll-vs-our-value framing
Of the buyer's total outlay, how much is a **platform toll we don't control** vs. **value we
capture**?
- State the toll (the vendor's cut the buyer pays regardless) and its lock-in (annual commitment,
  switching cost).
- The positioning consequence: **our value must visibly clear the toll** — the buyer's mental math is
  "our price *plus* the vendor substrate I had to buy to run it." Name what that means for pricing and
  messaging (this is the hand-off into the Positioning / GTM buckets). In `subject` mode, state it
  as the **decision consequence** instead (what the number means for the choice being made); the
  schema field keeps its `positioning_consequence` name.

## Write `cost-frame.json`
Conform to the `cost_frame` definition in `references/findings-schema.json`. Every dollar figure
carries `source` + `first_party: true|false`. Unpriced/unknowable items go in `cost_frame.gaps[]`
(e.g. "usage rate not public — request quote"), never guessed.

## Fold back into the outcome findings
Also ensure the **Economics/Cost-to-Adopt** bucket in `findings.json` carries the key cost claims as
normal scored findings (so they filter/sort alongside everything else). The `cost-frame.json` artifact
is the *structured* framing the report renders as a dedicated Cost panel; the bucket findings are the
same facts in the standard claim→evidence shape.

On completion, proceed to the Gate (Stage 7, below).

---

# Stage 7 — Gate (human-in-the-loop) — invariant 7: human ratifies the ceiling

The single review before the irreversible report build — it now ratifies **both** the synthesis and
the cost framing.

Present a concise summary in chat:
- **Synthesis:** the exec summary, per-bucket finding counts, top contradictions, the gaps, **and the
  refine-loop result** (best iteration + stop reason). The automated pairwise judge is a *signal, not
  the authority* — if the loop stopped **still short of the exemplar**, say so explicitly: *"synthesis
  below the exemplar bar — recommend review."*
- **Cost framing:** the substrate TCO (incremental vs. fresh), the cost-to-prove number + recommended
  hard cap, and the toll-vs-value split. Call out any figure that is `vendor_sourced` (not
  first-party) and any `cost_frame.gaps[]` — the buyer-facing cost number must wear its confidence.

Ask the user to **approve, adjust, or re-scope** before the report is built. Do not auto-build/publish
(invariant #5). If they adjust, loop back to the relevant stage — often Stage 2 for new queries
(that's how you add *evidence*, which the bounded synthesis loop deliberately cannot), or Stage 6 to
re-frame cost with a corrected assumption. Existing artifacts make this cheap.

On approval, proceed to Stage 8 (report).
