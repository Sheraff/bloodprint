"""What the tools share: where things are, and running a fingerprinter."""
import os, platform, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CORPUS = ROOT / "corpus"
ARCH = "arm64" if platform.machine() in ("aarch64", "arm64") else "x64"
# Set these to compare other builds.
OURS = os.environ.get("FPCALC", str(ROOT / "dist" / f"fpcalc-linux-{ARCH}"))
OFFICIAL = os.environ.get("FPCALC_OFFICIAL", str(CORPUS / "fpcalc-1.6.2"))
AUDIO = {".mp3", ".flac", ".ogg", ".m4a", ".aac", ".wav", ".opus", ".wma", ".tta", ".wv", ".aiff", ".ac3"}


@dataclass
class Result:
    code: int
    out: str
    err: str

    @property
    def items(self):
        """The fingerprint, if it was printed with -raw."""
        found = re.search(r"^FINGERPRINT=([\d,]+)$", self.out, re.M)
        return [int(x) for x in found[1].split(",")] if found else []

    @property
    def duration(self):
        found = re.search(r"^DURATION=(\d+)$", self.out, re.M)
        return int(found[1]) if found else None


def run(binary, *args, native_only=False, timeout=60, stdin=None):
    env = dict(os.environ, FPCALC_FALLBACK="/bin/false") if native_only else None
    p = subprocess.run([binary, *map(str, args)], capture_output=True, env=env, timeout=timeout,
                       stdin=stdin or subprocess.DEVNULL)
    return Result(p.returncode, p.stdout.decode(errors="replace"), p.stderr.decode(errors="replace"))


def differing_bits(a, b):
    """Differing bits, and all bits. Items that only one of the two has differ entirely."""
    bits = sum((x ^ y).bit_count() for x, y in zip(a, b))
    return bits + 32 * abs(len(a) - len(b)), 32 * max(len(a), len(b))


def audio_files(paths):
    """The audio files in `paths`, or in the whole corpus."""
    found = []
    for path in [Path(p) for p in paths] or [CORPUS]:
        found += [p for p in path.rglob("*") if p.suffix in AUDIO] if path.is_dir() else [path]
    if not found:
        sys.exit("No audio files; run tools/fetch.py first.")
    return sorted(found)


def parallel(work, jobs):
    with ThreadPoolExecutor(min(os.cpu_count(), 12)) as pool:
        yield from pool.map(work, jobs)


def short(path):
    path = Path(path).resolve()
    return str(path.relative_to(CORPUS)) if path.is_relative_to(CORPUS) else path.name
