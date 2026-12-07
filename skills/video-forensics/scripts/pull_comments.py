#!/usr/bin/env python3
"""Pull top-sorted comments for a video and print the most-liked ones.

Top comments are the crowd-sourced answer to "why did people like this" -- the
recurring phrases, the injokes, the emotional projections. yt-dlp fetches them
via the comment API (no key); this prints the top-level ones ranked by likes,
UTF-8 safe (emoji in comments otherwise crash cp1252 stdout on Windows).

Usage:
  python pull_comments.py <video_id> <out_dir> [--max 80] [--show 25]
Writes c.info.json into out_dir; prints "[likes] text" lines to stdout.
"""
import subprocess, json, sys, os, argparse, glob, shutil

YTDLP = os.environ.get("YTDLP") or shutil.which("yt-dlp") or "yt-dlp"

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("vid")
    ap.add_argument("out_dir")
    ap.add_argument("--max", type=int, default=80)
    ap.add_argument("--show", type=int, default=25)
    a = ap.parse_args()
    os.makedirs(a.out_dir, exist_ok=True)

    subprocess.run([
        YTDLP, "--skip-download", "--write-comments",
        "--extractor-args",
        f"youtube:comment_sort=top;max_comments={a.max},{a.max},0,0",
        "-o", os.path.join(a.out_dir, "c.%(ext)s"),
        f"https://www.youtube.com/watch?v={a.vid}",
    ], capture_output=True, text=True)

    hits = glob.glob(os.path.join(a.out_dir, "c*.info.json"))
    if not hits:
        sys.exit("no comment json written")
    j = json.load(open(hits[0], encoding="utf-8"))
    cs = [c for c in j.get("comments", [])
          if c.get("parent") in ("root", None)]
    cs.sort(key=lambda c: c.get("like_count") or 0, reverse=True)

    lines = []
    for c in cs[: a.show]:
        t = " ".join((c.get("text") or "").split())
        lines.append(f"[{c.get('like_count')}] {t[:200]}")
    sys.stdout.buffer.write(("\n".join(lines) + "\n").encode("utf-8", "replace"))

if __name__ == "__main__":
    main()
