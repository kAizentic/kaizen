---
id: video-forensics
name: video-forensics
provenance: authored
slug: video-forensics
description: Reverse-engineer why videos in a niche you specify get liked. Samples outlier videos (high views relative to subscriber count, to isolate replicable craft over distribution), then mines transcript, top comments, likes/views, and a keyframe filmstrip into an evidence-tagged "why liked" teardown per video. A single teardown is a hypothesis; recurring across many videos only makes a feature a "production-test candidate" (still observational) — "reliable" is earned later from the viral-clip loop's live-post analytics, never from this corpus. Builds a virality corpus feeding the content loop — the YouTube-content counterpart to motion-forensics. Use when the user says "tear down viral videos in <niche>", "why do these videos go viral", "video forensics", "find outlier videos to learn from", or wants the vault to learn what makes content in a niche get liked.
version: 1.1.0
category: Research
status: active
hitl_gate: confirm
tags: [video, youtube, virality, teardown, forensics, content, faceless, yt-dlp, outliers, comments]
inputs:
  - a niche/topic string (e.g. "funny animated clips"), or a specific video URL to tear down directly
  - optional duration/min-views filters for sampling
outputs:
  - a ranked outlier candidate table (views÷subs + like/view)
  - one evidence-tagged "why liked" teardown note per chosen video (+ saved filmstrip)
  - appended entries in the rolling virality corpus; on confirm, corpus-supported features graduate to *production-test candidates* handed to the viral-clip loop (NOT to concepts — "reliable" is earned downstream from live analytics)
tools: [Bash, Read, Write, cli:yt-dlp, cli:python]
triggers:
  - video forensics
  - tear down viral videos in
  - why do these videos go viral
  - find outlier videos to learn from
  - why is this video liked
dependencies: []
composes_with: [transcript-pull, capture, distill, motion-forensics]
aliases: [viral-teardown, why-liked]
owner: the operator
last_updated: 2026-07-13
---

# Video Forensics — why videos in a niche get liked

The temporal, YouTube-content counterpart to `motion-forensics` (which tears down website scroll
motion). Given a **niche**, it finds videos that beat their own distribution and reverse-engineers the
*replicable* reason they were liked, so the answer can feed generation instead of dying as a one-off.

**Core discipline (non-negotiable): three confidence tiers, and this skill only reaches the second.**
A feature earns trust in stages — never skip a tier:
- **Tier 1 `[hypothesis]`** — one teardown. A confident post-hoc story, unfalsifiable (survivorship, n=1).
- **Tier 2 `[corpus-supported]`** — recurs across **N≥8** teardowns spanning ≥2 sub-formats. Still only
  *observational*: the features are mined from videos that were **already** liked, so it's survivorship
  at the feature level too. Output of clearing this gate = a **production-test candidate** — a feature
  worth *generating against and testing live*. **NOT reliable.** This is the ceiling of what this skill
  can assert.
- **Tier 3 `[reliable]`** — our **own** generated post using the feature beats baseline in **live
  analytics** (the viral-clip loop's Review stage / Post-for-Me metrics). Only Tier 3 is causal, and only
  Tier 3 enters `short-form-video-virality` as a generation-trusted feature. That gate is owned by the
  generation+analytics loop, **downstream of this skill** — video-forensics never writes `[reliable]`.

This is `confidence-flagged-capture` applied to content: trust at the edge, verify to stakes, and let
the *consuming* stage (here, live analytics) be what promotes — not the observing stage.

## Why outliers, not trending
Trending selects on distribution and creator size (the one lever you can't copy — the "distribution"
moat in `three-ai-moats`). Sampling **outliers** — views ÷ subscribers — strips that out, leaving the
content as the cause. Cross with **like/view ratio** (active approval; dislikes are dead since 2021,
so this is the real "liked" proxy, typical ~2–4%). Neither signal alone is enough: like% favors big
engaged channels, outlier ratio favors tiny channels that may be flukes. Show both, let the human pick.

## Prerequisites (verified on this machine)
- `yt-dlp` on PATH (2025.12+). No API key for search / captions / comments / storyboards.
- Python with **opencv-python(-headless)** for webp decode. **ffmpeg is NOT needed** — storyboards
  replace frame extraction. Run scripts with the full python path if `python` isn't on the Bash PATH.

## Workflow

### Step 1 — Sample outliers for the niche  *(skip if the user gave a specific URL)*
```bash
python scripts/sample_outliers.py "<niche>" --top 12 [--min-dur 0 --max-dur 90 --min-views 250000]
```
Prints a ranked table (like% · outlier× · views · subs · dur · channel/title) + a JSON block.
Use duration filters to scope to short-form when that's the target.

### Step 2 — Human picks the specimens *(confirm gate — sampling side)*
Present the ranked table and **let the user choose 1–3 videos** to tear down. Recommend picks that are
high on *both* signals and, ideally, cover different sub-formats (contrast makes the corpus honest —
see the birds-vs-Radd example, which nearly contradict each other). Do not auto-pick silently.

### Step 3 — Pull the evidence (per chosen video)
```bash
python scripts/filmstrip.py    <video_id> <scratch>/<slug>      # storyboard -> montages (no ffmpeg)
python scripts/pull_comments.py <video_id> <scratch>/<slug> --show 25
```
Captions/transcript: reuse `transcript-pull` (`yt-dlp --write-auto-subs --sub-lang en …`). Many clips
are **non-verbal** — record "no captions exist" as a finding (non-verbal = no language barrier = wider
shareable audience), don't treat it as a failure.

### Step 4 — Read the filmstrip (native vision)
`Read` each `partN.png` and narrate the visual arc: the hook beat, the escalation, the payoff/turn, the
end-card. Name the *mechanic* (register-gap comedy, parasocial character, meme-template, etc.).

### Step 5 — Synthesize the teardown note
Write one note per video from `templates/teardown-note.md`: stats, visual arc, and a **why-liked**
section where every claim is `[confirmed]` (echoed in comments), `[hypothesis]` (your read, not yet
corroborated), or `[from-comments]`. Score observed technique against the existing hooks / Triangle-of-
Yaps rubric in `short-form-video-virality` rather than re-deriving one. Append a one-line entry to the
rolling corpus (`templates/corpus-schema.md`). Save the filmstrip alongside the note.

### Step 6 — Graduate to production-test candidate  *(confirm gate — the consequential act)*
When a feature clears the corpus gate (default **N≥8** teardowns spanning ≥2 sub-formats) it graduates
from `[hypothesis]` to **`[corpus-supported]` = a production-test candidate**, staged in the corpus for
the viral-clip loop to try. **It does NOT enter `short-form-video-virality` and is NOT `[reliable]`.**
**Never graduate silently** — present the candidate + its supporting teardowns and get explicit approval.
This is the `hitl_gate: confirm`. This skill stops here; it hands candidates *out*, it never writes
`[reliable]` *in*.

### Step 7 — (downstream, not this skill) Tier-3 promotion from live analytics
A production-test candidate becomes `[reliable]` **only** after the viral-clip loop generates content
using it, publishes, and the **live post analytics** (watch-time, sends/reach, retention vs. a baseline)
show it lifts performance. That promotion is owned by the generation+analytics loop's Review stage — the
"R" in the three-Rs of `short-form-video-virality` — and is where a feature finally earns a place in the
concept page. Recorded here only so the handoff is explicit; video-forensics does not perform it.

## Vault placement
- Per-video teardowns + filmstrips → `output/video-forensics/<niche>/<date>/`.
- Rolling **virality corpus** → `knowledge/feeds/virality-corpus.md` (the N-video evidence base + the
  `[corpus-supported]` production-test candidates) per `templates/corpus-schema.md`.
- *short form video virality* receives features **only** once the viral-clip loop's live
  analytics graduate them to `[reliable]` (Tier 3) — never straight from this skill's corpus gate.

## Hard rules (safety + honesty contract)
- **Read-only, public data only.** Search, captions, public comments, public storyboards. Never log in,
  submit, or scrape private/members data. Respect that comments are people — mine themes, don't dox.
- **Don't re-host copyrighted frames.** Storyboards/filmstrips are for *your* analysis in the output
  folder; describe the imagery in the note, don't republish the assets.
- **Never fabricate the "why."** No comment support = `[hypothesis]`, never `[confirmed]`. A single
  video never yields a `[reliable]` feature — that's a hard gate, not a guideline.
- **Correlation ≠ cause.** Say so in every teardown; the corpus, not the clip, is the evidence.

## Pipeline gotchas (encode — each cost a debugging round)
See `references/pipeline-gotchas.md`. The load-bearing two: the stdlib `email` module **corrupts** the
binary webp storyboard payloads (parse the MIME byte-exact — `filmstrip.py` does), and Pillow's webp
demuxer fails on these VP8 grids (decode with OpenCV). Both are handled in the scripts; the reference
explains why so a future edit doesn't "simplify" them back into the bugs.

## Escalation (optional)
`sample_outliers.py` is the key-free default. For breakout-*before-saturation* detection, the vetted
toolchain's **vidIQ** (via MCP) is the upgrade — compose, don't replace (see the vetted-stack notes in
`short-form-video-virality`).

---
**Cost Class: Heavy** — scripts (`sample_outliers`, `filmstrip`, `pull_comments`), references, templates,
example, and a regression test. Reference files load only when a workflow step needs them.
