# Pipeline gotchas — why the scripts look the way they do

Each of these cost a live debugging round on the first run (2026-07-13, funny-animated-clips POC).
They are load-bearing: a well-meaning "simplification" reintroduces the exact bug. Don't.

## 1. ffmpeg is NOT required — use storyboards
The instinct is `yt-dlp download → ffmpeg extract frames`. ffmpeg wasn't installed, and installing it
plus decoding video is heavy. YouTube already serves **storyboard sprite sheets** (`-f sb0`, the scrubber
thumbnails) — a ready-made keyframe filmstrip across the whole video, as plain images, no video decode.
Lighter, faster, key-free. This is a feature, not a workaround.

## 2. The stdlib `email` module CORRUPTS the webp payloads  *(the subtle one)*
Storyboards download as an **mhtml** MIME bundle. The obvious parse is Python's `email` /
`message_from_binary_file` + `get_payload(decode=True)`. It silently drops/alters bytes in binary parts
(newline translation on `Content-Transfer-Encoding: binary`). Symptom: the webp **header** still decodes
(you get correct dimensions) but the **pixel body** fails — off-by-one-byte file sizes vs a raw read.
Fix: split on the MIME `boundary` and take the bytes between blank-line and next boundary **verbatim**
(`rstrip(b"\r\n")` only). `filmstrip.py::extract_byte_exact` does this. The `tests/` fixture asserts the
extracted bytes are identical to a raw scan — that's the regression guard.

## 3. Pillow's webp demuxer fails on these VP8 grids
After a clean extraction, `PIL.Image.open(webp).convert("RGB")` still raises
`OSError: failed to read next frame` — Pillow routes single-frame VP8 storyboard webp through its anim
decoder, which chokes. `features.check('webp')` reports True; the header even reads (960×540). **OpenCV**
(`cv2.imread` / `cv2.imdecode`) has an independent decoder that reads them fine. So the montage step uses
cv2, not Pillow. (Installed `opencv-python-headless`; `cv2.getBuildInformation()` must show WEBP: True.)

## 4. Comment emoji crash cp1252 stdout on Windows
Printing comment text on Windows dies on `UnicodeEncodeError` (emoji → cp1252). `pull_comments.py`
writes via `sys.stdout.buffer.write(...encode('utf-8','replace'))`. Keep it.

## 5. `python` may not be on the Bash PATH
yt-dlp lives in `.../Python313/Scripts` but `python` itself isn't always on the Git-Bash PATH. Call the
interpreter by full path (`.../Python313/python.exe`) or via `py`. Not a code bug — an invocation note.

## 6. Ranking: neither signal alone is sufficient
`like%` alone favors big engaged channels (a 8.75M-sub channel at 2.2% outranks a genuine 1000× outlier);
`outlier×` alone favors tiny channels whose one hit may be a fluke or low-craft. The sampler prints
**both** and the human picks at the confirm gate. Don't collapse to a single auto-selected "winner".
