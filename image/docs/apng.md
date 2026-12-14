# APNG

Source checkout only, see [Getting started](getting-started.md). This program reads `animation.png` from the working directory:

```tigr
import fs
from image.png_animation import ApngAnimation, decode_apng

data: list[int] = fs.read_bytes("animation.png")
animation: ApngAnimation = decode_apng(data, 16777216)
print(animation.width, animation.height, animation.sample_depth, animation.plays)
for frame in animation.frames:
    print(frame.delay_num, frame.delay_den, len(frame.pixels))
```

`decode_apng(raw, max_output_pixels)` returns every displayed canvas with blending and disposal applied.

- `max_output_pixels` limits width x height x declared frame count.
- `ApngAnimation` has `width`, `height`, `sample_depth` (8 or 16), `plays` (0 means loop forever) and `frames`.
- Each `ApngFrame` has a delay of `delay_num / delay_den` seconds and `pixels`: the full canvas as straight-alpha RGBA, four integers per pixel at `sample_depth` bits. A 16-bit channel is one integer here, unlike [`PngImage.pixels`](png.md#decoding).
- A static fallback image that is not part of the animation is left out.

Invalid PNG data, invalid animation chunks, a PNG without animation control, or output over the limit raise `ValueError`.

There is no APNG encoder.
