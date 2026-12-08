#!/usr/bin/env python3
"""
skill-reload advisory — the "linker / hot-reload" for the vault-as-OS
(*ai os vs traditional os* optimization #2).

"Compiles outward" means one edit to a source page changes N skills' behavior next run
(edit `voice-profile` → every content skill inherits it). The gap that made #2 an
opportunity: that recompile was a *blind* manual `skill-pipeline-sync` — nothing told you
*which* skills a given edit touches. This is the linker that resolves those symbols: given the
vault pages a commit changes, it names the skills that compile against them and recommends
re-sync + re-verify.

ADVISORY ONLY (exit 0, never blocks — editing your own voice profile is legitimate). It reuses
`page_skill_coupling_advisory.py --json` as the SINGLE SOURCE of the skill→page parse, so the
extraction lives in exactly one place (no duplicated regex → no drift). Same blind spot as that
advisory: it sees STATIC, EXPLICIT page references, not purely semantic/retrieval reads — so an
empty result is "no *named* dependents," never a proof of "safe to change freely."

Run:
  py skill_reload_advisory.py --staged             # pages in `git diff --cached` (pre-commit use)
  py skill_reload_advisory.py --changed <path...>  # explicit vault-relative page list
  py skill_reload_advisory.py --staged --json
Exit code: always 0.
"""
from __future__ import annotations
import argparse, json, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
COUPLING = HERE / "page_skill_coupling_advisory.py"
# HERE is the scripts/ dir: scripts -> wiki-lint -> Automation -> Skills -> agent-os -> <vault>
VAULT_DEFAULT = HERE.parents[4]

# Wide-blast-radius "kernel config" pages: an edit here re-shapes many skills' output, so it
# deserves a louder nudge. Matched on the wiki-relative path (knowledge stripped).
CONFIG_PAGES = {
    "voice-profile.md", "voice-profile.md", "creative-writing-style.md",
    "ai-tells-deslop.md", "deslop-regression-fixtures.md",
    "dev-collaboration-style.md", "*vault page schema*",
}
CONFIG_PREFIXES = ("personas/",)

RESET, CYA, YEL, DIM = "\033[0m", "\033[36m", "\033[33m", "\033[2m"


def is_config(wiki_rel: str) -> bool:
    return wiki_rel in CONFIG_PAGES or wiki_rel.startswith(CONFIG_PREFIXES)


def load_coupling(vault: Path) -> dict | None:
    if not COUPLING.exists():
        return None
    try:
        out = subprocess.run([sys.executable, str(COUPLING), "--vault", str(vault), "--json"],
                             capture_output=True, text=True, encoding="utf-8", timeout=120).stdout
        return json.loads(out) if out.strip() else None
    except Exception:
        return None


def staged_pages(vault: Path) -> list[str]:
    try:
        out = subprocess.run(["git", "-C", str(vault), "diff", "--cached", "--name-only",
                              "--diff-filter=ACMR"], capture_output=True, text=True,
                             encoding="utf-8", timeout=30).stdout
    except Exception:
        return []
    return [ln.strip() for ln in out.splitlines() if ln.strip().startswith("knowledge/")
            and ln.strip().endswith(".md")]


def dependents(changed_vault_rel: list[str], coupling: dict) -> dict:
    """Return {skill: {'named': [wiki_rel...], 'wholesale_via': [dir...]}} for changed pages."""
    couple = coupling.get("coupling", {})           # skill -> [wiki_rel pages named]
    wholesale = coupling.get("wholesale_readers", {})  # skill -> [vault-rel dir strings]
    changed_wiki = {p[len("knowledge/"):]: p for p in changed_vault_rel}  # wiki_rel -> vault_rel

    out: dict[str, dict] = {}
    for skill, pages in couple.items():
        hit = [wr for wr in pages if wr in changed_wiki]
        if hit:
            out.setdefault(skill, {"named": [], "wholesale_via": []})["named"] = sorted(hit)
    for skill, dirs in wholesale.items():
        via = []
        for vr in changed_vault_rel:
            for d in dirs:
                if vr == d or vr.startswith(d.rstrip("/") + "/"):
                    via.append(d)
        if via:
            out.setdefault(skill, {"named": [], "wholesale_via": []})["wholesale_via"] = sorted(set(via))
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--vault", default=str(VAULT_DEFAULT))
    ap.add_argument("--staged", action="store_true", help="use pages in git diff --cached")
    ap.add_argument("--changed", nargs="*", default=None, help="explicit vault-relative page paths")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    vault = Path(args.vault).resolve()

    if args.changed is not None:
        changed = [c.replace("\\", "/") for c in args.changed
                   if c.replace("\\", "/").startswith("knowledge/") and c.endswith(".md")]
    else:  # default and --staged both read the index
        changed = staged_pages(vault)

    coupling = load_coupling(vault)
    if coupling is None:
        sys.stderr.write(f"{YEL}[skill-reload] coupling advisory unavailable — dependents NOT checked.{RESET}\n")
        return 0

    dep = dependents(changed, coupling) if changed else {}
    changed_with_deps = sorted({wr for d in dep.values() for wr in d["named"]}
                               | {p[len("knowledge/"):] for p in changed
                                  for s in dep.values() if s["wholesale_via"]})

    if args.json:
        print(json.dumps({"changed_pages": changed, "affected_skills": dep,
                          "changed_with_dependents": changed_with_deps}, indent=2))
        return 0

    # The high-signal case is a NAMED dependency (a skill references this exact page, so editing
    # it changes that skill's behavior). Whole-dir readers (distill dedups against every
    # summary, graphify reads all concepts) would fire on nearly every vault commit — that's noise
    # that trains you to ignore the advisory, so they're demoted to a one-line footnote.
    named = {s: v["named"] for s, v in dep.items() if v["named"]}
    wholesale_only = sorted(s for s, v in dep.items() if v["wholesale_via"] and not v["named"])

    if not named:
        if changed:
            extra = (f" ({len(wholesale_only)} whole-dir reader(s) touch them but don't name them)"
                     if wholesale_only else "")
            sys.stderr.write(f"{DIM}[skill-reload] {len(changed)} page(s) changed; none NAMED as a "
                             f"skill dependency{extra}. (Semantic reads not checked.){RESET}\n")
        return 0

    pages = sorted({p for ps in named.values() for p in ps})
    sys.stderr.write(
        f"\n{CYA}[skill-reload] {len(pages)} changed page(s) are a NAMED dependency of "
        f"{len(named)} skill(s):{RESET}\n")
    sys.stderr.write(f"{DIM}  -> re-run skill-pipeline-sync, then re-verify these skills' output:{RESET}\n")
    for s in sorted(named):
        tagged = [f"{p} {YEL}(config){RESET}" if is_config(p) else p for p in named[s]]
        sys.stderr.write(f"    - {s}: {', '.join(tagged)}\n")
    if wholesale_only:
        sys.stderr.write(f"{DIM}  (+{len(wholesale_only)} whole-dir reader(s) not shown, "
                         f"low reload signal){RESET}\n")
    sys.stderr.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
