#!/usr/bin/env python3
"""
Regression fixtures for the intel-opportunity fold-drift check in wiki_lint.py.

WHY THIS SUITE EXISTS (the measurement that shaped the check):
On 2026-07-26, "a knowledge page outside the ledger back-references OPP-x" was measured against
the real ledger: PERFECT RECALL (12/12 folded rows had one) and ZERO PRECISION (11/11
genuinely-open rows had one too). Both classes look identical from the page side, because a
residue-bearing row's *content half* gets folded as well. So the discriminator can never be the
back-reference — it is the row's `Close-on-fold` classification. This suite pins that
discrimination in place: the check must fire on `true` and stay silent on `false`.

The silent branch is the one that matters most. A check returning 0 because its regex broke is
indistinguishable from one returning 0 because the vault is clean (concepts/
fail-closed-guard-silent-degradation) — so every case below asserts a *specific* verdict, and
the `false` fixture is a real fixture, not an absence of one.

Run:  py test_opp_fold_drift.py     (exit 0 = pass)
"""
import json, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
WIKI_LINT = HERE.parent / "scripts" / "wiki_lint.py"

LEDGER = """---
type: feed
---
# Intel Opportunities

| ID | Status | First seen | Last flagged | Hits | Move (short) | Where it stands |
|---|---|---|---|---|---|---|
| OPP-content-only-open | 🟢 open | 2026-07-01 | 2026-07-02 | 1 | fold a thing | folded already |
| OPP-residue-open | 🟢 open | 2026-07-01 | 2026-07-02 | 1 | build a thing | content half folded |
| OPP-unclassified-open | 🟢 open | 2026-07-01 | 2026-07-02 | 1 | unclear | no classification |
| OPP-content-only-closed | ✅ actioned | 2026-07-01 | 2026-07-02 | 1 | fold a thing | done |
| OPP-never-folded | 🟢 open | 2026-07-01 | 2026-07-02 | 1 | fold a thing | not folded yet |

## Open — detail

### OPP-content-only-open 🟢
**Close-on-fold.** true — the fold is the whole move.
**Move.** Fold it.

### OPP-residue-open 🟢
**Close-on-fold.** false — the move is an external build the sweep cannot do.
**Move.** Build it.

### OPP-unclassified-open 🟢
**Move.** Something, unclassified.

### OPP-content-only-closed ✅
**Close-on-fold.** true — the fold is the whole move.
**Move.** Fold it.

### OPP-never-folded 🟢
**Close-on-fold.** true — the fold is the whole move.
**Move.** Fold it.

## Actioned / dismissed / parked — detail
"""

# A knowledge page carrying the folds. Note OPP-never-folded is absent here on purpose.
TARGET = """---
type: concept
---
# Target concept
A section citing *OPP-content-only-open*.
Another citing *OPP-residue-open*.
A third citing *OPP-unclassified-open*.
And one citing *OPP-content-only-closed*.
"""

# Bookkeeping surface: log.md names an OPP as a RUN RECORD, which is not a fold. This fixture
# guards the precision fix — before it, three rows read as folded on the first live run purely
# because the sweep log mentioned them.
LOG = """# Log
- sweep #1 flagged OPP-never-folded and re-flagged OPP-content-only-open.
"""

EXPECT_DRIFT = {"OPP-content-only-open"}
EXPECT_UNCLASSIFIED = {"OPP-unclassified-open"}


def build(root: Path) -> None:
    wiki = root / "knowledge"
    (wiki / "feeds").mkdir(parents=True)
    (wiki / "concepts").mkdir(parents=True)
    (wiki / "feeds" / "intel-opportunities.md").write_text(LEDGER, encoding="utf-8")
    (wiki / "concepts" / "target.md").write_text(TARGET, encoding="utf-8")
    (wiki / "log.md").write_text(LOG, encoding="utf-8")
    (wiki / "index.md").write_text("# Index\n*target*\n", encoding="utf-8")


def main() -> int:
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        build(root)
        out = subprocess.run(
            [sys.executable, str(WIKI_LINT), "--vault", str(root), "--json",
             "--skills-compiled", str(root / "nonexistent"),
             "--memory", str(root / "nonexistent")],
            capture_output=True, text=True)
        try:
            report = json.loads(out.stdout)
        except json.JSONDecodeError:
            print("FAIL: wiki_lint produced no parseable JSON")
            print(out.stdout[-2000:], out.stderr[-2000:])
            return 1

    drift = {i["row"] for i in report["opp_fold_drift"]}
    uncl = {i["row"] for i in report["opp_fold_unclassified"]}
    failures = []

    if drift != EXPECT_DRIFT:
        failures.append(f"opp_fold_drift: expected {EXPECT_DRIFT}, got {drift}")
    if uncl != EXPECT_UNCLASSIFIED:
        failures.append(f"opp_fold_unclassified: expected {EXPECT_UNCLASSIFIED}, got {uncl}")

    # Explicit discrimination assertions — each names the failure mode it guards.
    if "OPP-residue-open" in drift:
        failures.append("residue row flagged as drift — the fold-implies-close bug this check exists to avoid")
    if "OPP-content-only-closed" in drift or "OPP-content-only-closed" in uncl:
        failures.append("an already-closed row was flagged — status filter is broken")
    if "OPP-never-folded" in drift or "OPP-never-folded" in uncl:
        failures.append("a row mentioned only in log.md counted as folded — bookkeeping exclusion is broken")

    for f in failures:
        print("FAIL:", f)
    if failures:
        return 1
    print("PASS: fires on Close-on-fold:true, silent on false, ignores closed rows and log.md-only mentions")
    return 0


if __name__ == "__main__":
    sys.exit(main())
