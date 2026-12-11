# tigr-image

Decode and encode PNG and decode animated PNG in Tigr.

## Capabilities

- Decode indexed and grayscale PNGs at 1, 2, 4 or 8 bits, plus 8- and 16-bit grayscale-alpha, RGB and RGBA, and 16-bit grayscale. Both non-interlaced and Adam7 images are supported.
- Reconstruct all five scanline filters, expand palettes and `tRNS`, and return row-major channels plus RGBA pixel accessors. Preserve 16-bit samples as big-endian byte pairs.
- Encode all standard PNG color types and depths from integer samples. Emit optional Adam7 interlace, palettes and keyed transparency. Choose stored blocks or adaptive filters and Tigr DEFLATE compression.
- Decode APNG into display-order straight-alpha RGBA canvases, retaining frame delays and the play count. Handle both participating and separate default images.
- Validate chunk CRCs, zlib Adler-32 and reconstructed scanline sizes. Choose an explicit pixel cap with `decode_png_bounded`.

Distribution `tigr-image` exposes `png_decoder`. It uses `tigr-checksums` and `tigr-deflate` with `tigr-bytesutil` as a transitive dependency. The interpreter and native builds are tested on Windows x64 and glibc Linux x64. `png_encoder` and `png_animation` are source-preview imports. It requires `tigr-deflate` with `deflate_encoder` (verified at `c47da47`). For decoding, Adam7, packed samples, 16-bit channels, transparency, bounded decoding, and zlib trailer validation are source previews using `tigr-deflate` with `inflate_bytes` (verified at `5eec543`).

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

## Decode 16-bit samples

```tigr
from hexcodec import hex_to_bytes
from png_decoder import decode_png

raw = hex_to_bytes("89504e470d0a1a0a0000000d4948445200000001000000011004000001928be0d700000001494441547876e684e6000000004944415435af061e0000000a494441549c636060086e0400012cab15679e000000024944415400d58a429be10000000049454e44ae426082")
img = decode_png(raw)
assert img.error == 0 and img.sample_depth == 16 and img.bpp == 4
assert img.pixel_a(0, 0) == 0x5381
assert img.pixels == [0, 0, 0x53, 0x81]
```

## Encode a PNG

For a source checkout, make both `png_encoder.tg` and `png_decoder.tg` available to the build. The following example writes an interlaced 2×1 RGBA image.

```tigr
from png_encoder import encode_png_compressed
from png_decoder import decode_png
import fs

pixels: list[int] = [255, 0, 0, 128, 0, 0, 255, 255]
png: list[int] = encode_png_compressed(2, 1, 6, 8, pixels, [], [], True)
fs.write_bytes("example.png", png)
assert decode_png(png).pixels == pixels
```

`encode_png(width, height, color, depth, samples, palette=[], transparency=[], adam7=False)` returns PNG bytes or raises `ValueError` for invalid input. It consumes one integer per sample or index, including values through 65535 for depth 16. For indexed images, `palette` contains consecutive RGB byte triplets and `transparency` contains optional alpha bytes. For grayscale or RGB, `transparency` identifies one transparent sample or color. Grayscale-alpha and RGBA take alpha from `samples`.

`encode_png` uses filter None and stored DEFLATE blocks. `encode_png_compressed` accepts the same arguments. It selects a filter per scanline by the sum of residual magnitudes and buffers the filtered raster for fixed-Huffman DEFLATE compression with a stored fallback. Both generate a single zlib stream across the image's IDAT chunks.

## Decode an animation

Save this example as `app.tg` next to `included.png` from `python tests/reference_apng.py TEST_DIR`, with `png_animation.tg` and `png_decoder.tg` available on the import path.

```tigr
import fs
from png_animation import decode_apng

raw: list[int] = fs.read_bytes("included.png")
animation = decode_apng(raw, 48)
assert animation.width == 4 and animation.height == 3
assert animation.plays == 3 and len(animation.frames) == 4
assert animation.frames[0].delay_num == 1 and animation.frames[0].delay_den == 5
assert animation.frames[0].pixels[0] == 170
```

`decode_apng(raw, max_output_pixels)` raises `ValueError` for invalid input or if canvas width × height × frame count exceeds the budget. The result contains `width`, `height`, `sample_depth` (8 or 16), `plays` (zero means indefinite) and `frames`. Each frame holds four integer samples per canvas pixel and an exact delay fraction in seconds. Blending rounds encoded samples to the nearest integer. A separate static fallback is excluded from the animation. The API buffers all displayed frames.

## Test

Run `python tests/reference_png.py REFERENCE.txt` with Pillow to generate the comparison corpus and `fixtures/tiny4x4.png` beside the output file. Run `go run tests/png16_reference.go REFERENCE.txt` to verify all 14 valid PNG16 vectors against Go's `image/png`. Check out the dependencies alongside this repo before building the runner.

```sh
daomai build tests/verify_tiny.tg --path . --path ../tigr-bytesutil --path ../tigr-bytesutil/bytes_utils/exports --path ../tigr-checksums --path ../tigr-checksums/checksums/exports --path ../tigr-deflate --release -o module-test
./module-test
```

Generate encoder cases with `python tests/encode_fixture.py INPUTS.txt`. Build `tests/png_encode.tg` with the same paths and run it from an empty test directory with the absolute path to `INPUTS.txt`. Then run `python tests/encode_fixture.py INPUTS.txt --verify PNG_DIR ORACLE.txt` to check the chunk and zlib structure, and `go run tests/png16_reference.go ORACLE.txt 70` to check pixel values with Go.

Generate the APNG corpus using `python tests/reference_apng.py TEST_DIR`. Build `tests/apng_cases.tg` with the same paths and run it with `TEST_DIR/reference.txt`. Run `python tests/reference_apng.py TEST_DIR --ffmpeg PATH_TO_FFMPEG` for the independent canvas comparison. FFmpeg uses an equivalent transparent initial frame for the separate-default vector and the rational reference covers 16-bit OVER.

On Windows use `module-test.exe` for the output and executable. Build `tests/png_modes.tg` with the same paths and run it with the path to `REFERENCE.txt` for the full source-preview fixture.

## Metadata and license

[update.json](update.json) records the release ZIP, SHA-256, public imports and dependencies.

[LICENSE-APACHE](LICENSE-APACHE), [LICENSE-MIT](LICENSE-MIT)
## API reference

Import the following API from `png_decoder`. Pixel accessor coordinates start at zero.

| Function | Purpose |
| --- | --- |
| `PngImage` | Holds `width`, `height`, `bpp` (bytes per pixel), `sample_depth` (8 or 16 on success), `error` and row-major `pixels`. Check `error == 0` before accessing pixels. |
| `decode_png(raw)` | Decode PNG bytes. Malformed PNG or DEFLATE sets `error` and returns empty geometry. |
| `decode_png_bounded(raw, max_pixels)` | Decode PNG bytes when width × height fits the caller's pixel cap. |
| `decode_png_file(path)` | Read a PNG file through Tigr `fs` and decode it. |
| `PngImage.pixel_r(x, y)` | Read red, or grayscale intensity in a grayscale image. |
| `PngImage.pixel_g(x, y)` | Read green or grayscale intensity. |
| `PngImage.pixel_b(x, y)` | Read blue or grayscale intensity. |
| `PngImage.pixel_a(x, y)` | Read alpha in RGBA or grayscale-alpha, including expanded transparency. Return 255 for opaque 8-bit formats or 65535 for opaque 16-bit formats. |
| `paeth_predictor(a, b, c)` | Apply the PNG Paeth scanline predictor. |
| `unfilter_into(img, filtered, width, height, bpp)` | Reconstruct scanlines for PNG filter types 0–4. |
| `crc32_range(data, start, count)` | Compute CRC-32 over a complete byte range. |
| `read_u32be(data, i)` | Read four bytes in big-endian order from byte offset `i`. |
| `code4(b0, b1, b2, b3)`, `chunk_type_code(data, pos)` | Pack four chunk type bytes into a comparable code, directly or from a byte offset. |
| `iabs(v)` | Return the integer absolute value used by the Paeth predictor. |
| `channels_for_colortype(ct)` | Map a supported PNG color type to its encoded channel count or return zero. |


## Decoder scope

Packed grayscale expands to 8-bit luminance, and palette indices expand to 8-bit RGB or RGBA. Each 16-bit channel occupies two bytes in big-endian order in `pixels`. Accessors return samples in `0..255` or `0..65535` according to `sample_depth`. A valid `tRNS` chunk adds an alpha channel and matches the complete grayscale or RGB key at the source depth. Palette entries beyond its alpha table receive 255. Samples are returned without color correction. APNG encoding, streaming and color management remain outside this scope. See the [W3C PNG specification](https://www.w3.org/TR/png-3/).

## Module map

See [MODULE_MAP.md](MODULE_MAP.md) for source ownership, public API signatures and import/dependency edges.

