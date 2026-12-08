# Changelog

## 2026-12-08 `52a5f4c..64a4a6b`

- Added: nine knowledge-base skills: capture, distill, project-digest, apply-insights, blogwatcher, feed-synthesis, intent-scout, wiki-lint and skill-portfolio-review. Together they keep a notes folder that files new material, links it, flags contradictions on both pages and checks itself for rot.
- Added: docs/knowledge-base.md, the folder layout these skills expect and how they fit together.
- Changed: the README covers the knowledge base, lists 22 skills, and runs 15 test suites.

## 2026-12-08 `2002858..847c763`

- Changed: the README opens with what you can do with Kaizen in plain language (research, AI news alerts, tool choices, turning talks and videos into reusable knowledge, running safely on a schedule), followed by how it's built.
- Added: a Getting started section covering skills, the tools some skills need, vault paths, hooks and the compiler.

## 2026-12-08 `3ad26fb..776fd4d`

- Changed: the README now opens with the whole system: research and intelligence skills, skills that turn sources into knowledge, and the build-and-governance toolchain.
- Added: a Skills table with one line per skill, and the two newest hook test suites under Running the tests.

## 2026-12-08 `6733291..c419675`

- **Added** `deep-research`: a staged research pipeline that turns a question into a scored, outcome-organized HTML report, with an optional positioning lens.
- **Added** `ai-pulse`: a significance-gated breaking-news scan; most runs push nothing, and an alert needs a primary source.
- **Added** a hook that stops unattended runs from changing skills.

## 2026-12-07 `b4aa982..8c85e7d`

- **Added** a read hook that flags stored claims past their shelf life, and ADR 0020 on pre-registered fix claims.
- **Added** `verify_claims.py` to transcript-pull: marks each name and number in text written from a transcript as VERIFIED or UNVERIFIED.
- **Changed** the compiler: every compiled skill now carries a self-improvement section. secure-push gains `--accept` for a single reviewed finding.
- **Fixed** several hooks to stay quiet and refuse to launch servers during unattended runs.

## 2026-12-07 `ffd828e..cd918e5`

- **Added** `video-forensics`: samples outlier videos in a niche and mines transcript, comments and a keyframe filmstrip into an evidence-tagged teardown.
- **Added** `skill-builder`: builds and audits skills from transcripts, notes or workflow descriptions.

## 2026-10-03

### Changed
- Renamed `skillanvil` → `kaizen` (repository, README title). The old URL redirects. ADR 0019 carries the addendum.

## 2026-09-23 `52f0633..bf7dbad`

### Fixed
- `compiler/compile-skills.mjs` parses again, and the transcript cleaner's effect-line regex matches `[Music]`-style lines.
- The lint walker skips generated trees, and publish-integrity refuses to pass on a tree it could not observe.

### Added
- Hooks: an overwrite guard for immutable sources, just-in-time rule delivery, and a push-lag nudge, each with tests.
- `secure-push` 2.1 (a push gate tiered by the remote's audience, a history scan, patch notes) and `update-pulse` (deterministic upstream-drift detection).

### Changed
- ADRs 0011–0017 are marked deferred and never built; ADR 0018 records its resolution.
