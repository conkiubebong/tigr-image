# Platforms and testing

## Platforms

[update.json](../../update.json) lists Windows x64 and Linux x64 as verified targets of the release. The [conformance workflow](../../.github/workflows/gif.yml) is set up to cross-build the GIF, TIFF and PNG encoder test programs for Windows, Linux, macOS (x64 and arm64) and Android (arm64 and armv7), and to run them on Windows, Linux and both macOS hosts. It does not run them on Android.

Use a compiler with native ARM buffer operations on ARM hosts.

## Running the tests

Run from the repository root with the dependency checkouts next to it. `P` holds the search paths:

```sh
P="--path . --path ../tigr-deflate --path ../tigr-checksums --path ../tigr-checksums/checksums --path ../tigr-bytesutil --path ../tigr-bytesutil/bytes_utils/exports"
```

On Windows add `.exe` to the program names.

### GIF and TIFF

The checks need Python with Pillow, NumPy, tifffile and imagecodecs. Add `--ffmpeg /path/to/ffmpeg` to compare with FFmpeg too.

```sh
daomai build tests/gif_driver.tg --release --strict $P -o gif-test
daomai build tests/gif_encode_driver.tg --release --strict $P -o gif-encode-test
daomai build tests/tiff_driver.tg --release --strict $P -o tiff-test
python3 tests/check_gif.py ./gif-test
python3 tests/check_gif_encode.py ./gif-encode-test ./gif-test
python3 tests/check_tiff.py ./tiff-test
```

### PNG encoder

The last step uses Go as a second decoder.

```sh
daomai build tests/png_encode.tg --release $P -o png-encode-test
mkdir -p enc
python3 tests/encode_fixture.py enc/manifest.txt
(cd enc && ../png-encode-test manifest.txt)
python3 tests/encode_fixture.py enc/manifest.txt --verify enc enc/decoded.txt
go run tests/png16_reference.go enc/decoded.txt 70
```

### PNG decoder and APNG

`reference_png.py` also writes `fixtures/tiny4x4.png` next to its output, which `tests/verify_tiny.tg` reads from the working directory.

```sh
daomai build tests/png_modes.tg --release $P -o png-modes
daomai build tests/apng_cases.tg --release $P -o apng-cases
mkdir -p ref apng
python3 tests/reference_png.py ref/reference.txt
go run tests/png16_reference.go ref/reference.txt
./png-modes ref/reference.txt
python3 tests/reference_apng.py apng
python3 tests/reference_apng.py apng --ffmpeg /path/to/ffmpeg
./apng-cases apng/reference.txt
```

### PNG and Pixels round trip

This test also needs `tigr-pixels`. It uses release mode because the current DEFLATE sources use owned list temporaries.

```sh
daomai build tests/pixels_roundtrip.tg --release $P --path ../tigr-pixels -o png-roundtrip
./png-roundtrip
```
