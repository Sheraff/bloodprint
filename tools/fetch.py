#!/usr/bin/env python3
"""Get what the other tools need, into corpus/ (which git ignores).

fetch.py          the official fpcalc 1.6.2, and short files in many formats, made with ffmpeg
fetch.py --music  also 44 freely licensed recordings from the Internet Archive (600 MB), and AAC versions of them
"""
import hashlib, io, os, subprocess, sys, tarfile, time, urllib.parse, urllib.request
from common import ARCH, CORPUS, OFFICIAL, ROOT, parallel

RELEASE = "https://github.com/acoustid/chromaprint/releases/download/v1.6.2/chromaprint-fpcalc-1.6.2-linux-%s.tar.gz"
ARCHIVES = {
    "x64": ("x86_64", "c968ad4a0821592a79b158fb2e1f46cbe0a22a0a1dbc0743c67d68e75d15d2bb"),
    "arm64": ("arm64", "3aa1498126ed272d805bc9d081c77965c9e1e1a0891bb112c13b56ef2ad47bad"),
}
SMALL = {
    "cbr.mp3": "-c:a libmp3lame -b:a 320k", "vbr.mp3": "-c:a libmp3lame -q:a 2", "mono.mp3": "-c:a libmp3lame -ac 1 -b:a 64k",
    "48000.mp3": "-c:a libmp3lame -ar 48000 -b:a 192k", "22050.mp3": "-c:a libmp3lame -ar 22050 -b:a 64k",
    "8000.mp3": "-c:a libmp3lame -ar 8000 -b:a 16k", "no_header.mp3": "-c:a libmp3lame -b:a 128k -write_xing 0",
    "16.flac": "", "24.flac": "-sample_fmt s32", "mono.flac": "-ac 1", "48000.flac": "-ar 48000",
    "192k.m4a": "-c:a aac -b:a 192k -movflags +faststart", "mono.m4a": "-c:a aac -ac 1 -b:a 96k -movflags +faststart",
    "48000.m4a": "-c:a aac -ar 48000 -b:a 128k -movflags +faststart", "adts.aac": "-c:a aac -b:a 128k",
    "q6.ogg": "-c:a libvorbis -q:a 6", "mono.ogg": "-c:a libvorbis -ac 1 -q:a 3", "8000.ogg": "-c:a libvorbis -ar 8000",
    "16.wav": "", "24.wav": "-c:a pcm_s24le", "float.wav": "-c:a pcm_f32le",
    # These are left to ffmpeg.
    "opus.opus": "-c:a libopus -ar 48000 -b:a 128k", "alac.m4a": "-c:a alac -movflags +faststart", "tta.tta": "-c:a tta",
    "wavpack.wv": "-c:a wavpack", "wma.wma": "-c:a wmav2", "surround.ac3": "-c:a ac3 -ac 6",
}


def download(url):
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible)"})
    with urllib.request.urlopen(request, timeout=300) as r:
        return r.read()


def encode(source, target, options):
    if not target.exists():
        command = ["ffmpeg", "-v", "error", "-y", *source, "-map_metadata", "-1", "-vn", *options.split(), str(target)]
        if subprocess.run(command).returncode != 0:
            target.unlink(missing_ok=True)
            sys.exit(f"ffmpeg could not make {target.name}")


def official():
    if os.path.exists(OFFICIAL):
        return
    name, digest = ARCHIVES[ARCH]
    data = download(RELEASE % name)
    if hashlib.sha256(data).hexdigest() != digest:
        sys.exit("The archive with fpcalc is not the one that was expected.")
    with tarfile.open(fileobj=io.BytesIO(data)) as archive:
        member = next(m for m in archive if m.name.endswith("/fpcalc"))
        with open(OFFICIAL, "wb") as f:
            f.write(archive.extractfile(member).read())
    os.chmod(OFFICIAL, 0o755)


def small():
    folder = CORPUS / "small"
    folder.mkdir(exist_ok=True)
    # Two seconds of music, repeated; the sweep keeps the repetitions from being alike.
    raw = ["-f", "s16le", "-ar", "44100", "-ac", "2", "-stream_loop", "14", "-i", str(ROOT / "tests/data/test_stereo_44100.raw"),
           "-f", "lavfi", "-i", "aevalsrc='0.1*sin(2*PI*(200+40*t)*t)':s=44100:d=30",
           "-filter_complex", "[0][1]amix=2:duration=shortest:normalize=0", "-ar", "44100"]
    for _ in parallel(lambda x: encode(raw, folder / x[0], x[1]), SMALL.items()):
        pass


def music():
    folder = CORPUS / "music"
    folder.mkdir(exist_ok=True)
    for url in (ROOT / "tools/music.txt").read_text().split():
        target = folder / urllib.parse.unquote(url.rsplit("/", 1)[1])
        if not target.exists():
            print(target.name, flush=True)
            target.write_bytes(download(url))
            time.sleep(1)
    made = [(["-i", str(f)], f.with_suffix(".m4a"), "-c:a aac -b:a 192k") for f in sorted(folder.glob("*.flac"))]
    for _ in parallel(lambda x: encode(*x), made):
        pass


CORPUS.mkdir(exist_ok=True)
official()
small()
if "--music" in sys.argv:
    music()
