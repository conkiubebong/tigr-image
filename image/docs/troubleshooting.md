# Troubleshooting

## How failures are reported

| API | Failure |
| --- | --- |
| `decode_png`, `decode_png_bounded`, `decode_png_file` | `error != 0` with empty pixels |
| `probe_png`, PNG encoders, APNG, GIF, TIFF | `ValueError` |
| `decode_png_file` on a missing or unreadable file | The filesystem error propagates |

## Common problems

| Problem | Cause and fix |
| --- | --- |
| `image` cannot be imported after `daomai install` | The v0.1.6 release has only [`png_decoder`](png-decoder.md). Use a [source checkout](getting-started.md#source-checkout). |
| `adler32`, `crc32`, `deflate` or `hexcodec` is not found | Add the [dependency directories](getting-started.md#source-checkout) with `--path`. |
| A large GIF or TIFF is rejected | Raise `max_pixels`. The default is 16777216. |
| An animation is rejected although one frame fits | `decode_apng` and `decode_gif` count all frames against the limit. Raise it, or stream GIF frames with [`GifDecoder`](gif.md#decoding). |
| A TIFF appears rotated or mirrored | Apply `info.orientation` yourself. |
