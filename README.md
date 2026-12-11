# tigr-image

Read and write PNG images in pure Tigr. Decode PNG bytes or a file into a pixel buffer; encode a pixel buffer back to PNG bytes.

## Install

```
daomai install tigr-image
```

## Quick start

```tigr
from png_decoder import decode_png_file, decode_png, PngImage
from png_encoder import encode_png

# Decode a PNG file
img: PngImage = decode_png_file("photo.png")
print(str(img.width) + "x" + str(img.height))

# Read individual pixels (RGBA at sample_depth bits per channel)
r: int = img.pixel_r(0, 0)
g: int = img.pixel_g(0, 0)
b: int = img.pixel_b(0, 0)
a: int = img.pixel_a(0, 0)

# Encode to PNG bytes (color type 2 = RGB, depth 8)
png_bytes: list[int] = encode_png(img.width, img.height, 2, 8, img.pixels)
```

## API

### Decoding

- `decode_png(raw: list[int]) -> PngImage` — Decode PNG bytes into a `PngImage`.
- `decode_png_file(path: str) -> PngImage` — Read and decode a PNG file. Filesystem errors propagate.
- `decode_png_bounded(raw: list[int], max_pixels: int) -> PngImage` — Decode with a pixel-count budget (raises no error on oversized images; returns empty geometry instead).

### Encoding

- `encode_png(width: int, height: int, color: int, depth: int, samples: list[int], palette: list[int] = [], transparency: list[int] = [], adam7: bool = False) -> list[int]` — Encode a PNG and return its bytes. Raises `ValueError` for invalid inputs.
- `encode_png_compressed(width: int, height: int, color: int, depth: int, samples: list[int], palette: list[int] = [], transparency: list[int] = [], adam7: bool = False) -> list[int]` — Same as `encode_png` but uses per-row filters and DEFLATE compression.

### `PngImage`
Decoded image. Fields: `width`, `height`, `bpp`, `sample_depth`, `pixels`.

- `pixel_r(x: int, y: int) -> int` — Red or grayscale channel at `(x, y)`.
- `pixel_g(x: int, y: int) -> int` — Green channel.
- `pixel_b(x: int, y: int) -> int` — Blue channel.
- `pixel_a(x: int, y: int) -> int` — Alpha channel (maximum sample value for opaque formats).

Color type values for `encode_png`: `0` grayscale, `2` RGB, `3` indexed, `4` grayscale+alpha, `6` RGBA.

## Platform support

| Platform | Status |
|----------|--------|
| Windows x64 | ✅ |
| Linux x64 | ✅ |
| Android ARM64 | ✅ |

## License
MIT or Apache-2.0 — see LICENSE files.
