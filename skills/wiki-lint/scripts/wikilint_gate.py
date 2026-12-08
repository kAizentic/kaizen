#!/usr/bin/env python3
"""
wikilint_gate — active drift-PREVENTION layer over wiki_lint.py.

wiki_lint.py DETECTS drift (nightly, report-only). This gate PREVENTS net-new
drift from being committed, via a ratchet baseline + a hard/soft severity split.

  HARD categories  -> block the commit (referential integrity; ~never intentional)
      broken_links, index_unresolved, mirror_memory, mirror_skills
  SOFT categories  -> warn only, never block (legitimately transient mid-edit, or a
                      pending human judgment call rather than a mechanical mismatch)
      orphans, unreachable_from_index, fm_missing, mirror_promotion,
      promotion_confidence_uncaveated, promotion_unverified, promotion_provenance_missing
      (the promotion_* trio is the promotion gate's Layer A — shipped SOFT/report-only at
       rollout step 1; graduate individual checks to HARD once their false-positive rate is
       measured and the vault floor is clean. See *ai os vs traditional os*.)

Ratchet: the baseline (gate-baseline.json) holds today's ACCEPTED issue set.
The gate fails only on HARD issues that are NOT in the baseline. Fixing a
baselined issue tightens the ratchet automatically on the next --update-baseline;
a resolved issue can never silently reappear (it re-fires as net-new).

Design notes:
  - Calls wiki_lint.py --json as a subprocess -> stays decoupled from its internals
    and keeps wiki_lint.py as the single source of truth for the CHECKS.
  - Fail-open on INFRA failure (python/script missing) but LOUDLY (never silent);
    fail-closed on actual detected HARD drift. See vault concept
    fail-closed-guard-silent-degradation.

Usage:
  wikilint_gate.py                 # gate: exit 1 iff net-new HARD drift
  wikilint_gate.py --check         # same, but always exit 0 (report-only)
  wikilint_gate.py --update-baseline   # accept current issues as the baseline
"""
from __future__ import annotations
import argparse, json, os, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
WIKI_LINT = HERE / "wiki_lint.py"
# scripts/ -> wiki-lint -> Automation -> Skills -> agent-os -> <vault root>
VAULT = HERE.parents[4]
BASELINE = HERE.parent / "gate-baseline.json"

HARD = {"broken_links", "index_unresolved",
        "mirror_memory", "mirror_skills",
        # applies_when_missing: HARD from 2026-08-15 — the vault's only INFLOW gate.
        # Meets the mechanical test this set requires (cf. the mirror_promotion note
        # below): stating when a page applies is something the page's own author knows
        # at write time, not a deferred taste call, so it has exactly one right answer
        # and blocking is correct. The 51 pages predating the rule are grandfathered by
        # the baseline and the ratchet tightens as they are backfilled.
        # Shipped together with distill v1.15.0, which writes the key on every new
        # concept page — without that pairing this would block the nightly sweep's own
        # commit, which is the failure mirror_promotion was demoted for.
        "applies_when_missing",
        # scope_overturn_unrepaired: HARD from 2026-08-17, and deliberately NOT baselined.
        # Passes the same mechanical test: a human has already stated, in the ledger's own
        # `repair:` field, what the page's predicate should have been — so there is exactly
        # one right answer and it is already written down. This is the strictest member of
        # the set on purpose. `applies_when_missing` grandfathers 51 pages because nobody
        # has yet had reason to doubt them; a page here has been MEASURED wrong by a human
        # at the moment it was applied, which is the scarcest signal the vault collects.
        # Grandfathering that would discard the only evidence the corpus cannot self-generate.
        # Volume is self-limiting (5 overturns in the ledger's first 3 days), so this can
        # never mass-block the way an un-baselined bulk check would.
        # verifiability_missing: HARD from 2026-08-19, at the operator's explicit call. It is a
        # schema change, not a lint decision -- *vault page schema* listed
        # `verifiability:` as a canonical OPTIONAL key, and that page was updated in the same
        # commit so the docs cannot contradict the gate. Meets the mechanical test this set
        # requires: which oracle could settle a page's claims is something the author knows at
        # write time and nobody recovers cheaply afterwards, so there is exactly one right
        # answer and blocking is correct. The 84 pages predating the rule are grandfathered in
        # the baseline and ratchet in as they are backfilled.
        # Shipped together with distill v1.17.0, which writes the key on every new concepts/
        # page -- without that pairing this would block the nightly sweep's own commit, which
        # is the failure mirror_promotion was demoted for.
        "verifiability_missing",
        "scope_overturn_unrepaired"}
SOFT = {"orphans", "unreachable_from_index", "fm_missing",
        "contested_flag_missing",
        # external_provenance_untraceable: SOFT on rollout (2026-08-19), following the
        # promotion_* trio's precedent -- report-only at step 1, graduate once the
        # false-positive rate is known. NOT because the finding is weak: it caught 2 of the 4
        # `verifiability: external` pages on its first run, both with chains that never leave
        # the vault. Deliberately NOT baselined either, so those two stay visible.
        "external_provenance_untraceable",
        "promotion_confidence_uncaveated", "promotion_unverified",
        "promotion_provenance_missing",
        # contested_flag_missing: SOFT from 2026-09-21. The flag is DERIVED state -- a page
        # whose body carries a marker but whose frontmatter lacks `contested:` is a stale
        # artefact, not referential drift, and the repair is mechanical. Blocking the nightly
        # sweep's own commit over a derived-state lag would be the gate crying wolf.
        # contradiction_unreciprocated: SOFT from 2026-09-21, and deliberately NOT baselined --
        # external_provenance_untraceable's precedent, not applies_when_missing's. That one
        # grandfathers 47 pages because a bulk HARD check would block every commit on day one;
        # this one is SOFT (so it can never block) and returns exactly ONE live pair, the
        # measured fixture it was built against (*positioning notes* ->
        # *market research notes*, one-sided since 2026-08-20). Baselining that would
        # silence the single signal the check exists to raise -- the same trap the
        # lens_input_stale note below records. It stays SOFT rather than HARD because writing
        # the other half of a contradiction is a CURATION act needing judgment about what the
        # other page's claim actually is, not a mechanical one-right-answer fix; the HARD set's
        # entry test (see its notes) is exactly that distinction.
        "contradiction_unreciprocated",
        # Ledger-hygiene advisories: a stale-open row is a curation lag, not referential
        # drift, and closing one is a judgment call — never worth blocking a commit over.
        "opp_fold_drift", "opp_fold_unclassified",
        # mirror_promotion: SOFT since 2026-07-26 (was HARD). The other mirrors are
        # MECHANICAL — a memory missing from MEMORY.md or a source skill with no compiled
        # twin has exactly one right answer, so blocking is correct. An unpromoted
        # promotion candidate is a pending TASTE decision: the global CLAUDE.md is
        # hand-curated by contract ("never bulk-auto-copy memory into CLAUDE.md"), and the
        # designed lifecycle is flag -> periodic audit surfaces -> the operator decides. Blocking
        # commits on it inverted that: it made an un-actioned human decision look like
        # referential drift and held the nightly sweep's distill commit hostage to it.
        # wiki_lint.py still REPORTS it nightly, so the audit path is untouched.
        "mirror_promotion"}

RESET, RED, YEL, GRN, DIM = "\033[0m", "\033[31m", "\033[33m", "\033[32m", "\033[2m"


def sig(category: str, item) -> str:
    """Stable signature for one issue, for set-diff against the baseline."""
    if isinstance(item, dict):
        if category == "broken_links":
            return f"broken_links|{item['in']}|{item['target']}"
        if category == "fm_missing":
            return f"fm_missing|{item['page']}"          # ignore which key, keep page-stable
        if category == "applies_when_missing":
            return f"applies_when_missing|{item['page']}"
        if category == "verifiability_missing":
            return f"verifiability_missing|{item['page']}"  # page-stable, like the gate above
        if category == "lens_input_stale":
            # Page-stable, and load-bearing: the item carries `age_days` and a note
            # that both change EVERY DAY. Under the generic fallback below, a page
            # getting staler silently "resolves" its old signature and re-fires as a
            # new one — so the issue erases itself by worsening, and --update-baseline
            # would accept the staler reading as the new normal. Measured 2026-08-21:
            # *operating principles* was baselined at 44d, reported 50d, and
            # showed up in the gate's "baselined issue now fixed" list while being 6
            # days worse. Keyed on page only, so staleness persists until re-verified.
            return f"lens_input_stale|{item['page']}"
        if category == "contradiction_unreciprocated":
            # PAIR-stable, and deliberately excludes `marker_dated` and `note`. The generic
            # fallback joins every value, which would put a mutable field in the key -- the
            # same defect lens_input_stale was fixed for above
            # (*signature key must exclude self drifting fields*). The issue is the
            # unreciprocated PAIR; re-dating the marker must not mint a fresh signature and
            # retire the old one as "fixed".
            return (f"contradiction_unreciprocated|{item['flagged_on']}"
                    f"|{item['qualifies']}")
        if category == "mirror_memory":
            return f"mirror_memory|{item['file']}|{item['issue']}"
        if category == "mirror_skills":
            return f"mirror_skills|{item['skill']}|{item['issue']}"
        return category + "|" + "|".join(str(v) for v in item.values())
    return f"{category}|{item}"


def human(category: str, item) -> str:
    if isinstance(item, dict):
        if category == "broken_links":
            return f"[[{item['target']}]]  in {item['in']}"
        if category == "fm_missing":
            return f"{item['page']}  (missing: {item['missing']})"
        return "  ".join(f"{k}={v}" for k, v in item.items())
    return str(item)


LINT_TIMEOUT_S = 120


def run_lint() -> tuple[dict | None, str | None]:
    """Return (report, None) on success, or (None, reason) on INFRA failure.

    The reason NAMES which branch fired. These five failures used to collapse
    into one message blaming "python/script missing?", which is a
    proxy-signal-collapses-the-two-states defect: the same reading for causes
    needing opposite fixes. Measured 2026-08-01 - the gate was timing out
    (wiki_lint.py ran well past 5 minutes against this vault) and reported it as
    a missing interpreter, sending the first two repair attempts at PATH
    configuration that was never broken.
    """
    if not WIKI_LINT.exists():
        return None, f"linter not found at {WIKI_LINT}"
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    try:
        proc = subprocess.run(
            [sys.executable, str(WIKI_LINT), "--vault", str(VAULT), "--json"],
            capture_output=True, text=True, encoding="utf-8", env=env,
            timeout=LINT_TIMEOUT_S)
    except subprocess.TimeoutExpired:
        return None, (
            f"wiki_lint.py exceeded its {LINT_TIMEOUT_S}s budget. The interpreter "
            f"({sys.executable}) launched fine, so this is a RUNTIME problem, not a "
            f"path problem. Raising the budget alone just moves the wait onto every "
            f"commit; check vault size and whether the linter is spawning a "
            f"multiprocessing storm before changing this number.")
    except FileNotFoundError as e:
        return None, f"could not launch interpreter {sys.executable}: {e}"
    except Exception as e:
        return None, f"subprocess failed: {type(e).__name__}: {e}"
    if not proc.stdout.strip():
        tail = " | ".join((proc.stderr or "").strip().splitlines()[-3:])
        return None, (
            f"wiki_lint.py exited {proc.returncode} and produced no stdout "
            f"(a --json report was expected)"
            + (f". stderr tail: {tail}" if tail else ""))
    try:
        return json.loads(proc.stdout), None
    except Exception as e:
        return None, (
            f"wiki_lint.py stdout was not valid JSON ({type(e).__name__}: {e}). "
            f"First 200 chars: {proc.stdout.strip()[:200]!r}")


def all_sigs(report: dict) -> dict[str, set[str]]:
    """category-bucket -> set of signatures (only categories with issues)."""
    out: dict[str, set[str]] = {}
    for cat, items in report.items():
        for it in items:
            out.setdefault(cat, set()).add(sig(cat, it))
    return out


def load_baseline() -> set[str]:
    if not BASELINE.exists():
        return set()
    try:
        return set(json.loads(BASELINE.read_text(encoding="utf-8")).get("accepted", []))
    except Exception:
        return set()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true",
                    help="report only; always exit 0")
    ap.add_argument("--update-baseline", action="store_true",
                    help="write current issues as the accepted baseline")
    args = ap.parse_args()

    report, why = run_lint()
    if report is None:
        # INFRA failure -> fail OPEN, but loudly (never silent), and NAME the branch.
        # A fail-open guard that keeps printing looks alive; what is gone is its
        # discrimination. The reason line is what makes the degradation legible.
        sys.stderr.write(
            f"{YEL}[wikilint-gate] WARNING: drift NOT checked, commit allowed.{RESET}\n"
            f"{YEL}[wikilint-gate] reason: {why}{RESET}\n")
        return 0

    buckets = all_sigs(report)          # category -> {sig}
    flat = {s for ss in buckets.values() for s in ss}

    if args.update_baseline:
        # NEVER-BASELINE set. --update-baseline accepts whatever is firing AT THAT MOMENT as
        # the new normal. That is right for a structural backlog and wrong for a STALENESS
        # check: baselining one silences the very signal it exists to raise, and the page
        # then rots unwatched behind a green gate. This skill's own gate-signature note
        # records the trap being hit once (operating-principles, 44d -> 50d, 2026-08-21);
        # it was hit twice more on 2026-09-22 with *work*, because the only guard was
        # a prose note inside the file this writer regenerates. A note in a rewritten file is
        # a request; an exclusion in the writer is a constraint
        # (*gate enforced in the writer*).
        NEVER_BASELINE = ("lens_input_stale",)
        keep = sorted(s for s in flat if not s.startswith(NEVER_BASELINE))
        dropped = len(flat) - len(keep)
        BASELINE.write_text(json.dumps(
            {"accepted": keep,
             "note": "wiki-lint gate ratchet baseline; issues here do NOT block "
                     "commits. Regenerate after fixing drift to tighten the ratchet. "
                     "Staleness checks are excluded by NEVER_BASELINE in wikilint_gate.py "
                     "and must never be accepted here."},
            indent=2), encoding="utf-8")
        print(f"{GRN}[wikilint-gate] baseline updated: {len(keep)} accepted issue(s).{RESET}")
        if dropped:
            print(f"{YEL}[wikilint-gate] {dropped} staleness issue(s) deliberately NOT "
                  f"baselined (NEVER_BASELINE) - they stay visible until fixed.{RESET}")
        return 0

    baseline = load_baseline()
    hard_new: list[tuple[str, str]] = []
    soft_new: list[tuple[str, str]] = []
    for cat, items in report.items():
        for it in items:
            s = sig(cat, it)
            if s in baseline:
                continue
            (hard_new if cat in HARD else soft_new).append((cat, human(cat, it)))

    resolved = len(baseline - flat)     # baselined issues that are now gone

    if soft_new:
        sys.stderr.write(f"{YEL}[wikilint-gate] {len(soft_new)} new soft issue(s) "
                         f"(warn, not blocking):{RESET}\n")
        # Cap the per-category listing. A bulk SOFT check (verifiability_missing is 84 pages)
        # would otherwise bury the HARD block underneath it, and "a gate that cries wolf gets
        # bypassed by reflex, which is how it stops working" (wiki_lint.py, GENERATED_DIRS note).
        # DISPLAY only -- detection and blocking are unchanged; full list via wiki_lint.py --json.
        SOFT_SHOW = 5
        shown: dict[str, int] = {}
        for cat, h in soft_new:
            n = shown.get(cat, 0)
            if n < SOFT_SHOW:
                sys.stderr.write(f"{DIM}    - {cat}: {h}{RESET}\n")
            shown[cat] = n + 1
        for cat, n in sorted(shown.items()):
            if n > SOFT_SHOW:
                sys.stderr.write(f"{DIM}    - {cat}: ... and {n - SOFT_SHOW} more "
                                 f"(full list: wiki_lint.py --json){RESET}\n")

    if hard_new:
        sys.stderr.write(
            f"\n{RED}[wikilint-gate] BLOCKED: {len(hard_new)} new "
            f"referential-integrity issue(s) introduced by this commit:{RESET}\n")
        for cat, h in hard_new:
            sys.stderr.write(f"{RED}    X  {cat}: {h}{RESET}\n")
        sys.stderr.write(
            f"\n{DIM}  Fix them, or bypass with:  git commit --no-verify\n"
            f"  If intentional/accepted, run:  py \"{Path(__file__).name}\" --update-baseline{RESET}\n\n")
        return 0 if args.check else 1

    msg = f"{GRN}[wikilint-gate] OK - no new referential drift.{RESET}"
    if resolved:
        msg += f"{DIM} ({resolved} baselined issue(s) now fixed — run --update-baseline to tighten.){RESET}"
    sys.stderr.write(msg + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
