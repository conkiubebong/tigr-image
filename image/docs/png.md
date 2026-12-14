# PNG

Source checkout only, see [Getting started](getting-started.md). Byte input and output use `list[int]` with one item per byte.

## Encode and decode

```tigr
from image import PngImage, PngInfo, decode_png_bounded, probe_png
from image.png_encoder import encode_png_compressed

# Two RGBA8 pixels: opaque red, half-transparent blue.
samples: list[int] = [255, 0, 0, 255, 0, 0, 255, 128]
encoded: list[int] = encode_png_compressed(2, 1, 6, 8, samples)

info: PngInfo = probe_png(encoded)
print(info.width, info.height, info.bit_depth, info.color_type)

img: PngImage = decode_png_bounded(encoded, 1000000)
assert img.error == 0
assert img.pixels == samples
print(img.pixel_b(1, 0), img.pixel_a(1, 0))
```

## Decoding

| Function | Behavior |
| --- | --- |
| `probe_png(raw)` | Validate the signature and IHDR only and return `PngInfo`: `width`, `height`, `bit_depth`, `color_type`, `channels` (as stored) and `interlace`. Raise `ValueError` on a bad header. |
| `decode_png_bounded(raw, max_pixels)` | Decode an image of at most `max_pixels` pixels. |
| `decode_png(raw)` | Decode without a policy limit. Prefer the bounded form for untrusted input. |
| `decode_png_file(path)` | Read a file and call `decode_png`. Filesystem errors propagate. |

The decoders return a `PngImage`. Check `error == 0` before reading pixels. On failure the error is nonzero and the geometry and pixels are empty.

| Field | Meaning |
| --- | --- |
| `width`, `height` | Size in pixels |
| `bpp` | Bytes per pixel in `pixels` |
| `sample_depth` | 8 or 16 bits per channel |
| `pixels` | Row-major bytes. A 16-bit channel is two bytes, big-endian. |

`pixel_r(x, y)`, `pixel_g`, `pixel_b` and `pixel_a` return full channel values. They expect valid coordinates. Gray images return the gray value for red, green and blue. Images without alpha return 255 or 65535 for alpha.

Supported input:

| Color type | Meaning | Bit depths |
| --- | --- | --- |
| 0 | Grayscale | 1, 2, 4, 8, 16 |
| 2 | RGB | 8, 16 |
| 3 | Palette | 1, 2, 4, 8 |
| 4 | Grayscale with alpha | 8, 16 |
| 6 | RGBA | 8, 16 |

Both non-interlaced and Adam7 images decode. Palette images expand to RGB. A `tRNS` chunk adds an alpha channel. Grayscale below 8 bits is scaled to 0..255. Chunk CRCs and the zlib Adler-32 are checked.

## Encoding

```text
encode_png(width, height, color, depth, samples, palette=[], transparency=[], adam7=False) -> list[int]
encode_png_compressed(...same arguments...) -> list[int]
```

Both are in `image.png_encoder`. `encode_png` writes stored (uncompressed) DEFLATE blocks. `encode_png_compressed` chooses a filter per row and compresses; it buffers the filtered raster.

- `samples`: row-major, one integer per channel, or one palette index per pixel.
- `color`, `depth`: a combination from the table above.
- `palette`: flat RGB byte triplets, required for color type 3 only.
- `transparency`: alpha bytes per palette entry for color type 3, or one sample key for color types 0 and 2.
- `adam7`: write an interlaced image.

Invalid dimensions, formats, tables or samples raise `ValueError`.
