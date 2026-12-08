# Near-Duplicate Detector — Spec

_Component 1 of the distill deterministic pre-filter stage (Step 1.5, v1.3.0)._

## Purpose
A deterministic gate that answers **"have I already got this — and if it's similar-but-not-identical,
which existing page does it update?"** using lexical overlap math, not per-item LLM judgment. It does
double duty:

1. **Noise cull** — removes exact/near re-clips (blogwatcher ↔ intel-scan double-clips, syndicated
   copies, insights-snapshot overlap) before they reach the distill queue.
2. **Route, don't judge** — converts *new-page vs. update-existing-page* from a judgment call into a
   routed decision, directly serving the skill's "**Incremental, no duplicates**" hard rule with math
   instead of vigilance.

It is **not** a semantic/paraphrase detector. Catching a genuine reframing of the same idea in new
words is the LLM's job; MinHash is supposed to let that pass as `new`.

## Where it runs
Between Phase 1 *collect* (Procedure Step 1) and Phase 2 *distill* (Step 2). It reads the collected
inbox batch, compares against the existing vault, and emits a routing manifest. **It distills nothing,
deletes nothing, and never gets the last word on discard** — everything except a confirmed re-clip's
redundant inbox copy survives to the LLM.

## Algorithm
1. **Corpus.**
   - _New_: the collected inbox items (already read in Step 1).
   - _Existing_: filed pages under `sources/**` and `knowledge/**` (skip `.cache/`, `archive/`).
2. **Normalize** each doc → token stream:
   - strip YAML frontmatter, code fences, and markdown syntax (`#`, `*`, `[]()`, `>`, tables);
   - lowercase; strip punctuation; collapse whitespace;
   - rewrite every URL to its bare **registrable domain** (so re-clips differing only by tracking
     params/anchors still match);
   - keep stopwords (docs are short; removing them hurts recall more than it helps).
3. **Shingle**: overlapping **k-word** shingles, `k = 5`.
4. **MinHash signature**: `NUM_PERM = 128` permutations, **fixed seed** (determinism). Pure-stdlib
   implementation preferred (~40 lines over `hashlib`); reach for `datasketch` only if/when the corpus
   grows enough to need LSH.
5. **Compare** each inbox item against every other inbox item **and** every existing page. Estimated
   Jaccard `J` = fraction of matching MinHash slots. The vault is small (< ~1–2k docs) so pairwise
   `O(n·m)` is fine; add MinHashLSH banding only if it grows.

## Signature cache
Mirror the graincrawl/notcrawl "local index, refreshed only when stale" pattern.
- File: `knowledge/.cache/near-dup-index.json`.
- Keyed by path → `{ mtime, sha1, sig, size }` (`size` = shingle count, needed for containment).
  Recompute a doc's signature only when `sha1` changes. Full rebuild when `index_version`, `k`,
  `num_perm`, or `seed` changes (params mismatch → old entries ignored).

## Self-match guard (`--run-start`)
The procedure preserves each inbox item's original into `sources/` in Phase 1, *before* this gate
runs — so a naïve vault scan would match every inbox item against its own just-saved copy and drop the
entire batch. The skill passes `--run-start <heartbeat timestamp>` (ISO-8601 or epoch); filed pages with
`mtime ≥ run-start` are excluded from the comparison corpus. Semantics: "compare this run's inbox against
everything that existed *before* this run started." Validated: without the flag a genuinely-new item
false-drops against its fresh original; with it, `new`. **The skill must always pass it.**

## Decision bands
Two metrics, because they answer different questions. **Jaccard** (symmetric overlap) is right for
"same document." **Containment** (`|A∩B| / min(|A|,|B|)`) is right for "this substantially repeats an
existing page but adds material" — the update case — where symmetric Jaccard is misleadingly low
because the union is large. MinHash estimates Jaccard directly; containment is derived from that
estimate plus each doc's shingle count (`|A∩B| = J·(|A|+|B|)/(1+J)`), so both are deterministic and
need no extra passes. Evaluated in priority order:

| Band | Test | Verdict | Downstream action (Step 2) |
|---|---|---|---|
| Near-identical | `Jaccard ≥ 0.90` | `drop` | Remove the redundant **inbox copy**; note dedupe with matched path + score. **Requires the match to be a filed page** (`sources/` or `knowledge/`); if the top match is another *inbox* item, keep one and `drop` the rest. |
| Overlapping | `Containment ≥ 0.55` (and not a drop) | `update` | Open the matched page and fold new material in — do **not** create a new page. |
| Novel | below both | `new` | Normal read-vs-reuse distill routing. |

Worked example (validated): a note that repeats a whole filed page and appends one new paragraph scores
`J ≈ 0.77`, `C ≈ 1.00` → `update` (not `drop` — the appended material must survive; not `new` — it's not
a fresh node). Drop stays Jaccard-only so a long doc that merely *contains* a short existing page isn't
wrongly discarded.

Thresholds are **starting calibration**, defined as named constants at the top of the script (not
inline) so tuning is a one-line edit. Recalibrate against a labeled sweep once there's override data.

## Output manifest
Written to `knowledge/.cache/prefilter-manifest.json`; the distiller consumes it in Step 2.

```json
{
  "generated": "2026-07-02T14:03:00-05:00",
  "index_version": 1,
  "params": { "k": 5, "num_perm": 128, "seed": 1, "bands": { "drop_jaccard": 0.90, "update_containment": 0.55 } },
  "items": [
    { "inbox": "inbox/ahrefs-agentic.md", "verdict": "update", "match": "*2026 07 01 feed digest*", "jaccard": 0.41, "containment": 0.82 },
    { "inbox": "inbox/geo-audit-reclip.md", "verdict": "drop",   "match": "sources/articles/geo-audit.md",             "jaccard": 0.94, "containment": 1.00 },
    { "inbox": "inbox/new-webinar.md",      "verdict": "new",    "match": null,                                          "jaccard": 0.18, "containment": 0.22 }
  ]
}
```

## Safety — false-negative discipline
- **`drop` hard-removes only the inbox copy**, never a canonical page or a `sources/` original, and
  only when the match is a confirmed filed page. The original is already preserved from Phase 1.
- **Everything else routes; nothing is deleted on a maybe.** `update` and `new` both survive to the LLM.
- **Script suggests, judgment ratifies.** The distiller may override any band when it's plainly wrong
  (paraphrase mis-scored as `drop`; a real update mis-scored as `new`). **Every override is logged** in
  the sweep report so thresholds can be recalibrated — overrides are the training signal.
- **Observability.** Log per run: counts by verdict, override count, and the min/median/max `J` of the
  `drop` set, into the `log.md` sweep row. A run that drops nothing still logs `drop 0` (silence must
  never be indistinguishable from failure — same rule as the heartbeat).

## Non-goals
- Semantic paraphrase / cross-lingual dedup — LLM territory.
- A "value score." Value = relevance-to-the operator = taste = the LLM's job (and, per
  `*three ai moats*`, the thing not to automate away). This gate only measures redundancy.
- Graph-centrality ranking — a tiebreaker at most, never a verdict (god nodes track recent capture
  density, not core importance).

## Build notes
- **Location**: `library/scripts/inbox-prefilter/near_dup.py` (Python 3, stdlib-only target).
- **Invocation**: from the skill via the Bash tool — `python library/scripts/inbox-prefilter/near_dup.py`.
  On Windows also runnable as `& python ...` in PowerShell. Deterministic given the fixed permutation seed.
- **Args**: `--vault . --inbox inbox --out knowledge/.cache/prefilter-manifest.json`
  `--run-start <heartbeat ISO> --drop 0.90 --update 0.55`. `--run-start` is the Step-0 heartbeat
  timestamp (see self-match guard, above) and should always be passed; `--drop` (Jaccard) and
  `--update` (containment) bands are overridable for calibration runs.
- **Validated** against a synthetic fixture: re-clip→`drop` (matched filed page), intra-batch twin→one
  `new` + one `drop`, contains-page-plus-append→`update` (J 0.77 / C 1.00), unrelated→`new`, and the
  `--run-start` guard preventing a fresh-original false-drop.
- **Exit**: `0` on success (manifest written), non-zero on error → skill falls back to the manual
  duplicate check and notes the fallback in the report.

## Follow-on gates (same pre-filter stage, later versions)
Scaffolded, not yet built — order of leverage: **source-tier weighting** (queue ordering),
**structural quality floor** (boilerplate/empty cull, routes to holding not delete), **staleness decay**
(archive candidates), **domain/keyword blocklist** (known spam). Each is deterministic, each routes
rather than discards, and each keeps the taste call with the LLM.
