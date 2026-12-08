#!/usr/bin/env python3
"""
Regression fixtures for vault_health.py's UNMEASURABLE guards.

WHY THIS SUITE EXISTS (measured 2026-09-22):
`run_json` collapses a crash, a non-JSON stdout and a 180s timeout into {"_error": ...}. That
value was then read as "0 findings", so every hygiene metric rendered [ OK ]. Measured against
the REAL vault with only wiki_lint failing and nothing else wrong:

    [ OK ]  Broken wikilinks  0      [ OK ]  Inbox backlog          0
    [ OK ]  Orphan pages      0      [ OK ]  Oldest capture         0
    [ OK ]  Unreachable       0      [ OK ]  Days since last sweep  0
    [ OK ]  Frontmatter       0      [ OK ]  Named by a skill      27%
    [ OK ]  Mirror drift      0                      OVERALL: OK

A perfect board, produced by an instrument that never ran. That is
*fail closed guard silent degradation*, and it is the DANGEROUS direction: the sibling
bug fixed the same day (days-since-last-sweep) failed LOUD and was still only caught after 11
days — an all-green board is never investigated at all. Note that the same wiki_lint.py wrapped
by wikilint_gate.py fails open but LOUD by deliberate design; this consumer had inverted that
posture by accident.

WHY THESE CASES AND NOT A SINGLE HAPPY-PATH ASSERTION:
Each guard is a branch that only executes when something upstream is already broken, so it can
never be exercised by a normal run — precisely the untested-branch trap in
*prove the check fires before trusting a zero*. Every case below therefore forces the
failure and asserts the SPECIFIC verdict, and case 1 pins the healthy path so a future "make it
loud" change cannot start crying wolf on a clean vault.

WHY RISK AND NOT A NEW BAND LABEL:
print_console does `icon[b]` and write_html does `colors[b]` — direct subscripts over a
three-key dict. An unrecognised band would KeyError and take down the nightly HTML+PDF task,
turning a reporting bug into an outage. Case 5 pins that every emitted band stays in that set.

Run:  py test_vault_health_unmeasurable.py     (exit 0 = pass)
"""
import importlib.util, pathlib, sys, tempfile

HERE = pathlib.Path(__file__).resolve().parent
SCRIPT = HERE.parent / "scripts" / "vault_health.py"
VAULT = HERE.parents[4]          # the real vault root, used for the healthy-path case

spec = importlib.util.spec_from_file_location("vault_health", SCRIPT)
vh = importlib.util.module_from_spec(spec)
spec.loader.exec_module(vh)
REAL_RUN_JSON = vh.run_json
VALID_BANDS = {"OK", "WARN", "RISK"}


def collect_with(run_json, vault=None):
    vh.run_json = run_json
    try:
        return vh.collect(vault or VAULT)
    finally:
        vh.run_json = REAL_RUN_JSON


def rows(res, group=None):
    return [r for r in res["metrics"] if group is None or r[0] == group]


def main():
    fails = []

    def check(name, cond, detail=""):
        print(f"  {'ok  ' if cond else 'FAIL'} {name}")
        if not cond:
            fails.append(f"{name}{(' -- ' + detail) if detail else ''}")

    # 1. HEALTHY PATH — the guards must stay silent on a working vault.
    res = collect_with(REAL_RUN_JSON)
    hyg = rows(res, "Hygiene")
    check("healthy vault: no hygiene row reads UNMEASURABLE",
          all("UNMEASURABLE" not in r[4] for r in hyg))
    check("healthy vault: every hygiene value is numeric",
          all(isinstance(r[2], int) for r in hyg),
          str([r[2] for r in hyg]))

    # 2. wiki_lint.py DIES — every hygiene row must go UNMEASURABLE/RISK, never 0/OK.
    res = collect_with(lambda s, v: ({"_error": "boom"} if "wiki_lint" in s
                                     else REAL_RUN_JSON(s, v)))
    hyg = rows(res, "Hygiene")
    check("wiki_lint crash: all 5 hygiene rows are RISK",
          len(hyg) == 5 and all(r[3] == "RISK" for r in hyg),
          str([(r[1], r[3]) for r in hyg]))
    check("wiki_lint crash: no hygiene row reports a 0",
          not any(r[2] == 0 for r in hyg))
    check("wiki_lint crash: the reason names wiki_lint",
          all("wiki_lint.py failed" in r[4] for r in hyg))
    check("wiki_lint crash: overall is RISK, not OK", res["overall"] == "RISK")

    # 3. COUPLING ADVISORY DIES — compiles-outward must not read as a genuine 0%.
    res = collect_with(lambda s, v: ({"_error": "advisory died"} if "coupling" in s
                                     else REAL_RUN_JSON(s, v)))
    co = rows(res, "Compiles outward")[0]
    check("advisory crash: compiles-outward is RISK and unmeasurable",
          co[3] == "RISK" and "UNMEASURABLE" in co[4], f"{co[2]} / {co[3]}")
    check("advisory crash: value is not a percentage", co[2] == "?")

    # 4. inbox/ MISSING — distinct from a genuinely EMPTY inbox, which is healthy (0 = goal).
    with tempfile.TemporaryDirectory() as td:
        base = pathlib.Path(td)
        (base / "knowledge").mkdir(parents=True)
        (base / "knowledge" / "index.md").write_text("# Index\n", encoding="utf-8")
        (base / "knowledge" / "log.md").write_text(
            "# Log\n\n- 2026-09-22 01:18 | distill - Inbox sweep #251 | done | x\n",
            encoding="utf-8")
        res = collect_with(REAL_RUN_JSON, base)
        fly = {r[1]: r for r in rows(res, "Flywheel")}
        check("missing inbox: backlog is RISK/unmeasurable",
              fly["Inbox backlog"][3] == "RISK" and "UNMEASURABLE" in fly["Inbox backlog"][4],
              str(fly["Inbox backlog"]))
        check("missing inbox: oldest-capture is RISK/unmeasurable",
              fly["Oldest capture (days)"][3] == "RISK",
              str(fly["Oldest capture (days)"]))

        # 4b. EMPTY (but present) inbox is the healthy case and must stay OK.
        (base / "inbox").mkdir()
        res = collect_with(REAL_RUN_JSON, base)
        fly = {r[1]: r for r in rows(res, "Flywheel")}
        check("empty-but-present inbox stays OK (0 is the goal, not a defect)",
              fly["Inbox backlog"][3] == "OK" and fly["Inbox backlog"][2] == 0,
              str(fly["Inbox backlog"]))

    # 6. WRONG SHAPE, VALID JSON — the hole the 2026-09-22 _error guard did NOT close.
    #    `run_json` only flags a crash, non-JSON stdout or a timeout. A producer that returns
    #    perfectly valid JSON with the wrong keys sailed straight through `n()`'s duck-type
    #    (`len(v) if isinstance(v, list) else 0`) and rendered five green zeros. This is not a
    #    hypothetical shape: case 6b is exactly what the OTHER Python instance already emits
    #    (portfolio_check wraps its report as {"skills": {...}, "report": {category: [...]}}),
    #    and open-findings.mjs:200 carries a hardcoded unwrap for precisely that divergence.
    #    The contract (CONTEXT.md:148, ADR 0018 decision 3) had no schema and no validator
    #    anywhere in the tree, so nothing else asserts this.
    WRONG_SHAPES = [
        ("empty object", {}),
        ("portfolio_check's nested shape", {"skills": {}, "report": {"broken_links": ["a", "b", "c"]}}),
        ("one category renamed", {**{k: [] for k in vh.WIKI_REQUIRED_KEYS if k != "fm_missing"},
                                  "frontmatter_missing": []}),
        ("a category that is not a list", {**{k: [] for k in vh.WIKI_REQUIRED_KEYS},
                                           "broken_links": {"count": 3}}),
    ]
    for label, payload in WRONG_SHAPES:
        res = collect_with(lambda s, v, _p=payload: (_p if "wiki_lint" in s else {}))
        hyg = rows(res, "Hygiene")
        check(f"wrong shape ({label}): every hygiene row is UNMEASURABLE, not 0/OK",
              all(r[2] == "?" and "UNMEASURABLE" in r[4] for r in hyg),
              str([(r[1], r[2], r[3]) for r in hyg]))

    # 6b. And the mirror of it: a well-formed payload must NOT trip the shape gate, or the
    #     fix becomes a permanent false alarm. Non-empty categories included, since an
    #     all-empty fixture would pass a gate that only checked for key presence by accident.
    WELL_FORMED = {k: [] for k in vh.WIKI_REQUIRED_KEYS}
    WELL_FORMED["broken_links"] = ["a.md -> x", "b.md -> y", "c.md -> z"]
    res = collect_with(lambda s, v: (WELL_FORMED if "wiki_lint" in s else {}))
    hyg = rows(res, "Hygiene")
    check("well-formed payload does not trip the shape gate",
          all("UNMEASURABLE" not in r[4] for r in hyg),
          str([(r[1], r[2]) for r in hyg]))
    check("well-formed payload: the 3 broken links are actually counted",
          any(r[1] == "Broken wikilinks" and r[2] == 3 for r in hyg),
          str([(r[1], r[2]) for r in hyg]))

    # 5. BAND SAFETY — print_console/write_html subscript these directly; an unknown band is an
    #    outage of the nightly PDF task, not a cosmetic bug.
    res = collect_with(lambda s, v: {"_error": "everything is down"})
    bad = [r for r in res["metrics"] if r[3] not in VALID_BANDS]
    check("every emitted band stays within {OK,WARN,RISK} even when all inputs fail",
          not bad, str(bad))
    check("total failure: overall is RISK", res["overall"] == "RISK")

    if fails:
        print("\n" + "\n".join(f"  FAIL: {f}" for f in fails))
        print(f"\n{len(fails)} failure(s)")
        return 1
    print("\nall cases passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
