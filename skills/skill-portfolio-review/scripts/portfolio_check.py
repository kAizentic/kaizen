#!/usr/bin/env python3
"""
portfolio_check — deterministic structural hygiene for the SKILL portfolio.

Standing-stock hygiene for the *skill system* (the wiki-lint analogue for skills).
No LLM, no network. Reports; never edits. Composition *smells* that need judgment are
left to the skill-portfolio-review workflow (grill gate) — this script does the mechanical
part it can prove:

  1. hitl_gate missing/invalid   — frontmatter lacks a hitl_gate in {none,confirm,grill,pipeline}
  2. consequential-no-gate       — body uses consequential verbs but hitl_gate is none/missing
  2b. the `unattended` axis      — ADR 0010. `hitl_gate` describes AD HOC invocation only; a skill
                                   that also runs on a timer declares `unattended:` in
                                   {allowed,restricted,forbidden}. Four checks: invalid value,
                                   `restricted` without an `unattended_note` naming what is withheld,
                                   **gate fiction** (gated skill has a scheduled surface but no
                                   `unattended` key — the gate is structurally bypassed and still
                                   reads as present), and forbidden-but-scheduled.
  3. duplicate triggers          — the same trigger phrase claimed by >1 skill (mis-activation risk)
  4. dangling graph refs         — composes_with/dependencies pointing at an unknown skill id
  5. orphans                     — no composes_with/dependencies edge in either direction
  6. body over budget            — SKILL.md body exceeds the 500-line budget (skill-creator's
                                   own rule); the whole body loads on every invocation, so an
                                   oversized one is a per-invocation token/latency tax. The
                                   fix is progressive disclosure (move detail to references/),
                                   which needs judgment — this just surfaces the candidates.
  7. stale skill refs            — a live skill's body links *x* where x is
                                   deprecated/tombstoned (routing text that outlived a retire;
                                   caught by hand in apply-insights→grill-me, 2026-07-12)
  8. example stubs               — an examples/ file that just embeds the skill's own
                                   description verbatim: it can't serve as a regression
                                   fixture, only as word-count theatre
  9. mcp declared unused         - `tools:` declares mcp__X but the body never uses it.
                                   Not a permission bug (`tools:` never becomes
                                   allowed-tools) but it DOES feed the skill x resource
                                   map, so a stale entry overstates the real connector
                                   surface. Conservative by design: a prose mention of
                                   the service suppresses the flag, because a skill may
                                   name a connector without using the token.
 10. mcp used unguarded         - the body calls mcp__X by literal token but the skill
                                   states no precondition, degraded mode, or fallback.
                                   Connectors fail asymmetrically (the run continues and
                                   produces something thin), which is worst unattended.

Run:  py portfolio_check.py [--skills-root PATH] [--json]
Exit code = number of check categories that fired (0 = clean).
"""
from __future__ import annotations
import argparse, json, re, sys
from pathlib import Path

# Windows consoles default to cp1252, which can't encode report glyphs (→, ✓, …) and would
# crash the print path on any non-ASCII finding. Force UTF-8 stdout where supported.
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

VALID_GATES = {"none", "confirm", "grill", "pipeline"}
# ADR 0010 — the second axis. `hitl_gate` governs AD HOC invocation; `unattended` governs the
# SCHEDULED one. Absent is a legitimate value meaning "interactive-only, no scheduled surface" —
# it is the default for the ~70 skills that never run on a timer, so absence is NOT a defect by
# itself. It only becomes one when a scheduled surface demonstrably exists (see GATED_GATES).
VALID_UNATTENDED = {"allowed", "restricted", "forbidden"}
# Gates that assert a human is consulted. These are the ones a timer can make into a fiction;
# `none`/`pipeline` claim no human, so running them unattended contradicts nothing.
GATED_GATES = {"confirm", "grill"}

# --- axis 3: provenance (IP boundary) -------------------------------------------------
# Every skill must declare where it came from, because "is this mine to publish?" is a
# question with an irreversible wrong answer: a public git history cannot be un-pushed.
# This axis exists because it already failed once — `diagnose` (vendored from
# mattpocock/skills) was scheduled as week 1 of a public giveaway, since the ONLY record
# of that 13-skill set lived in a PROVENANCE.md inside one skill's folder, and `owner:`
# reads "the operator" on vendored and authored skills alike (it is a MAINTAINER field).
# FAIL CLOSED: a missing or unparseable value is an ERROR, never a pass. Silence here
# must mean "declared authored", never "nobody looked".
VALID_PROVENANCE_PREFIXES = ("vendored:", "fork:")
VALID_PROVENANCE_EXACT = {"authored"}
# A vendored/fork value must name a non-empty upstream after the colon, and that upstream
# must not still be the placeholder written when the source was unknown.
PLACEHOLDER_UPSTREAMS = {"unrecorded-upstream", "unknown", "tbd", "?", ""}


def provenance_problem(value: str) -> str | None:
    """Return a human-readable problem with a provenance value, or None if it is valid."""
    v = (value or "").strip()
    if not v:
        return "missing — declare authored | vendored:<source> | fork:<source>"
    if v in VALID_PROVENANCE_EXACT:
        return None
    for prefix in VALID_PROVENANCE_PREFIXES:
        if v.startswith(prefix):
            upstream = v[len(prefix):].strip().split("#", 1)[0].strip().lower()
            if upstream in PLACEHOLDER_UPSTREAMS:
                return f"'{v}' names no real upstream — record repo/commit/license before any public release"
            return None
    return f"'{v}' is not authored | vendored:<source> | fork:<source>"
# Intentional trigger overlaps (e.g. a documented alias → its target). A shared trigger is
# only flagged if its owner set is NOT a subset of one of these acknowledged groups.
ACK_TRIGGER_OVERLAPS = [frozenset({"site-synth", "studio"})]
# Skills that are legitimately standalone — niche utilities / creative generators with no
# honest workflow edge. Acknowledged (2026-07-06 portfolio review) so they don't show as
# orphan noise; drop a skill from here the moment it gains a real composition relationship.
ACK_ORPHANS = frozenset({
    "slack-gif-creator", "algorithmic-art", "canvas-design",
    "json-canvas", "obsidian-bases", "obsidian-cli", "xlsx",
})
BODY_LINE_BUDGET = 500   # skill-creator's own "<500 lines" rule for SKILL.md

# --- the ALWAYS-LOADED skill-listing budget -------------------------------------------------
# BODY_LINE_BUDGET above is the cost of INVOKING a skill. This is the cost of merely HAVING one,
# and until now nothing here measured it -- *eval ecc repo* section 1 grepped this file
# and wiki_lint.py for description-length measurement and found zero matches in both.
#
# THE MEASURED HARM (2026-08-19). Claude Code budgets the skill listing at
#   contextWindow x charsPerToken x skillListingBudgetFraction
# and on overflow it does not shorten descriptions, it DROPS them whole, starting with the
# least-invoked skills. A skill with no description cannot auto-trigger (matching runs against
# the description), so it gets invoked less, so it stays dropped -- a ratchet. On 2026-08-19,
# user skills alone were 40,964 chars against a 40,000-char budget, and ~30 skills were
# name-only, including `wisdom`, `review`, `triage`, `defuddle`, `design-patterns`. The skills
# cut first were workflow-critical but infrequently *named*.
#
# WHY IT WENT UNNOTICED, and why a guard is the only fix: "the skill did not apply" and "the
# skill was never offered" produce identical readings (*proxy signal collapses the two *
# states). Nothing in the vault could see it; it was found by an unrelated external repo eval.
#
# NO HARDCODED BUDGET. A fixed char figure was already refuted once in this system -- the
# "2.56x over budget" claim was wrong because the budget SCALES WITH THE CONTEXT WINDOW and the
# figure was the 200k case. So derive it from the formula and the live setting every run.
#
# WHY 200k IS CHECKED AND NOT JUST 1M. The fraction is relative, so a 200k-window session gets
# one fifth the chars. eval-ecc-repo states this as the standing limit of the 2026-08-19 fix:
# "a 200k-context session still gets only 16,000 chars and still trims."
SKILL_LISTING_FRACTION_DEFAULT = 0.01     # binary schema default, v2.1.235
SKILL_LISTING_MAX_DESC_DEFAULT = 1536     # binary schema default; a longer description is cut
CHARS_PER_TOKEN = 4
CONTEXT_WINDOWS = (1_000_000, 200_000)


def _user_settings() -> dict:
    p = Path.home() / ".claude" / "settings.json"
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _desc_of(f: Path) -> str:
    try:
        body = f.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""
    m = re.search(r"^description:\s*([\s\S]*?)(?=\n[A-Za-z_-]+:|\n---)", body, re.M)
    return m.group(1).strip() if m else ""


def _plugin_skill_files(plugins_root: Path, st: dict) -> list[tuple[str, Path]]:
    """SKILL.md files contributed to the listing by ENABLED plugins, as (plugin, path).

    Added 2026-10-16: the check measured ~/.claude/skills only, while the live listing also carried
    ~65 `second-brain:*` entries from the account-synced plugin, and from about the 50th of those
    the descriptions were already cut to names. So the 55%-at-1M figure was not the headroom.
    Two on-disk sources: account-synced plugins (`synced/<bucket>/<name>[~gN]`, newest generation
    wins) and marketplace installs (`installed_plugins.json`). A plugin set false in
    `enabledPlugins` is skipped.
    """
    enabled = st.get("enabledPlugins") or {}
    disabled = {k.split("@")[0] for k, v in enabled.items() if v is False}
    out: list[tuple[str, Path]] = []

    synced = plugins_root / "synced"
    newest: dict[str, tuple[int, Path]] = {}
    for d in synced.glob("*/*") if synced.is_dir() else []:
        if not d.is_dir():
            continue
        name, _, gen = d.name.partition("~g")
        g = int(gen) if gen.isdigit() else 1
        if name not in newest or g > newest[name][0]:
            newest[name] = (g, d)
    for name, (_, d) in sorted(newest.items()):
        if name in disabled:
            continue
        out += [(name, f) for f in sorted(d.glob("skills/*/SKILL.md"))]

    try:
        installed = json.loads((plugins_root / "installed_plugins.json").read_text(encoding="utf-8"))
    except Exception:
        installed = {}
    for key, entries in (installed.get("plugins") or {}).items():
        if enabled.get(key) is not True or not entries:
            continue
        p = Path(entries[0].get("installPath", ""))
        out += [(key.split("@")[0], f) for f in sorted(p.glob("skills/*/SKILL.md"))]
    return out


def check_skill_listing_budget(report: dict, rt: Path | None = None,
                               plugins_root: Path | None = None) -> str:
    """Measure the always-loaded description cost against the derived per-window budget.

    Returns a one-line human note for the report header. Appends findings to `report`.
    """
    st = _user_settings()
    env = st.get("env") or {}
    frac = st.get("skillListingBudgetFraction",
                  env.get("skillListingBudgetFraction", SKILL_LISTING_FRACTION_DEFAULT))
    try:
        frac = float(frac)
    except (TypeError, ValueError):
        frac = SKILL_LISTING_FRACTION_DEFAULT
    max_desc = int(st.get("skillListingMaxDescChars",
                          env.get("skillListingMaxDescChars", SKILL_LISTING_MAX_DESC_DEFAULT)))
    absolute = env.get("SLASH_COMMAND_TOOL_CHAR_BUDGET")

    # Measure the RUNTIME tree: the budget applies to what Claude Code actually loads, which is
    # the compiled set plus anything installed outside the vault, not the vault source.
    # `rt` is injectable ONLY so the non-empty assertion below can be exercised against an empty
    # tree. A guard whose failure branch has never been run is untested, and this one's failure
    # branch is the whole reason it exists.
    rt = rt or (Path.home() / ".claude" / "skills")
    total, counted = 0, 0
    for d in sorted(p for p in rt.glob("*") if p.is_dir()) if rt.is_dir() else []:
        f = d / "SKILL.md"
        if not f.exists():
            continue
        try:
            body = f.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        m = re.search(r"^description:\s*([\s\S]*?)(?=\n[A-Za-z_-]+:|\n---)", body, re.M)
        desc = (m.group(1).strip() if m else "")
        if not desc:
            continue
        total += len(desc)
        counted += 1
        if len(desc) > max_desc:
            report["listing_desc_over_max"].append(
                {"skill": d.name, "chars": len(desc), "max": max_desc})

    # NON-EMPTY ASSERTION. A run that measured nothing must not report a clean budget -- that is
    # the shape *empty set passes every check* describes, and it is the likely outcome if
    # the runtime tree moves or the frontmatter format changes.
    if counted == 0:
        report["listing_unmeasurable"].append(
            {"detail": f"parsed 0 descriptions under {rt} - the budget check inspected NOTHING, "
                       "so a clean result here would be meaningless"})
        return f"skill listing: UNMEASURABLE (0 descriptions parsed under {rt})"

    # Plugin entries share the same budget. Only measured on the default (live) tree: an injected
    # `rt` is a test fixture, and mixing in this machine's plugins would make it non-hermetic.
    runtime_total, plug_total, plug_n, by_plugin = total, 0, 0, {}
    if plugins_root is not None or rt == Path.home() / ".claude" / "skills":
        for plugin, f in _plugin_skill_files(plugins_root or rt.parent / "plugins", st):
            desc = _desc_of(f)
            if desc:
                plug_total += len(desc)
                plug_n += 1
                by_plugin[plugin] = by_plugin.get(plugin, 0) + 1
    total += plug_total

    notes = []
    for w in CONTEXT_WINDOWS:
        budget = int(w * CHARS_PER_TOKEN * frac)
        pct = (total / budget * 100) if budget else 0
        if total > budget:
            report["listing_over_budget"].append({
                "window": f"{w // 1000}k", "used": total, "budget": budget,
                "over_by": total - budget, "pct": round(pct, 1), "skills": counted + plug_n,
                "runtime_chars": runtime_total, "plugin_chars": plug_total,
                "fraction": frac,
            })
            notes.append(f"{w // 1000}k: {pct:.0f}% OVER")
        else:
            notes.append(f"{w // 1000}k: {pct:.0f}%")
    abs_note = f", SLASH_COMMAND_TOOL_CHAR_BUDGET={absolute}" if absolute else ""
    plug_note = (f" + {plug_total:,} chars across {plug_n} plugin skills ("
                 + ", ".join(f"{k}:{v}" for k, v in sorted(by_plugin.items())) + ")"
                 if plug_n else "")
    # Ceiling, stated so the figure is not read as complete: account-level skills
    # (`anthropic-skills:*`) and Claude Code built-ins are listed too but are not on disk.
    return (f"skill listing: {runtime_total:,} chars across {counted} runtime skills{plug_note}, "
            f"fraction={frac}{abs_note} -> " + ", ".join(notes)
            + "\n  (not measured: account-level and built-in skills, not on disk; real usage is higher)")

# Prose a skill may use for a connector instead of the literal mcp__ token.
# Generous on purpose - see the conservative note at the check site (axis 9).
# NOTE: "github" deliberately does NOT list `gh ` / `gh auth`. Using the gh CLI is
# evidence AGAINST using the GitHub MCP, not for it, so keying on it produces a
# false clean (measured on secure-push, 2026-08-19).
# Language that states what happens when a connector is missing. Bare service names and
# generic words are deliberately absent: the phrase must describe a MISSING-CASE.
MCP_GUARD = re.compile(
    r"if it isn't|if it is not|if not connected|isn't connected|not connected"
    r"|if missing|when missing|if absent|falls? ?back|fallback"
    r"|unavailable|not available|only if|if present|when present|if available"
    r"|optional|re-?authenticat|ask the user to connect",
    re.I,
)


def _guard_block(body: str, start: int) -> str:
    """The bullet or paragraph containing offset `start`.

    Scope is the load-bearing part. A character window is too coarse: notcrawl and
    graincrawl declare their connector and then, four lines later, say "If missing"
    about a stale INDEX. Any window wide enough to catch a real guard also catches
    that, and the check reads clean while both skills are genuinely unguarded.
    """
    lo = body.rfind("\n\n", 0, start) + 2
    for m in re.finditer(r"\n\s*[-*] ", body[:start]):
        lo = max(lo, m.end())
    nxt = re.search(r"\n\s*[-*] |\n#{1,4} |\n\n", body[start:])
    return body[lo:start + (nxt.start() if nxt else 400)]


def mcp_guarded(body: str, description: str, tool: str) -> bool:
    """Does the skill say what happens when THIS connector is missing?

    Two accepted places, matching how the portfolio actually documents it:
      - the frontmatter `description` (web-research declares its WebSearch fallback
        there, which is correct practice - selection happens on the description); or
      - the same bullet/paragraph that mentions the tool (meeting-sync: "the Granola
        MCP connector ... If it isn't connected this session").

    Calibrated 2026-08-19 against all 11 literal-token connector uses in the portfolio:
    9 verified-guarded readings pass, and the 2 hand-confirmed gaps fire.
    """
    if MCP_GUARD.search(description or ""):
        return True
    for m in re.finditer(re.escape(tool), body):
        if MCP_GUARD.search(_guard_block(body, m.start())):
            return True
    return False


SERVICE_HINTS = {
    "obsidian": ["obsidian", "wikilink"],
    "playwright": ["playwright", "browser", "headless"],
    "claude-in-chrome": ["chrome", "browser", "screenshot", "tab"],
    "graphify": ["graphify", "knowledge graph"],
    "exa": ["exa", "neural search", "web search"],
    "github": ["github mcp"],
    "fetch": ["fetch"],
    "context7": ["context7"],
    "nanobanana": ["nanobanana", "nano banana"],
    "magic": ["21st.dev", "magic"],
    "producer-pal": ["producer-pal", "ableton"],
    "claude_ai_Granola": ["granola"],
    "claude_ai_Slack": ["slack"],
    "claude_ai_Gmail": ["gmail"],
    "claude_ai_Notion": ["notion"],
    "claude_ai_Google_Drive": ["drive", "gdrive"],
    "claude_ai_Google_Calendar": ["calendar"],
    "claude_ai_Ahrefs": ["ahrefs"],
    "claude_ai_Canva": ["canva"],
    "claude_ai_Netlify": ["netlify"],
    "claude_ai_Microsoft_365": ["microsoft 365", "m365", "sharepoint"],
}
CONSEQUENTIAL = re.compile(
    r"\b(delete|deletes|overwrite|overwrites|publish|publishes|deploy|deploys|"
    r"send|sends|push|pushes|commit|commits|charge|charges|\bpay\b|email|emails|"
    r"remove|removes)\b", re.I)
FM_DELIM = "---"

def read(p: Path) -> str:
    try:
        return p.read_text(encoding="utf-8-sig")
    except Exception:
        return p.read_text(encoding="utf-8", errors="replace")

def split_fm(text: str) -> tuple[str, str]:
    """Return (frontmatter_block, body)."""
    if not text.startswith(FM_DELIM):
        return "", text
    end = text.find("\n" + FM_DELIM, len(FM_DELIM))
    if end == -1:
        return "", text
    return text[len(FM_DELIM):end], text[end + 4:]

def parse_fm(fm: str) -> dict:
    """Minimal YAML-ish parse: scalars + inline [a,b] and block '- ' lists."""
    out: dict = {}
    key = None
    for line in fm.splitlines():
        if re.match(r"^\s*#", line) or not line.strip():
            continue
        if re.match(r"^\s+-\s+", line) and isinstance(out.get(key), list):  # block list item
            out[key].append(line.strip()[2:].strip().strip('"\''))
            continue
        m = re.match(r"^([A-Za-z0-9_]+):\s*(.*)$", line)
        if not m:
            continue
        key, val = m.group(1), m.group(2).strip()
        if val.startswith("[") and val.endswith("]"):       # inline list
            out[key] = [x.strip().strip('"\'') for x in val[1:-1].split(",") if x.strip()]
        elif val == "":                                     # opens a block list (or empty)
            out[key] = []
        else:
            out[key] = val.strip().strip('"\'')
    return out

def as_list(v) -> list[str]:
    if isinstance(v, list):
        return [x for x in v if x]
    if isinstance(v, str) and v:
        return [v]
    return []

def default_skills_root() -> Path:
    """Nearest ancestor directory named 'Skills'/'skills' — the skills root — whether this
    runs from the category-nested vault source (…/Skills/<Category>/<skill>/scripts) or the
    flattened runtime (~/.claude/skills/<skill>/scripts). Replaces the old fixed parents[3],
    which only landed on the source root (the runtime layout is one level shallower, so it
    overshot to ~/.claude and scanned the whole tree — the crash). Prefer running against the
    authoritative source: --skills-root "agent-os/Skills" from the vault repo."""
    here = Path(__file__).resolve()
    for anc in here.parents:
        if anc.name.lower() == "skills":
            return anc
    return here.parents[2]


# Directories that may contain a SKILL.md that is NOT one of the operator's skills.
# `node_modules` is the load-bearing one: a vendored dependency can ship its own
# SKILL.md (playwright-core ships two — cli-client/skill and trace), and a bare
# rglob picks them up as real skills. They then read as gate-less orphans, so the
# lint INVENTS defects — the fail-open twin of a guard that silently stops firing.
# `Templates` holds authoring scaffolds, not live skills. Mirrors the compiler's
# own SKIP_DIRS (compiler/compile-skills.mjs), which is the upstream authority.
SKIP_DIRS = {"node_modules", "Templates", ".git", "__pycache__"}


def iter_skill_specs(root: Path):
    """Yield every real SKILL.md under `root`, sorted, skipping SKIP_DIRS.

    THE single discovery authority for the portfolio scripts — same reasoning as
    the shared frontmatter parser: one walker, one authority, no drift. Import it
    rather than re-rolling `root.rglob("SKILL.md")`, which is how the vendored
    Playwright specs got counted as skills in the first place."""
    for p in sorted(root.rglob("SKILL.md")):
        if SKIP_DIRS.intersection(p.relative_to(root).parts[:-1]):
            continue
        yield p


def find_vault_root():
    """Locate the Second Brain vault root by its unambiguous markers ('agent-os/Skills' +
    'knowledge'), searching cwd and its ancestors first (the documented run location AND the
    compile-pipeline's cwd), then this file's ancestors.

    Returns the vault Path, or None if not found. Callers that need vault-only artifacts
    (scheduled routines, graphify-out/) MUST treat None as a resolution FAILURE — never a
    clean result. Those artifacts don't exist in the flattened ~/.claude runtime, so a
    fixed parents[N] walk from the runtime copy lands in C:\\Users and silently reported a
    false 'clean' (0 routines / 0 skills, graph-not-found). This anchors on cwd so a run
    from the vault repo resolves with no flags, whether the script lives in the vault source
    tree or the runtime copy."""
    def looks_like_vault(d: Path) -> bool:
        return (d / "agent-os" / "Skills").is_dir() and (d / "knowledge").is_dir()
    for start in (Path.cwd(), Path(__file__).resolve().parent):
        cur = start.resolve()
        for anc in (cur, *cur.parents):
            if looks_like_vault(anc):
                return anc
    return None


# The runner scripts are THE local authority on which skills have a scheduled surface: every
# `Second Brain - *` Windows task shells out to one of `library/scripts/run-*.ps1`, and each
# runner names the skill it drives in its embedded prompt (`` `distill` skill ``).
# Deliberately NOT inferred from telemetry timestamps: anchoring runs to trigger times is a
# heuristic that silently mis-classifies (a 22:30 hand-run reads as the sweep), and weekly/monthly
# routines fall outside the ~15-day retention entirely — absence of runs is not absence of a
# schedule. Grepping the runners is a fact; time-matching is a guess.
RUNNER_SKILL_RE = re.compile(r"`([a-z][a-z0-9-]+)`\s+skill\b")

def scheduled_skill_ids(vault: Path | None) -> tuple[set[str], str]:
    """Return (skill ids with a scheduled surface, provenance note).

    An empty set with a 'FAILED' note means resolution failed — callers MUST NOT read that as
    'nothing is scheduled' (the find_vault_root docstring's rule: None is a failure, not a clean
    result). Every dependent check is skipped in that case rather than reporting a false clean.
    """
    if vault is None:
        return set(), "FAILED: vault root not resolved"
    runners = sorted((vault / "library" / "scripts").glob("run-*.ps1"))
    if not runners:
        return set(), "FAILED: no run-*.ps1 runners found"
    ids: set[str] = set()
    for r in runners:
        ids.update(RUNNER_SKILL_RE.findall(read(r)))
    # The sweep runner chains a post-sweep tail in-script (wiki-lint -> vault-health ->
    # reports-to-pdf) rather than naming those as `x` skill, so pick them up by tail invocation.
    sweep = vault / "library" / "scripts" / "run-inbox-sweep.ps1"
    if sweep.is_file():
        tail = read(sweep)
        for chained in ("wiki-lint",):
            if chained in tail:
                ids.add(chained)
    return ids, f"{len(ids)} skill(s) from {len(runners)} runner script(s)"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--skills-root", default=str(default_skills_root()))
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    root = Path(args.skills_root).resolve()
    skills: dict[str, dict] = {}
    for p in iter_skill_specs(root):
        fm_block, body = split_fm(read(p))
        fm = parse_fm(fm_block)
        sid = fm.get("id") or fm.get("slug") or p.parent.name
        skills[sid] = {
            "path": str(p.relative_to(root)).replace("\\", "/"),
            "category": p.relative_to(root).parts[0] if len(p.relative_to(root).parts) > 1 else "",
            "gate": (fm.get("hitl_gate") or "").strip().lower(),
            "unattended": (fm.get("unattended") or "").strip().lower(),
            "provenance": (fm.get("provenance") or "").strip(),
            "unattended_note": (fm.get("unattended_note") or "").strip(),
            "triggers": [t.lower() for t in as_list(fm.get("triggers"))],
            "composes_with": as_list(fm.get("composes_with")),
            "dependencies": as_list(fm.get("dependencies")),
            "status": (fm.get("status") or "").lower(),
            "consequential": bool(CONSEQUENTIAL.search(body)),
            "body_lines": body.count("\n") + 1,
            "body_kb": round(len(body.encode("utf-8")) / 1024, 1),
            "has_refs": any((p.parent / d).is_dir() for d in ("references", "reference", "docs")),
            "description": fm.get("description") or "",
            "body_skill_refs": sorted(set(re.findall(r"\[\[skills/([a-z0-9_-]+)\]\]", body))),
            "tools": as_list(fm.get("tools")),
            "body": body,
            "dir": str(p.parent),
        }

    ids = set(skills)
    report = {"gate_missing": [], "gate_fiction": [], "forbidden_but_scheduled": [],
              "unattended_invalid": [], "unattended_note_missing": [],
              "duplicate_triggers": [], "dangling_refs": [], "orphans": [],
              "body_over_budget": [], "stale_skill_refs": [], "example_stubs": [],
              "provenance_unknown": [], "mcp_declared_unused": [], "mcp_used_unguarded": [],
              "listing_over_budget": [], "listing_desc_over_max": [],
              "listing_unmeasurable": []}

    listing_note = check_skill_listing_budget(report)

    scheduled, sched_note = scheduled_skill_ids(find_vault_root())
    sched_resolved = not sched_note.startswith("FAILED")

    trig_owners: dict[str, list[str]] = {}
    for sid, s in skills.items():
        # --- axis 3: provenance (IP boundary) — fail closed, no exemptions ---
        prov_issue = provenance_problem(s["provenance"])
        if prov_issue:
            report["provenance_unknown"].append({"skill": sid, "problem": prov_issue})

        # --- axis 2: unattended (ADR 0010) ---
        if s["unattended"] and s["unattended"] not in VALID_UNATTENDED:
            report["unattended_invalid"].append({"skill": sid, "value": s["unattended"]})
        if s["unattended"] == "restricted" and not s["unattended_note"]:
            report["unattended_note_missing"].append({"skill": sid})
        # These two need the scheduled-surface fact. If resolution failed, skip them entirely —
        # an unresolved vault would make every gated skill look honest (a false clean), which is
        # the exact fail-open shape this script's SKIP_DIRS comment warns about.
        if sched_resolved:
            if sid in scheduled and s["gate"] in GATED_GATES and not s["unattended"]:
                report["gate_fiction"].append({
                    "skill": sid, "gate": s["gate"],
                    "fix": "declare unattended: allowed|restricted|forbidden"})
            if s["unattended"] == "forbidden" and sid in scheduled:
                report["forbidden_but_scheduled"].append({
                    "skill": sid, "runner": "library/scripts/run-*.ps1"})
        if s["gate"] not in VALID_GATES:
            # unclassified — flag the risky ones (consequential verbs) to classify first
            report["gate_missing"].append({
                "skill": sid, "gate": s["gate"] or "(none)",
                "priority": "consequential" if s["consequential"] else "-"})
        for ref in s["composes_with"] + s["dependencies"]:
            if ref not in ids:
                report["dangling_refs"].append({"skill": sid, "ref": ref})
        for t in s["triggers"]:
            trig_owners.setdefault(t, []).append(sid)

    for t, owners in sorted(trig_owners.items()):
        if len(owners) > 1:
            own = frozenset(owners)
            if any(own <= ack for ack in ACK_TRIGGER_OVERLAPS):
                continue   # acknowledged intentional overlap (e.g. alias → target)
            report["duplicate_triggers"].append({"trigger": t, "skills": owners})

    # orphan = no edge in or out (ignore deprecated)
    has_out = {sid for sid, s in skills.items() if s["composes_with"] or s["dependencies"]}
    has_in: set[str] = set()
    for s in skills.values():
        for ref in s["composes_with"] + s["dependencies"]:
            has_in.add(ref)
    for sid, s in skills.items():
        if s["status"] == "deprecated":
            continue
        if sid in ACK_ORPHANS:            # acknowledged standalone (see ACK_ORPHANS)
            continue
        if sid not in has_out and sid not in has_in:
            report["orphans"].append(sid)

    for sid, s in sorted(skills.items(), key=lambda kv: -kv[1]["body_lines"]):
        if s["status"] == "deprecated":
            continue
        if s["body_lines"] > BODY_LINE_BUDGET:
            report["body_over_budget"].append({
                "skill": sid, "lines": s["body_lines"], "kb": s["body_kb"],
                # references/ already exists → slimming is a move, not new authoring
                "refs_dir": "yes" if s["has_refs"] else "no"})

    # --- axis 9: MCP declared-vs-actual drift (BIV) ------------------------
    # A skill declares mcp__X in `tools:` but never uses it in the body.
    # `tools:` is not a permission grant (it never compiles to allowed-tools),
    # but it DOES compile into the skill x resource map via
    # compiler/build-resource-map.mjs - so a stale entry silently overstates
    # the vault's real connector surface. This is the declared-vs-actual (BIV)
    # lens from *skill supply chain security* turned on first-party
    # skills; measured 2026-08-19, six such declarations across five skills.
    #
    # DELIBERATELY CONSERVATIVE: flag only when neither the literal mcp__ token
    # NOR any prose hint for that service appears. A skill can legitimately use
    # a connector while naming it in prose ("browser tab", "the Granola
    # connector") instead of by token - animation-rig/mcp__claude-in-chrome was
    # exactly that, and a narrower keyword set would have deleted a live
    # dependency. Under-report rather than mis-flag; the inverse error is
    # expensive and silent.
    for sid, s_ in sorted(skills.items()):
        if s_["status"] == "deprecated":
            continue
        blow = s_["body"].lower()
        for tool in s_["tools"]:
            if not tool.startswith("mcp__"):
                continue
            if tool in s_["body"]:
                continue
            if any(h in blow for h in SERVICE_HINTS.get(tool[5:], [])):
                continue
            report["mcp_declared_unused"].append({"skill": sid, "tool": tool})

    # --- axis 10: MCP used but unguarded -----------------------------------
    # The body calls mcp__X by LITERAL token - so the dependency is real, not
    # decorative - yet the skill states no precondition, degraded mode, or
    # fallback. Connectors fail asymmetrically: the skill keeps running and
    # produces something thin rather than erroring, which is worst in an
    # unattended routine. Measured 2026-08-19: 7 of ~20 servers were unusable on
    # an ordinary day (github/magic 401, obsidian refused, Notion/M365/Canva
    # needing auth), with no alert anywhere.
    #
    # Literal-token use ONLY. A prose mention of a service is too weak a signal
    # to demand a guard, and axis 9's animation-rig near-miss is the standing
    # reminder that loose matching here deletes or nags about working wiring.
    for sid, s_ in sorted(skills.items()):
        if s_["status"] == "deprecated":
            continue
        for tool in s_["tools"]:
            if not tool.startswith("mcp__") or tool not in s_["body"]:
                continue
            if mcp_guarded(s_["body"], s_["description"], tool):
                continue
            report["mcp_used_unguarded"].append({"skill": sid, "tool": tool})

    # stale skill refs — a live body still routes to a deprecated/tombstoned skill
    deprecated = {sid for sid, s in skills.items() if s["status"] == "deprecated"}
    for sid, s in sorted(skills.items()):
        if s["status"] == "deprecated":
            continue
        for ref in s["body_skill_refs"]:
            if ref in deprecated:
                report["stale_skill_refs"].append({"skill": sid, "ref": ref})

    # example stubs — an examples/ file that embeds the skill's own description verbatim
    # (normalized whitespace) is a restatement, not a worked trace / regression fixture
    for sid, s in sorted(skills.items()):
        if s["status"] == "deprecated":
            continue
        desc_norm = " ".join(s["description"].split())
        if len(desc_norm) < 80:      # too short to be a meaningful verbatim test
            continue
        ex_dir = Path(s["dir"]) / "examples"
        if not ex_dir.is_dir():
            continue                 # missing examples are the compiler validator's finding
        for ex in sorted(ex_dir.glob("*.md")):
            if desc_norm in " ".join(read(ex).split()):
                report["example_stubs"].append({
                    "skill": sid, "file": ex.name})
                break

    if args.json:
        print(json.dumps({"skills": skills, "report": report}, indent=2))
        return sum(1 for v in report.values() if v)

    LABELS = {
        "gate_missing": "hitl_gate missing/invalid (priority=consequential → classify first)",
        "gate_fiction": "GATE FICTION — declares a human gate but runs on a timer with no `unattended:` axis (ADR 0010)",
        "forbidden_but_scheduled": "unattended: forbidden, yet a runner script schedules it (declaration or schedule is wrong)",
        "unattended_invalid": f"unattended not in {sorted(VALID_UNATTENDED)}",
        "unattended_note_missing": "unattended: restricted without an unattended_note naming what is withheld",
        "duplicate_triggers": "Duplicate trigger phrases (mis-activation risk)",
        "dangling_refs": "Dangling composes_with/dependencies",
        "orphans": "Orphan skills (no graph edges)",
        "body_over_budget": f"SKILL.md body over {BODY_LINE_BUDGET}-line budget (per-invocation token tax; slim via references/)",
        "stale_skill_refs": "Stale *x* body refs to deprecated skills (routing text outlived a retire)",
        "example_stubs": "Example stubs (examples/ file embeds the description verbatim — not a regression fixture)",
        "mcp_used_unguarded": "MCP used in body with no stated precondition/fallback (fails asymmetrically when the connector is down)",
        "mcp_declared_unused": "MCP declared but unused in body (stale `tools:` entry inflates the skill x resource map)",
        "provenance_unknown": "PROVENANCE UNKNOWN — cannot answer 'is this mine to publish?' (a public push is irreversible)",
        "listing_over_budget": "SKILL LISTING OVER BUDGET — descriptions exceed the always-loaded budget at this window size, so Claude Code DROPS whole descriptions (least-invoked first) and those skills can no longer auto-trigger",
        "listing_desc_over_max": f"Description longer than skillListingMaxDescChars (truncated in the listing, so its tail never reaches trigger matching)",
        "listing_unmeasurable": "LISTING BUDGET UNMEASURABLE — the check parsed zero descriptions, so its clean result would be meaningless",
    }
    print("=" * 64)
    print(f" SKILL-PORTFOLIO CHECK  ({len(skills)} skills)")
    print("=" * 64)
    # Always print the listing measurement, over budget or not. A number that only appears when
    # it is already bad gives no warning of approaching the cliff, and this one moves every time
    # a skill is added -- it went 40,964 -> 43,680 chars in the 33 days after the 2026-08-19 fix.
    print(f" {listing_note}")
    total = sum(len(v) for v in report.values())
    if total == 0:
        print("\n  CLEAN - no structural issues.\n")
        return 0
    for k, items in report.items():
        if not items:
            continue
        print(f"\n### {LABELS[k]}  ({len(items)})")
        for it in items:
            print("  - " + ("  ".join(f"{a}={b}" for a, b in it.items())
                             if isinstance(it, dict) else str(it)))
    fired = [k for k, v in report.items() if v]
    print(f"\n{'-'*64}\n  {total} issue(s) across {len(fired)} categor(y/ies).\n")
    return len(fired)

if __name__ == "__main__":
    sys.exit(main())
