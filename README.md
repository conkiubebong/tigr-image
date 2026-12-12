# Tigr Image

Read and write PNG and GIF images and decode TIFF pages in pure Tigr. The source package decodes PNG and APNG, exposes 8-bit and 16-bit PNG channels, and encodes static PNG with optional Adam7 interlacing and DEFLATE compression.

## Published decoder

Install the v0.1.6 decoder with its pinned dependencies.

```sh
daomai install tigr-bytesutil-0.1.5 tigr-checksums-0.1.5 tigr-deflate-0.1.5 tigr-image-0.1.6
```

Import it with `from png_decoder import PngImage, decode_png_file`. The release manifest lists Windows x64 and Linux x64 as verified targets.

## Source package

Add this checkout, Tigr Deflate, Tigr Checksums, and Tigr Bytesutil to the module search path. The source lookup also needs `tigr-bytesutil/bytes_utils/exports` for the hex compatibility module.

```python
from image import decode_png_file
from image.png_encoder import encode_png

photo = decode_png_file("photo.png")
print(photo.width, photo.height, photo.error)

rgba: list[int] = [255, 0, 0, 255]
palette: list[int] = []
transparency: list[int] = []
encoded = encode_png(1, 1, 6, 8, rgba, palette, transparency, False)
```

### API

- `image.decode_png(raw)` and `image.decode_png_file(path)` decode PNG bytes or a local file into `PngImage`. Check `error == 0` before accessing pixels.
- `image.probe_png(raw)` validates the PNG signature and IHDR and returns a `PngInfo` header. It reports width, height, bit depth, color type, encoded channel count and interlace mode. An invalid header raises `ValueError`.
- `image.decode_png_bounded(raw, max_pixels)` accepts a per-image pixel budget. Invalid or oversized data returns empty geometry with a nonzero error.
- `PngImage` exposes `width`, `height`, `bpp`, `sample_depth`, `error` and `pixels`, plus `pixel_r`, `pixel_g`, `pixel_b` and `pixel_a` for valid coordinates.
- `image.png_encoder.encode_png(width, height, color, depth, samples, palette, transparency, adam7)` encodes static PNG using stored blocks. `encode_png_compressed` accepts the same arguments and uses row filters and compressed DEFLATE. Invalid arguments raise `ValueError`.
- `image.png_animation.decode_apng(raw, max_pixels)` decodes animation canvases, frame delays and repeat count with a budget over all decoded canvases.

Color type values are 0 for grayscale, 2 for RGB, 3 for palette, 4 for grayscale with alpha, and 6 for RGBA.

### GIF decoding

The dependency-free GIF source module is available as `image.gif` in this checkout. The published v0.1.6 ZIP contains the PNG decoder.

```python
import fs
from image.gif import GifDecoder

data: list[int] = fs.read_bytes("animation.gif")
decoder: GifDecoder = GifDecoder(data, 16777216)
rgba: bytearray = bytearray(decoder.info.width * decoder.info.height * 4)
while decoder.read_frame(data, rgba):
    print(decoder.delay_cs)
```

- `probe_gif(data)` reads the GIF87a or GIF89a logical screen, version, global palette size and background index without visiting frame data.
- `GifDecoder(data, max_pixels=16777216)` bounds the logical screen before allocating its canvas. Use the same input bytes in every call to `read_frame(data, rgba)`. Each successful call writes one tightly packed straight-alpha RGBA8 canvas and updates `delay_cs`. A short destination raises `ValueError` before consuming a frame.
- `decoder.skip_frame(data)` advances one frame, updating its delay and applying disposal without copying out the canvas. It returns false at the trailer, like `read_frame`.
- `decode_gif(data, max_output_pixels=16777216)` collects independently owned canvases and counts each canvas toward the cumulative limit. It returns `GifAnimation` containing `info`, `frames` and `repeat_count`. A repeat count of −1 indicates an absent loop extension, 0 indicates infinite looping and positive counts specify repeats after the first play.

The decoder implements GIF LZW, interlacing, local and global palettes, transparency, frame delays, restore-background and restore-previous. It ignores the rendering of plain-text extensions. For compositing with transparency, it uses a transparent initial or restoration background when a frame declares a transparent color. Each image frame's opaque indices are checked against its active color table. [GIF89a specification](https://www.w3.org/Graphics/GIF/spec-gif89a.txt)

Build the test driver with `daomai build tests/gif_driver.tg --release --strict --path . -o gif-test` and run `python3 tests/check_gif.py ./gif-test` with Pillow 13.0.0. Pass `--ffmpeg /path/to/ffmpeg` to enable the second reference decoder. Use `gif-test.exe` on Windows.

### GIF encoding

- `encode_gif(data, width, height, channels, stride, alpha_threshold=128, max_pixels=16777216)` encodes Gray8, RGB8 or RGBA8 as a one-frame GIF89a bytearray. Stride is measured in bytes. RGBA pixels below the alpha threshold are transparent and the remaining pixels are opaque.
- `quantize_gif(data, width, height, channels, stride, alpha_threshold=128)` returns packed byte indices, a palette of RGB values in `0xRRGGBB` order, and a transparency index. It preserves exact colors that fit the palette. For richer inputs it uses the means of occupied RGB332 buckets.
- `GifEncoder(width, height, repeat_count=-1, max_output_pixels=16777216, background_rgb=0)` builds a static image or animation. Append full rasters with `add_raster(data, channels, stride, delay_cs, alpha_threshold, transparent_canvas)`, or supply a local palette, rectangle and disposal method through `add_indexed`. Frame delays are centiseconds. Set `transparent_canvas=True` when mixing opaque and RGBA input to restore transparency between frames. `finish()` returns independently owned GIF bytes.

```sh
daomai build tests/gif_encode_driver.tg --release --strict --path . -o gif-encode-test
python3 tests/check_gif_encode.py ./gif-encode-test ./gif-test
```

### PNG and Pixels integration test

With the checkouts next to this repository, compile and run the test from the repository root.

```sh
daomai build tests/pixels_roundtrip.tg --release --path . \
  --path ../tigr-pixels --path ../tigr-deflate --path ../tigr-checksums \
  --path ../tigr-bytesutil --path ../tigr-bytesutil/bytes_utils/exports \
  -o png-roundtrip
./png-roundtrip
```

Use a compiler with native ARM buffer operations on ARM hosts. The source round-trip test uses the release build mode because the current DEFLATE sources use owned list temporaries.


## BMP

Use `from image.bmp import probe_bmp, decode_bmp, encode_bmp` in a source checkout. The existing v0.1.6 package exposes `png_decoder`.

- `probe_bmp(data)` reads a borrowed BMP header and returns dimensions, stored bit count, compression, decoded channel count and row order in `BmpInfo`. Pixel bytes may be absent.
- `decode_bmp(data, max_pixels=16777216)` returns `BmpImage` with independently owned, tightly packed RGB8 or straight-alpha RGBA8 in top-to-bottom order. It supports 1/4/8-bit palettes, RGB555, 24-bit BGR, 32-bit BGRX, 16/32-bit RGB and alpha masks, RLE4 and RLE8. Color masks scale to 8-bit channels. Explicit alpha masks preserve alpha. The decoder handles Windows and OS/2 1.x core headers. It leaves embedded JPEG/PNG and color profiles outside this interface.
- `encode_bmp(data, width, height, channels, stride, max_pixels=16777216)` borrows a top-to-bottom Gray8, GrayAlpha8, RGB8 or RGBA8 `bytearray`. Stride includes row padding. The returned buffer uses an 8-bit grayscale palette, 24-bit BGR or 32-bit V5 bitfields with explicit alpha. GrayAlpha expands grayscale to RGB. Malformed input and exhausted pixel budgets raise `ValueError`.

[Microsoft BMP header](https://learn.microsoft.com/en-us/windows/win32/api/wingdi/ns-wingdi-bitmapinfoheader) · [Bitmap compression](https://learn.microsoft.com/en-us/windows/win32/gdi/bitmap-compression)

```sh
daomai build tests/bmp_driver.tg --release --strict --path . -o bmp-test
python3 tests/check_bmp.py ./bmp-test --ffmpeg /path/to/ffmpeg
```

## TIFF pages

`image.tiff` opens classic TIFF and BigTIFF in either byte order. `probe_tiff(data, page_index=0)` reads page geometry, stored sample depth, photometric interpretation, compression and orientation. `decode_tiff(data, page_index=0, max_pixels=16777216)` returns a packed raster and enforces the pixel limit on the page and each stored tile.

The decoder accepts strips and tiles, chunky and planar data, uncompressed samples, PackBits, LZW, and zlib Deflate codes 8 and 32946. It supports 1/2/4-bit grayscale, 1/2/4/8-bit palettes, and unsigned 8/16-bit grayscale and RGB, including declared alpha. Horizontal differencing supports 8- and 16-bit channels. The output uses straight alpha and big-endian 16-bit samples. It retains stored orientation and exposes the orientation tag. Palettes expand to RGB8 using the high eight bits of their entries.

Build `tests/tiff_driver.tg` in strict release mode with the repository, Tigr Deflate, `tigr-checksums/checksums`, Tigr Bytesutil and its `bytes_utils/exports` on the import path. Use the dependency revisions pinned in the conformance workflow for the source build. Run `python3 tests/check_tiff.py ./tiff-test` with Pillow, NumPy, tifffile and imagecodecs installed. Use `--ffmpeg /path/to/ffmpeg` to enable the FFmpeg comparison. [TIFF 6.0](https://pdfa.org/wp-content/uploads/2020/07/TIFF6.pdf) · [Adobe TIFF technical notes](https://download-cache.osgeo.org/libtiff/doc/TIFFphotoshop.pdf) · [BigTIFF](https://libtiff.gitlab.io/libtiff/specification/bigtiff.html)

## License

MIT or Apache-2.0. See [LICENSE-MIT](image/LICENSE-MIT) and [LICENSE-APACHE](image/LICENSE-APACHE).
