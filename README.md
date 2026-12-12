# Tigr Image

Read and write PNG images in pure Tigr. The source package decodes PNG and APNG, exposes 8-bit and 16-bit channels, and encodes static PNG with optional Adam7 interlacing and DEFLATE compression.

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

## License

MIT or Apache-2.0. See [LICENSE-MIT](image/LICENSE-MIT) and [LICENSE-APACHE](image/LICENSE-APACHE).
