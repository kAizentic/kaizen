#!/usr/bin/env python3
"""Check every name and number in a transcript-derived answer against the transcript.

An answer, summary or note written from a transcript can carry a proper noun,
date or figure the speaker never said. This lists each candidate in the answer
and marks it VERIFIED (it appears in the transcript, case-insensitive, whitespace
and thousands-separators normalized) or UNVERIFIED (it does not). It adds no
facts and judges nothing else: a VERIFIED name can still be misattributed.

It also scores transcript cleanliness (caption-noise markers, empty cues,
repeated-character runs, encoding junk). A low score means exact wording in the
transcript is itself unreliable, so downstream text should hedge.

Ported from Eavesdropper (kAizentic/Eavesdropper, 2026-06), with one fix: the
original number pattern could not match 4+ digit numbers, so years went unchecked.

Stdlib only, ASCII output. Usage:
    python verify_claims.py transcript.txt answer.md
    python verify_claims.py transcript.txt -              # answer on stdin
    python verify_claims.py transcript.txt answer.md --json
Exit codes: 0 all verified, 1 at least one UNVERIFIED, 2 usage/read error.
"""
import argparse
import json
import re
import sys

# Title Case runs (up to 5 words) or ALLCAPS runs; numbers with optional
# separators, decimals, a leading $ and a trailing %.
ENTITY_RE = re.compile(
    r"\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,4}|[A-Z]{2,}(?:\s+[A-Z]{2,}){0,3})\b"
)
NUMBER_RE = re.compile(r"\$?\b\d+(?:,\d{3})*(?:\.\d+)?\b%?")

# Capitalized only because they start a sentence or a heading, not names.
IGNORE = {
    "A", "An", "And", "As", "At", "But", "By", "For", "From", "He", "Her", "His",
    "How", "I", "If", "In", "It", "Its", "Of", "On", "Or", "She", "So", "That",
    "The", "Their", "Then", "There", "These", "They", "This", "Those", "To",
    "We", "What", "When", "Where", "Which", "Who", "Why", "With", "You", "Your",
    "Summary", "Answer", "Final", "Notes", "Note", "Key", "Takeaways",
    "Speaker", "Transcript", "VERIFIED", "UNVERIFIED",
}

EFFECT_RE = re.compile(r"\[(music|applause|laughter|inaudible|noise)\]", re.I)


def norm(s):
    s = s.lower().replace(",", "")
    return re.sub(r"\s+", " ", s).strip()


def candidates(answer):
    ents = []
    for m in ENTITY_RE.finditer(answer):
        e = m.group(1).strip()
        words = e.split()
        while words and words[0] in IGNORE:   # "The Verge" -> "Verge"
            words = words[1:]
        e = " ".join(words)
        if e and e not in IGNORE:
            ents.append(e)
    nums = [m.group(0) for m in NUMBER_RE.finditer(answer)]
    return list(dict.fromkeys(ents)), list(dict.fromkeys(nums))


def check(term, transcript_norm):
    t = norm(term).lstrip("$").rstrip("%")
    if not t:
        return False
    if t[0].isdigit():
        # digit-bounded so "12" does not match inside "2012"
        return re.search(r"(?<![\d.])" + re.escape(t) + r"(?![\d])", transcript_norm) is not None
    return re.search(r"\b" + re.escape(t) + r"\b", transcript_norm) is not None


def cleanliness(transcript):
    lines = [l for l in transcript.splitlines() if l.strip()] or [transcript]
    if not transcript.strip():
        return 0.0, ["empty transcript"]
    n = len(lines)
    total = max(len(transcript), 1)
    f_effect = sum(1 for l in lines if EFFECT_RE.search(l)) / n
    f_short = sum(1 for l in lines if len(l.strip()) <= 2) / n
    f_repeat = sum(1 for l in lines if re.search(r"(.)\1{6,}", l)) / n
    # curly quotes and the caption music note are normal caption text, not noise
    f_weird = sum(1 for ch in transcript if ord(ch) > 127 and ch not in "’‘“”♪") / total
    score = 0.95
    score -= min(0.45, f_effect * 0.8)
    score -= min(0.35, f_short * 0.7)
    score -= min(0.25, f_repeat * 0.8)
    score -= min(0.20, f_weird * 3.0)
    score = max(0.0, min(1.0, score))
    notes = []
    if f_effect > 0.08:
        notes.append("many non-speech caption markers (%d%%)" % round(f_effect * 100))
    if f_short > 0.10:
        notes.append("many very short or empty cues (%d%%)" % round(f_short * 100))
    if f_repeat > 0.02:
        notes.append("repeated-character corruption")
    if f_weird > 0.01:
        notes.append("non-standard characters (possible encoding noise)")
    return round(score, 2), notes


def read(path):
    if path == "-":
        return sys.stdin.read()
    with open(path, encoding="utf-8") as f:
        return f.read()


def main():
    ap = argparse.ArgumentParser(description="Verify names and numbers in an answer against a transcript.")
    ap.add_argument("transcript", help="cleaned transcript (output of clean_transcript.py)")
    ap.add_argument("answer", help="answer/summary/note to check, or '-' for stdin")
    ap.add_argument("--json", action="store_true", help="machine-readable output")
    ap.add_argument("--max", type=int, default=40, help="cap on candidates listed (default 40)")
    args = ap.parse_args()

    try:
        transcript = read(args.transcript)
        answer = read(args.answer)
    except OSError as e:
        print("error: %s" % e, file=sys.stderr)
        return 2

    tn = norm(transcript)
    ents, nums = candidates(answer)
    rows = [(c, "entity", check(c, tn)) for c in ents] + [(c, "number", check(c, tn)) for c in nums]
    truncated = len(rows) > args.max
    rows = rows[: args.max]
    score, notes = cleanliness(transcript)
    unverified = [c for c, _, ok in rows if not ok]

    if args.json:
        print(json.dumps({
            "transcript_cleanliness": score,
            "cleanliness_notes": notes,
            "items": [{"term": c, "kind": k, "status": "VERIFIED" if ok else "UNVERIFIED"} for c, k, ok in rows],
            "unverified_count": len(unverified),
            "truncated": truncated,
        }, ensure_ascii=True, indent=2))
    else:
        print("Transcript cleanliness: %.2f%s" % (score, (" (" + "; ".join(notes) + ")") if notes else ""))
        print("Entities & Numbers:")
        if not rows:
            print("- (none detected)")
        for c, k, ok in rows:
            print("- %s: %s" % (c, "VERIFIED" if ok else "UNVERIFIED"))
        if truncated:
            print("- ... list capped at %d; rerun with --max" % args.max)
        print("%d of %d unverified" % (len(unverified), len(rows)))
    return 1 if unverified else 0


if __name__ == "__main__":
    sys.exit(main())
