#!/usr/bin/env python3
"""
Regression fixtures for "days since last sweep" in vault_health.py.

WHY THIS SUITE EXISTS (two measured freezes, a different axis each time):
This one metric has silently frozen TWICE. Both times it returned a valid-looking OLDER date
while newer rows went unseen, and a frozen max date reads exactly like a dead sweep — so the
scorecard sat at RISK on a false signal, which is the failure mode concepts/
red-gate-is-as-untested-as-a-green-one names: a failing gate is a claim, and this one was never
tested.

  1. 2026-08-09 — the date CELL gained an annotation. 115 rows unseen, RISK for 11 days.
     Fixed by widening the cell pattern, with a comment advising "widen the cell again".
  2. 2026-09-22 — the ROW DELIMITER changed. Newer rows are appended at the bottom of log.md as
     bullets (`- 2026-09-22 01:18 | distill - Inbox sweep #251 | ...`) rather than pipe-table
     rows, so the leading `\\|` stopped matching. 18 dates unseen; the board reported "5 days
     since last sweep" on the day sweep #251 ran and committed.

Freeze #2 proves fix #1 generalised along the wrong axis. So the parse is now keyed on the
stable thing — sweeps are NUMBERED and monotonic — and is delimiter-agnostic. These fixtures pin
BOTH historical formats plus the guard, so a third format change cannot pass silently.

THE GUARD IS THE POINT. Cases 3 and 4 below are the ones that matter: a check returning a
plausible number because its regex half-broke is indistinguishable from a correct one
(*fail closed guard silent degradation*), so the monotonic cross-check must be proven to
FIRE, not merely observed not firing on a clean vault
(*prove the check fires before trusting a zero*).

Run:  py test_vault_health_sweep_parse.py     (exit 0 = pass)
"""
import re, sys

# ---------------------------------------------------------------- the parse under test
# Mirrors vault_health.py. Kept in sync deliberately: this suite pins the CONTRACT (which row
# shapes must be seen), so if the script's parse changes shape, this copy must change with it
# and the fixtures below are what prove the change did not narrow coverage.
SWEEP_NUM = re.compile(r"sweep\s*#(\d+)", re.I)
ISO_DATE = re.compile(r"(\d{4}-\d{2}-\d{2})")
LEGACY = r"\|\s*(\d{4}-\d{2}-\d{2})[^|]*\|\s*[^|]*sweep[^|]*\|"


def parse(txt):
    """Returns (last_sweep_date, suspect_note_or_None)."""
    numbered = []
    for line in txt.splitlines():
        m, d = SWEEP_NUM.search(line), ISO_DATE.search(line)
        if m and d:
            numbered.append((int(m.group(1)), d.group(1)))
    legacy = re.findall(LEGACY, txt, re.I)
    dates = [d for _, d in numbered] + legacy
    if not dates:
        return None, None
    note = None
    if numbered:
        hi_date = max(numbered)[1]
        if hi_date != max(d for _, d in numbered):
            note = f"PARSER SUSPECT: highest sweep #{max(numbered)[0]} dated {hi_date}"
    return max(dates), note


# ---------------------------------------------------------------- fixtures
# 1. LEGACY pipe-table row with the annotated date cell — the shape freeze #1 produced.
LEGACY_TABLE = """# Activity Log

| 2026-08-17 22:50 (interactive, user-requested) | distill - Inbox sweep #200 - **processed 3** | detail |
| 2026-08-18 09:10 (unattended, scheduled run) | distill - Inbox sweep #201 - **processed 0** | detail |
"""

# 2. CURRENT bullet rows appended at the bottom — the shape freeze #2 made invisible.
BULLET_ROWS = """# Activity Log

- 2026-09-21 19:01 | distill - Inbox sweep #249 (scheduled/unattended) | started | Heartbeat.
- 2026-09-22 01:18 | distill - Inbox sweep #251 (interactive, user-requested) | **processed 5** | detail
"""

# 3. BOTH formats in one file — the real log.md, which carries a table at the top and bullets
#    at the bottom. The newest sweep is in the bullet region.
MIXED = LEGACY_TABLE + "\n" + BULLET_ROWS

# 4. GUARD TRIP: highest-numbered sweep is NOT the latest-dated. This is what partial parser
#    blindness looks like from the inside, and the note must fire.
NON_MONOTONIC = """# Activity Log

- 2026-09-22 01:18 | distill - Inbox sweep #251 | **processed 5** | detail
- 2026-09-25 03:00 | distill - Inbox sweep #200 | **processed 1** | detail
"""

# 5. A log with no sweep rows at all must report unknown, never a confident zero.
NO_SWEEPS = """# Activity Log

| 2026-09-20 21:28 | intel-scan (blended/daily) | detail |
"""

CASES = [
    ("legacy pipe-table still seen (no regression from fix #1)", LEGACY_TABLE, "2026-08-18", False),
    ("current bullet rows seen (the freeze #2 regression)",       BULLET_ROWS,  "2026-09-22", False),
    ("mixed file resolves to the newest across both formats",     MIXED,        "2026-09-22", False),
    ("guard FIRES when numbering and dates disagree",             NON_MONOTONIC, "2026-09-25", True),
    ("no sweep rows -> unknown, not a confident zero",            NO_SWEEPS,    None,         False),
]


def main():
    failures = []
    for name, txt, want_date, want_note in CASES:
        got_date, got_note = parse(txt)
        if got_date != want_date:
            failures.append(f"  FAIL [{name}]: date {got_date!r}, expected {want_date!r}")
        if bool(got_note) != want_note:
            failures.append(
                f"  FAIL [{name}]: suspect-note fired={bool(got_note)}, expected {want_note}"
                + (f" (note: {got_note})" if got_note else ""))
        if not failures or failures[-1].find(name) == -1:
            print(f"  ok  {name}")

    if failures:
        print("\n".join(failures))
        print(f"\n{len(failures)} failure(s)")
        return 1
    print(f"\nall {len(CASES)} cases passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
