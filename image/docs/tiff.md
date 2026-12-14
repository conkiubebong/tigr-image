# TIFF

Source checkout only, see [Getting started](getting-started.md). `image.tiff` reads classic TIFF and BigTIFF in either byte order. It does not write TIFF.

## Decode a page

This program builds a 2x1 grayscale TIFF in memory and decodes it:

```tigr
from image.tiff import TiffImage, TiffInfo, decode_tiff, probe_tiff


def add(data: list[int], value: int, size: int) -> None:
    for i in range(size):
        data.append((value >> (8 * i)) & 255)


data: list[int] = [73, 73, 42, 0]
add(data, 8, 4)
add(data, 6, 2)
# Tag, value: width, height, bits, photometric, strip offset, strip length.
tags: list[int] = [256, 257, 258, 262, 273, 279]
values: list[int] = [2, 1, 8, 1, 86, 2]
for i in range(6):
    add(data, tags[i], 2)
    add(data, 4, 2)
    add(data, 1, 4)
    add(data, values[i], 4)
add(data, 0, 4)
data.append(10)
data.append(200)

info: TiffInfo = probe_tiff(data)
print(info.width, info.height, info.bits_per_sample, info.compression)
image: TiffImage = decode_tiff(data)
print(image.channels, image.sample_depth, int(image.pixels[0]), int(image.pixels[1]))
```

## API

| Function | Behavior |
| --- | --- |
| `probe_tiff(data, page_index=0)` | Return `TiffInfo` without decoding: `width`, `height`, `samples`, `bits_per_sample`, `compression`, `photometric`, `orientation`, `big_tiff`. |
| `decode_tiff(data, page_index=0, max_pixels=16777216)` | Return `TiffImage`: `info`, `channels`, `sample_depth` (8 or 16) and `pixels` (`bytearray`). |

Page indices start at zero. `max_pixels` limits the page and each stored tile.

## Supported input

- Strips and tiles, chunky and planar data.
- Compression: none (1), LZW (5), zlib Deflate (8 and 32946), PackBits (32773).
- Unsigned samples only.
- Grayscale 1, 2, 4, 8 or 16 bits; RGB 8 or 16 bits; palette 1, 2, 4 or 8 bits.
- Alpha as one declared extra channel, at 8 or 16 bits.
- Horizontal differencing for 8- and 16-bit channels.

## Output

- Stored order. The `orientation` tag is reported and not applied.
- Straight alpha; associated alpha is converted.
- 16-bit samples are big-endian.
- White-is-zero grayscale is inverted to black-is-zero.
- Palettes expand to RGB8 using the high eight bits of each entry.

Invalid or unsupported files raise `ValueError`.

References: [TIFF 6.0](https://pdfa.org/wp-content/uploads/2020/07/TIFF6.pdf), [Adobe TIFF technical notes](https://download-cache.osgeo.org/libtiff/doc/TIFFphotoshop.pdf), [BigTIFF](https://libtiff.gitlab.io/libtiff/specification/bigtiff.html).
