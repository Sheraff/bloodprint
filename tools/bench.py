#!/usr/bin/env python3
"""Time fingerprinting: bench.py [-s SECONDS] [-b BINARY]... [FILE|FOLDER...]

Compares this build with the official fpcalc, or the given binaries with the first. They take turns, so that whatever else
the computer does affects all of them. Run nothing else meanwhile. Times include starting the process.
"""
import argparse, collections, statistics, subprocess, time
from common import OFFICIAL, OURS, audio_files

parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
parser.add_argument("-s", "--seconds", type=float, default=60)
parser.add_argument("-b", "--binary", action="append")
parser.add_argument("paths", nargs="*")
options = parser.parse_args()
binaries = options.binary or [OFFICIAL, OURS]
files = audio_files(options.paths)

times = collections.defaultdict(list)
end = time.time() + options.seconds
rounds = 0
while rounds < 3 or time.time() < end:
    for f in files:
        for i in range(len(binaries)):
            b = binaries[(i + rounds) % len(binaries)]
            start = time.perf_counter()
            subprocess.run([b, f], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            times[b, f].append(time.perf_counter() - start)
    rounds += 1

groups = collections.defaultdict(list)
for f in files:
    groups[f.suffix].append(f)
print(f"{rounds} rounds; mean over the files of the median, in ms")
for i, b in enumerate(binaries):
    print(f"  {chr(65 + i)} = {b}")
for name, members in sorted(groups.items()):
    means = [1000 * statistics.mean(statistics.median(times[b, f]) for f in members) for b in binaries]
    print(f"{name:6} {len(members):3} files " + "  ".join(f"{chr(65 + i)} {m:6.1f} ({means[0] / m:4.2f}x)" for i, m in enumerate(means)))
