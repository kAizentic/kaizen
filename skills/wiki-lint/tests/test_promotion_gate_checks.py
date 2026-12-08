#!/usr/bin/env python3
"""
Regression fixtures for the promotion-gate Layer A checks in wiki_lint.py.

Matched pairs (deslop-regression-fixtures discipline): each "bad" page must trip its check and
its clean twin must NOT. These keep the epistemic-integrity checks verifiable — a check that
silently stops firing (e.g. a regex typo) is caught here, not months later when a laundered
claim slips through. Run:  py test_promotion_gate_checks.py   (exit 0 = pass)

Covers: promotion_confidence_uncaveated, promotion_provenance_missing, promotion_unverified.
Not covered here: Layer B (LLM claim-tracing at distill time) — different enforcement point.
"""
import json, os, subprocess, sys, tempfile
from datetime import date, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
WIKI_LINT = HERE.parent / "scripts" / "wiki_lint.py"

# Lens-input fixture dates are COMPUTED, never hardcoded: a literal "fresh" date would silently
# age past the 30d window and turn this suite red for a reason that has nothing to do with the
# check. Relative offsets keep both fixtures meaning the same thing forever.
FRESH = (date.today() - timedelta(days=1)).isoformat()
STALE = (date.today() - timedelta(days=400)).isoformat()

FIXTURES = {
    # name : (frontmatter, body, {check: should_trip})
    "bad-conf": (
        "type: summary\nconfidence: low\nsource: http://example.com\nfiled: 2026-07-17",
        "The new model definitively beats every competitor on every benchmark.",
        {"promotion_confidence_uncaveated": True}),
    "good-conf": (
        "type: summary\nconfidence: low\nsource: http://example.com\nfiled: 2026-07-17",
        "The vendor claims a win. Evidence note: single-source, unverified - confirm before relying on it.",
        {"promotion_confidence_uncaveated": False}),
    "no-prov": (
        "type: summary\ntags: [x]",
        "A distilled claim with nowhere to trace it back to.",
        {"promotion_provenance_missing": True}),
    "good-prov": (
        "type: summary\nsource_url: http://example.com\nfiled: 2026-07-17",
        "A distilled claim with provenance.",
        {"promotion_provenance_missing": False}),
    "unverified": (
        "type: summary\nsource: http://example.com\npromotion: unverified",
        "A page Layer B could not adjudicate.",
        {"promotion_unverified": True}),
    "verified": (
        "type: summary\nsource: http://example.com\npromotion: verified",
        "A page Layer B cleared.",
        {"promotion_unverified": False}),

    # --- lens-input staleness (check 7). The discriminating pair is stale-vs-fresh: a check that
    # fires on everything is as broken as one that fires on nothing, so "fresh" must stay silent
    # and "not-a-lens-input" must stay silent even at 400 days old.
    "lens-stale": (
        f"type: concept\nsource: http://example.com\nlens_input: true\nlast_verified: {STALE}",
        "A hand-maintained priority input nobody has re-read in over a year.",
        {"lens_input_stale": True}),
    "lens-fresh": (
        f"type: concept\nsource: http://example.com\nlens_input: true\nlast_verified: {FRESH}",
        "A hand-maintained priority input confirmed yesterday.",
        {"lens_input_stale": False}),
    "lens-no-date": (
        "type: concept\nsource: http://example.com\nlens_input: true",
        "Tagged as a lens input but carrying no last_verified at all - unauditable, so it trips.",
        {"lens_input_stale": True}),
    "lens-untagged": (
        f"type: concept\nsource: http://example.com\nlast_verified: {STALE}",
        "An ordinary old page. Not a lens input, so age is none of this check's business.",
        {"lens_input_stale": False}),
}


def build(root: Path):
    summaries = root / "knowledge" / "summaries"
    summaries.mkdir(parents=True)
    links = " ".join(f"*{n}*" for n in FIXTURES)
    (root / "knowledge" / "index.md").write_text(f"# Index\n{links}\n", encoding="utf-8")
    for name, (fm, body, _) in FIXTURES.items():
        (summaries / f"{name}.md").write_text(f"---\n{fm}\n---\n{body}\n", encoding="utf-8")


def main() -> int:
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        (root / "mem").mkdir(); (root / "skills").mkdir()
        build(root)
        out = subprocess.run(
            [sys.executable, str(WIKI_LINT), "--vault", str(root),
             "--memory", str(root / "mem"), "--skills-compiled", str(root / "skills"), "--json"],
            capture_output=True, text=True, encoding="utf-8").stdout
        report = json.loads(out)

    fails = []
    for name, (_, _, expect) in FIXTURES.items():
        page = f"knowledge/summaries/{name}.md"
        for check, should_trip in expect.items():
            hits = [i if isinstance(i, str) else i.get("page") for i in report.get(check, [])]
            tripped = page in hits
            if tripped != should_trip:
                fails.append(f"{check}: {name} tripped={tripped}, expected={should_trip}")

    if fails:
        print("FAIL:"); [print("  -", f) for f in fails]; return 1
    print(f"OK - {sum(len(e) for _,_,e in FIXTURES.values())} assertions across "
          f"{len(FIXTURES)} fixtures passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
