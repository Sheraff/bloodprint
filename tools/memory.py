#!/usr/bin/env python3
"""Peak memory of this build and the official fpcalc: memory.py [FILE...]"""
import subprocess, sys
from common import OFFICIAL, OURS, audio_files, short


def peak(binary, path):
    # One file is over too soon to be measured; forty in one process are not.
    p = subprocess.Popen([binary, *[path] * 40], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    own = total = 0
    while p.poll() is None:
        try:
            with open(f"/proc/{p.pid}/smaps_rollup") as f:
                sizes = {line.split(":")[0]: int(line.split()[1]) for line in f if line.startswith(("Rss:", "Anonymous:"))}
        except (OSError, ValueError, IndexError):
            continue
        own = max(own, sizes.get("Anonymous", 0))
        total = max(total, sizes.get("Rss", 0))
    return own / 1024, total / 1024


print("own memory / with mapped files, MB")
for path in audio_files(sys.argv[1:]):
    (a, b), (c, d) = peak(OURS, path), peak(OFFICIAL, path)
    print(f"{short(path)[:40]:40} ours {a:4.1f} / {b:4.1f}   fpcalc {c:4.1f} / {d:4.1f}")
