#!/usr/bin/env python3
"""
Regression fixtures for sig() stability in wikilint_gate.py.

WHY THIS SUITE EXISTS (the measurement that shaped the fix):
On 2026-08-21 the gate reported *operating principles* in its "baselined issue(s)
now fixed" list while the page was SIX DAYS MORE STALE than when it was baselined (44d -> 50d).
`lens_input_stale` had no dedicated case in sig(), so it fell through to the generic
    category + "|" + "|".join(str(v) for v in item.values())
which embeds `age_days` and a note string -- both of which change EVERY DAY. The consequence is
that a staleness issue erases itself by worsening: the old signature stops matching, the issue
reads as resolved, and `--update-baseline` would then accept the staler reading as the new normal.

This is the fail-closed-guard-silent-degradation shape aimed at a check's own bookkeeping: the
signal degrades in the direction of looking clean, and nothing announces it. The two neighbouring
cases (`fm_missing`, `verifiability_missing`) already carried "keep page-stable" comments -- the
pattern was known, `lens_input_stale` just never got its case.

WHAT IS PINNED HERE, and why each case is needed:
  1. Stable under worsening  -- the fix itself.
  2. Distinct across pages   -- the inverse failure. A sig that collapsed everything to a constant
                                would satisfy (1) and be useless.
  3. Worsening != resolved   -- the bug as actually observed, at the level it was observed
                                (baseline set-diff), not just the pure function.
  4. Genuinely fixed IS resolved -- THE SILENT BRANCH. A sig that never matched anything would
                                pass (1) and (3) while permanently breaking the ratchet, and
                                nothing in the gate's output would say so. This case is a real
                                fixture, not an absence of one.

Run:  py test_gate_signature_stability.py     (exit 0 = pass)
"""
import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
GATE = HERE.parent / "scripts" / "wikilint_gate.py"

_spec = importlib.util.spec_from_file_location("_wikilint_gate", GATE)
gate = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gate)

PAGE = "*operating principles*"
OTHER = "*work*"


def stale(page: str, age: int) -> dict:
    """A lens_input_stale item exactly as wiki_lint.py emits it."""
    return {"page": page, "age_days": age, "note": f"unverified {age}d (threshold 30d)"}


def main() -> int:
    failures: list[str] = []

    # --- 1. stable under worsening staleness (the fix) ---------------------
    s44 = gate.sig("lens_input_stale", stale(PAGE, 44))
    s50 = gate.sig("lens_input_stale", stale(PAGE, 50))
    if s44 != s50:
        failures.append(
            "sig() changes as a page gets staler -- a staleness issue erases itself by "
            f"worsening (44d={s44!r} vs 50d={s50!r})")

    # --- 2. distinct across pages (guards the over-collapse inverse) -------
    if gate.sig("lens_input_stale", stale(OTHER, 32)) == s50:
        failures.append(
            "two different pages share one signature -- sig() has collapsed to a constant, "
            "which would satisfy case 1 while making the baseline meaningless")

    # --- 3. a WORSENING page must not count as resolved --------------------
    # Mirrors main(): resolved = baseline - all_sigs(report)
    baseline = {s44}
    report_worse = {"lens_input_stale": [stale(PAGE, 50)]}
    flat_worse = set().union(*gate.all_sigs(report_worse).values())
    if baseline - flat_worse:
        failures.append(
            "a page that got MORE stale was counted as a fixed baselined issue -- this is the "
            "2026-08-21 defect verbatim (baselined at 44d, reported at 50d, listed as fixed)")

    # --- 4. THE SILENT BRANCH: a genuinely fixed page must count as resolved
    # If sig() ever stopped matching real reports, cases 1 and 3 still pass and the ratchet
    # silently never tightens again.
    report_fixed = {"lens_input_stale": [stale(OTHER, 31)]}   # PAGE re-verified, gone from report
    flat_fixed = set().union(*gate.all_sigs(report_fixed).values())
    if not (baseline - flat_fixed):
        failures.append(
            "a re-verified page was NOT counted as resolved -- the ratchet can no longer "
            "tighten, and the gate reports success while doing nothing")

    # --- 5. the generic fallback is still reachable for other categories ---
    # Not a bug: scalar items (e.g. mirror_promotion) are already stable under it. Pinned so a
    # future refactor of sig() does not silently drop the fallback.
    if gate.sig("mirror_promotion", "some-file.md") != "mirror_promotion|some-file.md":
        failures.append("the scalar fallback in sig() changed shape -- mirror_promotion sigs moved")

    for f in failures:
        print("FAIL:", f)
    if failures:
        return 1
    print("PASS: lens_input_stale sigs are page-stable under worsening age, distinct across "
          "pages, exclude worsening pages from 'resolved', and still detect genuine fixes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
