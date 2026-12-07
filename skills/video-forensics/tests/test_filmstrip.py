#!/usr/bin/env python3
"""Hermetic regression test for the two load-bearing filmstrip bugs.

No network, no copyrighted fixtures: we synthesize an mhtml with (a) a real
cv2-encoded webp and (b) a binary blob full of CR/LF bytes, then assert the
byte-exact extractor recovers both verbatim and cv2 decodes the webp.

Run:  python tests/test_filmstrip.py   (exit 0 = pass)
Guards: email-module binary corruption (gotcha #2) and webp decode (gotcha #3).
"""
import os, sys, tempfile, importlib.util
import numpy as np
import cv2

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location(
    "filmstrip", os.path.join(HERE, "..", "scripts", "filmstrip.py"))
fs = importlib.util.module_from_spec(spec); spec.loader.exec_module(fs)

def build_mhtml(parts, boundary=b"TESTBOUND"):
    out = [b"From: <test>\r\nContent-Type: multipart/related; boundary=\"%s\"\r\n\r\n" % boundary]
    for ct, body in parts:
        out.append(b"--%s\r\nContent-Type: %s\r\nContent-Transfer-Encoding: binary\r\n\r\n" % (boundary, ct))
        out.append(body)
        out.append(b"\r\n")
    out.append(b"--%s--\r\n" % boundary)
    return b"".join(out)

def main():
    # (a) a genuine webp; (b) a binary blob laced with the bytes newline-translation mangles
    img = (np.random.rand(180, 320, 3) * 255).astype("uint8")
    ok, buf = cv2.imencode(".webp", img)
    assert ok, "cv2 could not encode webp — bad opencv build"
    webp_bytes = buf.tobytes()
    trap = (bytes(range(256)) + b"\r\n\r\n\n\r" * 8) * 4   # CR/LF traps, >500B to clear the min-frame filter
    # give the trap an image/* content-type so the extractor picks it up too
    mhtml = build_mhtml([(b"image/webp", webp_bytes), (b"image/x-trap", trap)])

    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "board.mhtml"); open(p, "wb").write(mhtml)
        sheets = fs.extract_byte_exact(p, d)
        assert len(sheets) == 2, f"expected 2 image parts, got {len(sheets)}"
        got_webp = open(sheets[0], "rb").read()
        got_trap = open(sheets[1], "rb").read()
        assert got_webp == webp_bytes, "webp part not byte-identical (regression: binary corruption)"
        assert got_trap == trap, "binary trap not byte-identical (regression: newline translation)"
        dec = cv2.imread(sheets[0], cv2.IMREAD_COLOR)
        assert dec is not None and dec.shape == (180, 320, 3), "cv2 failed to decode extracted webp"

    # Informational: the email-module path is unreliable on binary (corruption is
    # data-dependent; on real storyboards it dropped bytes). Not asserted — the
    # byte-exact + decode checks above are the actual guard.
    import email
    msg = email.message_from_bytes(mhtml)
    naive = [pt.get_payload(decode=True) for pt in msg.walk()
             if pt.get_content_type().startswith("image/")]
    naive_ok = bool(naive) and naive[-1] == trap
    print("PASS: byte-exact extraction + cv2 decode verified")
    print(f"  (email-module trap byte-exact on this fixture? {naive_ok} -- unreliable in general)")

if __name__ == "__main__":
    main()
