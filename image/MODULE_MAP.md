# Tigr Image module map

| Path | Responsibility |
| --- | --- |
| `image/__init__.tg` | Source import `image`. PNG header validation, decoding, per-image limits and channel access |
| `image/png_encoder.tg` | Source import `image.png_encoder`. Static PNG encoding, filtering and IDAT compression |
| `image/png_animation.tg` | Source import `image.png_animation`. APNG frame control, compositing, timing and cumulative budgets |
| `image/gif/__init__.tg` | Source import `image.gif`. Logical-screen probe, frame iteration, loop metadata and cumulative budgets |
| `image/gif/_stream.tg`, `image/gif/_lzw.tg` | Bounded GIF block parsing and 12-bit LZW dictionary |
| `image/gif/_canvas.tg` | Interlaced palette expansion, transparent pixels and rectangle disposal |
| `image/gif/_encode.tg`, `image/gif/_quantize.tg` | GIF89a frame writing, exact palette mapping and reduced-color rasters |
| `image/gif/_encode_lzw.tg`, `image/gif/_write.tg` | GIF LZW compression, code widths and sub-block output |
| `image/bmp/` | Source import `image.bmp`. BMP headers, packed and RLE rows, color masks and encoding |
| `image/tiff/__init__.tg`, `image/tiff/_ifd.tg` | Page selection and bounded classic TIFF and BigTIFF field reading |
| `image/tiff/_raster.tg`, `image/tiff/_compression.tg` | TIFF strips and tiles, raster normalization, PackBits, LZW and Deflate |
| `tests/png_modes.tg` | Decode PNG modes, exact samples, invalid inputs and per-image limits |
| `tests/png_encode.tg` | Plain and compressed PNG generation across formats and Adam7 |
| `tests/apng_cases.tg` | Frame pixels, delays, repeat count and malformed APNG inputs |
| `tests/pixels_roundtrip.tg` | Decode, crop with Tigr Pixels, encode, and compare each channel |
| `tests/gif_driver.tg`, `tests/check_gif.py` | Native GIF frame iteration and collection, scripted LZW, Pillow and FFmpeg comparisons |
| `tests/gif_encode_driver.tg`, `tests/check_gif_encode.py` | Indexed and raster encoding, exact and reduced palettes, binary alpha and independent decode checks |
| `tests/bmp_driver.tg`, `tests/check_bmp.py` | BMP codec reference comparisons, malformed inputs and stride tests |
| `tests/tiff_driver.tg`, `tests/check_tiff.py` | Native TIFF probe and byte-for-byte reference checks |

PNG and TIFF decoding use Tigr Checksums and Tigr Deflate. PNG encoding also calls the DEFLATE encoder. The APNG module uses the static PNG decoder. The GIF source module has no external dependencies. Tigr Pixels is a test dependency for the cross-module round trip. The published v0.1.6 ZIP exposes `png_decoder`.

See [the README](../README.md) for install and source usage.
