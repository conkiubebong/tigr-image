# Tigr Image module map

| Path | Responsibility |
| --- | --- |
| `image/__init__.tg` | Source import `image`. PNG header validation, decoding, per-image limits and channel access |
| `image/png_encoder.tg` | Source import `image.png_encoder`. Static PNG encoding, filtering and IDAT compression |
| `image/png_animation.tg` | Source import `image.png_animation`. APNG frame control, compositing, timing and cumulative budgets |
| `tests/png_modes.tg` | Decode PNG modes, exact samples, invalid inputs and per-image limits |
| `tests/png_encode.tg` | Plain and compressed PNG generation across formats and Adam7 |
| `tests/apng_cases.tg` | Frame pixels, delays, repeat count and malformed APNG inputs |
| `tests/pixels_roundtrip.tg` | Decode, crop with Tigr Pixels, encode, and compare each channel |

The decoder uses Tigr Checksums and Tigr Deflate. The encoder also calls the DEFLATE encoder. The APNG module uses the static decoder. Tigr Pixels is a test dependency for the cross-module round trip. The published v0.1.6 ZIP exposes `png_decoder`.

See [the README](../README.md) for install and source usage.
