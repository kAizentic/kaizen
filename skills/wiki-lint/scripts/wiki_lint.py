#!/usr/bin/env python3
"""
wiki-lint — deterministic standing-stock hygiene for the Second Brain vault.

Checks (no LLM, no network):
  1. Broken wikilinks   — `target` that resolves to no file
  2. Orphans            — knowledge pages nothing links to (and not reachable from index)
  3. Index drift        — index.md links that don't resolve + wiki pages missing from index
  4. Frontmatter schema — knowledge pages missing required keys
  5. Mirror drift       — four mirror pairs that must agree:
        a) index.md            <-> knowledge/*.md
        b) memory/MEMORY.md    <-> memory/*.md
        c) agent-os/Skills/* <-> ~/.claude/skills/*   (source vs compiled)
        d) CLAUDE.md-promotion candidates flagged in memory but not yet in CLAUDE.md
        e) parts-bin reached-from-bin.json  ->  orphan-exemption for build-notes (ADR 0008,
           produced by design-system-review; consumed here so bin-reached pages aren't false orphans)
  6. Lens-input staleness — a hand-maintained intel-scan priority input (`lens_input: true`)
        whose `last_verified:` is past the re-verify window. Nothing writes to these pages,
        so they steer every scan while silently rotting.
  7. Intel-opportunity fold drift — an `open` ledger row whose content-only fold has already
        landed on a vault page (i.e. the sweep did the work and nothing retired the row).
        Backstop for distill Step 4.7; fires only when the row is classified
        `Close-on-fold: true`. See the long note above the constants for why a back-reference
        alone proves nothing (perfect recall, zero precision — measured against the real ledger).

Exit code = number of distinct problem categories that fired (0 = clean).
Run:  python wiki_lint.py [--vault PATH] [--json]
"""
from __future__ import annotations
import argparse, json, os, re, sys
from datetime import date
from pathlib import Path

WIKILINK = re.compile(r"\[\[([^\]]+?)\]\]")
FENCE = re.compile(r"```.*?```", re.DOTALL)     # fenced code blocks
INLINE = re.compile(r"`[^`]*`")                 # inline code spans
FM_DELIM = "---"
FM_BLOCK = re.compile(r"^﻿?---\r?\n.*?\r?\n---\r?\n", re.DOTALL)  # whole frontmatter block

# --- Promotion-gate Layer A (deterministic epistemic-integrity checks) -------------------------
# The at-rest, script-checkable half of the promotion gate (*ai os vs traditional os*,
# optimization #1). Layer B — "does each asserted fact trace to a source?" — needs an LLM and
# lives at distill time (distill Step 4.6), not here. These three catch, without a model:
#   1. a page that self-declares low/medium confidence but reads as settled fact (no caveat)
#   2. a page still carrying the fail-closed `promotion: unverified` stamp (Layer B skipped/failed)
#   3. a distilled summary with no provenance at all (nothing to trace a claim back to)
# A caveat is any hedge marker in the BODY that tells a downstream read the claim is not settled.
CAVEAT_RE = re.compile(
    r"evidence note|unverified|unconfirmed|not verified|confirm before|"
    r"single[- ]source|low[- ]confidence|needs? verif|caveat|⚠",  # ⚠ = ⚠
    re.IGNORECASE)
PROVENANCE_KEYS = {"source", "source_url", "clipped", "filed", "provenance"}

# --- verifiability routing (2026-08-19) -------------------------------------------------------
# *vault page schema* names TWO consumers for `verifiability:`, "or this is decoration":
# the challenger pass picks an oracle from it, and "wiki-lint can require a source_url on any
# `external` page, since an external claim with no traceable source is the one that quietly rots."
# The challenger half exists. This is the wiki-lint half, and it was never built.
#
# THE CHECK IS TRANSITIVE, and it has to be. A wiki page cites its clip (`source: *...*`)
# and the clip carries the URL, so requiring `source_url:` on the PAGE flags all 4 external pages
# as false positives. The real question is whether the provenance chain terminates at something
# OUTSIDE the vault. Accepted anchors, cheapest first: a URL or arXiv id on the page itself, or on
# the clip it points to, or in that clip's body.
#
# MEASURED 2026-08-19, first run: 4 of 4 `verifiability: external` pages FAIL. Their clips are
# `type: capture`, `source_project: <VAULT_ROOT> (vault itself)`, with zero URLs anywhere in the
# chain -- the "external" evidence was captured from the vault's own session. This is the exact
# closed-loop failure *closed loop knowledge systems need external grounding* describes,
# and that page's own instruction ("Verify the arXiv ids resolve before quoting them outward")
# had no mechanism behind it. The pages DO disclose this in their evidence notes -- the gap was
# never honesty, it was that the caveat lived in prose (*gate enforced in the writer*).
#
# SOFT on rollout, following the promotion_* trio's precedent (report-only at step 1, graduate to
# HARD once the false-positive rate is known), not because the finding is weak.
EXTERNAL_ANCHOR_RE = re.compile(
    r"https?://"                       # a plain URL
    r"|arxiv[:\s.]*\d{4}\.\d{4,5}|arXiv"     # an arXiv id
    r"|github\.com"                     # a repo reference
    r"|[\w.-]+/[\w.-]+ ?@ ?[0-9a-f]{7,40}"  # owner/repo @ <sha> -- pinned, and MORE
                                       # traceable than a URL: a SHA cannot drift.
    r"|\b10\.\d{4,9}/"                 # a DOI
    , re.IGNORECASE)


def has_external_anchor(text: str) -> bool:
    return bool(EXTERNAL_ANCHOR_RE.search(text or ""))

# --- Lens-input staleness (SOFT) --------------------------------------------------------------
# intel-scan rebuilds the operator's priorities every run from six vault files. Three of them
# (*ai*, *projects*, *linkedin*) are rewritten nightly by the sweep, so they can't
# rot. The other two are HAND-MAINTAINED and nothing in the system writes to them — they go stale
# silently while continuing to steer every scan. On 2026-07-20 both were 18 days old and
# *work* still described vault-installer through its pre-pivot M365 frame.
# The check: a page marked `lens_input: true` whose `last_verified:` is older than the threshold.
# Deliberately opt-in via frontmatter, not a hardcoded path list, so a new hand-maintained lens
# input is covered by tagging it rather than by editing this script.
LENS_INPUT_STALE_DAYS = 30
DATE_RE = re.compile(r"(\d{4})-(\d{2})-(\d{2})")

# --- Intel-opportunity fold drift (SOFT) ------------------------------------------------------
# Backstop for the scan -> fold -> close loop (intel-scan Stage 4b writes the row;
# distill Step 4.7 closes it when it folds the clip). If a clip ever misses its
# `opp_id` stamp, the sweep folds the content and nothing retires the row, so `open` silently
# inflates ~1 row per fold. That is exactly what happened before the seam existed: two
# consecutive triages (2026-07-15, 2026-07-26) found the same over-count, the second finding
# 12 of 24 `open` rows already folded.
#
# WHAT THIS CAN AND CANNOT PROVE — measured, not assumed (2026-07-26, against the real ledger):
# "a knowledge page outside the ledger back-references OPP-x" has PERFECT RECALL (12/12 folded
# rows) and ZERO PRECISION (11/11 genuinely-open rows also had one). Both classes look
# identical from the page side, because a residue-bearing row's *content half* gets folded too.
# So a back-reference alone can never justify "close this" — on its own it would have flagged
# every open row, including OPP-skillfortify (content folded 07-16, the actual tool trial still
# undone). The discriminator is the row's MOVE TYPE, which lives only in the ledger:
#   `Close-on-fold: true`  -> the fold IS the whole move  -> open + back-ref = real drift
#   `Close-on-fold: false` -> residue the sweep can't do  -> open is CORRECT, never flag
#   (field absent)         -> unclassified; report separately, never as a closure call
#
# BOOKKEEPING SURFACES DON'T COUNT AS A FOLD. log.md names every OPP a run touched, and the
# feed-state files name every row they opened — those are run records, not knowledge. Counting
# them made three rows look folded on the first live run when nothing had been folded at all.
# A real fold lands on a knowledge page (areas/, concepts/, personas/, summaries/, people/).
OPP_LEDGER_REL = "feeds/intel-opportunities.md"

# --- Scope-overturn repair drift (HARD) -------------------------------------------------------
# Closes the second open loop in the same family as the fold seam above. citation-ledger.mjs
# records the one signal the corpus cannot generate internally: a human contradicting a vault
# citation at the moment it is applied. Each `overturned` record carries a `repair:` field naming
# what must change on the page. Nothing read that field, so the repair was executed by hand —
# and measured on 2026-08-17, by hand meant 1 of 2:
#   *distribution as the binding constraint*  -> repaired (applies_when narrowed to
#       product-to-cold-audience, motion_class key added, body Scope limb cross-checked)
#   *instrument asserts its own measurement conditions* -> NOT repaired, 3 days later.
#       Its recorded limb ("binds corpus-internal checkers; does not bind a checker importing
#       external evidence") appears NOWHERE in that page's 86 lines — it was filed into
#       vault-page-schema.md, the page that discovered it, instead of the page it qualifies.
# Both were overturned on the SAME DAY for the SAME class. A prose repair field has no gate,
# so which of the two got fixed was down to whoever was holding the pen — exactly the failure
# mode *gate enforced in the writer* names ("a gate in prose is a request").
#
# THE CHECK: a `scope`-class overturn naming a concepts/ page requires that page to carry a
# non-empty `applies_when`. Deliberately the same instrument as the admission gate, because a
# scope overturn IS the discovery that the page's predicate was too broad.
#
# WHAT IT CANNOT PROVE (stated, not hidden — same limit the admission gate accepts): presence,
# not narrowing. A page could satisfy this with an `applies_when` written before the overturn.
# Tightening it deterministically needs a `repaired` event appended to the ledger (it is
# append-only by design, so a repair confirmation must be a new record, never a mutated one) —
# that is a real design, deliberately NOT built yet: it adds a logging step to every overturn
# that can itself be skipped, and the cheap version already catches the only miss on record.
# See *price the measurement before building it*.
CITATION_LEDGER_REL = ("agent-os", "telemetry", "citations.jsonl")

OPP_BOOKKEEPING = {"log.md", "inbox-report.md", "tags.md", "index.md"}
OPP_BOOKKEEPING_DIRS = ("feeds/",)
OPP_ID_RE = re.compile(r"OPP-[a-z0-9-]+")
OPP_ROW_RE = re.compile(r"^\|\s*(OPP-[a-z0-9-]+)\s*\|\s*([^|]*?)\s*\|", re.MULTILINE)
CLOSE_ON_FOLD_RE = re.compile(r"close[- ]on[- ]fold[:.*\s]*\**\s*(true|false)", re.IGNORECASE)

# --- Unreciprocated contradiction markers (SOFT) -----------------------------------------------
# distill Step 4 already requires surfacing a contradiction instead of silently picking a winner
# ("recency is not authority"), and it works -- 27 live pages carry a marker. The residual defect
# is WHERE the marker lands: a cross-page contradiction gets annotated on the page that
# DISCOVERED it and never on the page whose claim it QUALIFIES. That is verbatim the vault's own
# scope rule ("a qualifier writes back to the page it qualifies", *vault page schema*),
# and the same failure shape scope_overturn_unrepaired was built for one level up: there a limb
# was filed into vault-page-schema.md instead of the page it narrowed.
#
# MEASURED 2026-09-21, the fixture this check was built against:
#   *positioning notes* carries a marker (stamped 2026-08-20) naming a G2 finding
#   banked on *market research notes* on 2026-07-23 -- review sites 38% vs AI chatbots 37%
#   -- which contradicts this page's headline claim, and says so in its own words: "the
#   two pages have quietly disagreed for a month." market-research-notes.md links back only as a
#   generic "see also" and a "Related:" footer. One-sided a month after the flag, because nothing
#   ever asked the other page.
#
# WHAT IT CAN AND CANNOT PROVE. It proves PRESENCE of a reciprocal marker, never that the two
# markers describe the same contradiction -- the same trade the admission gate accepts. A page
# could satisfy it with a marker about an unrelated dispute that happens to name the source page.
# Settling that needs a paired contradiction id, which is a schema change, deliberately not built:
# see *price the measurement before building it*.
#
# CONSERVATIVE BY CONSTRUCTION -- false positives are the failure mode here, because a marker is
# expensive to write and a gate that cries wolf gets bypassed by reflex:
#   - only paragraph blocks carrying an explicit marker phrase are scanned (not any paragraph
#     that happens to use the word "contradiction" in passing -- "not a contradiction" is a
#     resolution, not a flag, and must never trip this),
#   - only wikilinks to in-scope knowledge PAGES count as the other side (sources clips, feeds
#     ledgers, output artifacts and self-links are all skipped),
#   - reciprocation is accepted from a wikilink back OR a bare mention of the source page's stem
#     inside the target's own marker block, so a legitimately-annotated pair never fires.
# Bookkeeping surfaces are excluded for the same reason OPP_BOOKKEEPING exists: log.md,
# inbox-report.md and the feeds/ ledgers NAME every contradiction a run touched, as a run record,
# and the routers (index.md, *index*, *index*) carry one-line hooks that
# quote a page's verdict. None of those are the page a qualifier should write back to.
CONTRA_MARKER_RE = re.compile(
    r"⚠[^\n]{0,80}?contradict"              # a warning-flagged contradiction callout
    r"|(?:open|genuine|standing|unresolved)\s+(?:\w+\s+){0,2}?contradiction"
    r"|contradiction[^\n]{0,20}?not\s+(?:resolved|settled)"
    r"|flagged,\s*not\s+yet\s+resolved"
    r"|contested,\s*not\s+confirmed"
    r"|held,\s*not\s+resolved",
    re.IGNORECASE)
CONTRA_BOOKKEEPING = {"log.md", "inbox-report.md", "tags.md", "index.md"}
CONTRA_BOOKKEEPING_DIRS = ("feeds/",)
# "/index.md" covers the sub-routers (concepts/, summaries/, people/, skills/, meetings/);
# "-feed-digest.md" covers the dated daily digests, which restate a day's clips verbatim.
CONTRA_BOOKKEEPING_SUFFIXES = ("/index.md", "-feed-digest.md")
# A block starts at a blank line OR at any new block-level element: a list item, a heading, or
# a blockquote line. Splitting on blank lines ALONE is wrong here and measurably so -- a vault
# entry is a bullet, and a run of bullets has no blank line between them, so one 4-line / 3583-char
# "paragraph" in *ai* handed a single marker every wikilink in its three unrelated siblings.
# First run with that chunker produced 7 findings, 6 of them manufactured this way. Attributing a
# link to a marker it does not belong to is exactly the false positive this check cannot afford.
BLOCK_START = re.compile(r"^\s*(?:[-*+]\s|\d+[.)]\s|#{1,6}\s|>)")


def contra_in_scope(wrel: str) -> bool:
    """Is this knowledge-relative path a page a contradiction marker should live on?"""
    if not wrel or not wrel.endswith(".md"):
        return False
    if wrel in CONTRA_BOOKKEEPING:
        return False
    if any(wrel.startswith(d) for d in CONTRA_BOOKKEEPING_DIRS):
        return False
    if any(wrel.endswith(s) for s in CONTRA_BOOKKEEPING_SUFFIXES):
        return False
    return True


def marker_blocks(text: str) -> list[str]:
    """Paragraph blocks (blank-line separated) carrying an explicit contradiction marker.
    Code is stripped first, so a marker quoted inside backticks or a fence cannot trip the
    check -- the same by-construction immunity broken_links gets, and the reason a detector
    rule living in the scanned corpus does not flag itself
    (*detector rules in the scanned corpus flag themselves*)."""
    chunks: list[str] = []
    cur: list[str] = []
    for line in strip_code(text).splitlines():
        if not line.strip() or BLOCK_START.match(line):
            if cur:
                chunks.append("\n".join(cur))
            cur = [line] if line.strip() else []
        else:
            cur.append(line)
    if cur:
        chunks.append("\n".join(cur))
    return [c for c in chunks if CONTRA_MARKER_RE.search(c)]


def days_since(value: str) -> int | None:
    """Whole days since the first YYYY-MM-DD in `value`; None if unparseable."""
    m = DATE_RE.search(str(value))
    if not m:
        return None
    try:
        then = date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        return None
    return (date.today() - then).days

def strip_code(text: str) -> str:
    """Blank out code so `links` inside backticks (path references Obsidian
    renders literally, not as links) aren't counted as broken."""
    return INLINE.sub(" ", FENCE.sub(" ", text))
REQUIRED_FM = {"type"}          # minimal shared schema across knowledge pages
WIKI = "knowledge"
# Hub/special pages intentionally kept frontmatter-free (README.md = namespace doc)
FM_EXEMPT = {"index.md", "about-me.md", "log.md", "tags.md",
             "voice-profile.md", "inbox-report.md", "README.md"}
# Walled quarantine namespaces (knowledge-relative). Pages here are BY DESIGN
# unlinked from the vault graph — intent-scout's directional-falsity wall; the
# only path out is human-gated graduation ("sweep the quarantine"). Exempt from
# orphan + reachability checks; broken-link and frontmatter checks still apply
# to non-README pages. Schema contract: *vault page schema*.
QUARANTINE_DIRS = ("feeds/inferred-intent",)

# Generated/gitignored trees that must never be walked as vault pages. Same class of
# blind-spot as the node_modules exclusion on SKILL.md discovery below (see
# *skill system hygiene* §8): any rglob-based discovery check needs a standing
# exclusion list the moment a generated tree appears inside the scanned directory.
#
# `.cache` is distill's mutation-snapshot store (`knowledge/.cache/mutation-snapshots/`,
# gitignored at .gitignore:16). Its files are *copies of real pages taken before a fold*,
# so walking them:
#   - double-reports every genuine defect once per snapshot that captured it (measured
#     2026-08-15: 25 blocking findings were really 7 defects plus 18 snapshot echoes),
#   - manufactures orphans/unreachable_from_index by construction, since no page links
#     to a snapshot and nothing ever should,
#   - inflates the corpus 35% (119 of 337 .md files), which is pure noise in every count.
# A gate that cries wolf gets bypassed by reflex, which is how it stops working.
GENERATED_DIRS = (".cache", "node_modules", ".git")

def is_quarantined(page: Path, wiki: Path) -> bool:
    try:
        rp = page.relative_to(wiki).as_posix()
    except ValueError:
        return False
    return any(rp.startswith(d + "/") for d in QUARANTINE_DIRS)

def read(p: Path) -> str:
    try:
        return p.read_text(encoding="utf-8-sig")   # tolerate BOM
    except Exception:
        return p.read_text(encoding="utf-8", errors="replace")

def frontmatter(text: str) -> dict | None:
    if not text.startswith(FM_DELIM):
        return None
    end = text.find("\n" + FM_DELIM, len(FM_DELIM))
    if end == -1:
        return None
    fm = {}
    for line in text[len(FM_DELIM):end].splitlines():
        if ":" in line and not line.startswith(" "):
            k = line.split(":", 1)[0].strip()
            if k:
                fm[k] = line.split(":", 1)[1].strip()
    return fm

def clean_target(raw: str) -> str:
    # *alias* -> path ; drop #anchor ; strip embed '!'
    t = raw.split("|", 1)[0].split("#", 1)[0].strip().lstrip("!").strip()
    return t

def resolve_path(target: str, vault: Path, wiki: Path,
                 basenames: dict[str, list[Path]]) -> Path | None:
    """Resolve a wikilink target to a real file, or None if broken."""
    if not target:
        return wiki / "index.md"
    # Literal path first. Non-.md vault artifacts are FIRST-CLASS wikilink targets: the
    # routines link their own generated briefings from log.md ([[../output/ai-pulse/
    # 2026-07-22.html]]), and the insights SOP mandates exactly that shape. Appending
    # ".md" unconditionally made every one of them read as broken — a HARD category, so
    # the pre-commit gate blocked the nightly sweep's own `distill:` commit on all 14 runs
    # from 2026-07-23 to 07-26 while the `chore(artifacts):` half kept succeeding and made
    # the log look healthy. is_file() (not exists()) so a directory can never satisfy a link.
    for base in (wiki, vault):
        p = (base / target).resolve()
        if p.is_file():
            return p
    cand = target if target.endswith(".md") else target + ".md"
    # relative to knowledge (handles *x*, ../private/x, *y*)
    for base in (wiki, vault):
        p = (base / cand).resolve()
        if p.exists():
            return p
    # A slashed target is an explicit path — no basename fallback (a broken
    # path like skills/index must not be masked by some other index.md).
    if "/" in target or "\\" in target:
        return None
    # bare slug (`jordan-hand`) resolves by basename anywhere, Obsidian-style
    hits = basenames.get(target.lower())
    return hits[0] if hits else None

def resolve(target: str, vault: Path, wiki: Path, basenames) -> bool:
    return resolve_path(target, vault, wiki, basenames) is not None

def all_md(root: Path):
    """Every real vault page under `root`, excluding generated/gitignored trees.

    Non-empty assertion is the caller's job, but note the shape: this is a *derived*
    set feeding universally-quantified checks, so an exclusion bug that emptied it
    would make every check report clean (*empty set passes every check*).
    """
    return [p for p in root.rglob("*.md")
            if p.is_file() and not any(part in GENERATED_DIRS for part in p.parts)]

def rel(p: Path, vault: Path) -> str:
    try:
        return str(p.relative_to(vault)).replace("\\", "/")
    except ValueError:
        return str(p)

def main() -> int:
    ap = argparse.ArgumentParser()
    # scripts/ -> wiki-lint -> Automation -> Skills -> agent-os -> <vault root>
    ap.add_argument("--vault", default=str(Path(__file__).resolve().parents[5]))
    ap.add_argument("--skills-compiled", default=str(Path.home() / ".claude" / "skills"))
    ap.add_argument("--memory", default=None)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--emit-contested", default=None,
                    help="write the contested-page index (path -> oldest marker date) "
                         "as JSON for vault-retrieval.mjs to surface at prompt time")
    ap.add_argument("--lens-stale-days", type=int, default=LENS_INPUT_STALE_DAYS,
                    help="re-verify window for lens_input pages (default 30); "
                         "lower it to exercise the firing branch")
    args = ap.parse_args()
    lens_stale_days = args.lens_stale_days

    vault = Path(args.vault).resolve()
    wiki = vault / WIKI
    compiled = Path(args.skills_compiled)
    mem_dir = Path(args.memory) if args.memory else (
        Path.home() / ".claude" / "projects" /
        "<your-encoded-vault-path>" / "memory")

    # 5th mirror pair (ADR 0008): concept build-notes reachable from the parts-bin INDEX are
    # NOT vault-orphans even with zero inbound knowledge wikilinks — their inbound reference lives
    # outside the vault, in site-harvest/components/. design-system-review produces this manifest
    # (nightly, immediately BEFORE this runs); wiki-lint consumes it as an orphan-exemption.
    reached_from_bin: set[str] = set()
    manifest = vault / "agent-os" / "Skills" / "Coding" / "site-harvest" / "components" / "reached-from-bin.json"
    if manifest.exists():
        try:
            reached_from_bin = {str(s).lower()
                                for s in json.loads(read(manifest)).get("reached_concept_stems", [])}
        except Exception:
            pass

    report: dict[str, list] = {
        "broken_links": [], "orphans": [], "index_unresolved": [],
        "unreachable_from_index": [], "fm_missing": [], "applies_when_missing": [],
        "mirror_memory": [], "mirror_skills": [], "mirror_promotion": [],
        "promotion_confidence_uncaveated": [], "promotion_unverified": [],
        "promotion_provenance_missing": [], "lens_input_stale": [],
        "opp_fold_drift": [], "opp_fold_unclassified": [],
        "scope_overturn_unrepaired": [],
        "verifiability_missing": [], "external_provenance_untraceable": [],
        "contradiction_unreciprocated": [], "contested_flag_missing": [],
    }

    # OPP back-references: id -> wiki pages (outside the ledger) that mention it.
    opp_refs: dict[str, set[str]] = {}

    # Contradiction markers: knowledge-relative page -> [(named in-scope pages, block text, date)].
    # Built in the single page-read pass below so the reciprocity check costs no extra file I/O
    # (the cloud-sync folder cold reads run ~2s/file — *cloud-sync cold read io tax*).
    contra_markers: dict[str, list[tuple[set[str], str, str]]] = {}
    # Which pages carried a non-empty `applies_when:` AT THIS RUN. Emitted for the retrieval
    # hook, which records it per surfacing (2026-09-21). The un-backfillable fact is whether a
    # page had a predicate AT THE MOMENT it was surfaced — reconstructing it later reads the
    # frontmatter as it is THEN, so a page that gained one in between scores as if it always
    # had it, biasing any predicate-vs-similarity comparison toward the predicate. Built in
    # the same single page-read pass, so it costs no extra file I/O.
    applies_when_index: set[str] = set()

    wiki_pages = all_md(wiki)
    basenames: dict[str, list[Path]] = {}
    for p in all_md(vault):
        basenames.setdefault(p.stem.lower(), []).append(p)

    # link graph over the wiki
    linked_to: set[str] = set()
    adj: dict[Path, set[Path]] = {}   # wiki page -> wiki pages it links to
    for page in wiki_pages:
        text = read(page)
        adj.setdefault(page.resolve(), set())
        # OPP back-refs — a fold lands as a section on the target page citing the row it served.
        # Ledger + bookkeeping surfaces excluded: they name every id by construction (see above).
        try:
            wrel = page.relative_to(wiki).as_posix()
        except ValueError:
            wrel = ""
        if (wrel and wrel != OPP_LEDGER_REL
                and wrel not in OPP_BOOKKEEPING
                and not any(wrel.startswith(d) for d in OPP_BOOKKEEPING_DIRS)):
            for oid in OPP_ID_RE.findall(text):
                opp_refs.setdefault(oid, set()).add(rel(page, vault))
        # Contradiction markers — collect the block, the in-scope knowledge pages it names, and
        # the date it was stamped, so the pairing pass below can run without re-reading anything.
        if contra_in_scope(wrel):
            for block in marker_blocks(text):
                named: set[str] = set()
                for m in WIKILINK.finditer(block):
                    dest = resolve_path(clean_target(m.group(1)), vault, wiki, basenames)
                    if dest is None or dest.suffix.lower() != ".md" or wiki not in dest.parents:
                        continue
                    try:
                        drel = dest.relative_to(wiki).as_posix()
                    except ValueError:
                        continue
                    if drel != wrel and contra_in_scope(drel):
                        named.add(drel)
                dm = DATE_RE.search(block)
                contra_markers.setdefault(wrel, []).append(
                    (named, block.lower(), dm.group(0) if dm else "undated"))
        for m in WIKILINK.finditer(strip_code(text)):
            tgt = clean_target(m.group(1))
            dest = resolve_path(tgt, vault, wiki, basenames)
            if dest is None:
                report["broken_links"].append({"in": rel(page, vault), "target": tgt})
            else:
                # Orphan detection is about PAGES, so only a .md dest counts as inbound
                # cover — otherwise a linked output/intel/2026-07-25.html would silently
                # un-orphan a same-stemmed wiki page it has nothing to do with.
                if dest.suffix.lower() == ".md":
                    linked_to.add(dest.stem.lower())
                if wiki in dest.parents:      # only wiki-internal edges for BFS
                    adj[page.resolve()].add(dest)
        # frontmatter schema (hub pages exempt)
        if page.name not in FM_EXEMPT:
            fm = frontmatter(text)
            if fm is None or not REQUIRED_FM.issubset(fm):
                missing = "no-frontmatter" if fm is None else ",".join(sorted(REQUIRED_FM - set(fm)))
                report["fm_missing"].append({"page": rel(page, vault), "missing": missing})

            # Admission gate: a concept page must state WHEN it applies (2026-08-15).
            # Every prior mechanism in this vault audited the OUTFLOW (what to retire);
            # this is the only one on the INFLOW. Rationale: 51 revisions of index.md ran
            # 134 additions to 9 removals, and an unscoped page cannot be judged later --
            # "nobody read it" and "the situation never arose" are indistinguishable
            # without a predicate, so retirement of an unscoped page is unfalsifiable.
            # Cheaper at the door than in the room. Existing pages are grandfathered by
            # the gate's ratchet baseline; only NEW unscoped concept pages block, and the
            # baseline tightens automatically as backfill lands.
            if fm is not None and (wiki / "concepts") in page.parents:
                if not str(fm.get("applies_when", "")).strip():
                    report["applies_when_missing"].append({"page": rel(page, vault)})

            # Recorded for EVERY wiki page, not just concepts/, because retrieval surfaces
            # areas/ and summaries/ too and the question the log has to answer later is
            # "did the page that surfaced have a predicate", not "was it required to".
            if fm is not None and str(fm.get("applies_when", "")).strip():
                applies_when_index.add(rel(page, vault))

            # `verifiability:` routing key (see notes at top). Absent = the challenger pass has
            # no oracle to route to and silently grades the page with whatever it has.
            if fm is not None and (wiki / "concepts") in page.parents:
                if not str(fm.get("verifiability", "")).strip():
                    report["verifiability_missing"].append({"page": rel(page, vault)})

            # An `external` page whose provenance chain never leaves the vault.
            if fm is not None and str(fm.get("verifiability", "")).strip().lower() == "external":
                anchored = has_external_anchor(fm.get("source_url", "")) or has_external_anchor(text)
                where = "page"
                if not anchored:
                    raw_src = str(fm.get("source", "")).strip().strip('"').strip("'")
                    tgt = clean_target(raw_src.strip("[]"))
                    clip = resolve_path(tgt, vault, wiki, basenames) if tgt else None
                    if clip is not None and clip.is_file():
                        ctext = read(clip)
                        anchored = has_external_anchor(ctext)
                        where = f"clip {rel(clip, vault)}"
                    else:
                        # ASCII-only console output (house rule): page content carries em-dashes.
                        safe = raw_src[:60].encode("ascii", "replace").decode("ascii")
                        where = f"clip UNRESOLVED ({safe})"
                if not anchored:
                    report["external_provenance_untraceable"].append(
                        {"page": rel(page, vault), "note": f"no URL/arXiv anchor on page or {where}"})

            # Promotion-gate Layer A — skip the walled quarantine (intentionally odd pages).
            if fm and not is_quarantined(page, wiki):
                conf = fm.get("confidence", "").strip().lower()
                if conf in ("low", "medium"):
                    body = FM_BLOCK.sub("", text, count=1)
                    if not CAVEAT_RE.search(strip_code(body)):
                        report["promotion_confidence_uncaveated"].append(
                            {"page": rel(page, vault), "confidence": conf})
                if fm.get("promotion", "").strip().lower() == "unverified":
                    report["promotion_unverified"].append(rel(page, vault))
                if fm.get("type", "").strip().lower() == "summary" and not (PROVENANCE_KEYS & set(fm)):
                    report["promotion_provenance_missing"].append(rel(page, vault))

                # Lens-input staleness — a hand-maintained intel-scan priority input that
                # nothing writes to, left unverified past the threshold (see notes at top).
                if str(fm.get("lens_input", "")).strip().lower() in ("true", "yes"):
                    age = days_since(fm.get("last_verified", ""))
                    if age is None:
                        report["lens_input_stale"].append(
                            {"page": rel(page, vault), "age_days": None,
                             "note": "no parseable last_verified"})
                    elif age > lens_stale_days:
                        report["lens_input_stale"].append(
                            {"page": rel(page, vault), "age_days": age,
                             "note": f"unverified {age}d (threshold {lens_stale_days}d)"})

    # orphans: wiki page whose stem nothing links to (exclude index itself;
    # quarantine namespaces are deliberately unlinked, not rot)
    for page in wiki_pages:
        if page.name == "index.md" or is_quarantined(page, wiki):
            continue
        if page.stem.lower() in reached_from_bin:   # build-note reached from the parts bin (ADR 0008)
            continue
        if page.stem.lower() not in linked_to:
            report["orphans"].append(rel(page, vault))

    # index drift: unresolved index links + pages unreachable from index (BFS)
    index = (wiki / "index.md").resolve()
    if index.exists():
        for m in WIKILINK.finditer(strip_code(read(index))):
            tgt = clean_target(m.group(1))
            if resolve_path(tgt, vault, wiki, basenames) is None:
                report["index_unresolved"].append(tgt)
        # transitive closure from index through wiki-internal links
        seen: set[Path] = {index}
        stack = [index]
        while stack:
            cur = stack.pop()
            for nxt in adj.get(cur, ()):
                if nxt not in seen:
                    seen.add(nxt)
                    stack.append(nxt)
        for page in wiki_pages:
            if is_quarantined(page, wiki):
                continue
            if page.stem.lower() in reached_from_bin:   # reached from the parts bin (ADR 0008)
                continue
            if page.resolve() not in seen:
                report["unreachable_from_index"].append(rel(page, vault))

    # mirror b) MEMORY.md <-> memory/*.md
    mem_index = mem_dir / "MEMORY.md"
    if mem_index.exists():
        mtext = read(mem_index)
        listed = {Path(m.group(1)).name.lower()
                  for m in re.finditer(r"\(([^)]+\.md)\)", mtext)}
        actual = {p.name.lower() for p in mem_dir.glob("*.md") if p.name != "MEMORY.md"}
        for missing in sorted(actual - listed):
            report["mirror_memory"].append({"file": missing, "issue": "not listed in MEMORY.md"})
        for dangling in sorted(listed - actual):
            report["mirror_memory"].append({"file": dangling, "issue": "MEMORY.md points to missing file"})

    # mirror c) source skills <-> compiled skills
    # Exclude vendored SKILL.md under any node_modules/ — authored vault skills never live there,
    # but installed packages can ship their own (e.g. playwright-core vendors tools/*/SKILL.md),
    # which would otherwise be flagged as "vault source but not compiled" the moment a skill's
    # harness runs `npm install`. node_modules is gitignored; skill discovery must skip it too.
    src_skill_files = {
        p.parent.name: p
        for p in (vault / "agent-os" / "Skills").rglob("SKILL.md")
        if "node_modules" not in p.parts
    }
    src_skills = set(src_skill_files)
    # A `status: deprecated` skill that some other skill supersedes is intentionally
    # NOT compiled to the runtime (compile-skills.mjs retires it; source stays as a
    # tombstone). Exempt those from the "vault source but not compiled" check so the
    # intentional gap isn't flagged as drift. supersedes lives on the replacing skill.
    superseded_ids: set[str] = set()
    status_by_dir: dict[str, str] = {}
    id_by_dir: dict[str, str] = {}
    for name, sp in src_skill_files.items():
        fm = frontmatter(read(sp)) or {}
        status_by_dir[name] = str(fm.get("status", "")).strip().lower()
        id_by_dir[name] = (str(fm.get("id", "")).strip() or name)
        sup = fm.get("supersedes")
        if sup:
            for tok in re.split(r"[\[\],]", str(sup)):
                tok = tok.strip().strip("'\"")
                if tok:
                    superseded_ids.add(tok)
    intentionally_uncompiled = {
        name for name in src_skills
        if status_by_dir.get(name) == "deprecated"
        and (id_by_dir.get(name) in superseded_ids or name in superseded_ids)
    }
    if compiled.exists():
        # A compiled skill is a directory that HOLDS a SKILL.md. Platform-managed containers
        # under ~/.claude/skills (e.g. `synced/<bucket-uuid>/<skill>/`, created 2026-09-16 for
        # plugin/marketplace skills) hold only sub-buckets and are not vault-compiled skills;
        # counting them raised a HARD `mirror_skills` blocker that stopped every commit.
        # Keyed on SKILL.md, NOT on metadata.json: a half-published skill dir loses
        # metadata.json and keeping that case visible is the point (see memory
        # `partial-publish-self-locks`) — keying on metadata.json would hide it.
        comp_skills = {d.name for d in compiled.iterdir() if d.is_dir() and (d / "SKILL.md").exists()}
        for only_compiled in sorted(comp_skills - src_skills):
            report["mirror_skills"].append({"skill": only_compiled, "issue": "compiled but no vault source (retired?)"})
        for only_source in sorted(src_skills - comp_skills - intentionally_uncompiled):
            report["mirror_skills"].append({"skill": only_source, "issue": "vault source but not compiled"})

    # intel-opportunity fold drift — an `open` row whose content already landed on a vault page.
    # See the notes at the top of this file for why a back-reference alone proves nothing: it is
    # the `Close-on-fold` classification, not the back-reference, that separates real drift from a
    # correctly-open row whose residue the sweep structurally cannot do.
    ledger = wiki / OPP_LEDGER_REL
    if ledger.exists():
        ltext = read(ledger)
        # detail block per row: "### OPP-x ..." up to the next "###"/"##"
        blocks: dict[str, str] = {}
        for m in re.finditer(r"^###\s+(OPP-[a-z0-9-]+)(.*?)(?=^##)", ltext, re.MULTILINE | re.DOTALL):
            blocks.setdefault(m.group(1), "")
            blocks[m.group(1)] += m.group(2)
        for m in OPP_ROW_RE.finditer(ltext):
            oid, status = m.group(1), m.group(2).lower()
            if "open" not in status:          # only open rows can be stale-open
                continue
            pages = sorted(opp_refs.get(oid, ()))
            if not pages:                     # content hasn't landed anywhere yet — nothing to say
                continue
            cof = CLOSE_ON_FOLD_RE.search(blocks.get(oid, ""))
            if cof and cof.group(1).lower() == "true":
                report["opp_fold_drift"].append(
                    {"row": oid, "folded_into": ", ".join(pages),
                     "note": "open, but Close-on-fold: true and the fold has landed — should be actioned"})
            elif not cof:
                report["opp_fold_unclassified"].append(
                    {"row": oid, "folded_into": ", ".join(pages),
                     "note": "content folded but move type unclassified — add Close-on-fold: true|false"})
            # Close-on-fold: false -> correctly open (residue remains). Never flagged.

    # scope-overturn repair drift — a page a human has already contradicted on SCOPE that still
    # carries no applies_when predicate. See the notes at the top of this file: the ledger's
    # `repair:` field had no consumer, so repairs landed 1-of-2 by hand.
    # Fail-open on infra (no ledger yet -> nothing to check), fail-closed on drift, matching the
    # gate's documented posture in *fail closed guard silent degradation*.
    cit_ledger = vault.joinpath(*CITATION_LEDGER_REL)
    if cit_ledger.exists():
        for line in read(cit_ledger).splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except ValueError:
                continue
            if rec.get("event") != "overturned" or rec.get("class") != "scope":
                continue
            src = str(rec.get("source", "")).split("#", 1)[0].strip().strip("/")
            # applies_when is a concepts/ instrument; a scope overturn on an area or a
            # deliverable needs a different repair and is out of this check's competence.
            if not src.startswith("concepts/"):
                continue
            page = wiki / (src + ".md")
            if not page.exists():
                report["scope_overturn_unrepaired"].append(
                    {"page": src, "note": "scope overturn logged against a page that does not resolve"})
                continue
            fm = frontmatter(read(page))
            if fm is None or not str(fm.get("applies_when", "")).strip():
                report["scope_overturn_unrepaired"].append(
                    {"page": src,
                     "overturned": str(rec.get("date", rec.get("ts", "")))[:10],
                     "note": "human overturned this page on SCOPE; it still has no applies_when. "
                             "Repair recorded in the ledger: " + str(rec.get("repair", "(none)"))[:160]})

    # unreciprocated contradiction markers — the qualifier wrote back to the page that
    # DISCOVERED the conflict and never to the page it QUALIFIES (see notes at the top).
    def reciprocates(src: str, tgt: str) -> bool:
        """Does `tgt`'s OWN marker block name `src` back — as a wikilink or a bare stem
        mention? Both count: an annotation reading "see positioning-notes" in prose has
        done the job this check asks for."""
        src_stem = Path(src).stem.lower()
        return any(src in tnamed or src_stem in tblock
                   for tnamed, tblock, _ in contra_markers.get(tgt, ()))

    for src, blocks in sorted(contra_markers.items()):
        pairs: list[tuple[str, str]] = []
        seen: set[str] = set()
        for named, _btext, stamped in blocks:
            for tgt in sorted(named):
                if tgt not in seen:
                    seen.add(tgt)
                    pairs.append((tgt, stamped))
        # PAGE-LEVEL exemption, and the reason is a measured false positive. A marker block
        # cites pages for two different jobs: the page holding the OTHER SIDE of the conflict,
        # and a page named as the METHOD/LENS being applied. Only the first is what this check
        # is about, and nothing deterministic tells them apart from the link alone. Measured
        # 2026-09-21: *ai search geo* flags a LinkedIn citation-share contradiction
        # against *linkedin* (properly reciprocated there), and a LATER block on the same
        # page says filing a third study on that axis "would be the
        # *proxy signal collapses the two states* error" -- a pattern citation, read
        # by a pair-level check as a second, unreciprocated contradiction. So: if ANY page this
        # page's markers name reciprocates, the annotation has been written back and the page
        # is quiet.
        # WHAT THIS COSTS, stated not hidden: a page carrying TWO distinct contradictions, one
        # reciprocated and one not, hides the second. That is the deliberate direction to err --
        # a missed flag leaves the status quo, a false one burns a marker nobody should write.
        if any(reciprocates(src, tgt) for tgt, _ in pairs):
            continue
        for tgt, stamped in pairs:
            report["contradiction_unreciprocated"].append(
                {"flagged_on": WIKI + "/" + src, "qualifies": WIKI + "/" + tgt,
                 "marker_dated": stamped,
                 "note": "contradiction marker names this page; that page carries no "
                         "marker referencing back"})

    # ---- contested-state propagation (2026-09-21) --------------------------------
    # A marker in the BODY protects nothing at decision time. Both always-on
    # representations of this vault emit ONE LINE per page -- index.md's router hook and
    # vault-retrieval.mjs's `- <path> - <heading>` -- so a page whose central claim is
    # contested is indistinguishable from a settled one exactly when a decision is being
    # made. Measured 2026-09-21: *positioning notes* had carried an open,
    # unresolved contradiction for 32 days and still surfaced to every session as
    # "its headline recommendation".
    # This is the vault's own "a retrieved page's SCOPE is the part retrieval hides" rule
    # applied to contestedness instead of scope. The `contested:` key is the channel;
    # this check keeps it from drifting from the body, and --emit-contested feeds the hook.
    # SOFT by design: the flag is derived, so a missing one is a stale artefact, never
    # referential drift, and it must never block the sweep's own commit.
    contested_index: dict[str, str] = {}
    for src, blocks in sorted(contra_markers.items()):
        dates = sorted(st for _n, _b, st in blocks if st != "undated")
        oldest = dates[0] if dates else "undated"
        contested_index[WIKI + "/" + src] = oldest
        cfm = frontmatter(read(wiki / src))
        if cfm is None or not str(cfm.get("contested", "")).strip():
            report["contested_flag_missing"].append(
                {"page": WIKI + "/" + src, "oldest_marker": oldest,
                 "note": "open contradiction marker in the body, no `contested:` "
                         "frontmatter -- retrieval surfaces this page as settled"})

    if args.emit_contested:
        # NAMING DEBT, stated: the file is `contested.json` because contestedness was its first
        # field, but it is really the retrieval-time page-metadata cache. `applies_when` is a
        # second, additive top-level key -- readers that only know `pages` are unaffected.
        # One file and one nightly call site beats a second flag nobody remembers to wire up.
        out = Path(args.emit_contested)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(
            json.dumps({"generated": date.today().isoformat(),
                        "pages": contested_index,
                        "applies_when": sorted(applies_when_index)}, indent=2, sort_keys=True),
            encoding="utf-8")

    # mirror d) promotion candidates flagged in memory, not yet in CLAUDE.md
    claude_md = Path.home() / ".claude" / "CLAUDE.md"
    claude_txt = read(claude_md).lower() if claude_md.exists() else ""
    for mp in mem_dir.glob("*.md"):
        if mp.name == "MEMORY.md":
            continue
        body = read(mp).lower()
        if "promotion candidate" in body or "claude.md-promotion" in body or "promote to claude.md" in body:
            if mp.stem.lower() not in claude_txt:
                report["mirror_promotion"].append(mp.name)

    fired = [k for k, v in report.items() if v]

    if args.json:
        print(json.dumps(report, indent=2))
        return len(fired)

    # human report
    LABELS = {
        "broken_links": "Broken wikilinks",
        "orphans": "Orphan pages (nothing links to them)",
        "index_unresolved": "index.md links that don't resolve",
        "unreachable_from_index": "Wiki pages unreachable from index.md (transitive)",
        "fm_missing": "Frontmatter schema violations",
        "applies_when_missing": "Concept pages with no applies_when predicate (admission gate)",
        "mirror_memory": "MEMORY.md <-> memory files drift",
        "mirror_skills": "Source skills <-> compiled skills drift",
        "mirror_promotion": "CLAUDE.md-promotion candidates not yet promoted",
        "promotion_confidence_uncaveated": "Low/medium-confidence pages with no caveat in the body (promotion gate)",
        "promotion_unverified": "Pages still carrying the fail-closed promotion:unverified stamp",
        "promotion_provenance_missing": "Distilled summaries with no provenance to trace claims back to",
        "lens_input_stale": "Hand-maintained intel-scan lens inputs past their re-verify window",
        "opp_fold_drift": "Intel-opportunity rows still open whose content-only fold already landed",
        "opp_fold_unclassified": "Intel-opportunity rows folded but missing a Close-on-fold classification",
        "scope_overturn_unrepaired": "Pages overturned on SCOPE by a human that still carry no applies_when",
        "verifiability_missing": "Concept pages with no verifiability: oracle (challenger pass has nothing to route on)",
        "external_provenance_untraceable": "verifiability:external pages whose provenance chain never leaves the vault",
        "contested_flag_missing": "Contested pages with no `contested:` frontmatter (invisible to retrieval)",
        "contradiction_unreciprocated": "One-sided contradiction markers (flagged on the discovering page, never on the page it qualifies)",
    }
    print("=" * 64)
    print(" WIKI-LINT REPORT")
    print(f" vault: {vault}")
    print("=" * 64)
    total = sum(len(v) for v in report.values())
    if total == 0:
        print("\n  CLEAN - no issues across any category.\n")
        return 0
    for key, items in report.items():
        if not items:
            continue
        print(f"\n### {LABELS[key]}  ({len(items)})")
        for it in items:
            if isinstance(it, dict):
                print("  - " + "  ".join(f"{k}={v}" for k, v in it.items()))
            else:
                print(f"  - {it}")
    print(f"\n{'-'*64}\n  {total} issue(s) across {len(fired)} categor(y/ies).\n")
    return len(fired)

if __name__ == "__main__":
    sys.exit(main())
