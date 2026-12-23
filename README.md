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
| MP3, 320 kbit/s | 10 | 17.5 ms | 86.1 ms | 4.9× |
| MP3, VBR | 5 | 14.9 ms | 74.2 ms | 5.0× |
| FLAC | 13 | 34.7 ms | 94.6 ms | 2.7× |
| Ogg, via the original `fpcalc` | 1 | 63 ms | 63 ms | 1× |
| Ogg, via `ffmpeg` | 3 | 111 ms | 66 ms | 0.6× |

`fpcalc` spends nine tenths of its time decoding audio, most of which the fingerprint then ignores: it only
looks at frequencies up to 3520 Hz, in mono. Bloodprint's decoders produce just that.

- **MP3**: Huffman decoding stops at the last useful line of each granule, 6 of 32 subbands are
  transformed, channels are mixed before the transforms, and the side channel of mid/side frames is skipped.
  At 44.1 kHz the filter bank and the resampler are merged into one filter that goes from subbands straight to
  11025 Hz (`src/mp3_direct.blood`).
- **FLAC**: the side channel of mid/side frames is skipped by scanning for the next frame.
- **Fingerprint**: eight frames at a time go through the FFT, one per SIMD lane.

Only decoding by these native decoders is faster. Formats that go through a helper take as long as the helper does.

| | Bloodprint | fpcalc 1.6.2 |
|---|---|---|
| Binary, Linux x86-64 | 0.95 MB, needs glibc | 5.4 MB, static |
| Binary, Linux arm64 | 0.92 MB, needs glibc | 2.8 MB |
| Memory it allocates | 0.7 MB | 1.5 to 2 MB |
| Peak resident memory | 5 to 26 MB | 5 to 6 MB |

The peak is higher because the input file is mapped into memory instead of read through a buffer. Those pages belong
to the system's file cache, which can take them back at any time.

## Accuracy

Fingerprints are equivalent to those of `fpcalc`, but not always bit for bit: skipping the parts of the audio that
fingerprints ignore changes the rounding. Official releases differ from each other too. Compared with `fpcalc` 1.6.0
over 38 MP3 and FLAC files, with about 30,000 fingerprint bits each:

| | Identical fingerprints | Differing bits | Worst file | Different durations |
|---|---|---|---|---|
| fpcalc 1.6.2 | 38 of 38 | 0 | 0 | 0 |
| fpcalc 1.5.1 | 31 of 38 | 0.0013% | 0.020% | 17 |
| **Bloodprint** | 27 of 38 | 0.0024% | 0.023% | 0 |
| fpcalc 1.4.3 | 12 of 38 | 0.0062% | 0.020% | 17 |

16 Ogg and M4A files, decoded by `ffmpeg`, gave identical fingerprints.

So do not expect equal strings from two versions; compare fingerprints by their differing bits. For scale,
Chromaprint's own matcher accepts items that differ in up to 10 of 32 bits.

## Tests

`blood test` covers 86 of the 111 unit tests in Chromaprint's repository, with upstream's expected values. The other 25
test code that has no counterpart here (helpers of the standard library, null pointers, configurable filters that
nothing configures, and chroma interpolation and resampling, which no algorithm uses). Further tests check the MP3 and
FLAC decoders, the command line, and that corrupt files do no harm. One needs `ffmpeg` and is skipped without it.

## Differences from fpcalc

- MP3, FLAC (up to 24 bits, mono or stereo) and WAV are decoded natively. **Other formats** need a helper: the
  original `fpcalc`, if the environment variable `FPCALC_FALLBACK` holds its path, or else `ffmpeg` from `PATH`.
- Damaged MP3 and FLAC frames are skipped. `fpcalc` stops at the first one with an error.
- The duration of a VBR MP3 without a Xing header is counted, not estimated.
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

## Library

```blood
let f = bloodprint.Fingerprinter.new(.Test2, 44100, 2)?
f.feed(samples)      // interleaved 16-bit samples, split however you like
f.finish()
let text = bloodprint.base64_encode(f.compressed()?)
```

`find_matches` locates what two fingerprints have in common, `hash` condenses one into 32 bits, and `compress`
and `decompress` convert between items and the compact encoding. Chromaprint's C API is not provided.

[LGPL 2.1 or later](LICENSE.md), like Chromaprint.
