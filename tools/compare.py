#!/usr/bin/env python3
"""Compare fingerprints, durations and exit codes with the official fpcalc: compare.py [FILE|FOLDER...]

Fails if exit codes differ, or a fingerprint by more than 0.2% of its bits.
"""
import collections, sys
from common import OFFICIAL, OURS, audio_files, differing_bits, parallel, run, short

LIMIT = 0.002


def compare(path):
    return path, run(OFFICIAL, "-raw", path), run(OURS, "-raw", path)


groups = collections.defaultdict(list)
problems = []
for path, a, b in parallel(compare, audio_files(sys.argv[1:])):
    bits, total = differing_bits(a.items, b.items)
    error = bits / total if total else 0.0
    groups[path.suffix].append((error, a.items == b.items, a.duration == b.duration))
    if a.code != b.code:
        problems.append(f"{short(path)}: exit code {b.code} instead of {a.code}: {b.err.strip()[-100:]}")
    elif error > LIMIT:
        problems.append(f"{short(path)}: {error:.3%} of the bits differ ({len(b.items)} items, expected {len(a.items)})")

print("format  files  identical  mean error  worst    other durations")
for name, rows in sorted(groups.items()):
    errors = [r[0] for r in rows]
    print(f"{name:6} {len(rows):6} {sum(r[1] for r in rows):10} {sum(errors) / len(rows):11.4%} {max(errors):8.4%}"
          f" {sum(not r[2] for r in rows):9}")
print("\n".join(problems))
sys.exit(bool(problems))
