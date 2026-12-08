---
type: intent-scout-state
last run: <date>
last checked: <date>
last reconciled: <date>
---
# Intent Scout — state + inferred-intent ledger

Durable state for ``intent-scout``. Lives in `knowledge/feeds/` (outside the skill folder)
so it survives skill recompiles. Two parts: the seen-URL dedup list and the ledger.

## Seen URLs (rolling ~30 days)
<!-- one normalized URL per line; prune entries older than 30 days each run -->

## Inferred-intent ledger
Skill **opens and re-flags**; the operator **approves / dismisses** at Review. Never auto-close.

| ID | Direction (one line) | Provenance | Status | First seen | Last flagged | Hits |
|---|---|---|---|---|---|---|
| INT-example | (example row — delete on first real run) | inferred | open | 2026-07-09 | 2026-07-09 | 1 |

### Open-detail blocks
<!-- one block per open/approved intent -->
#### INT-example
- **Direction:** <forward-framed hypothesis>
- **Evidence:** <which operating-layer streams/lines it was inferred from>
- **Findings:** <count in the bucket>
- **Confidence spread:** <n high / n low>
- **Notes:** <review notes, dates>
