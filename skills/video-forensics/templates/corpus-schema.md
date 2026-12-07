# Virality Corpus — schema

Lives at `knowledge/feeds/virality-corpus.md`. The durable N-video evidence base that turns single-video
hypotheses into promotable, reliable features. Append-only per teardown; the promotion tally is what the
Step-6 confirm gate reads.

## Section 1 — Teardown ledger (one row per video)
| Date | Niche | Video (link) | Views | Outlier× | Like% | Mechanic | Votes-for (features) |
|---|---|---|---|---|---|---|---|
| 2026-07-13 | funny animated clips | [birds for some reason](https://youtu.be/bp4_7T9J6Fg) | 29.5M | 9.9× | 5.8% | register-gap comedy | craft-as-share-trigger; quotable-micro-moment; audio-lever; longevity-signal; emotional-legibility |
| 2026-07-13 | funny animated clips | [Bang Bang meme](https://youtu.be/rKw0jtdMiLM) | 20.4M | 15.2× | 3.9% | parasocial character | craft-as-share-trigger; quotable-micro-moment; audio-lever; longevity-signal; emotional-legibility; collab-pooled-audience |

## Section 2 — Feature tally (promotion tracker)
At **N≥8 votes across ≥2 sub-formats** a feature graduates to Tier-2 `[corpus-supported]` = a
**production-test candidate** for the viral-clip loop (NOT `[reliable]`, NOT into concepts). `[reliable]`
(Tier 3) is earned only when the loop's live-post analytics show the feature lifts performance. Track
votes here; never graduate silently, never write `[reliable]` from this page.
| Feature | Votes | Sub-formats | Status |
|---|---|---|---|
| craft-as-share-trigger (audience comments on the animation quality itself) | 2 | 2 | `[hypothesis]` |
| quotable-micro-moment (one replayable/timestamped beat) | 2 | 2 | `[hypothesis]` |
| audio-lever (song resurrection or meme-template doing structural work) | 2 | 2 | `[hypothesis]` |
| longevity-signal in comments ("internet classic" / "here after X years") | 2 | 2 | `[hypothesis]` |
| emotional-legibility (a character to root for, even wordless) | 2 | 2 | `[hypothesis]` |
| collab-pooled-audience | 1 | 1 | `[hypothesis]` |

## Section 3 — Divergent / format-specific (do NOT promote as universal)
Features that appear in one sub-format but are contradicted or absent in another. These are the guardrail
against the n=1 overfit — kept explicitly so the loop remembers what *doesn't* generalize.
- register-gap concept comedy (birds) vs. parasocial recurring OC (Radd) — opposite engines, both viral.
- non-verbal universal (birds) vs. niche kawaii/meme-literate (Radd).
