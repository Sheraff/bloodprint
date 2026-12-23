#!/usr/bin/env python3
"""Feed broken files to the native decoders: fuzz.py [SECONDS] [SEED]

Files that crash or hang are kept in corpus/crashes. There are two kinds of damage: random changes anywhere, and extreme
numbers in headers, which random changes hardly ever produce.
"""
import collections, os, random, subprocess, sys, tempfile, time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from common import CORPUS, OURS, ROOT, run

NATIVE = {".mp3", ".flac", ".ogg", ".m4a", ".aac", ".wav"}
EXTREMES = [0, 1, 2, 0x7F, 0x80, 0xFF, 0x7FFFFFFF, 0x80000000, 0xFFFFFFF0, 0xFFFFFFFF, 1 << 40, (1 << 63) - 1, 1 << 63, (1 << 64) - 1]
WORKERS = min(os.cpu_count(), 16)


def seeds():
    files = [*(ROOT / "tests/data").iterdir(), *(CORPUS / "small").glob("*")]
    return [(f.name, f.read_bytes()[:90000]) for f in sorted(files) if f.suffix in NATIVE]


def change(d, r):
    kind = r.randrange(6)
    for _ in range(r.choice((1, 3, 30, 400))):
        if len(d) < 200: return
        at = r.randrange(len(d)) if r.random() < 0.6 else r.randrange(min(len(d), 4000))
        match kind:
            case 0: d[at] ^= 1 << r.randrange(8)
            case 1: d[at] = r.choice((0, 255, r.randrange(256)))
            case 2: del d[at:at + r.randrange(1, 60)]
            case 3: d[at:at] = r.randbytes(r.randrange(1, 40))
            case 4: d[at:at + 16] = b"\xff" * 16
            case 5: d[at:at + 32] = bytes(32)
    if r.random() < 0.2: del d[r.randrange(len(d)):]


def exaggerate(d, r):
    starts = [0]
    for mark in (b"moov", b"OggS"):
        at = d.find(mark)
        while at >= 0:
            starts.append(at)
            at = d.find(mark, at + 1)
    for _ in range(r.choice((1, 1, 1, 2, 3))):
        size = r.choice((1, 2, 4, 4, 8, 8))
        at = min(r.choice(starts) + r.randrange(r.choice((30, 300, 1500))), len(d) - size)
        value = r.choice(EXTREMES) & ((1 << 8 * size) - 1)
        d[at:at + size] = value.to_bytes(size, r.choice(("big", "little")))


def work(job):
    seed, folder, until = job
    r = random.Random(seed)
    files = seeds()
    path = Path(folder) / str(seed)
    codes = collections.Counter()
    while time.time() < until:
        name, data = r.choice(files)
        data = bytearray(data)
        r.choice((change, change, exaggerate))(data, r)
        path.write_bytes(data)
        try:
            code = run(OURS, "-plain", "-length", r.choice((0, 120)), path, native_only=True, timeout=10).code
        except subprocess.TimeoutExpired:
            code = "hang"
        codes[code] += 1
        # The fallback, /bin/false, returns 1.
        if code not in (0, 1, 2, 3):
            (CORPUS / "crashes").mkdir(exist_ok=True)
            (CORPUS / "crashes" / f"{code}_{seed}_{sum(codes.values())}_{name}").write_bytes(data)
    return codes


if __name__ == "__main__":
    seconds = float(sys.argv[1]) if len(sys.argv) > 1 else 20
    first = int(sys.argv[2]) if len(sys.argv) > 2 else int(time.time())
    total = collections.Counter()
    memory = "/dev/shm" if os.access("/dev/shm", os.W_OK) else None
    with tempfile.TemporaryDirectory(dir=memory) as folder, ProcessPoolExecutor(WORKERS) as pool:
        for codes in pool.map(work, [(first + i, folder, time.time() + seconds) for i in range(WORKERS)]):
            total += codes
    bad = sum(n for code, n in total.items() if code not in (0, 1, 2, 3))
    print(f"seed {first}: {sum(total.values())} files, exit codes {dict(total)}, {bad} crashes or hangs")
    sys.exit(bool(bad))
