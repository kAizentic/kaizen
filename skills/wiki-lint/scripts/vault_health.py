#!/usr/bin/env python3
"""
vault-health — a lightweight, deterministic health scorecard for the Second Brain.

Aggregates the signals that prove the vault is actually *running* (not just accumulating):
  * hygiene       — broken links / orphans / unreachable / frontmatter / mirror drift (wiki_lint)
  * flywheel      — inbox backlog size + age of oldest capture; days since last sweep (log.md)
  * compiles-out  — % of concept/summary pages named as an explicit skill dep (coupling advisory)

Report-only, exit 0 always. Prints a console board and (with --html) writes a self-contained
HTML dashboard to output/vault-health/. The thing that keeps the vault honest is also the
demo artifact for the product line.

Run:  py vault_health.py [--vault PATH] [--html] [--json]
"""
from __future__ import annotations
import argparse, json, subprocess, sys, re, html, datetime as dt
from pathlib import Path

HERE = Path(__file__).resolve().parent
TODAY = dt.date.today()


def run_json(script: str, vault: Path) -> dict:
    try:
        out = subprocess.run(
            [sys.executable, str(HERE / script), "--vault", str(vault), "--json"],
            capture_output=True, text=True, timeout=180)
        return json.loads(out.stdout or "{}")
    except Exception as e:
        return {"_error": str(e)}


# The keys `collect()` reads out of wiki_lint's --json payload. Module-level because it IS the
# consumer half of the instance contract: the set of categories this scorecard depends on. The
# regression suite imports it, so a key added here without a matching `hygiene()` row, or renamed
# in wiki_lint without being renamed here, is caught rather than silently reading as zero.
WIKI_REQUIRED_KEYS = ("broken_links", "orphans", "unreachable_from_index", "fm_missing",
                      "mirror_memory", "mirror_skills", "mirror_promotion")


def band(value: float, green: float, amber: float) -> str:
    """Lower is better. OK if <=green, WARN if <=amber, else RISK."""
    if value <= green:
        return "OK"
    if value <= amber:
        return "WARN"
    return "RISK"


def collect(vault: Path) -> dict:
    wiki = run_json("wiki_lint.py", vault)
    coup = run_json("page_skill_coupling_advisory.py", vault)

    # AN INSTRUMENT THAT COULD NOT MEASURE MUST NOT REPORT HEALTH. `run_json` collapses a crash,
    # a non-JSON stdout and a 180s timeout into {"_error": ...}; before 2026-09-22 that was then
    # read as "0 findings" and every hygiene metric rendered [ OK ]. Measured on the real vault
    # with only wiki_lint failing: all nine metrics green, OVERALL: OK, nothing naming the
    # failure. That is *fail closed guard silent degradation*, and it is the DANGEROUS
    # direction - the sibling bug fixed the same day (days-since-last-sweep) failed loud and was
    # caught after 11 days; an all-green board is never investigated at all. Note the same
    # wiki_lint.py wrapped by wikilint_gate.py fails open but LOUD by deliberate design; this
    # consumer inverted that posture by accident.
    # Reported as RISK, not a new band label: `icon[b]` / `colors[b]` are direct subscripts, so
    # an unrecognised band would KeyError and take down the nightly HTML+PDF task with it.
    wiki_err = wiki.get("_error") if isinstance(wiki, dict) else "wiki_lint.py returned non-JSON"
    coup_err = coup.get("_error") if isinstance(coup, dict) else "coupling advisory returned non-JSON"

    # SHAPE ASSERTION (2026-09-22). `run_json` collapses a crash, a non-JSON stdout and a 180s
    # timeout into {"_error": ...}. It does NOT catch valid JSON of the WRONG SHAPE - and that
    # is not hypothetical, it is the shape the other Python instance already emits
    # (portfolio_check wraps its report as {"skills": {...}, "report": {category: [...]}}).
    # Without this, a renamed or re-nested category makes `n()` return 0 for every metric, all
    # five hygiene rows render [ OK ], and the board reads OVERALL: OK on an instrument that
    # measured nothing. That is the dangerous direction of
    # *fail closed guard silent degradation*: an all-green board is never investigated.
    #
    # Key presence is settleable from the payload alone, which is exactly what CONTEXT.md's
    # "Rule enforcement terms" require before a check may be a Gate rather than a Nudge. The
    # contract itself (CONTEXT.md:148, ADR 0018 decision 3) had no schema, no validator and no
    # assertion anywhere in the tree - it was prose, and this is the first thing that enforces it.
    if not wiki_err:
        missing = [k for k in WIKI_REQUIRED_KEYS if not isinstance(wiki.get(k), list)]
        if missing:
            wiki_err = ("wiki_lint.py --json returned an unrecognised shape - missing "
                        "list-valued key(s): " + ", ".join(missing))

    def n(key):
        """Category length. 0 is only trustworthy when the run succeeded AND the payload
        carried the expected keys - callers must gate on `wiki_err` first.

        NOTE: an earlier version of this docstring claimed wiki_lint "omits empty categories
        entirely". That was false - wiki_lint.py:412 pre-initialises all 20 categories and
        emits every one, measured 2026-09-22. The real hazard is the opposite and is handled
        above: a payload whose keys are absent or re-nested, where `isinstance(v, list)` is
        False and this silently returns 0."""
        v = wiki.get(key)
        return len(v) if isinstance(v, list) else 0

    def hygiene(label, value, bandval, detail):
        """One hygiene row, forced to UNMEASURABLE when wiki_lint did not run."""
        if wiki_err:
            return ("Hygiene", label, "?", "RISK", f"UNMEASURABLE - wiki_lint.py failed: {wiki_err}")
        return ("Hygiene", label, value, bandval, detail)

    # flywheel: inbox backlog (top-level inbox/*.md; excludes cc-insights/)
    inbox = vault / "inbox"
    # An EMPTY inbox is genuinely healthy (0 is the goal); a MISSING one is unmeasurable. Before
    # 2026-09-22 both produced files=[] -> 0 -> [ OK ], so a vanished/unsynced inbox read as a
    # perfectly drained one (*empty set passes every check*).
    inbox_missing = not inbox.exists()
    files = list(inbox.glob("*.md")) if not inbox_missing else []
    now = dt.datetime.now()
    oldest_days = max(
        ((now - dt.datetime.fromtimestamp(p.stat().st_mtime)).days for p in files),
        default=0)

    # flywheel: days since last sweep row in log.md
    log = vault / "knowledge" / "log.md"
    days_since_sweep, last_sweep, sweep_note = None, None, None
    if log.exists():
        try:
            txt = log.read_text(encoding="utf-8-sig", errors="replace")
        except Exception:
            txt = ""
        # THIS METRIC HAS SILENTLY FROZEN TWICE, on a different axis each time. Both times it
        # kept returning a valid-looking older date while newer rows went unseen, and a frozen
        # max date reads EXACTLY like a dead sweep - so the board sat at RISK on a false signal
        # (*red gate is as untested as a green one*: a failing gate is a claim too).
        #   1. 2026-08-09 - the date CELL gained an annotation (`| 2026-08-17 22:50 (interactive,
        #      user-requested) |`); the pattern anchored the date to the closing pipe. 115 rows
        #      unseen, RISK for 11 days. Fixed by widening the cell pattern with `[^|]*`.
        #   2. 2026-09-22 - the ROW DELIMITER changed: newer rows are appended at the bottom of
        #      log.md as bullets (`- 2026-09-22 01:18 | distill - Inbox sweep #251 | ...`), not
        #      as pipe-table rows. The leading `\|` stopped matching. 18 dates unseen; the board
        #      reported "5 days since last sweep" on the day sweep #251 ran.
        # Fix #1 widened the cell and advised widening the cell again next time - which is the
        # wrong generalisation, as #2 shows. So the primary parse is now DELIMITER-AGNOSTIC and
        # keyed on the thing that is actually stable: sweeps are NUMBERED and monotonic. Any line
        # carrying `sweep #N` and a date is a sweep row, whatever punctuation surrounds it.
        SWEEP_NUM = re.compile(r"sweep\s*#(\d+)", re.I)
        ISO_DATE = re.compile(r"(\d{4}-\d{2}-\d{2})")
        numbered = []                       # (N, date) for every numbered sweep row
        for line in txt.splitlines():
            m, d = SWEEP_NUM.search(line), ISO_DATE.search(line)
            if m and d:
                numbered.append((int(m.group(1)), d.group(1)))
        # Legacy pipe-table rows that carry no `#N` at all still count - union, never replace,
        # so a fix here can only widen coverage (*keyed extractor widening is a migration*).
        legacy = re.findall(r"\|\s*(\d{4}-\d{2}-\d{2})[^|]*\|\s*[^|]*sweep[^|]*\|", txt, re.I)
        dates = [d for _, d in numbered] + legacy
        if dates:
            last_sweep = max(dates)
            try:
                days_since_sweep = (TODAY - dt.date.fromisoformat(last_sweep)).days
            except ValueError:
                pass
            # SELF-ASSERTED MEASUREMENT CONDITION, so a THIRD format change is loud instead of
            # silent (*instrument asserts its own measurement conditions*). Sweep
            # numbers are monotonic, so the highest-numbered sweep must also be the latest-dated.
            # If it is not, some rows are parsing and others are not - exactly the partial
            # blindness that produced #1 and #2 - and the date is not trustworthy.
            if numbered:
                hi_date = max(numbered)[1]          # date of the highest-numbered sweep
                if hi_date != max(d for _, d in numbered):
                    sweep_note = (f"PARSER SUSPECT: highest sweep #{max(numbered)[0]} dated "
                                  f"{hi_date} but a later-dated sweep row exists - log.md format "
                                  f"may have changed again; this number is not trustworthy")

    # compiles-outward: % of concept/summary pages named as an explicit skill dep
    universe = coup.get("candidate_universe", 0) or 0
    not_named = len(coup.get("candidates_not_named", []) or [])
    named_pct = round(100 * (universe - not_named) / universe) if universe else 0

    metrics = [
        # (group, label, value_display, band, detail)
        hygiene("Broken wikilinks", n("broken_links"),
                band(n("broken_links"), 0, 5), "target 0"),
        hygiene("Orphan pages", n("orphans"), band(n("orphans"), 0, 3), "nothing links to them"),
        hygiene("Unreachable from index", n("unreachable_from_index"),
                band(n("unreachable_from_index"), 0, 3), "BFS from index.md"),
        hygiene("Frontmatter violations", n("fm_missing"), band(n("fm_missing"), 0, 3),
                "missing required keys"),
        hygiene("Mirror drift", n("mirror_memory") + n("mirror_skills") + n("mirror_promotion"),
                band(n("mirror_memory") + n("mirror_skills") + n("mirror_promotion"), 0, 3),
                "index/memory/skills/CLAUDE.md"),
        ("Flywheel", "Inbox backlog",
         "?" if inbox_missing else len(files),
         "RISK" if inbox_missing else band(len(files), 0, 10),
         "UNMEASURABLE - inbox/ does not exist" if inbox_missing else "unprocessed inbox items"),
        ("Flywheel", "Oldest capture (days)",
         "?" if inbox_missing else oldest_days,
         "RISK" if inbox_missing else band(oldest_days, 1, 3),
         "UNMEASURABLE - inbox/ does not exist" if inbox_missing else "age of oldest inbox item"),
        ("Flywheel", "Days since last sweep",
         days_since_sweep if days_since_sweep is not None else "?",
         # A suspect parse must never present as a confident band - it reads as WARN and says why.
         "WARN" if sweep_note else
         (band(days_since_sweep, 1, 3) if days_since_sweep is not None else "WARN"),
         sweep_note or f"last: {last_sweep or 'unknown'}"),
        # A crashed advisory yields universe=0 -> 0% -> WARN, which is indistinguishable from a
        # genuine collapse to zero coverage. Separate the two: no universe means no measurement.
        ("Compiles outward", "Concepts/summaries named by a skill",
         "?" if (coup_err or not universe) else f"{named_pct}%",
         "RISK" if (coup_err or not universe) else ("OK" if named_pct >= 20 else "WARN"),
         (f"UNMEASURABLE - coupling advisory failed: {coup_err}" if coup_err else
          "UNMEASURABLE - candidate universe is 0 (no concept/summary pages found)"
          if not universe else
          f"{universe - not_named}/{universe} pages are explicit skill deps")),
    ]
    worst = "OK"
    for *_, b, _ in metrics:
        if b == "RISK":
            worst = "RISK"
        elif b == "WARN" and worst != "RISK":
            worst = "WARN"
    return {"generated": TODAY.isoformat(), "overall": worst, "metrics": metrics,
            "raw": {"wiki_lint": wiki, "coupling": {k: coup.get(k) for k in
                    ("skills_scanned", "pages_named_as_dep", "candidate_universe")}}}


def print_console(data: dict) -> None:
    icon = {"OK": "[ OK ]", "WARN": "[WARN]", "RISK": "[RISK]"}
    print("=" * 68)
    print(f" VAULT HEALTH SCORECARD  --  overall: {icon[data['overall']]}   ({data['generated']})")
    print("=" * 68)
    group = None
    for g, label, value, b, detail in data["metrics"]:
        if g != group:
            print(f"\n## {g}")
            group = g
        print(f"  {icon[b]}  {label:<34} {str(value):>6}   ({detail})")
    print()


def write_html(data: dict, vault: Path) -> Path:
    colors = {"OK": ("#16a34a", "#dcfce7"), "WARN": ("#d97706", "#fef3c7"), "RISK": ("#dc2626", "#fee2e2")}
    cards = []
    group = None
    for g, label, value, b, detail in data["metrics"]:
        if g != group:
            cards.append(f'</div><h2>{html.escape(g)}</h2><div class="grid">' if group else '<div class="grid">')
            group = g
        fg, bg = colors[b]
        cards.append(
            f'<div class="card" style="--fg:{fg};--bg:{bg}">'
            f'<div class="v">{html.escape(str(value))}</div>'
            f'<div class="l">{html.escape(label)}</div>'
            f'<div class="d">{html.escape(detail)}</div>'
            f'<div class="s">{b}</div></div>')
    cards.append("</div>")
    ov_fg, ov_bg = colors[data["overall"]]
    body = "".join(cards)
    doc = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Vault Health — {data['generated']}</title>
<style>
:root{{color-scheme:light dark}}
*{{box-sizing:border-box}}
body{{margin:0;font:15px/1.5 system-ui,-apple-system,Segoe UI,Roboto,sans-serif;
background:#f8fafc;color:#0f172a;padding:2.5rem 1.25rem}}
@media(prefers-color-scheme:dark){{body{{background:#0b1120;color:#e2e8f0}}
.card{{background:#111827 !important;border-color:#1f2937 !important}}}}
.wrap{{max-width:960px;margin:0 auto}}
h1{{font-size:1.5rem;margin:0 0 .25rem}}
.sub{{color:#64748b;margin:0 0 1.5rem;font-size:.9rem}}
.overall{{display:inline-block;padding:.35rem .9rem;border-radius:999px;font-weight:700;
color:{ov_fg};background:{ov_bg};margin-bottom:1.75rem}}
h2{{font-size:.8rem;text-transform:uppercase;letter-spacing:.06em;color:#64748b;
margin:1.75rem 0 .6rem}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(200px,1fr));gap:.9rem}}
.card{{background:#fff;border:1px solid #e2e8f0;border-radius:12px;padding:1rem 1.1rem;
border-left:5px solid var(--fg)}}
.v{{font-size:1.9rem;font-weight:700;color:var(--fg);line-height:1}}
.l{{font-weight:600;margin:.4rem 0 .15rem}}
.d{{color:#64748b;font-size:.82rem}}
.s{{display:inline-block;margin-top:.55rem;font-size:.68rem;font-weight:700;letter-spacing:.05em;
padding:.15rem .5rem;border-radius:6px;color:var(--fg);background:var(--bg)}}
footer{{margin-top:2rem;color:#94a3b8;font-size:.78rem}}
</style></head><body><div class="wrap">
<h1>Second Brain — Vault Health</h1>
<p class="sub">Deterministic scorecard · generated {data['generated']}</p>
<span class="overall">OVERALL: {data['overall']}</span>
{body}
<footer>Report-only. Green thresholds are hygiene targets, not gates. Regenerate:
<code>py AI&nbsp;Systems/Skills/Automation/wiki-lint/scripts/vault_health.py --html</code></footer>
</div></body></html>"""
    out_dir = vault / "output" / "vault-health"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / f"{data['generated']}.html").write_text(doc, encoding="utf-8")
    latest = out_dir / "latest.html"
    latest.write_text(doc, encoding="utf-8")
    return latest


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--vault", default=str(Path(__file__).resolve().parents[5]))
    ap.add_argument("--html", action="store_true")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    vault = Path(args.vault).resolve()
    data = collect(vault)
    if args.json:
        print(json.dumps(data, indent=2, default=str))
        return 0
    print_console(data)
    if args.html:
        p = write_html(data, vault)
        print(f"  HTML dashboard -> {p}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
