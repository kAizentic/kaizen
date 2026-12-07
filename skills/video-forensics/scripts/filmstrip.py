#!/usr/bin/env python3
"""Video ID -> keyframe filmstrip montages, WITHOUT ffmpeg.

YouTube serves storyboard sprite sheets (the scrubber thumbnails). yt-dlp grabs
them as an mhtml bundle of webp grids. Two gotchas this script exists to handle
(each cost a debugging round to learn -- see references/pipeline-gotchas.md):

  1. The stdlib `email` module CORRUPTS the binary webp payloads (newline
     translation drops bytes). We MUST parse the MIME boundaries byte-exact.
  2. Pillow's webp demuxer chokes on these VP8 grids ("failed to read next
     frame") even though the header decodes. OpenCV decodes them fine.

Output: part1.png, part2.png ... temporal montages (~5 grid-sheets each) ready
for a native-vision read.

Usage:
  python filmstrip.py <video_id> <out_dir>
Requires yt-dlp on PATH (or YTDLP env) and opencv-python(-headless).
"""
import subprocess, sys, os, re, glob, shutil
import numpy as np
import cv2

YTDLP = os.environ.get("YTDLP") or shutil.which("yt-dlp") or "yt-dlp"

def download_board(vid, out_dir):
    dest = os.path.join(out_dir, "board.%(ext)s")
    subprocess.run([YTDLP, "-f", "sb0", "-o", dest,
                    f"https://www.youtube.com/watch?v={vid}"],
                   capture_output=True, text=True)
    hits = glob.glob(os.path.join(out_dir, "board.*"))
    if not hits:
        sys.exit("no storyboard downloaded (sb0 unavailable?)")
    return hits[0]

def extract_byte_exact(path, out_dir):
    """Manual MIME split so binary webp bytes survive intact."""
    raw = open(path, "rb").read()
    m = re.search(rb'boundary="?([^"\r\n]+)"?', raw)
    if not m:
        sys.exit("no MIME boundary in mhtml")
    boundary = m.group(1)
    sheets = []
    for i, part in enumerate(raw.split(b"--" + boundary)):
        head, _, body = part.partition(b"\r\n\r\n")
        if b"image/" not in head[:400] or not body:
            continue
        if body.endswith(b"\r\n"):           # strip exactly the ONE MIME separator CRLF,
            body = body[:-2]                 # not greedily (payload may itself end in CR/LF)
        if len(body) < 500:
            continue
        p = os.path.join(out_dir, f"raw_{len(sheets):02d}.webp")
        open(p, "wb").write(body)
        sheets.append(p)
    if not sheets:
        sys.exit("no image parts extracted")
    return sheets

def montage(sheets, out_dir):
    imgs = [cv2.imread(s, cv2.IMREAD_COLOR) for s in sheets]
    imgs = [i for i in imgs if i is not None]
    if not imgs:
        sys.exit("cv2 decoded 0 sheets (webp codec missing in this cv2 build?)")
    half = (len(imgs) + 1) // 2
    groups = [imgs[:half], imgs[half:]] if len(imgs) > 5 else [imgs]
    outs = []
    for idx, g in enumerate(groups, 1):
        if not g:
            continue
        g = [cv2.resize(i, (720, 405)) for i in g]
        out = os.path.join(out_dir, f"part{idx}.png")
        cv2.imwrite(out, cv2.vconcat(g))
        outs.append(out)
    return len(imgs), outs

def main():
    if len(sys.argv) != 3:
        sys.exit("usage: filmstrip.py <video_id> <out_dir>")
    vid, out_dir = sys.argv[1], sys.argv[2]
    os.makedirs(out_dir, exist_ok=True)
    board = download_board(vid, out_dir)
    sheets = extract_byte_exact(board, out_dir)
    n, outs = montage(sheets, out_dir)
    print(f"sheets: {len(sheets)}  decoded: {n}  montages: {outs}")

if __name__ == "__main__":
    main()
