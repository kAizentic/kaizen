#!/usr/bin/env python3
"""
page-skill coupling advisory — the narrow, skill-DERIVED "compiles outward" report.

ADVISORY ONLY. This never lints, gates, or fails (exit code is always 0). It answers
one question: which distilled vault pages does at least one skill *name as an explicit
dependency*, and which concept/summary pages are *not specifically named by any skill*?

WHAT IT DETECTS (and only this):
  Static, explicit references from skill source files (agent-os/Skills/**/*.md) to a
  specific knowledge page, via either an `knowledge/<path>.md` path or a `wikilink` that
  resolves to a real page. It reuses wiki_lint's resolver so resolution stays identical.

WHAT IT CANNOT DETECT — read this before trusting the "not-named" list:
  * Semantic / retrieval reads. Skills read the vault by MEANING at runtime
    (apply-insights via MCP search; distill dedups against the WHOLE vault;
    session-start pulls related pages). A page a skill never *names* may still be read
    constantly. So "not named by any skill" != "inert" != "unused" != "delete me". It is
    a prompt to LOOK — never a defect.
  * Directory / whole-vault reads. A skill that reads `knowledge/` or `knowledge/concepts/`
    wholesale consumes everything under it. Those are reported SEPARATELY (Section 2) and
    deliberately NOT expanded to per-page naming — expanding them would mark every page
    "used" and destroy the only real signal (which pages are *specifically* named).

WHY the stronger page->skill binding was rejected (design record):
  A `consumed_by:` field ON pages would (a) add a hand-maintained mirror that silently
  drifts — the exact fragility wiki-lint exists to catch — and (b) invert authority: a
  skill knows its own inputs; a page should not assert about a skill. This derives the
  coupling FROM the skills (the authoritative side), stays report-only, and adds no
  page-side field. See the 2026-07-06 capture note on the substrate/advisory decision.

Run:  py page_skill_coupling_advisory.py [--vault PATH] [--json]
Exit code: always 0.
"""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path

# Reuse wiki_lint's resolver/helpers verbatim (no duplicated logic -> no drift).
sys.path.insert(0, str(Path(__file__).resolve().parent))
import wiki_lint as wl  # noqa: E402

import re
EXPLICIT_PATH = re.compile(r"knowledge/[A-Za-z0-9._/#|-]+")
# concept/summary knowledge that is *supposed* to compile outward; the advisory
# candidate universe. Hubs/scaffolding/profiles/personas are excluded (they are
# consumed structurally or by content skills, and would only add noise here).
CANDIDATE_PREFIXES = ("concepts/", "summaries/")


def wiki_rel(p: Path, wiki: Path) -> str:
    return str(p.resolve().relative_to(wiki)).replace("\\", "/")


def resolve_explicit(raw: str, vault: Path, wiki: Path):
    """An `knowledge/...` path -> (abs page Path) if it names a real page, else None
    (returns the string 'DIR' when it points at a directory / the whole tree, so the
    caller can log a wholesale read instead of a per-page naming)."""
    t = raw.split("|", 1)[0].split("#", 1)[0].strip().rstrip(".").rstrip("/").strip("`")
    if not t or t == "knowledge":
        return "DIR"
    cand = t if t.endswith(".md") else t + ".md"
    p = (vault / cand).resolve()
    if p.exists() and p.is_file() and wiki in p.parents:
        return p
    # points at an existing directory (e.g. knowledge/concepts/) -> wholesale read
    d = (vault / t).resolve()
    if d.exists() and d.is_dir():
        return "DIR"
    return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--vault", default=str(Path(__file__).resolve().parents[5]))
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    vault = Path(args.vault).resolve()
    wiki = vault / "knowledge"
    skills_root = vault / "agent-os" / "Skills"

    wiki_pages = wl.all_md(wiki)
    page_by_abs = {p.resolve(): p for p in wiki_pages}
    basenames: dict[str, list[Path]] = {}
    for p in wl.all_md(vault):
        basenames.setdefault(p.stem.lower(), []).append(p)

    page_to_skills: dict[Path, set[str]] = {p: set() for p in page_by_abs}
    skill_to_pages: dict[str, set[Path]] = {}
    wholesale: dict[str, set[str]] = {}   # skill -> {dir strings it reads wholesale}

    for skill_md in skills_root.rglob("SKILL.md"):
        skill_dir = skill_md.parent
        skill = skill_dir.name
        skill_to_pages.setdefault(skill, set())
        for f in skill_dir.rglob("*.md"):
            try:
                text = wl.read(f)
            except Exception:
                continue
            # (a) explicit knowledge/... path refs (raw text — paths live in code/backticks)
            for m in EXPLICIT_PATH.finditer(text):
                r = resolve_explicit(m.group(0), vault, wiki)
                if r == "DIR":
                    wholesale.setdefault(skill, set()).add(m.group(0).rstrip("`").rstrip("."))
                elif isinstance(r, Path):
                    page_to_skills[r].add(skill)
                    skill_to_pages[skill].add(r)
            # (b) `wikilinks` that resolve to a real knowledge page
            for m in wl.WIKILINK.finditer(text):
                tgt = wl.clean_target(m.group(1))
                dest = wl.resolve_path(tgt, vault, wiki, basenames)
                if dest is not None and dest.resolve() in page_to_skills:
                    page_to_skills[dest.resolve()].add(skill)
                    skill_to_pages[skill].add(dest.resolve())

    # candidate universe: concept/summary pages named by NO skill
    named = {p for p, s in page_to_skills.items() if s}
    candidates = sorted(
        wiki_rel(p, wiki) for p in page_by_abs
        if not page_to_skills[p] and wiki_rel(p, wiki).startswith(CANDIDATE_PREFIXES)
    )
    cand_total = sum(1 for p in page_by_abs if wiki_rel(p, wiki).startswith(CANDIDATE_PREFIXES))

    coupling = {
        s: sorted(wiki_rel(p, wiki) for p in pages)
        for s, pages in sorted(skill_to_pages.items()) if pages
    }
    result = {
        "skills_scanned": len(skill_to_pages),
        "pages_named_as_dep": len(named),
        "candidate_universe": cand_total,
        "candidates_not_named": candidates,
        "wholesale_readers": {k: sorted(v) for k, v in sorted(wholesale.items())},
        "coupling": coupling,
    }

    if args.json:
        print(json.dumps(result, indent=2))
        return 0

    print("=" * 68)
    print(" PAGE-SKILL COUPLING ADVISORY  (report-only; never a defect)")
    print(f" vault: {vault}")
    print("=" * 68)
    print("\nDetects only STATIC, EXPLICIT page references from skills. It CANNOT see")
    print("semantic/retrieval reads or whole-dir reads, so 'not named' != 'unused'.")
    print("Treat the list below as 'worth a look', never as something to delete.\n")

    print(f"  skills scanned ............. {result['skills_scanned']}")
    print(f"  pages named as a dep ....... {result['pages_named_as_dep']}")
    print(f"  concept+summary pages ...... {cand_total}")
    print(f"  ... not named by any skill . {len(candidates)}")

    if wholesale:
        print("\n### Wholesale readers (read whole dirs / the vault -- why 'not named' != 'unused')")
        for s, dirs in sorted(wholesale.items()):
            print(f"  - {s}: {', '.join(dirs)}")

    print(f"\n### Advisory -- concept/summary pages NOT specifically named by any skill  ({len(candidates)})")
    print("    (candidates to wire into a skill, OR confirm as human-reference knowledge -- not defects)")
    for c in candidates:
        print(f"  - {c}")

    print("\n### Coupling map (skill -> pages it explicitly names)")
    for s, pages in coupling.items():
        print(f"  - {s} ({len(pages)}): {', '.join(pages)}")
    print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
