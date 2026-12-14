# Tigr Image

Read and write PNG and GIF images, decode APNG and TIFF pages, in pure Tigr.

## Install

The published v0.1.6 release ships the PNG decoder:

```sh
daomai install tigr-bytesutil-0.1.5 tigr-checksums-0.1.5 tigr-deflate-0.1.5 tigr-image-0.1.6
```

The `image` imports are newer than that release. Use them from a [source checkout](image/docs/getting-started.md#source-checkout).

## Example

```tigr
from hexcodec import hex_to_bytes
from png_decoder import PngImage, decode_png

raw = hex_to_bytes("89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c48900000010494441547801010500faff00ff00008004810180192f85b00000000049454e44ae426082")
img: PngImage = decode_png(raw)
assert img.error == 0
print(img.width, img.height, img.pixel_r(0, 0), img.pixel_a(0, 0))
```

## Imports

| Import | Provides | In v0.1.6 |
| --- | --- | --- |
| [`png_decoder`](image/docs/png-decoder.md) | PNG decoding | Yes |
| [`image`](image/docs/png.md) | PNG probe and decoding, 8 and 16 bit | No |
| [`image.png_encoder`](image/docs/png.md#encoding) | PNG encoding | No |
| [`image.png_animation`](image/docs/apng.md) | APNG decoding | No |
| [`image.gif`](image/docs/gif.md) | GIF decoding, encoding and quantization | No |
| [`image.tiff`](image/docs/tiff.md) | TIFF and BigTIFF decoding | No |

[All documentation](image/docs/README.md), including [platforms and testing](image/docs/developers.md).

## License

MIT or Apache-2.0. See [LICENSE-MIT](image/LICENSE-MIT) and [LICENSE-APACHE](image/LICENSE-APACHE).
