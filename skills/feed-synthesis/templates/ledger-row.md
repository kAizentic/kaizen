# Ledger row template — corrections into `*intel opportunities*`

A **correction** (a standing vault claim contradicted or aged out) is appended to the
existing opportunity ledger rather than to a bucket of this skill's own. That ledger is
already the vault's durable, deduplicated backlog with a triage ritual the operator runs
("triage my intel opportunities"); adding a second backlog would split the queue.

Direction candidates never come here — they go to the walled bucket in the rolling
report and reach *system trajectory* only through approval at Review.

## Row shape (match the ledger's existing columns exactly)

```
| OPP-<slug> | 🟢 open | <first seen> | <last flagged> | <hits> | <move, one line> | <where it stands> |
```

- **ID** — stable `OPP-<kebab-slug>`. **Dedup key.** If a row already covers the same
  move on the same vault page, **bump** `Last flagged` + `Hits` on that row; never add
  a second. This mirrors `intel-scan`'s Stage 4b contract.
- **Status vocab** (unchanged): `🟢 open` · `✅ actioned` · `⏸️ parked` · `dismissed` ·
  `stale`. A correction always opens as `🟢 open`.
- **Move** — the *action*, not the finding. "Verify whether carousel-first is still the
  right default for *social-content*" beats "carousel reach is declining."
- **Where it stands** — name the tied page, both evidence bases, and the recommended
  next skill.

## Mark the provenance

Every row this skill writes carries **`via: feed-synthesis`** in the "Where it stands"
cell. The ledger is shared with `intel-scan`, and the two produce different things: an
intel-scan row comes from *new external signal*, a feed-synthesis row comes from
*re-reading material already harvested*. Triage should be able to tell them apart —
and if these rows turn out to be consistently lower-value, the tag is what makes that
visible instead of invisible.

## Worked example

```
| OPP-social-carousel-reach-decline | 🟢 open | 2026-07-19 | 2026-07-19 | 1 |
Verify whether carousel-first is still the right default for *social-content* +
the content pipeline given a 2026 reversal signal | via: feed-synthesis —
4 independent trackers show carousel reach declining, contrary to the
Socialinsider/AuthoredUp benchmarks the standing rule rests on. Stakes 9/10
(drives the engine's default output format). Asymmetry 1: counter-set is newer and
distinct-origin but an order of magnitude smaller-N → **verify, don't flip** |
```

## The one rule that is not negotiable

**Flag and recommend only — nothing here auto-starts** (operating-principles #5), and
this skill never edits the page whose claim it contradicts. The fold is a curator
decision made downstream by ``distill`` after the operator approves it at Review.
