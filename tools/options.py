#!/usr/bin/env python3
"""Compare the command line with that of the official fpcalc: output, messages and exit codes.

Fingerprints themselves may differ in a few bits, so only their presence is compared here.
"""
import re, sys
from common import CORPUS, OFFICIAL, OURS, parallel, run, short

A, B = CORPUS / "small/cbr.mp3", CORPUS / "small/16.flac"
CASES = [
    [A], ["-json", A], ["-plain", A], ["-raw", A], ["-raw", "-signed", A], ["-json", "-raw", A], [A, B], ["--", A],
    ["-length", 20, A], ["-t", 7.5, A], ["-length", 0.5, B], ["-length", 0, "-plain", B],
    ["-chunk", 10, B], ["-chunk", 10, "-overlap", B], ["-chunk", 10, "-overlap", "-json", B], ["-chunk", 13.7, "-json", "-raw", A],
    ["-chunk", 1, "-length", 5, A], ["-chunk", 20, "-overlap", "-plain", "-length", 0, A],
    *[["-algorithm", n, B] for n in range(7)],
    ["-channels", 0, B], ["-length", -3, B], ["-bogus", B], ["-rate"], [], [CORPUS / "missing.mp3"], [A, CORPUS / "missing.mp3"],
    ["-ignore-errors", A],
]


def outline(result):
    """The output with fingerprints replaced by whether they are signed."""
    text = re.sub(r"(-?\d+,){3,}-?\d+", lambda m: "ITEMS" + ("-" if "-" in m[0] else ""), result.out)
    return result.code, re.sub(r"[\w-]{20,}", "TEXT", text), result.err


bad = 0
for case, a, b in parallel(lambda c: (c, run(OFFICIAL, *c), run(OURS, *c)), CASES):
    if outline(a) != outline(b):
        bad += 1
        print("DIFFERENT:", *[short(x) if "/" in str(x) else x for x in case])
        print("  fpcalc:", outline(a), "\n  ours:  ", outline(b))
print(f"{len(CASES) - bad} of {len(CASES)} command lines behave the same")
sys.exit(bool(bad))
