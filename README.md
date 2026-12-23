# Bloodprint

[Chromaprint](https://github.com/acoustid/chromaprint) rewritten in [Blood](https://blood-lang.org): audio
fingerprints for [AcoustID](https://acoustid.org), and a drop-in replacement for `fpcalc`.

```sh
$ fpcalc -json song.mp3
{"duration": 191.01, "fingerprint": "AQADtE0SKYoSpQlS0cSJn9CSB316pE8slAxOTPHRLsfJ4Qlb..."}
```

## Speed

Fingerprinting one track (the first 120 seconds, `fpcalc`'s default), compared with the official
`fpcalc` 1.6.2 binary on a Ryzen 9 9955HX. Median wall time per file, averaged over the files:

| Format | Files | Bloodprint | fpcalc 1.6.2 | |
|---|---|---|---|---|
| MP3, 320 kbit/s | 10 | 16.6 ms | 87.7 ms | 5.3× |
| MP3, VBR | 5 | 13.8 ms | 75.8 ms | 5.5× |
| FLAC | 13 | 32.5 ms | 96.1 ms | 3.0× |
| AAC, 192 kbit/s | 7 | 23.2 ms | 59.0 ms | 2.5× |
| AAC, 256 kbit/s | 6 | 23.0 ms | 63.7 ms | 2.8× |
| Ogg Vorbis | 15 | 22.4 ms | 60.2 ms | 2.7× |
| Already decoded, 11025 Hz mono | 1 | 3.9 ms | 8.3 ms | 2.1× |

`fpcalc` spends nine tenths of its time decoding audio, most of which the fingerprint then ignores: it only
looks at frequencies up to 3520 Hz, in mono. Bloodprint's decoders produce just that.

- **MP3**: Huffman decoding stops at the last useful line of each granule, 6 of 32 subbands are
  transformed, channels are mixed before the transforms, and the side channel of mid/side frames is skipped.
  At 44.1 kHz the filter bank and the resampler are merged into one filter that goes from subbands straight to
  11025 Hz (`src/mp3_direct.blood`).
- **AAC and Vorbis**: every coefficient has to be unpacked to find the next one, but only those below 3800 Hz are
  used. The inverse MDCT computes every fourth output sample (at 44.1 kHz), which leaves a transform a quarter of
  the size, and does eight blocks at a time (`src/mdct.blood`).
- **FLAC**: the side channel of mid/side frames is skipped by scanning for the next frame.
- **Fingerprint**: eight frames at a time go through the FFT, one per SIMD lane.

Other formats go through a helper (see below) and take as long as the helper does.

| | Bloodprint | fpcalc 1.6.2 |
|---|---|---|
| Binary, Linux x86-64 | 1.4 MB, needs glibc | 5.4 MB, static |
| Binary, Linux arm64 | 1.4 MB, needs glibc | 2.8 MB |
| Memory it allocates | 0.7 to 1.2 MB | 1.5 to 5 MB |
| Peak resident memory | 4 to 26 MB | 4 to 9 MB |

The peak can be higher because the input file is mapped into memory instead of read through a buffer. Those pages belong
to the system's file cache, which can take them back at any time.

## Accuracy

Fingerprints are equivalent to those of `fpcalc`, but not always bit for bit: skipping the parts of the audio that
fingerprints ignore changes the rounding. Official releases differ from each other too. Compared with `fpcalc` 1.6.0
over 67 files (25 MP3, 13 FLAC, 15 Ogg Vorbis, 14 AAC), with about 30,000 fingerprint bits each:

| | Identical fingerprints | Differing bits | Worst file | Different durations |
|---|---|---|---|---|
| fpcalc 1.6.2 | 67 of 67 | 0 | 0 | 0 |
| fpcalc 1.5.1 | 60 of 67 | 0.0007% | 0.020% | 17 |
| **Bloodprint** | 42 of 67 | 0.0031% | 0.023% | 0 |
| fpcalc 1.4.3 | 41 of 67 | 0.0035% | 0.020% | 17 |

HE-AAC differs more, by about 0.04%: only its core, which holds the lower half of the spectrum, is decoded.

AcoustID does not mind: for the eight recordings that differed most from `fpcalc` 1.6.2, it found the same tracks, with
scores that changed by 0.0002 at most.

So do not expect equal strings from two versions; compare fingerprints by their differing bits. For scale,
Chromaprint's own matcher accepts items that differ in up to 10 of 32 bits.

## Tests

`blood test` covers 86 of the 111 unit tests in Chromaprint's repository, with upstream's expected values. The other 25
test code that has no counterpart here (helpers of the standard library, null pointers, configurable filters that
nothing configures, and chroma interpolation and resampling, which no algorithm uses). Further tests check the
decoders, the command line, and that damage is reported and does no harm. Two need `ffmpeg` and pass without testing anything if it is missing.

## Differences from fpcalc

- MP3, FLAC (up to 24 bits), AAC (LC and HE-AAC, in MP4/M4A or raw ADTS), Ogg Vorbis and WAV are decoded natively, in
  mono or stereo. **Everything else** needs a helper: the original `fpcalc`, if the environment variable
  `FPCALC_FALLBACK` holds its path, or else `ffmpeg` from `PATH`. That includes Opus, ALAC, WMA and surround sound, and
  the rare kinds of files that the native decoders decline: HE-AAC v2 and mono HE-AAC, AAC Main and xHE-AAC, fragmented
  MP4, several songs joined into one Ogg file, and Vorbis from before 2002 (floor type 0).
- Damaged frames are skipped, and the fingerprint covers the whole file. `fpcalc` stops at the first one. Both then
  print an error and exit with 3, or with 0 if `-ignore-errors` is given. Damage that only touches parts of the audio
  that fingerprints ignore can go unnoticed, and what follows the end of an intact FLAC or MP3 file (tags, padding) is
  not an error here.
- The durations of raw AAC files, and of VBR MP3s without a Xing header, are counted, not estimated.
- `-version` reports 1.6.2, the version it is compatible with, followed by its own.

## Build

Needs Blood 0.0.20 and Clang 16 or newer (`apt install clang`).

```sh
blood test
blood build -o fpcalc
```

The result needs glibc 2.34 and, on x86-64, a CPU with AVX2 (2013 or later). Set `BLOOD_CPU=generic` to build for
older ones, and for a Raspberry Pi 4 or older:

```sh
BLOOD_CPU=generic blood build --target linux-arm64 -o fpcalc
```

## Development

The scripts in `tools` compare builds with the official `fpcalc` 1.6.2. They need Python 3.10 and `ffmpeg`, and read
`dist/fpcalc-linux-x64` (or `-arm64`), so build with `-o` that path.

| | |
|---|---|
| `fetch.py [--music]` | Gets the official `fpcalc` and makes test files; with `--music`, also the recordings used for the numbers above |
| `compare.py` | Fingerprints, durations and exit codes |
| `options.py` | The command line |
| `damage.py` | Exit codes for damaged files |
| `fuzz.py` | Looks for crashes and hangs |
| `bench.py`, `memory.py` | Time and memory; run nothing else meanwhile |
| `acoustid.py` | Whether AcoustID finds the same recordings. Uses their free service sparingly; not for CI |

CI runs the tests and all but the last two rows on x86-64 and arm64.

## Library

```blood
let f = bloodprint.Fingerprinter.new(.Test2, 44100, 2)?
f.feed(samples)      // interleaved 16-bit samples, split however you like
f.finish()
let text = bloodprint.base64_encode(f.compressed()?)
```

`find_matches` locates what two fingerprints have in common (unlike upstream's matcher, it does not join matches across a
stretch that differs), `hash` condenses one into 32 bits, and `compress`
and `decompress` convert between items and the compact encoding. Chromaprint's C API is not provided.

[LGPL 2.1](LICENSE) or later, like Chromaprint. [NOTICE.md](NOTICE.md) says which parts come from where.
