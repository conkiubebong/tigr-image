# Module map

## Capabilities

Install `tigr-image` with `daomai install tigr-image`. Public import `png_decoder` is implemented by `png_decoder.tg`. Source-preview import `png_encoder` is implemented by `png_encoder.tg`. It imports `adler32` and `adler32_update`, `deflate_bytes` from `tigr-deflate`'s `deflate_encoder`, and PNG layout, filtering and CRC helpers from `png_decoder.tg`. Source-preview import `png_animation` is implemented by `png_animation.tg` and uses the static PNG parser and raster decoder in `png_decoder.tg`. The static decoder imports `crc32`, `adler32`, `deflate` and built-in `fs`. See the [README examples](README.md#import).

| Capability | API | Verified targets |
| --- | --- | --- |
| Decode and bound 1-, 2-, 4-, 8- and 16-bit PNG, including Adam7 | `decode_png`, `decode_png_bounded`, `decode_png_file` | Windows x64, glibc Linux x64 |
| Expand PLTE and tRNS and inspect 8- or 16-bit channels through RGBA accessors | `PngImage.sample_depth`, `pixel_r`, `pixel_g`, `pixel_b`, `pixel_a` | Windows x64, glibc Linux x64 |
| Encode static PNG in all standard color modes with optional Adam7, palette and transparency | `png_encoder.encode_png` | Windows x64, glibc Linux x64 |
| Decode APNG frames, timing, repeat count and compositing | `png_animation.decode_apng`, `ApngAnimation`, `ApngFrame` | Windows x64, glibc Linux x64 |
| Compress filtered scanlines across IDAT chunks | `png_encoder.encode_png_compressed` | Windows x64, glibc Linux x64 |
| Reverse scanline filters and compute chunk integrity values | `unfilter_into`, `paeth_predictor`, `crc32_range` | Windows x64, glibc Linux x64 |

The generated snapshot below predates bounded decoding, direct binary DEFLATE, and packed samples, 16-bit channels, the encoder and APNG decoder.

- Distribution/import identifiers: `png_decoder`

## Source ownership

- `png_decoder.tg`

## Public API

- `png_decoder.tg` — `channels_for_colortype(ct: int)`
- `png_decoder.tg` — `chunk_type_code(data: list[int], pos: int)`
- `png_decoder.tg` — `code4(b0: int, b1: int, b2: int, b3: int)`
- `png_decoder.tg` — `crc32_range(data: list[int], start: int, count: int)`
- `png_decoder.tg` — `decode_png_file(path: str)`
- `png_decoder.tg` — `decode_png(raw: list[int])`
- `png_decoder.tg` — `iabs(v: int)`
- `png_decoder.tg` — `paeth_predictor(a: int, b: int, c: int)`
- `png_decoder.tg` — `pixel_a(self, x: int, y: int)`
- `png_decoder.tg` — `pixel_b(self, x: int, y: int)`
- `png_decoder.tg` — `pixel_g(self, x: int, y: int)`
- `png_decoder.tg` — `pixel_r(self, x: int, y: int)`
- `png_decoder.tg` — `read_u32be(data: list[int], i: int)`
- `png_decoder.tg` — `unfilter_into(img: PngImage, filtered: list[int], width: int, height: int, bpp: int)`

## Dependencies

- `png_decoder.tg` → `crc32`
- `png_decoder.tg` → `deflate`
- `png_decoder.tg` → `fs`
- `png_decoder.tg` → `hexcodec`
