# Failure log — video-forensics

Failures observed and the fix that hardened the skill. Append newest first.

## 2026-07-13 — sample_outliers crashed on non-cp1252 titles (found dogfooding a batch)
- **Symptom:** the ranked-table print raised `UnicodeEncodeError` on a title with emoji / non-Latin
  chars (Windows stdout is cp1252). Aborted the run mid-table. Same class as the comment-emoji crash.
- **Fix:** `sys.stdout.reconfigure(encoding="utf-8", errors="replace")` at the top of `main()`.
- **Note:** surfaced only when running real batches toward the promotion gate — the value of dogfooding.

## 2026-07-13 — greedy rstrip over-stripped binary payloads (caught by test, pre-release)
- **Symptom:** `extract_byte_exact` used `body.rstrip(b"\r\n")`, which greedily removes ALL trailing
  CR/LF bytes — corrupting any payload that legitimately ends in `\r`/`\n`. Invisible on webp (never
  ends in those bytes) but not byte-exact in general.
- **Fix:** strip exactly one trailing MIME-separator CRLF (`if body.endswith(b"\r\n"): body = body[:-2]`).
- **Guard:** `tests/test_filmstrip.py` trap blob ends in CR/LF and asserts byte-identity.

## 2026-07-13 — three tooling frictions on first live run (folded into design)
- **email module corrupts binary webp** → parse MIME byte-exact (gotcha #2).
- **Pillow webp demux fails** on VP8 storyboard grids → decode with OpenCV (gotcha #3).
- **ffmpeg absent** → not needed; storyboards replace frame extraction (gotcha #1).
All three documented in `references/pipeline-gotchas.md` so a future edit doesn't reintroduce them.
