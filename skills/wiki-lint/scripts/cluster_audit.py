#!/usr/bin/env python3
"""
cluster-audit — the semantic sibling of wiki_lint.py: surfaces intent clusters
that no hub owns ("improve the schema" input, not defects).

Question it answers: which concepts/ + summaries/ pages are reachable ONLY
through the flat routers (index.md, *index*, *index*) — i.e. no
area page, persona, people/skills/meetings hub, or core page links them — and
how do those pages cluster among themselves?

A multi-page cluster = a reorganization candidate: knowledge converging on an
intent with no hub page owning it (the gap that produced *design engineering*,
*content engine*, *feed digests* on 2026-07-12). The fix pattern is
the hub SOP in this skill's SKILL.md, conventions in *vault page schema*.

ADVISORY, never a defect: router-only ≠ misfiled (PKM-foundation summaries are
fine as router-only). Exit code is always 0. Report-only; hub-building is a
curator decision.

Run:  py cluster_audit.py [--vault PATH] [--json]
"""
from __future__ import annotations
import argparse, json, re, sys
from collections import defaultdict
from pathlib import Path

# Reuse wiki_lint's walk/resolver/frontmatter verbatim (no duplicated logic -> no
# drift), as page_skill_coupling_advisory.py already does. Before 2026-09-22 this
# script carried three private copies and two were wrong: the walk had no
# GENERATED_DIRS exclusion (512 files walked, 204 inside .cache/node_modules/.git,
# so 40% of the clustered corpus was generated content), and the resolver lacked
# wiki_lint's literal-path-first rule, resolving non-.md targets differently than
# its two siblings did.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import wiki_lint as wl  # noqa: E402

WIKILINK = re.compile(r"\[\[([^\]]+?)\]\]")
FENCE = re.compile(r"```.*?```", re.DOTALL)
INLINE = re.compile(r"`[^`]*`")
WIKI = "knowledge"
# Flat routers: an inbound link from these does NOT count as hub ownership.
# Neither does a link from another *summaries* content page (mutual
# cross-links are the cluster signal, not ownership).
ROUTERS = {"index.md", "*index*", "*index*",
           "log.md", "inbox-report.md", "tags.md"}

def strip_code(t: str) -> str:
    return INLINE.sub(" ", FENCE.sub(" ", t))

def read(p: Path) -> str:
    try:
        return p.read_text(encoding="utf-8-sig")
    except Exception:
        return p.read_text(encoding="utf-8", errors="replace")

def fm_type(text: str) -> str:
    """Frontmatter `type:` value, or '' if none. Delegates to wiki_lint."""
    fm = wl.frontmatter(text)
    return (fm or {}).get("type", "")

def main() -> int:
    ap = argparse.ArgumentParser()
    # scripts/ -> wiki-lint -> Automation -> Skills -> agent-os -> <vault root>
    ap.add_argument("--vault", default=str(Path(__file__).resolve().parents[5]))
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    vault = Path(args.vault).resolve()
    wiki = vault / WIKI
    pages = wl.all_md(wiki)
    by_stem: dict[str, list[Path]] = defaultdict(list)
    for p in pages:
        by_stem[p.stem.lower()].append(p)

    def resolve(raw: str) -> Path | None:
        t = raw.split("|", 1)[0].split("#", 1)[0].strip().lstrip("!").strip()
        if not t:
            return None
        return wl.resolve_path(t, vault, wiki, by_stem)

    def rp(p: Path) -> str:
        return str(p.relative_to(wiki)).replace("\\", "/")

    # Hubs (basename index.md, or a topical hub carrying `type: index`, e.g.
    # *feed digests*) count as OWNERS and are excluded from the pool.
    hubs = {rp(p) for p in pages
            if p.name == "index.md" or fm_type(read(p)) == "index"}

    inbound: dict[str, set[str]] = defaultdict(set)
    for page in pages:
        src = rp(page)
        for m in WIKILINK.finditer(strip_code(read(page))):
            d = resolve(m.group(1))
            if d is None:
                continue
            try:
                dst = str(d.relative_to(wiki)).replace("\\", "/")
            except ValueError:
                continue
            if dst != src:
                inbound[dst].add(src)

    pool = [rp(p) for p in pages
            if rp(p).startswith(("concepts/", "summaries/")) and rp(p) not in hubs]
    router_only = {t for t in pool
                   if not {l for l in inbound.get(t, set())
                           if l not in ROUTERS
                           and (l in hubs
                                or not l.startswith(("concepts/", "summaries/")))}}

    # connected components among router-only pages via their own cross-links
    adj: dict[str, set[str]] = defaultdict(set)
    for page in pages:
        src = rp(page)
        if src not in router_only:
            continue
        for m in WIKILINK.finditer(strip_code(read(page))):
            d = resolve(m.group(1))
            if d is None:
                continue
            try:
                dst = str(d.relative_to(wiki)).replace("\\", "/")
            except ValueError:
                continue
            if dst in router_only and dst != src:
                adj[src].add(dst)
                adj[dst].add(src)

    seen: set[str] = set()
    comps: list[list[str]] = []
    for n in sorted(router_only):
        if n in seen:
            continue
        comp, stack = [], [n]
        seen.add(n)
        while stack:
            c = stack.pop()
            comp.append(c)
            stack.extend(x for x in adj.get(c, ()) if x not in seen)
            seen.update(adj.get(c, ()))
        comps.append(sorted(comp))
    comps.sort(key=len, reverse=True)
    clusters = [c for c in comps if len(c) >= 2]
    singletons = [c[0] for c in comps if len(c) == 1]

    if args.json:
        print(json.dumps({"pool": len(pool), "router_only": len(router_only),
                          "clusters": clusters, "singletons": singletons}, indent=2))
        return 0

    print("=" * 64)
    print(" CLUSTER AUDIT - router-only intent clusters (advisory)")
    print(f" vault: {vault}")
    print("=" * 64)
    print(f"\n  pool: {len(pool)} concepts+summaries pages / "
          f"router-only: {len(router_only)}\n")
    if not clusters:
        print("  No multi-page router-only clusters - every knowledge cluster has a hub.\n")
    for i, c in enumerate(clusters):
        print(f"### CLUSTER {i} ({len(c)} pages, interlinked, no hub owns them)")
        for x in c:
            print(f"  - {x}")
        print()
    print(f"### SINGLETONS ({len(singletons)} router-only, unclustered - usually fine)")
    for s in singletons:
        print(f"  - {s}")
    print("\nAdvisory only: a cluster is a hub *candidate*, not a defect. "
          "Fix pattern: hub page + feeder one-liner + index link (see SKILL.md).")
    return 0

if __name__ == "__main__":
    sys.exit(main())
