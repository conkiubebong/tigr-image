# tigr-image

Decode PNG images.

## Install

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

## Test

The `tests/verify_tiny.tg` runner expects a `fixtures/tiny4x4.png` RGBA image relative to its working directory. Supply that fixture and check out the dependencies alongside this repo before building the runner.

```sh
daomai build tests/verify_tiny.tg --path . --path ../tigr-bytesutil --path ../tigr-bytesutil/bytes_utils/exports --path ../tigr-checksums --path ../tigr-checksums/checksums/exports --path ../tigr-deflate --release -o module-test
./module-test
```

On Windows use `module-test.exe` for the output and executable. Verified native hosts: windows-x64, linux-x64.

## Metadata and license

[update.json](update.json) records the release ZIP, SHA-256, public imports and dependencies.

[LICENSE-APACHE](LICENSE-APACHE), [LICENSE-MIT](LICENSE-MIT)
## API reference

Import the following API from `png_decoder`. Pixel accessor coordinates start at zero.

| Function | Purpose |
| --- | --- |
| `PngImage` | Holds `width`, `height`, `bpp` (bytes per pixel), `error` and row-major `pixels`. Check `error == 0` before accessing pixels. |
| `decode_png(raw)` | Decode PNG bytes. Detected invalid headers or chunks set `error`; corrupt DEFLATE can raise `ValueError`. |
| `decode_png_file(path)` | Read a PNG file through Tigr `fs` and decode it. |
| `PngImage.pixel_r(x, y)` | Read red, or grayscale intensity in a grayscale image. |
| `PngImage.pixel_g(x, y)` | Read green in an RGB or RGBA image. |
| `PngImage.pixel_b(x, y)` | Read blue in an RGB or RGBA image. |
| `PngImage.pixel_a(x, y)` | Read alpha in RGBA or grayscale-alpha. Return 255 for images with no alpha channel. |
| `paeth_predictor(a, b, c)` | Apply the PNG Paeth scanline predictor. |
| `unfilter_into(img, filtered, width, height, bpp)` | Reconstruct scanlines for PNG filter types 0–4. |
| `crc32_range(data, start, count)` | Compute CRC-32 over a complete byte range. |
| `read_u32be(data, i)` | Read four bytes in big-endian order from byte offset `i`. |
| `code4(b0, b1, b2, b3)`, `chunk_type_code(data, pos)` | Pack four chunk type bytes into a comparable code, directly or from a byte offset. |
| `iabs(v)` | Return the integer absolute value used by the Paeth predictor. |
| `channels_for_colortype(ct)` | Map a supported PNG color type to its channel count or return zero. |


## Decoder scope

The decoder handles non-interlaced 8-bit grayscale, grayscale-alpha, RGB and RGBA. It checks chunk CRCs. The zlib Adler-32 trailer and interlace flag are unchecked. Supply known inputs with bounded dimensions and expansion. Palette PNG, APNG, streaming and PNG encoding are outside the supported scope.

## Module map

See [MODULE_MAP.md](MODULE_MAP.md) for source ownership, public API signatures and import/dependency edges.

