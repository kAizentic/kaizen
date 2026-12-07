#!/usr/bin/env python3
"""Sample outlier videos in a niche and rank by replicable-craft signal.

Outlier ratio (views / subscribers) strips out distribution advantage; like/view
ratio proxies active approval (dislikes are dead since 2021). High on both =
content whose virality is reproducible, not bought with an existing audience.

Usage:
  python sample_outliers.py "funny animated clips" [--n 40] [--top 12]
      [--min-dur 0] [--max-dur 100000] [--min-views 250000]
Prints a ranked table + a machine-readable JSON block (between BEGIN_JSON/END_JSON).
Requires yt-dlp on PATH (or set YTDLP env var to its full path).
"""
import subprocess, json, sys, argparse, os, shutil

YTDLP = os.environ.get("YTDLP") or shutil.which("yt-dlp") or "yt-dlp"

def run(args):
    return subprocess.run([YTDLP, *args], capture_output=True, text=True,
                          encoding="utf-8", errors="replace")

def flat_search(query, n):
    """Fast metadata-only search: (id, views, channel, duration, title)."""
    fmt = "%(id)s|%(view_count)s|%(channel)s|%(duration)s|%(title)s"
    r = run([f"ytsearch{n}:{query}", "--flat-playlist", "--print", fmt])
    out = []
    for line in r.stdout.splitlines():
        p = line.split("|", 4)
        if len(p) != 5:
            continue
        vid, views, ch, dur, title = p
        try:
            views = int(views)
        except ValueError:
            continue
        try:
            dur = float(dur)
        except ValueError:
            dur = None
        out.append({"id": vid, "views": views, "channel": ch,
                    "duration": dur, "title": title})
    return out

def enrich(vid):
    """Per-video: subs, likes, comments, upload_date (one extra request)."""
    fmt = ("%(channel_follower_count)s|%(like_count)s|%(comment_count)s|"
           "%(upload_date)s")
    r = run(["--skip-download", "--print", fmt,
             f"https://www.youtube.com/watch?v={vid}"])
    p = (r.stdout.strip().splitlines() or [""])[0].split("|")
    def num(x):
        try: return int(x)
        except: return None
    subs = num(p[0]) if len(p) > 0 else None
    likes = num(p[1]) if len(p) > 1 else None
    comments = num(p[2]) if len(p) > 2 else None
    date = p[3] if len(p) > 3 and p[3] not in ("NA", "") else None
    return subs, likes, comments, date

def main():
    # Titles carry emoji / non-Latin chars; Windows stdout defaults to cp1252 and
    # would crash on them. Force UTF-8 (see FAILURE_LOG — found dogfooding a batch).
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser()
    ap.add_argument("query")
    ap.add_argument("--n", type=int, default=40, help="candidates per search")
    ap.add_argument("--top", type=int, default=12, help="enrich+rank this many")
    ap.add_argument("--min-dur", type=float, default=0)
    ap.add_argument("--max-dur", type=float, default=100000)
    ap.add_argument("--min-views", type=int, default=250000)
    a = ap.parse_args()

    # Two query variants widen the net; dedup by id.
    pool, seen = [], set()
    for q in (a.query, f"{a.query} short"):
        for c in flat_search(q, a.n):
            if c["id"] in seen:
                continue
            seen.add(c["id"])
            pool.append(c)

    pool = [c for c in pool
            if c["views"] >= a.min_views
            and (c["duration"] is None
                 or a.min_dur <= c["duration"] <= a.max_dur)]
    pool.sort(key=lambda c: c["views"], reverse=True)

    ranked = []
    for c in pool[: a.top]:
        subs, likes, comments, date = enrich(c["id"])
        c.update(subs=subs, likes=likes, comments=comments, date=date)
        c["outlier"] = round(c["views"] / subs, 1) if subs else None
        c["like_ratio"] = round(likes / c["views"], 4) if likes else None
        ranked.append(c)

    # Rank: primary = like/view (active approval), secondary = outlier ratio.
    ranked.sort(key=lambda c: (c["like_ratio"] or 0, c["outlier"] or 0),
                reverse=True)

    print(f"\nNiche: {a.query!r}   candidates: {len(pool)}   ranked: {len(ranked)}\n")
    print(f"{'like%':>6} {'outlier':>8} {'views':>12} {'subs':>10} {'dur':>5}  channel / title")
    for c in ranked:
        lr = f"{c['like_ratio']*100:.1f}" if c["like_ratio"] else "  ?"
        ol = f"{c['outlier']}x" if c["outlier"] else "  ?"
        print(f"{lr:>6} {ol:>8} {c['views']:>12,} "
              f"{(c['subs'] or 0):>10,} {int(c['duration'] or 0):>5}  "
              f"{c['channel']} / {c['title'][:60]}")
    print("\nBEGIN_JSON")
    print(json.dumps(ranked, ensure_ascii=False))
    print("END_JSON")

if __name__ == "__main__":
    main()
