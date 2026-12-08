#!/usr/bin/env python3
"""
graph_pair_gaps — pair-level composes_with declaration check against the knowledge graph.

For every skill<->skill edge in the vault's graphify graph, checks whether EITHER side
declares the relationship in frontmatter (composes_with, dependencies, or supersedes —
declaration is directional, so one side suffices). Pairs undeclared by BOTH sides are the
real self-model gaps; the naive per-skill diff over-flags edges the other side already owns
(proven 2026-07-12: a "13 skills under-declare" scare collapsed to 2 genuine gaps).

Acknowledged kinship/co-mention pairs (ACK_PAIRS) are skipped — they are real graph edges
that are deliberately NOT workflow composition. Pairs joined only by inferred similarity are
dismissed as a class (DISMISS_IF_ONLY) and listed separately. Report-only; exit code = gap count.

Run:  py graph_pair_gaps.py [--skills-root PATH] [--graph PATH] [--json]
"""
from __future__ import annotations
import argparse, json, re, sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from portfolio_check import (  # noqa: E402
    read, split_fm, parse_fm, as_list, default_skills_root, find_vault_root, iter_skill_specs,
)

# Acknowledged non-composition pairs (2026-07-12 review). A pair lands here when the graph
# edge is real but deliberately NOT a composes_with edge: vendored siblings, shared design
# pattern, concept kinship, or plain co-mention. Remove a pair the moment a true handoff
# is built between the two.
ACK_PAIRS = {
    frozenset({"docx", "pdf"}),                                   # vendored Office siblings
    frozenset({"meeting-debrief", "wisdom"}),                     # kin: transcript->insight, different jobs
    frozenset({"site-synth", "softdev-workflows"}),               # shared pull-orchestrator pattern (ADRs)
    frozenset({"consulting-proposal-template", "internal-comms"}),# Writing-suite co-mention
    frozenset({"diagnose", "improve-codebase-architecture"}),     # both routed via softdev-workflows
    frozenset({"graphify", "wisdom"}),                            # concept kinship, no handoff
    # LINEAGE, NOT COMPOSITION (added 2026-09-22). The 2026-09-20 review filed this as part of
    # the "softdev-workflows cluster" and recommended declaring all five; the other four are real
    # pipeline-table rows, this one is not. softdev-workflows' body never mentions wisdom at all
    # (zero hits, case-insensitive); the entire edge is one prose line on WISDOM's side -- "this
    # is the meta-process behind the softdev-workflows skill". That says softdev-workflows is an
    # INSTANCE of wisdom's pattern, not that either hands off to the other. Same false-positive
    # class as the retracted frontend-design<->studio pair: a references edge sourced from prose.
    frozenset({"softdev-workflows", "wisdom"}),                   # lineage remark, not a handoff
    # SIBLING-FAMILY ANALOGY, NOT COMPOSITION (added 2026-09-22). feed-synthesis names its peers in
    # one sentence -- "the feed sibling of wiki-lint (pages), skill-portfolio-review (skills), and
    # design-system-review (components). Same four-layer shape" -- which mints a references edge per
    # name. Disjoint subjects, no handoff in either direction.
    frozenset({"design-system-review", "feed-synthesis"}),        # standing-stock siblings, disjoint subjects
    frozenset({"meeting-sync", "wiki-lint"}),                     # lint covers all producers; not composition
    # --- 2026-08-02 review ---
    frozenset({"graincrawl", "notcrawl"}),                        # same local-index-over-an-MCP pattern, different source (Granola/Notion)
    frozenset({"notcrawl", "web-research"}),                      # FALSE POSITIVE: shared search vocabulary, disjoint sources (Notion vs web)
    frozenset({"algorithmic-art", "slack-gif-creator"}),          # vendored generative-art leaves
    frozenset({"graphify", "wiki-lint"}),                         # both vault hygiene, different mechanism; no handoff
    frozenset({"ai-pulse", "deep-research"}),                 # both research, split on cadence+depth; escalation goes via grill-with-docs
    frozenset({"grill-with-docs", "triage"}),                     # co-mention inside the softdev pipeline, not a handoff
    # --- 2026-08-20 review: each is the SAME CLASS as a pair already acked above,
    # and each had been re-surfacing every review as noise. Added so they stop costing a cycle.
    frozenset({"docx", "pptx"}),                                  # vendored Office siblings — same class as the acked docx<->pdf
    frozenset({"graincrawl", "web-research"}),                    # FALSE POSITIVE, same shape as the acked notcrawl<->web-research: shared search vocabulary, disjoint sources (Granola vs the open web)
    frozenset({"json-canvas", "obsidian-bases"}),                 # kepano vendored leaves — same class as the acked algorithmic-art<->slack-gif-creator
    # --- 2026-09-20 review ---
    # FALSE POSITIVE, and a NEW class worth naming: an ALIAS's body prose. `studio` is not an
    # orchestrator — ADR-0005 merged it into `site-synth`, leaving an alias whose only
    # composition is [site-synth]. Its body names frontend-design only while describing what
    # site-synth's `original` head does, which the graph reads as a [references] edge. The real
    # handoff EXISTS and IS DECLARED: site-synth composes_with [.., frontend-design, ..].
    # Declaring studio<->frontend-design would encode a handoff that does not exist and
    # contradict the ADR. Generalises: for an alias/router skill, check the target's
    # declarations before believing an edge sourced from the alias's prose.
    frozenset({"frontend-design", "studio"}),
    # --- 2026-10-16 review (first rebuild since 08-17; 14 gaps, each passage read) ---
    # DIFFERENTIATION PROSE: update-pulse's body explains how it differs from the feeders
    # ("blogwatcher watches things that get *published*", "that's intel-scan's Friday
    # competitors thread"). Naming a neighbour to rule it out is not a handoff.
    frozenset({"ai-pulse", "update-pulse"}),                      # differentiation prose, different watch targets
    frozenset({"blogwatcher", "update-pulse"}),                   # differentiation prose
    frozenset({"intel-scan", "update-pulse"}),                    # differentiation prose
    frozenset({"skill-builder", "update-pulse"}),                 # one passing "worth an update-pulse check"
    # WHEN-NOT-TO-USE ROUTES: "for X, use Y instead" mints a references edge in the wrong direction.
    frozenset({"ai-pulse", "web-research"}),                      # "one open research question -> web-research"
    frozenset({"graincrawl", "meeting-debrief"}),                 # "just search them -> graincrawl"
    frozenset({"transcript-pull", "web-research"}),               # "to find a URL use web-research; this only transcribes"
    # INFERRED SIMILARITY: a semantically_similar_to edge with no mention on either side.
    frozenset({"skill-creator", "wisdom"}),                       # both make skills, different scale; wisdom delegates to skill-builder
}


# Class-level dismissal (2026-10-17). A pair whose ONLY graph edges are inferred
# `semantically_similar_to` has no mention on either side, so it cannot be an undeclared
# handoff; it is a redundancy question, which Workflow step 2's semantic-overlap pass owns.
# Measured on the 2026-10-16 graph: catches 5 of 23 hand-acked pairs, suppresses 0 of 225
# declared (real) pairs. Two other classes were tested and REJECTED: same-vendor siblings
# (would hide 18 of 225 real pairs, e.g. to-issues<->to-prd) and differentiation-cue prose
# (2 of 23 acks caught, 3 of 225 real pairs hidden, e.g. framer-package<->secure-push).
DISMISS_IF_ONLY = {"semantically_similar_to"}


def norm(s: str) -> str:
    return re.sub(r"[^a-z0-9_]", "_", s.lower().replace("-", "_"))


def default_graph_path(skills_root: Path) -> Path:
    # skills root = <vault>/agent-os/Skills -> graph at <vault>/graphify-out/graph.json
    return skills_root.parents[1] / "graphify-out" / "graph.json"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--skills-root", default=None)
    ap.add_argument("--graph", default=None)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    # This check needs the VAULT: it reads the graphify graph (vault-only) and the source
    # SKILL.md frontmatter. Prefer the vault located from cwd so a run from the repo needs no
    # flags; only fall back to the runtime skills dir if the vault can't be found (in which
    # case the graph-not-found guard below reports honestly rather than a false clean).
    vault = find_vault_root()
    if args.skills_root:
        root = Path(args.skills_root).resolve()
    elif vault is not None:
        root = (vault / "agent-os" / "Skills").resolve()
    else:
        root = default_skills_root()
    if args.graph:
        graph_path = Path(args.graph)
    elif vault is not None:
        graph_path = vault / "graphify-out" / "graph.json"
    else:
        graph_path = default_graph_path(root)
    if not graph_path.exists():
        print(f"graph not found: {graph_path} — run /graphify first (check is graph-backed)")
        return 0

    skills: dict[str, dict] = {}
    for p in iter_skill_specs(root):
        fm_block, _ = split_fm(read(p))
        fm = parse_fm(fm_block)
        sid = fm.get("id") or fm.get("slug") or p.parent.name
        skills[sid] = {
            "declares": {norm(x) for x in as_list(fm.get("composes_with"))
                         + as_list(fm.get("dependencies")) + as_list(fm.get("supersedes"))},
        }

    g = json.loads(graph_path.read_text(encoding="utf-8"))
    canon_to_skill = {f"{norm(s)}_skill_{norm(s)}": s for s in skills}

    pairs: dict[tuple, set] = {}
    for e in g["links"]:
        s, t = e["source"], e["target"]
        if s in canon_to_skill and t in canon_to_skill and s != t:
            a, b = sorted([canon_to_skill[s], canon_to_skill[t]])
            pairs.setdefault((a, b), set()).add(e.get("relation") or "")

    gaps, class_dismissed = [], []
    for (a, b), rels in sorted(pairs.items()):
        if frozenset({a, b}) in ACK_PAIRS:
            continue
        if norm(b) in skills[a]["declares"] or norm(a) in skills[b]["declares"]:
            continue
        rel = ", ".join(sorted(r for r in rels if r))
        if rels <= DISMISS_IF_ONLY:
            class_dismissed.append({"a": a, "b": b, "relation": rel})
            continue
        gaps.append({"a": a, "b": b, "relation": rel})

    if args.json:
        print(json.dumps({"pairs_total": len(pairs), "gaps": gaps,
                          "class_dismissed": class_dismissed}, indent=2))
        return len(gaps)

    print("=" * 64)
    print(f" GRAPH PAIR-GAP CHECK  ({len(pairs)} skill-pair edges, {len(ACK_PAIRS)} acknowledged)")
    print("=" * 64)
    if class_dismissed:
        print(f"\n  Similarity-only pairs not flagged ({len(class_dismissed)}) - no mention on either"
              " side; judge them in the semantic-overlap redundancy pass instead:")
        for d in class_dismissed:
            print(f"    . {d['a']} <-> {d['b']}")
    if not gaps:
        print("\n  CLEAN - every skill-pair edge is declared by at least one side.\n")
        return 0
    print(f"\n### Pairs undeclared by BOTH sides ({len(gaps)}) — declare on the side that owns the handoff:")
    for gap in gaps:
        print(f"  - {gap['a']} <-> {gap['b']}   [{gap['relation']}]")
    print()
    return len(gaps)


if __name__ == "__main__":
    sys.exit(main())
