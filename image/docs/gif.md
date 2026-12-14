# GIF

Source checkout only, see [Getting started](getting-started.md). `image.gif` handles GIF87a and GIF89a input and writes GIF89a.

## Encode and decode an animation

```tigr
from image.gif import GifDecoder, GifEncoder

encoder: GifEncoder = GifEncoder(2, 1, 0)
first: bytearray = bytearray(6)
first[0] = u8(255)
encoder.add_raster(first, 3, 6, 10)
second: bytearray = bytearray(6)
second[5] = u8(255)
encoder.add_raster(second, 3, 6, 10)
encoded: bytearray = encoder.finish()

data: list[int] = []
for i in range(len(encoded)):
    data.append(int(encoded[i]))

decoder: GifDecoder = GifDecoder(data, 16777216)
rgba: bytearray = bytearray(decoder.info.width * decoder.info.height * 4)
while decoder.read_frame(data, rgba):
    print(decoder.delay_cs, int(rgba[0]), int(rgba[6]))
print(decoder.repeat_count)
```

Use `fs.read_bytes(path)` to get `data` from a file.

## Decoding

| API | Behavior |
| --- | --- |
| `probe_gif(data)` | Read the logical screen without visiting frames. Returns `GifInfo`: `width`, `height`, `version` (`"87a"` or `"89a"`), `global_colors`, `background_index` (-1 without a global palette). |
| `GifDecoder(data, max_pixels=16777216)` | Stream one canvas at a time. The limit applies to the logical screen. |
| `decoder.read_frame(data, rgba)` | Write the next full straight-alpha RGBA8 canvas into `rgba` and set `delay_cs`. Return `False` at the trailer. |
| `decoder.skip_frame(data)` | Advance one frame, update the delay and apply disposal without copying. |
| `decode_gif(data, max_output_pixels=16777216)` | Return `GifAnimation` with `info`, `frames` (each `delay_cs` and `pixels`) and `repeat_count`. The limit counts all canvases together. |

- Pass the same `data` to every call on one decoder.
- `rgba` needs at least width x height x 4 bytes. A shorter buffer raises `ValueError` before a frame is consumed.
- Malformed input raises `ValueError` and leaves the decoder unusable.
- Delays are centiseconds.
- `repeat_count` is -1 without a loop extension, 0 for endless looping, otherwise the repeats after the first play. The decoder sets it when it reaches the extension.
- Interlacing, local and global palettes, transparency, restore-background and restore-previous are handled. Plain-text extensions are not rendered.
- When a frame declares a transparent color, the initial or restored background is transparent.

## Encoding

| API | Behavior |
| --- | --- |
| `encode_gif(data, width, height, channels, stride, alpha_threshold=128, max_pixels=16777216)` | Encode one Gray8 (1 channel), RGB8 (3) or RGBA8 (4) raster and return a `bytearray`. |
| `GifEncoder(width, height, repeat_count=-1, max_output_pixels=16777216, background_rgb=0)` | Build a still image or animation. Sides are 1..65535. |
| `encoder.add_raster(data, channels, stride, delay_cs=0, alpha_threshold=128, transparent_canvas=False)` | Quantize and append a full canvas. |
| `encoder.add_indexed(data, palette, left, top, width, height, stride, delay_cs=0, transparent_index=-1, disposal=1, interlaced=False)` | Append an indexed rectangle with its own palette of 1..256 `0xRRGGBB` entries and disposal 0..3. |
| `encoder.finish()` | Return the GIF bytes. At least one frame is required. |
| `quantize_gif(data, width, height, channels, stride, alpha_threshold=128, reserve_transparent=False)` | Return `GifPalette`: `indices`, `colors` and `transparent_index`. |

- `stride` is the number of bytes per row.
- RGBA pixels with alpha below `alpha_threshold` become transparent; the rest become opaque.
- Colors are kept exactly when they fit in the palette. Otherwise RGB input uses the mean of each occupied RGB332 bucket.
- `max_output_pixels` counts the pixels of all appended frames.
- Set `transparent_canvas=True` on every frame when you mix RGBA with opaque input.

Invalid arguments raise `ValueError`.

Format reference: [GIF89a specification](https://www.w3.org/Graphics/GIF/spec-gif89a.txt).
