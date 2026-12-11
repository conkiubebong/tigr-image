# tigr-image

Decode PNG images.

## Capabilities

- Decode indexed and grayscale PNGs at 1, 2, 4 or 8 bits, plus 8-bit grayscale-alpha, RGB and RGBA. Both non-interlaced and Adam7 images are supported.
- Reconstruct all five scanline filters, expand palettes and `tRNS`, and return row-major 8-bit channels plus RGBA pixel accessors.
- Validate chunk CRCs, zlib Adler-32 and reconstructed scanline sizes. Choose an explicit pixel cap with `decode_png_bounded`.

Distribution `tigr-image` exposes `png_decoder`. It uses `tigr-checksums` and `tigr-deflate` with `tigr-bytesutil` as a transitive dependency. The interpreter and native builds are tested on Windows x64 and glibc Linux x64. Adam7, packed samples, transparency, bounded decoding, and zlib trailer validation are source previews using `tigr-deflate` with `inflate_bytes` (verified at `5eec543`).

## Install

Use these commands for the published v0.1.6.

Run from the consumer project's directory.

```sh
daomai install tigr-bytesutil-0.1.5
daomai install tigr-checksums-0.1.5
daomai install tigr-deflate-0.1.5
daomai install tigr-image
```

You can also pass the ZIP URL from the [latest release](https://github.com/conkiubebong/tigr-image/releases/latest) to `daomai install`.

## Import

Save as `app.tg` and run `daomai run app.tg` after installation. The example decodes an embedded 1×1 RGBA image and checks its channels without any fixture file.

```tigr
from hexcodec import hex_to_bytes
from png_decoder import PngImage, decode_png

raw = hex_to_bytes("89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c48900000010494441547801010500faff00ff00008004810180192f85b00000000049454e44ae426082")
img: PngImage = decode_png(raw)
assert img.error == 0
assert img.width == 1 and img.height == 1
assert img.pixel_r(0, 0) == 255 and img.pixel_a(0, 0) == 128
```

The distribution exposes `png_decoder.tg` as `png_decoder`. Use `decode_png_file(path)` when the image is on disk.

## Decode with a pixel budget

```tigr
from hexcodec import hex_to_bytes
from png_decoder import decode_png_bounded

raw = hex_to_bytes("89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c48900000010494441547801010500faff00ff00008004810180192f85b00000000049454e44ae426082")
img = decode_png_bounded(raw, 1)
assert img.error == 0 and img.pixel_a(0, 0) == 128
assert decode_png_bounded(raw, 0).error != 0
```

## Decode indexed transparency

```tigr
from hexcodec import hex_to_bytes
from png_decoder import decode_png_bounded

packed = hex_to_bytes("89504e470d0a1a0a0000000d4948445200000002000000010103000000ceecedc900000006504c5445ff00000000ff6ca1fd8e0000000174524e53600d54b93e0000000a49444154789c63700000004200412937f4ef0000000049454e44ae426082")
img = decode_png_bounded(packed, 2)
assert img.error == 0 and img.bpp == 4
assert img.pixel_r(0, 0) == 255 and img.pixel_a(0, 0) == 96
assert img.pixel_b(1, 0) == 255 and img.pixel_a(1, 0) == 255
```

## Test

Run `python tests/reference_png.py REFERENCE.txt` with Pillow to generate the comparison corpus and `fixtures/tiny4x4.png` beside the output file. Check out the dependencies alongside this repo before building the runner.

```sh
daomai build tests/verify_tiny.tg --path . --path ../tigr-bytesutil --path ../tigr-bytesutil/bytes_utils/exports --path ../tigr-checksums --path ../tigr-checksums/checksums/exports --path ../tigr-deflate --release -o module-test
./module-test
```

On Windows use `module-test.exe` for the output and executable. Build `tests/png_modes.tg` with the same paths and run it with the path to `REFERENCE.txt` for the full source-preview fixture.

## Metadata and license

[update.json](update.json) records the release ZIP, SHA-256, public imports and dependencies.

[LICENSE-APACHE](LICENSE-APACHE), [LICENSE-MIT](LICENSE-MIT)
## API reference

Import the following API from `png_decoder`. Pixel accessor coordinates start at zero.

| Function | Purpose |
| --- | --- |
| `PngImage` | Holds `width`, `height`, `bpp` (bytes per pixel), `error` and row-major 8-bit `pixels`. Check `error == 0` before accessing pixels. |
| `decode_png(raw)` | Decode PNG bytes. Malformed PNG or DEFLATE sets `error` and returns empty geometry. |
| `decode_png_bounded(raw, max_pixels)` | Decode PNG bytes when width × height fits the caller's pixel cap. |
| `decode_png_file(path)` | Read a PNG file through Tigr `fs` and decode it. |
| `PngImage.pixel_r(x, y)` | Read red, or grayscale intensity in a grayscale image. |
| `PngImage.pixel_g(x, y)` | Read green or grayscale intensity. |
| `PngImage.pixel_b(x, y)` | Read blue or grayscale intensity. |
| `PngImage.pixel_a(x, y)` | Read alpha in RGBA or grayscale-alpha, including expanded transparency. Return 255 for images with no alpha channel. |
| `paeth_predictor(a, b, c)` | Apply the PNG Paeth scanline predictor. |
| `unfilter_into(img, filtered, width, height, bpp)` | Reconstruct scanlines for PNG filter types 0–4. |
| `crc32_range(data, start, count)` | Compute CRC-32 over a complete byte range. |
| `read_u32be(data, i)` | Read four bytes in big-endian order from byte offset `i`. |
| `code4(b0, b1, b2, b3)`, `chunk_type_code(data, pos)` | Pack four chunk type bytes into a comparable code, directly or from a byte offset. |
| `iabs(v)` | Return the integer absolute value used by the Paeth predictor. |
| `channels_for_colortype(ct)` | Map a supported PNG color type to its encoded channel count or return zero. |


## Decoder scope

Grayscale is expanded to 8-bit luminance, and palette indices expand to RGB or RGBA. A valid `tRNS` chunk adds an alpha channel, with 255 for palette entries beyond its alpha table. Samples are returned without color correction. 16-bit samples, APNG animation, streaming and encoding remain outside this scope. See the [W3C PNG specification](https://www.w3.org/TR/png-3/).

## Module map

See [MODULE_MAP.md](MODULE_MAP.md) for source ownership, public API signatures and import/dependency edges.

