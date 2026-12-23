#!/usr/bin/env python3
"""Damage files in various ways and compare exit codes with the official fpcalc: damage.py [ROUNDS]

Prints how often each pair of codes occurs. Some damage goes unnoticed, and what follows an intact file is no error here;
see the README. Fails for errors that fpcalc does not report, and for crashes.
"""
import collections, random, sys, tempfile
from pathlib import Path
from common import CORPUS, OFFICIAL, OURS, parallel, run

FILES = ["cbr.mp3", "16.flac", "192k.m4a", "adts.aac", "q6.ogg", "16.wav"]


def cut(d, r): del d[r.randrange(len(d) // 3, len(d)):]
def flip(d, r):
    for _ in range(3): d[r.randrange(len(d) // 5, len(d))] ^= 1 << r.randrange(8)
def noise(d, r): at = r.randrange(len(d) // 5, len(d) - 300); d[at:at + 200] = r.randbytes(200)
def zeros(d, r): at = r.randrange(len(d) // 5, len(d) - 5000); d[at:at + 4000] = bytes(4000)
def gap(d, r): at = r.randrange(len(d) // 5, len(d) - 5000); del d[at:at + 3000]
def tag(d, r): d += b"TAG" + bytes(125)
def junk(d, r): d += r.randbytes(r.randrange(1, 3000))


def attempt(job):
    folder, name, damage, seed = job
    data = bytearray((CORPUS / "small" / name).read_bytes())
    damage(data, random.Random(f"{seed}{name}"))
    path = Path(folder) / f"{damage.__name__}{seed}_{name}"
    path.write_bytes(data)
    codes = run(OFFICIAL, path).code, run(OURS, path, native_only=True).code
    path.unlink()
    return name, damage.__name__, codes


rounds = int(sys.argv[1]) if len(sys.argv) > 1 else 20
seen = collections.defaultdict(collections.Counter)
with tempfile.TemporaryDirectory() as folder:
    jobs = [(folder, f, d, seed) for f in FILES for d in (cut, flip, noise, zeros, gap, tag, junk) for seed in range(rounds)]
    for name, damage, codes in parallel(attempt, jobs):
        seen[name, damage][codes] += 1
bad = 0
for (name, damage), counts in seen.items():
    print(f"{name:9} {damage:6}", "  ".join(f"fpcalc {a} ours {b}: {n}" for (a, b), n in sorted(counts.items())))
    # A cut can remove so little of the last frame that fpcalc does not mind.
    bad += sum(n for (a, b), n in counts.items() if b not in (0, 1, 2, 3) or (a == 0 and b != 0 and damage != "cut"))
sys.exit(bool(bad))
