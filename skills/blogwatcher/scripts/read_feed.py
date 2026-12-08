#!/usr/bin/env python3
"""Deterministic RSS/Atom/RDF feed reader for the blogwatcher skill.

Fetches one or more feed URLs and emits parsed entries as JSON on stdout.
No LLM anywhere in the read path: the bytes are decompressed, the XML is
parsed, and the fields come out exactly as the publisher wrote them.

This exists because routing feed reads through WebFetch's summarizer model
repeatedly returned items OLDER than the feed's own marker, framed as if
they were new (see knowledge/feeds/blogwatch.md run notes, 2026-07-23 onward).
A parser cannot make that mistake.

Usage:
    py read_feed.py <feed_url> [<feed_url> ...] [--max-items N] [--timeout S]

Output: JSON array, one object per feed, in the order given.
    [{"feed_url", "ok", "status", "format", "count", "error", "items": [
        {"title", "link", "published", "guid", "excerpt", "position"}]}]

`published` is ISO 8601 UTC, or null when the feed carries no usable date.
Item order always mirrors the feed document, so list-position markers still
work on dateless feeds. Output is pure ASCII (JSON \\u escapes) so it survives
a Windows console.
"""

import argparse
import email.utils
import gzip
import io
import json
import re
import sys
import urllib.error
import urllib.request
import zlib
from datetime import datetime, timezone
from html import unescape
from xml.etree import ElementTree

# A real browser UA: several feeds (notably Substack-hosted ones) 403 the
# default python-urllib agent.
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

TAG_RE = re.compile(r"<[^>]+>")
WS_RE = re.compile(r"\s+")
EXCERPT_CHARS = 400


def localname(tag):
    """Strip the XML namespace: '{http://www.w3.org/2005/Atom}entry' -> 'entry'."""
    return tag.rsplit("}", 1)[-1] if "}" in tag else tag


def child_text(element, *names):
    """First non-empty text among direct children matching any local name."""
    for name in names:
        for child in element:
            if localname(child.tag) == name:
                text = "".join(child.itertext()).strip()
                if text:
                    return text
    return None


def parse_date(raw):
    """Normalize RFC 822 (RSS) or ISO 8601 (Atom) to ISO 8601 UTC, else None."""
    if not raw:
        return None
    raw = raw.strip()

    # Atom / W3CDTF: 2026-07-31T23:59:44Z
    try:
        iso = raw.replace("Z", "+00:00").replace("z", "+00:00")
        parsed = datetime.fromisoformat(iso)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc).isoformat()
    except ValueError:
        pass

    # RSS / RFC 822: Mon, 31 Jul 2026 14:30:32 +0000
    try:
        parsed = email.utils.parsedate_to_datetime(raw)
        if parsed is None:
            return None
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc).isoformat()
    except (TypeError, ValueError):
        return None


def clean_excerpt(raw):
    """Strip markup and entities, collapse whitespace, trim to a thin clip."""
    if not raw:
        return None
    text = WS_RE.sub(" ", unescape(TAG_RE.sub(" ", raw))).strip()
    if not text:
        return None
    if len(text) > EXCERPT_CHARS:
        text = text[:EXCERPT_CHARS].rsplit(" ", 1)[0] + "..."
    return text


def extract_link(entry, feed_format):
    """Atom puts the URL in link/@href; RSS puts it in link's text."""
    if feed_format == "atom":
        fallback = None
        for child in entry:
            if localname(child.tag) != "link":
                continue
            href = child.get("href")
            if not href:
                continue
            rel = child.get("rel", "alternate")
            if rel == "alternate":
                return href
            if fallback is None:
                fallback = href
        if fallback:
            return fallback
    link = child_text(entry, "link")
    if link:
        return link
    # Some RSS feeds only carry a permalink guid.
    for child in entry:
        if localname(child.tag) == "guid" and child.get("isPermaLink") != "false":
            text = (child.text or "").strip()
            if text.startswith("http"):
                return text
    return None


def fetch(url, timeout):
    """GET the URL, decompressing gzip/deflate explicitly (urllib will not)."""
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "application/atom+xml, application/rss+xml, application/xml;q=0.9, */*;q=0.8",
            "Accept-Encoding": "gzip, deflate",
        },
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        raw = response.read()
        encoding = (response.headers.get("Content-Encoding") or "").lower()
        status = response.status
    if "gzip" in encoding:
        raw = gzip.GzipFile(fileobj=io.BytesIO(raw)).read()
    elif "deflate" in encoding:
        try:
            raw = zlib.decompress(raw)
        except zlib.error:
            raw = zlib.decompress(raw, -zlib.MAX_WBITS)
    return raw, status


def find_entries(root):
    """Return (format, [entry elements]) for RSS 2.0, Atom, or RSS 1.0/RDF."""
    root_name = localname(root.tag)

    if root_name == "feed":
        return "atom", [e for e in root.iter() if localname(e.tag) == "entry"]

    if root_name == "rss":
        return "rss", [e for e in root.iter() if localname(e.tag) == "item"]

    if root_name == "RDF":
        return "rdf", [e for e in root.iter() if localname(e.tag) == "item"]

    # Unrecognized root: try both shapes before giving up.
    entries = [e for e in root.iter() if localname(e.tag) == "entry"]
    if entries:
        return "atom", entries
    return "rss", [e for e in root.iter() if localname(e.tag) == "item"]


def read_feed(url, max_items, timeout):
    result = {
        "feed_url": url,
        "ok": False,
        "status": None,
        "format": None,
        "count": 0,
        "error": None,
        "items": [],
    }

    try:
        raw, status = fetch(url, timeout)
        result["status"] = status
    except urllib.error.HTTPError as exc:
        result["status"] = exc.code
        result["error"] = "HTTP {}: {}".format(exc.code, exc.reason)
        return result
    except Exception as exc:  # noqa: BLE001 - report any transport failure verbatim
        result["error"] = "{}: {}".format(type(exc).__name__, exc)
        return result

    if not raw.strip():
        result["error"] = "empty response body"
        return result

    try:
        root = ElementTree.fromstring(raw)
    except ElementTree.ParseError as exc:
        preview = raw[:120].decode("utf-8", "replace")
        result["error"] = "XML parse failed ({}); first bytes: {!r}".format(exc, preview)
        return result

    feed_format, entries = find_entries(root)
    result["format"] = feed_format

    for position, entry in enumerate(entries[:max_items]):
        raw_date = child_text(entry, "published", "updated", "pubDate", "date")
        result["items"].append(
            {
                "title": child_text(entry, "title") or "(untitled)",
                "link": extract_link(entry, feed_format),
                "published": parse_date(raw_date),
                "published_raw": raw_date,
                "guid": child_text(entry, "guid", "id"),
                "excerpt": clean_excerpt(
                    child_text(entry, "summary", "description", "content", "encoded")
                ),
                "position": position,
            }
        )

    result["count"] = len(result["items"])
    result["ok"] = True
    return result


def main():
    parser = argparse.ArgumentParser(
        description="Fetch and parse RSS/Atom/RDF feeds deterministically."
    )
    parser.add_argument("urls", nargs="+", help="One or more feed URLs.")
    parser.add_argument(
        "--max-items", type=int, default=40, help="Max entries per feed (default 40)."
    )
    parser.add_argument(
        "--timeout", type=float, default=20.0, help="Per-feed timeout in seconds."
    )
    args = parser.parse_args()

    results = [read_feed(url, args.max_items, args.timeout) for url in args.urls]

    # ensure_ascii keeps the output safe for a Windows console.
    sys.stdout.write(json.dumps(results, indent=2, ensure_ascii=True))
    sys.stdout.write("\n")

    return 0 if any(r["ok"] for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())
