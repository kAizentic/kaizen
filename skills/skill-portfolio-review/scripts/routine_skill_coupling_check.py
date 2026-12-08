#!/usr/bin/env python3
"""
routine-skill coupling check — the THIRD mirror: does any automated routine invoke a
skill that no longer resolves?

The vault runs ~8+ scheduled tasks whose wrapper prompts NAME the skill they drive
(e.g. "Use the `distill` skill") or invoke it by TRIGGER PHRASE
(e.g. `-p "digest my projects"`). Rename, retire, tombstone (deprecated+superseded ->
not emitted to runtime), or change a skill's trigger and that reference silently dies:
the headless `claude -p` can't find the skill or improvises, and it still exits 0 — so
the routine-health watchdog (which only reads exit codes + staleness) never sees it.
This closes that blind spot. It is the routine<->skill analogue of wiki-lint's
source<->compiled mirror and the page<->skill coupling advisory.

DESIGN (same contract as page_skill_coupling_advisory.py):
  * skill-DERIVED — the live skill set (ids, triggers, status, supersedes) is the
    authority; routines are checked AGAINST it. No routine-side "invokes:" field to
    hand-maintain and drift (that would invert authority AND add a mirror).
  * report-only — never edits, never gates. Exit code = number of BROKEN references so
    an interactive/monthly caller can log it; the compile pipeline invokes this as a
    NON-FATAL prominent stage and does not abort on it.
  * high precision over recall — only two unambiguous reference forms are detected
    (backtick+"skill", and a short literal `-p "phrase"`). A linter that cries wolf
    gets ignored; better to miss an exotic invocation than to nag about prose.

WHAT COUNTS AS A ROUTINE (the executed automation, not documentation):
  library/scripts/*.ps1  ·  agent-os/docs/cowork-routines/*.md  ·
  agent-os/docs/dispatch-tasks.md
  The ledger (agent-os/docs/routines.md) is documentation, not executed, so it is
  deliberately NOT scanned here — its drift is a wiki-lint-class concern, not a
  broken-automation one.

Run:  py routine_skill_coupling_check.py [--vault PATH] [--json]
Exit code = number of BROKEN references (0 = every routine resolves to a live skill).
"""
from __future__ import annotations
import argparse, json, re, sys
from pathlib import Path

# Reuse portfolio_check's frontmatter parser verbatim — one parser, one authority, no drift.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import portfolio_check as pc  # noqa: E402

# Windows consoles default to cp1252 and would crash printing report glyphs.
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

# A skill named in backticks and immediately called a "skill":  `distill` skill
BACKTICK_SKILL = re.compile(r"`([a-z][a-z0-9-]+)`\s+skill\b", re.I)
# A literal headless invocation by trigger phrase:  -p "digest my projects"
DASH_P = re.compile(r'-p\s+"([^"]+)"')
MAX_TRIGGER_WORDS = 6  # longer -p strings are prose prompts, not bare triggers

# Claude Code BUILT-IN slash commands. A routine may legitimately drive one headlessly
# (verified 2026-07-28: `claude -p "/insights"` regenerates the usage report). They are not
# vault skills and will never appear in the skill model, so without this they read as
# permanently-broken references — a check that nags every compile is a check that gets
# ignored, which is the failure mode this script's own docstring warns about.
# Only add a command here once it has been observed working headlessly.
BUILTIN_COMMANDS = {"/insights", "/doctor", "/init", "/context", "/cost"}


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip().strip(".").lower()


def load_skills(skills_root: Path) -> dict:
    """Return the authoritative live-skill model derived from the source SKILL.md files."""
    skills = {}          # canonical id -> record
    id_to_skill = {}     # every alias id (folder/id/slug) -> canonical id
    supersedes_all = set()
    for skill_md in pc.iter_skill_specs(skills_root):
        fm, _ = pc.split_fm(pc.read(skill_md))
        d = pc.parse_fm(fm)
        canon = (d.get("id") or d.get("slug") or skill_md.parent.name).lower()
        ids = {skill_md.parent.name.lower()}
        for k in ("id", "slug"):
            if d.get(k):
                ids.add(str(d[k]).lower())
        rec = {
            "id": canon,
            "name": d.get("name") or canon,
            "status": (d.get("status") or "active").lower(),
            "triggers": [norm(t) for t in pc.as_list(d.get("triggers"))],
            "ids": ids,
        }
        skills[canon] = rec
        for i in ids:
            id_to_skill[i] = canon
        for sup in pc.as_list(d.get("supersedes")):
            supersedes_all.add(str(sup).lower())

    # Tombstoned = deprecated AND some other skill supersedes it -> NOT emitted to runtime.
    for rec in skills.values():
        rec["tombstoned"] = rec["status"] == "deprecated" and bool(rec["ids"] & supersedes_all)

    # trigger phrase -> canonical id (first declarer wins; duplicates are portfolio_check's job)
    trigger_to_skill = {}
    for cid, rec in skills.items():
        for t in rec["triggers"]:
            trigger_to_skill.setdefault(t, cid)
    return {"skills": skills, "id_to_skill": id_to_skill, "trigger_to_skill": trigger_to_skill}


def routine_files(vault: Path) -> list[Path]:
    files = []
    files += sorted((vault / "library" / "scripts").glob("*.ps1"))
    files += sorted((vault / "agent-os" / "docs" / "cowork-routines").glob("*.md"))
    dispatch = vault / "agent-os" / "docs" / "dispatch-tasks.md"
    if dispatch.exists():
        files.append(dispatch)
    return [f for f in files if f.exists()]


def extract_refs(text: str) -> list[tuple]:
    """Return deduped (kind, value) refs. kind in {'id','trigger'}."""
    refs = set()
    for m in BACKTICK_SKILL.finditer(text):
        refs.add(("id", m.group(1).lower()))
    for m in DASH_P.finditer(text):
        phrase = m.group(1)
        if "$" in phrase:                       # PowerShell variable, not a literal phrase
            continue
        if len(phrase.split()) > MAX_TRIGGER_WORDS:
            continue
        if norm(phrase) in BUILTIN_COMMANDS:    # Claude Code builtin, not a vault skill
            continue
        refs.add(("trigger", norm(phrase)))
    return sorted(refs)


def resolve(kind: str, val: str, model: dict) -> dict:
    """-> {level: ok|caution|broken, skill, reason}."""
    skills, id_to, trig_to = model["skills"], model["id_to_skill"], model["trigger_to_skill"]
    if kind == "id":
        canon = id_to.get(val)
        if not canon:
            return {"level": "broken", "skill": None,
                    "reason": f"names skill `{val}` — no such skill (renamed or retired)"}
        rec = skills[canon]
        if rec["tombstoned"]:
            return {"level": "broken", "skill": canon,
                    "reason": f"names `{val}`, which is deprecated + superseded — NOT emitted to "
                              f"runtime, so the routine can no longer activate it"}
        if rec["status"] == "deprecated":
            return {"level": "caution", "skill": canon,
                    "reason": f"names `{val}`, which is deprecated (still live, but slated for removal)"}
        return {"level": "ok", "skill": canon, "reason": ""}
    # kind == "trigger"
    canon = trig_to.get(val)
    if canon:
        rec = skills[canon]
        if rec["tombstoned"]:
            return {"level": "broken", "skill": canon,
                    "reason": f'invokes trigger "{val}" of `{canon}`, which is deprecated + '
                              f"superseded (not emitted to runtime)"}
        if rec["status"] == "deprecated":
            return {"level": "caution", "skill": canon,
                    "reason": f'invokes trigger "{val}" of deprecated skill `{canon}`'}
        return {"level": "ok", "skill": canon, "reason": ""}
    return {"level": "broken", "skill": None,
            "reason": f'invokes trigger phrase "{val}" that no live skill declares '
                      f"(trigger renamed or removed)"}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--vault", default=None)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    if args.vault:
        vault = Path(args.vault).resolve()
    else:
        vault = pc.find_vault_root()
        if vault is None:
            print("ERROR: could not locate the vault (looked for 'agent-os/Skills' + "
                  "'knowledge' from cwd and the script dir). Run from the vault repo or pass "
                  "--vault PATH. Refusing to report a false 'clean' - routines and the graph "
                  "don't exist in the ~/.claude runtime.", file=sys.stderr)
            return 2
    skills_root = vault / "agent-os" / "Skills"
    model = load_skills(skills_root)

    findings = []   # {routine, kind, value, level, skill, reason}
    coupling = {}   # routine -> sorted list of live skills it invokes
    for f in routine_files(vault):
        rel = str(f.resolve().relative_to(vault)).replace("\\", "/")
        try:
            text = pc.read(f)
        except Exception:
            continue
        for kind, val in extract_refs(text):
            r = resolve(kind, val, model)
            if r["level"] == "ok":
                coupling.setdefault(rel, set()).add(r["skill"])
                continue
            findings.append({"routine": rel, "kind": kind, "value": val,
                             "level": r["level"], "skill": r["skill"], "reason": r["reason"]})

    broken = [x for x in findings if x["level"] == "broken"]
    caution = [x for x in findings if x["level"] == "caution"]
    coupling = {k: sorted(v) for k, v in sorted(coupling.items())}

    result = {
        "routines_scanned": len(routine_files(vault)),
        "skills_known": len(model["skills"]),
        "broken": broken,
        "caution": caution,
        "coupling": coupling,
    }
    if args.json:
        print(json.dumps(result, indent=2))
        return len(broken)

    print("=" * 72)
    print(" ROUTINE-SKILL COUPLING CHECK  (report-only; the routine<->skill mirror)")
    print(f" vault: {vault}")
    print("=" * 72)
    print("\nDoes any scheduled routine invoke a skill that no longer resolves? A broken")
    print("reference still exits 0, so the routine-health watchdog can't see it — this can.\n")
    print(f"  routines scanned ........... {result['routines_scanned']}")
    print(f"  skills known ............... {result['skills_known']}")
    print(f"  BROKEN references .......... {len(broken)}")
    print(f"  caution (deprecated) ....... {len(caution)}")

    if broken:
        print("\n" + "!" * 72)
        print(f"### BROKEN — {len(broken)} routine reference(s) point at a skill that won't activate")
        print("!" * 72)
        for x in broken:
            print(f"  X  {x['routine']}")
            print(f"       {x['reason']}")
        print("\n  Fix: repoint the routine's prompt/trigger to the live skill, or restore the")
        print("  skill. Then re-run this check to confirm it clears.")

    if caution:
        print(f"\n### Caution — {len(caution)} routine(s) invoke a deprecated (but still-live) skill")
        for x in caution:
            print(f"  ~  {x['routine']} — {x['reason']}")

    if not broken and not caution:
        print("\n  OK — every routine reference resolves to a live skill.")

    print("\n### Coupling map (routine -> live skills it invokes)")
    for rtn, sk in coupling.items():
        print(f"  - {rtn}: {', '.join(sk)}")
    print()
    return len(broken)


if __name__ == "__main__":
    sys.exit(main())
