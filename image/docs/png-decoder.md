# The `png_decoder` import

`png_decoder` is the import in the published v0.1.6 release, and the only one that release has. [Install it](getting-started.md#published-release), then save this as `app.tg` and run `daomai run app.tg`:

```tigr
from hexcodec import hex_to_bytes
from png_decoder import PngImage, decode_png

raw = hex_to_bytes("89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c48900000010494441547801010500faff00ff00008004810180192f85b00000000049454e44ae426082")
img: PngImage = decode_png(raw)
assert img.error == 0
assert img.width == 1 and img.height == 1
assert img.pixel_r(0, 0) == 255 and img.pixel_a(0, 0) == 128
print(img.width, img.height, img.pixel_r(0, 0), img.pixel_a(0, 0))
```

## Scope of v0.1.6

- Non-interlaced 8-bit grayscale, grayscale with alpha, RGB and RGBA.
- Chunk CRCs are checked. The zlib Adler-32 and the interlace flag are not.
- Invalid headers or chunks set `error`; corrupt DEFLATE data can raise `ValueError`.
- No palette, 16-bit, interlaced, APNG or encoding support.

Use it with known inputs of bounded size.

`PngImage` has `width`, `height`, `bpp`, `error` and `pixels`, plus `pixel_r`, `pixel_g`, `pixel_b` and `pixel_a`. The other names are `decode_png_file(path)` and the low-level helpers listed below.

## In a source checkout

Here `png_decoder` is a thin entry over [`image`](png.md), so it decodes everything the `image` decoder does. It re-exports:

- `PngImage`, `decode_png`, `decode_png_file`
- `crc32_range`, `read_u32be`, `code4`, `chunk_type_code`, `iabs`, `paeth_predictor`, `channels_for_colortype`, `unfilter_into`
- `IHDR_CODE`, `IDAT_CODE`, `IEND_CODE`

Import `probe_png`, `PngInfo` and `decode_png_bounded` from `image`.
