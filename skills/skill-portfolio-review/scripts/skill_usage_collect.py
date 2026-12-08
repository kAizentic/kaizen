#!/usr/bin/env python3
"""
skill-usage collector — persist the ephemeral skill-run log and roll it up.

A PostToolUse hook (~/.claude/hooks/skill-run-log.mjs) already writes one JSONL line
per skill invocation into %TEMP%/claude-skill-runs/<session_id>.jsonl. That directory
is OS temp: it is evicted on a schedule outside our control and never reaches the
vault. Its only other consumer (example-backlog-nudge.mjs) reads ONLY the current
session's file, so nothing has ever read across sessions.

This script:
  1. ingests new lines into an append-only raw log in the vault (idempotent),
  2. normalizes cwd to a SCOPE (never stores absolute paths — see PRIVACY below),
  3. rolls the raw log up into knowledge/feeds/skill-usage.md,
  4. prunes only temp sessions that are fully ingested AND older than --prune-days.

Spec: agent-os/docs/specs/skill-usage-aggregation.md

WHAT THIS IS NOT (the boundary — spec "Non-goals"):
  It never edits a SKILL.md, never adds a composes_with edge, and never ranks a
  skill by invocation count. Invocation count is EXPOSURE, not value — a skill
  fires often because it sits in a nightly routine. Findings here are candidates
  for skill-portfolio-review's judgment layer, never verdicts. This is not the
  self-evolving skill loop (agentic-claude-code-workflows §7 = NO-GO).

PRIVACY: cwd is reduced to 'vault' | '<project-basename>' | 'other'. No absolute
paths, no args, no content — the raw log is git-tracked.

Run:  py skill_usage_collect.py [--vault PATH] [--json] [--dry-run] [--no-prune]
Exit code = number of finding categories that fired (0 = nothing to report).
"""
from __future__ import annotations

import argparse
import collections
import datetime as dt
import json
import os
import re
import sys
import tempfile
from pathlib import Path

# The engine lives in the vault, and these scripts run from the vault source tree
# (wiki-lint's Run block and compile-skills.mjs both invoke by source path), so a
# path insert is sufficient — no packaging, no compiler change.
_HERE = Path(__file__).resolve()

# Share portfolio_check's SKILL.md walker — one discovery authority, no drift. A bare
# rglob here would count vendored specs (playwright-core ships two under node_modules)
# as real skills and quietly inflate every usage denominator.
sys.path.insert(0, str(_HERE.parent))
from portfolio_check import iter_skill_specs  # noqa: E402


RUNS_DIRNAME = "claude-skill-runs"
RAW_REL = Path("agent-os") / "telemetry" / "skill-runs.jsonl"
STATE_REL = Path("agent-os") / "telemetry" / "collector-state.json"
ROLLUP_REL = Path("knowledge") / "feeds" / "skill-usage.md"
PRUNE_DAYS = 7
# Below this many distinct observed days, "never fired" says nothing: most skills
# are situational and a short window makes almost all of them look dead.
MIN_WINDOW_DAYS_NEVER_FIRED = 30

# Counts before this date are CONFOUNDED and must not be read as a retirement signal.
# Until 2026-08-19 the skill listing was saturated (40,964 chars of descriptions against a
# 40,000-char budget), so Claude Code was silently dropping ~30 skill descriptions to
# name-only — those skills could not auto-trigger, and a zero count measures invisibility,
# not disuse. Fixed 2026-08-19 by setting skillListingBudgetFraction: 0.02.
# Derivation: *eval ecc repo* section 1.
# This is emitted as a caveat only while the window still reaches back past the fix, so it
# retires itself once the confounded days roll out of the window.
CLEAN_WINDOW_START = "2026-08-19"


# --------------------------------------------------------------------------- ingest
def scope_of(cwd: str, vault: Path) -> str:
    """Absolute cwd -> a coarse scope. Never store the path itself."""
    if not cwd:
        return "other"
    try:
        p = Path(cwd.replace("\\", "/")).resolve()
    except Exception:
        return "other"
    try:
        if p == vault.resolve() or vault.resolve() in p.parents:
            return "vault"
    except Exception:
        pass
    name = p.name
    return name if name else "other"


def read_state(vault: Path) -> dict:
    sp = vault / STATE_REL
    if sp.exists():
        try:
            return json.loads(sp.read_text(encoding="utf-8-sig"))
        except Exception:
            pass
    return {"ingested": {}, "last_collected": None}


def ingest(vault: Path, runs_dir: Path, state: dict, dry: bool) -> tuple[list[dict], int]:
    """Return (new_records, sessions_seen). Dedup by (session, line_index)."""
    new: list[dict] = []
    seen = 0
    if not runs_dir.is_dir():
        return new, 0
    for f in sorted(runs_dir.glob("*.jsonl")):
        session = f.stem
        seen += 1
        already = int(state["ingested"].get(session, 0))
        try:
            lines = [l for l in f.read_text(encoding="utf-8", errors="replace").splitlines()
                     if l.strip()]
        except Exception:
            continue
        if len(lines) <= already:
            continue
        for idx, line in enumerate(lines[already:], start=already):
            try:
                d = json.loads(line)
            except Exception:
                continue
            if not d.get("skill") or not d.get("ts"):
                continue
            new.append({
                "skill": d["skill"],
                "ts": d["ts"],
                "scope": scope_of(d.get("cwd", ""), vault),
                "session": session,
                "idx": idx,
            })
        if not dry:
            state["ingested"][session] = len(lines)
    return new, seen


def append_raw(vault: Path, records: list[dict], dry: bool) -> None:
    if dry or not records:
        return
    raw = vault / RAW_REL
    raw.parent.mkdir(parents=True, exist_ok=True)
    with raw.open("a", encoding="utf-8", newline="\n") as fh:
        for r in records:
            fh.write(json.dumps(r, sort_keys=True) + "\n")


def load_raw(vault: Path) -> list[dict]:
    raw = vault / RAW_REL
    if not raw.exists():
        return []
    out = []
    for line in raw.read_text(encoding="utf-8-sig", errors="replace").splitlines():
        if line.strip():
            try:
                out.append(json.loads(line))
            except Exception:
                continue
    return out


def prune(runs_dir: Path, state: dict, days: int, dry: bool) -> list[str]:
    """Delete ONLY sessions fully ingested AND older than `days`.

    example-backlog-nudge.mjs reads the CURRENT session's file at Stop, so the age
    floor is what keeps this from racing it. Read-only otherwise.
    """
    removed = []
    if not runs_dir.is_dir():
        return removed
    cutoff = dt.datetime.now() - dt.timedelta(days=days)
    for f in sorted(runs_dir.glob("*.jsonl")):
        session = f.stem
        if session not in state["ingested"]:
            continue
        try:
            lines = [l for l in f.read_text(encoding="utf-8", errors="replace").splitlines()
                     if l.strip()]
            if len(lines) != int(state["ingested"][session]):
                continue  # gained lines since ingest; leave it
            if dt.datetime.fromtimestamp(f.stat().st_mtime) > cutoff:
                continue  # too fresh
        except Exception:
            continue
        if not dry:
            try:
                f.unlink()
                latch = f.with_suffix(".nudged")
                if latch.exists():
                    latch.unlink()
            except Exception:
                continue
        removed.append(session)
    return removed


# --------------------------------------------------------------------------- portfolio
def load_portfolio(vault: Path, fm_mod) -> dict[str, dict]:
    """slug -> {status, composes_with, has_examples} from the authoritative source."""
    root = vault / "agent-os" / "Skills"
    out: dict[str, dict] = {}
    for spec in iter_skill_specs(root):
        try:
            data = fm_mod.parse(spec.read_text(encoding="utf-8-sig", errors="replace"))
        except Exception:
            continue
        slug = (data.get("slug") or data.get("id") or spec.parent.name)
        if isinstance(slug, list):
            slug = slug[0] if slug else spec.parent.name
        cw = data.get("composes_with") or []
        if isinstance(cw, str):
            cw = [cw]
        out[str(slug)] = {
            "status": data.get("status") or "active",
            "composes_with": [str(x) for x in cw],
            "has_examples": (spec.parent / "examples").is_dir()
            and any((spec.parent / "examples").iterdir()),
            "dir": spec.parent.name,
        }
    return out


# --------------------------------------------------------------------------- rollup
# The breadcrumb this whole rollup rests on is a PostToolUse hook with `matcher: Skill`
# (~/.claude/hooks/skill-run-log.mjs) reading `tool_input.skill`. So it records exactly one
# thing: an invocation that went through the SKILL TOOL. A scheduled routine whose runner is
# pure PowerShell never touches that tool, and its skill is therefore STRUCTURALLY INCAPABLE
# of appearing here -- not unused, unobservable. Measured 2026-09-21: `update-pulse` ran at
# 11:20 with exit 0 and sat on the never-fired list the same day.
#
# That is a different class from the two confounds this page already discloses (the pre-08-19
# description-drop invisibility, and unverified sub-agent attribution). Those are statistical;
# this one is categorical, and a categorical zero must never be offered as a retirement signal.
#
# DERIVED, not hand-listed, so adding a routine cannot silently break it: scan `run-*.ps1`,
# split on whether the runner invokes claude.exe at all, and for the script-only ones look for a
# live skill id in the text. The FALSE-POSITIVE GUARD is load-bearing -- a skill merely
# *mentioned* in a script-only runner's comments is not script-only. Without it this derivation
# wrongly captured ai-pulse, intel-scan, capture, review and wiki-lint (verified 2026-09-21);
# with it, the set is exactly {update-pulse}.
#
# Stated ceiling: the scrape can only see a skill whose id appears in its runner's text. A
# script-only runner that never names its skill would be missed, so `unobservable_check` below
# ratchets -- if an excluded skill ever DOES appear in telemetry, the exclusion was wrong and
# that is reported rather than silently trusted.
_CLAUDE_INVOKE = re.compile(r"claude\.exe|&\s*\$claude", re.I)
# `. (Join-Path $PSScriptRoot 'routine-lib.ps1')` -> routine-lib.ps1
_DOT_SOURCE = re.compile(r"^\s*\.\s*\(\s*Join-Path\s+\$PSScriptRoot\s+['\"]([^'\"]+\.ps1)['\"]", re.I | re.M)


def unobservable_skills(vault: Path, live_ids) -> dict[str, list[str]]:
    """Live skills whose only automated path cannot emit Skill-tool telemetry."""
    scripts = vault / "library" / "scripts"
    if not scripts.is_dir():
        return {}
    def read(p: Path) -> str:
        try:
            return p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return ""

    # A runner that dot-sources a library inherits the library's claude call. Fixed 2026-10-16:
    # once runners moved onto routine-lib.ps1 (`Invoke-Routine`), the runner's own text no longer
    # named claude.exe, so blogwatcher / feed-synthesis / meeting-sync / project-digest were held
    # out as unobservable while appearing in telemetry -- the falsification banner caught it.
    def invokes_claude(body: str, seen: frozenset = frozenset()) -> bool:
        if _CLAUDE_INVOKE.search(body):
            return True
        for lib in _DOT_SOURCE.findall(body):
            if lib not in seen and invokes_claude(read(scripts / lib), seen | {lib}):
                return True
        return False

    script_only, emitters = [], []
    for f in sorted(scripts.glob("run-*.ps1")):
        body = read(f)
        if not body:
            continue
        (emitters if invokes_claude(body) else script_only).append((f.name, body))

    def mentions(body: str, sid: str) -> bool:
        return re.search(r"(^|[^a-z0-9-])" + re.escape(sid) + r"([^a-z0-9-]|$)",
                         body, re.I) is not None

    cand: dict[str, list[str]] = {}
    for name, body in script_only:
        for sid in live_ids:
            if mentions(body, sid):
                cand.setdefault(sid, []).append(name)
    # Drop anything a claude-invoking runner also references: it has an observable path.
    return {s: v for s, v in cand.items()
            if not any(mentions(b, s) for _, b in emitters)}


def build_rollup(vault: Path, rows: list[dict], portfolio: dict, window_days: int) -> str:
    if not rows:
        return ""
    by_skill = collections.Counter(r["skill"] for r in rows)
    first: dict[str, str] = {}
    last: dict[str, str] = {}
    scopes: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    session_size = collections.Counter(r["session"] for r in rows)
    solo: collections.Counter = collections.Counter()
    for r in rows:
        s = r["skill"]
        first[s] = min(first.get(s, r["ts"]), r["ts"])
        last[s] = max(last.get(s, r["ts"]), r["ts"])
        scopes[s][r["scope"]] += 1
        if session_size[r["session"]] == 1:
            solo[s] += 1

    days = sorted({r["ts"][:10] for r in rows})
    observed = set(by_skill)
    live = {k: v for k, v in portfolio.items() if v["status"] != "deprecated"}

    # `observed` is a SUPERSET of the vault portfolio. The breadcrumb records every Skill-tool
    # invocation, which includes Claude Code built-ins and plugin skills that were never vault
    # skills, plus skills since renamed. Measured 2026-09-21, the 6 extras were:
    # artifact-design, claude-in-chrome, schedule, update-config (never vault skills) and
    # inbox-processing, pmm-deep-research (renamed to distill and deep-research). Reporting
    # len(observed) against len(live) compared incompatible sets and overstated the numerator:
    # the header read "40 of 83 live" while the never-fired list -- correctly computed as
    # live - observed -- held 49, so the page contradicted itself by exactly those 6.
    observed_live = observed & set(live)
    observed_foreign = sorted(observed - set(live))

    # signal 1 — never fired, split by whether a zero is even READABLE for that skill
    never_all = sorted(set(live) - observed)
    unobs = unobservable_skills(vault, set(live))
    never = [s for s in never_all if s not in unobs]
    never_unobservable = [s for s in never_all if s in unobs]
    # Ratchet on the derivation: an "unobservable" skill that DID appear means the exclusion is
    # wrong. Report it rather than quietly trusting a rule that has been falsified.
    unobs_falsified = sorted(s for s in unobs if s in observed)
    # signal 2 — declared composes_with pairs never co-observed in one session
    sess_skills: dict[str, set] = collections.defaultdict(set)
    for r in rows:
        sess_skills[r["session"]].add(r["skill"])
    co_seen = set()
    for sk in sess_skills.values():
        for a in sk:
            for b in sk:
                if a != b:
                    co_seen.add((a, b))
    unobserved_edges = []
    for a, meta in sorted(live.items()):
        for b in meta["composes_with"]:
            if b in live and (a, b) not in co_seen and (b, a) not in co_seen:
                pair = tuple(sorted((a, b)))
                if pair not in [tuple(sorted(p)) for p in unobserved_edges]:
                    unobserved_edges.append((a, b))
    # signal 5 — example-backlog readiness
    ready = sorted(s for s in observed
                   if s in live and not live[s]["has_examples"])

    L = []
    L.append("---")
    L.append("type: feed")
    L.append("tags: [skill-usage, telemetry, feed, state]")
    L.append("status: active")
    L.append(f"last collected: {dt.date.today().isoformat()}")
    L.append(f"window: {days[0]} to {days[-1]}")
    L.append(f"clean_window_start: {CLEAN_WINDOW_START}")
    L.append("---")
    L.append("# Skill usage — rollup")
    L.append("")
    L.append("> Derived from the `skill-run-log.mjs` PostToolUse breadcrumbs, persisted by")
    L.append("> `skill-portfolio-review/scripts/skill_usage_collect.py`. Raw log:")
    L.append("> `agent-os/telemetry/skill-runs.jsonl`. Spec:")
    L.append("> `agent-os/docs/specs/skill-usage-aggregation.md`.")
    L.append(">")
    L.append("> **Read this as exposure, not value.** A high count usually means the skill sits")
    L.append("> in a scheduled routine, not that it earns its place. Everything below is a")
    L.append("> *candidate* for `skill-portfolio-review`'s judgment layer (*index*) —")
    L.append("> never a verdict.")
    L.append("> Co-occurrence in a session is adjacency, not a validated handoff.")
    L.append(">")
    L.append("> **Coverage caveat:** whether a skill invoked inside a sub-agent emits a parent")
    L.append("> `PostToolUse` event is UNVERIFIED, so these counts may undercount agent-driven")
    L.append("> use. Scheduled/unattended runs ARE captured (confirmed 2026-07-20).")
    if days[0] < CLEAN_WINDOW_START:
        confounded = sum(1 for d in days if d < CLEAN_WINDOW_START)
        clean = len(days) - confounded
        L.append(">")
        L.append(f"> **⚠ PARTIALLY CONFOUNDED WINDOW — {confounded} of {len(days)} days in this "
                 f"rollup predate {CLEAN_WINDOW_START}.** Until that date the skill listing was")
        L.append("> saturated and Claude Code silently dropped ~30 skill descriptions to name-only,")
        L.append("> so those skills *could not auto-trigger*. A zero count over the pre-fix days")
        L.append("> measures **invisibility, not disuse** — do NOT read it as a retirement signal")
        L.append("> (*eval ecc repo* section 1). Grade the two apart before retiring")
        L.append("> anything.")
        if clean > 0:
            L.append(">")
            L.append(f"> **{clean} CLEAN day(s) now exist** (since {CLEAN_WINDOW_START}), so the "
                     f"window is no longer wholly confounded. A skill in **Never fired** below")
            L.append("> did not fire during those clean days either, which makes that list *partially*")
            L.append("> readable as disuse rather than invisibility. Two limits still bind: a short")
            L.append("> clean window under-reports genuinely **situational** skills (a skill that fires")
            L.append("> when a rare situation arrives is not dead at 30 days), and exposure-not-value still")
            L.append("> applies. Treat it as evidence to weigh, never as a retirement trigger on its own.")
    L.append("")
    L.append(f"- **invocations:** {len(rows)} across {len(days)} days "
             f"({days[0]} → {days[-1]})")
    L.append(f"- **distinct skills seen:** {len(observed_live)} of {len(live)} live "
             f"portfolio skills")
    if observed_foreign:
        L.append(f"- **plus {len(observed_foreign)} non-portfolio skill(s) invoked** "
                 f"(Claude Code built-ins, plugins, or since-renamed ids): "
                 + ", ".join(f"`{s}`" for s in observed_foreign)
                 + " — counted in `invocations` above, excluded from the ratio, and NOT a "
                   "portfolio signal either way")
    L.append(f"- **sessions:** {len(session_size)}")
    L.append("")
    L.append("## Per-skill")
    L.append("")
    L.append("`solo` = invocations that were the only skill in their session — a *proxy* for "
             "unattended/scheduled runs, not a reliable classifier.")
    L.append("")
    L.append("| Skill | Runs | Solo | Scopes | First | Last |")
    L.append("|---|---|---|---|---|---|")
    for s, n in by_skill.most_common():
        sc = ", ".join(f"{k}:{v}" for k, v in scopes[s].most_common(3))
        L.append(f"| `{s}` | {n} | {solo[s]} | {sc} | {first[s][:10]} | {last[s][:10]} |")
    L.append("")
    L.append("## Never fired in window (signal 1)")
    L.append("")
    L.append("Live skills with zero observed invocations **that could have been observed**. "
             "Vendored leaf tools (docx/pdf/pptx/xlsx, art generators) are *expected* here — "
             "acknowledged, not defects.")
    L.append("")
    L.append(", ".join(f"`{s}`" for s in never) if never else "_none_")
    L.append("")
    L.append("### Excluded — structurally unobservable (not a disuse signal)")
    L.append("")
    L.append("These have zero invocations because the only automated path that runs them is a "
             "PowerShell runner that never invokes `claude.exe`, so nothing ever reaches the "
             "`PostToolUse: Skill` breadcrumb this rollup is built from. A zero here measures "
             "the **instrument**, not the skill — categorically, not statistically — so they "
             "are held out of the list above rather than read as retirement candidates. "
             "Measured case: `update-pulse` ran 2026-09-21 11:20 exit 0 and was listed as "
             "never-fired the same day.")
    L.append("")
    if never_unobservable:
        for s in never_unobservable:
            L.append(f"- `{s}` — script-only path: " + ", ".join(f"`{r}`" for r in unobs[s]))
    else:
        L.append("_none_")
    L.append("")
    L.append("_Derivation ceiling: this is found by scanning `run-*.ps1` for a runner that "
             "never calls `claude.exe` and names a live skill id, minus any skill a "
             "claude-invoking runner also names. A script-only runner that never names its "
             "skill would be missed._")
    L.append("")
    if unobs_falsified:
        L.append("> **DERIVATION FALSIFIED.** " + ", ".join(f"`{s}`" for s in unobs_falsified)
                 + " was excluded as unobservable but DID appear in telemetry, so the rule "
                   "above is wrong for it. Fix `unobservable_skills()` rather than trusting "
                   "this section.")
        L.append("")
    L.append("## Declared edges never co-observed (signal 2)")
    L.append("")
    L.append("A `composes_with` pair that never appeared in the same session in this window. "
             "Aspirational or dead — the review decides which; the window may simply be short.")
    L.append("")
    if unobserved_edges:
        for a, b in unobserved_edges[:40]:
            L.append(f"- `{a}` → `{b}`")
        if len(unobserved_edges) > 40:
            L.append(f"- … {len(unobserved_edges) - 40} more")
    else:
        L.append("_none_")
    L.append("")
    L.append("## Example-backlog readiness (signal 5)")
    L.append("")
    L.append("Skills that ran but still have no `examples/` — a real trace exists to offer. "
             "**Never fabricate one**; the backlog is burned down from real runs only.")
    L.append("")
    L.append(", ".join(f"`{s}`" for s in ready) if ready else "_none_")
    L.append("")
    L.append("_Signals 3 (observed adjacency without a declared edge) and 6 (routine-execution "
             "census) are specced but not implemented — both need a longer window, and 6 needs "
             "per-routine signatures established first. See the spec._")
    L.append("")
    return "\n".join(L)


# --------------------------------------------------------------------------- main
def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--vault")
    ap.add_argument("--runs-dir")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--no-prune", action="store_true")
    ap.add_argument("--prune-days", type=int, default=PRUNE_DAYS)
    args = ap.parse_args()

    # portfolio_lint is a sibling package now (ADR 0018 fork -> 1c), so there is nothing to
    # bootstrap. What USED to be here was a hand-rolled copy of fs.find_vault_root -- the same
    # ancestor walk, the same predicate -- running ten lines before `from portfolio_lint import
    # fs`, because the script had to find the vault in order to find the engine. The chassis's
    # flagship fail-closed function, duplicated by its only consumer.
    from portfolio_lint import Finding, Result, AckLedger, HARD, SOFT, fs, frontmatter, report  # noqa: E402

    # The guard itself is kept and is the part that mattered: an unresolved root reports a
    # false clean, so this refuses rather than scanning nothing and calling it healthy.
    # require_vault_root is fail-closed and raises; exit 2 is "the check could not run",
    # distinct from exit 1 "the check found something".
    try:
        vault = fs.require_vault_root(args.vault)
    except Exception as e:
        print(f"could not resolve the vault root ({e}). Pass --vault. Refusing to run: "
              "an unresolved root reports a false clean.", file=sys.stderr)
        return 2
    runs_dir = Path(args.runs_dir) if args.runs_dir else Path(tempfile.gettempdir()) / RUNS_DIRNAME

    state = read_state(vault)
    new, sessions_seen = ingest(vault, runs_dir, state, args.dry_run)
    append_raw(vault, new, args.dry_run)
    removed = [] if args.no_prune else prune(runs_dir, state, args.prune_days, args.dry_run)

    if not args.dry_run:
        state["last_collected"] = dt.datetime.now().isoformat(timespec="seconds")
        sp = vault / STATE_REL
        sp.parent.mkdir(parents=True, exist_ok=True)
        sp.write_text(json.dumps(state, indent=2, sort_keys=True), encoding="utf-8")

    rows = load_raw(vault)
    portfolio = load_portfolio(vault, frontmatter)

    result = Result(instance="skill-usage-collect")
    result.scanned = len(rows)
    result.notes.append(f"ingested {len(new)} new line(s) from {sessions_seen} temp session(s)")
    if removed:
        result.notes.append(f"pruned {len(removed)} fully-ingested session file(s) "
                            f"older than {args.prune_days}d")
    if not rows:
        result.notes.append("raw log is empty — nothing to roll up yet")

    if rows:
        md = build_rollup(vault, rows, portfolio, args.prune_days)
        if md and not args.dry_run:
            out = vault / ROLLUP_REL
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(md, encoding="utf-8", newline="\n")
        observed = {r["skill"] for r in rows}
        live = {k: v for k, v in portfolio.items() if v["status"] != "deprecated"}
        ack = AckLedger.load(_HERE.parent / "usage_acks.json")
        days_span = len({r["ts"][:10] for r in rows})

        # never_fired is only MEANINGFUL over a long window. Most skills are
        # situational: at an 8-day window 55 of 77 had not fired, which is normal
        # and would bury the signal in noise. A linter that cries wolf gets
        # ignored — the same reason routine_skill_coupling_check.py chose high
        # precision over recall. Below the threshold the full list still appears
        # in the rollup as DESCRIPTION; it just isn't asserted as a finding.
        if days_span >= MIN_WINDOW_DAYS_NEVER_FIRED:
            for s in sorted(set(live) - observed):
                result.add(Finding(
                    category="never_fired", subject=s, severity=SOFT,
                    message=f"live skill with zero observed invocations in {days_span}d",
                    route_to="skill-portfolio-review"))
        else:
            result.notes.append(
                f"never_fired suppressed: window is {days_span}d, needs "
                f"{MIN_WINDOW_DAYS_NEVER_FIRED}d to be meaningful "
                f"({len(set(live) - observed)} skills unfired — see the rollup)")

        # A skill with no SKILL.md in the vault source is usually a Claude Code
        # BUILT-IN or plugin skill (artifact-design, dataviz, simplify, …), not a
        # defect. SOFT + ack-able; it only matters if it names something that
        # looks vault-authored, which the human decides.
        for s in sorted(observed - set(portfolio)):
            result.add(Finding(
                category="non_vault_skill", subject=s, severity=SOFT,
                message="invoked skill has no SKILL.md in the vault source — "
                        "expected for Claude Code built-ins/plugins; a defect only "
                        "if it should have been vault-authored",
                route_to="skill-portfolio-review"))
        seen_keys = {f.key() for f in result.findings}
        ack.apply(result)
        stale = ack.stale(seen_keys)
    else:
        stale = []

    if args.json:
        report.emit_json(result, stale_acks=stale)
    else:
        report.emit_console(result, stale_acks=stale)
        if rows and not args.dry_run:
            print(f"\n  rollup -> {fs.rel(vault / ROLLUP_REL, vault)}")
    return result.exit_code()


if __name__ == "__main__":
    raise SystemExit(main())
