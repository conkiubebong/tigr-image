"""Build owned PNG fixtures and use Pillow as an independent pixel oracle."""

import io
from pathlib import Path
import struct
import sys
import zlib

from PIL import Image, __version__


SIGNATURE = b"\x89PNG\r\n\x1a\n"
PASSES = [(0, 0, 8, 8), (4, 0, 8, 8), (0, 4, 4, 8), (2, 0, 4, 4),
          (0, 2, 2, 4), (1, 0, 2, 2), (0, 1, 1, 2)]


def chunk(kind, payload=b""):
    return struct.pack(">I", len(payload)) + kind + payload + struct.pack(">I", zlib.crc32(kind + payload))


def header(width, height, color, interlace):
    return struct.pack(">IIBBBBB", width, height, 8, color, 0, 0, interlace)


def paeth(a, b, c):
    p = a + b - c
    return min((a, b, c), key=lambda value: abs(p - value))


def pack(samples, depth):
    if depth == 8:
        return bytes(samples)
    packed = bytearray((len(samples) * depth + 7) // 8)
    for index, value in enumerate(samples):
        offset = index * depth
        packed[offset // 8] |= value << (8 - depth - offset % 8)
    return bytes(packed)


def scanlines(width, height, channels, pixels, interlace, depth=8):
    result = bytearray()
    passes = PASSES if interlace else [(0, 0, 1, 1)]
    for number, (x0, y0, dx, dy) in enumerate(passes):
        xs = range(x0, width, dx)
        if not xs:
            continue
        filter_bpp = (channels * depth + 7) // 8
        previous = bytes((len(xs) * channels * depth + 7) // 8)
        for row, y in enumerate(range(y0, height, dy)):
            samples = b"".join(pixels[(y * width + x) * channels:(y * width + x + 1) * channels] for x in xs)
            data = pack(samples, depth)
            mode = (row + number) % 5
            result.append(mode)
            for index, value in enumerate(data):
                left = data[index - filter_bpp] if index >= filter_bpp else 0
                above = previous[index]
                upper_left = previous[index - filter_bpp] if index >= filter_bpp else 0
                predictor = (0, left, above, (left + above) // 2, paeth(left, above, upper_left))[mode]
                result.append((value - predictor) % 256)
            previous = data
    return bytes(result)


def png_bytes(ihdr, stream, split=False, prefix=b""):
    chunks = [stream] if not split else [stream[:1], b"", stream[1:-2], stream[-2:]]
    return SIGNATURE + chunk(b"IHDR", ihdr) + prefix + b"".join(chunk(b"IDAT", part) for part in chunks) + chunk(b"IEND")


def palette_cases():
    width, height = 11, 9
    for depth in (1, 2, 4, 8):
        count = min(1 << depth, 13)
        palette = bytes((73 * i + 17) % 256 for i in range(3 * count))
        samples = bytes((x + 3 * y) % count for y in range(height) for x in range(width))
        alpha = bytes((51 * i) % 256 for i in range(count - 1))
        for interlace in (0, 1):
            for transparent in (False, True):
                ihdr = struct.pack(">IIBBBBB", width, height, depth, 3, 0, 0, interlace)
                metadata = chunk(b"PLTE", palette)
                if transparent:
                    metadata += chunk(b"tRNS", alpha)
                raw = scanlines(width, height, 1, samples, interlace, depth)
                data = png_bytes(ihdr, zlib.compress(raw), split=True, prefix=metadata)
                with Image.open(io.BytesIO(data)) as image:
                    expected = image.convert("RGBA" if transparent else "RGB").tobytes()
                    rgba = image.convert("RGBA").tobytes()
                yield (f"indexed_{depth}_{interlace}_{int(transparent)}", data.hex(), width,
                       height, 4 if transparent else 3, expected.hex(), rgba.hex())


def grayscale_cases():
    width, height = 13, 7
    for depth in (1, 2, 4, 8):
        samples = bytes((x + 3 * y) % (1 << depth) for y in range(height) for x in range(width))
        for transparent in (False, True):
            ihdr = struct.pack(">IIBBBBB", width, height, depth, 0, 0, 0, 1)
            metadata = chunk(b"tRNS", b"\0\1") if transparent else b""
            raw = scanlines(width, height, 1, samples, 1, depth)
            data = png_bytes(ihdr, zlib.compress(raw), prefix=metadata)
            with Image.open(io.BytesIO(data)) as image:
                luminance = image.convert("L").tobytes()
                if transparent:
                    # Compare the unscaled input sample as required by PNG.
                    # Pillow's grayscale expansion supplies the component oracle.
                    opacity = bytes(0 if sample == 1 else 255 for sample in samples)
                    expected = bytes(channel for pair in zip(luminance, opacity) for channel in pair)
                    rgba = bytes(channel for value, alpha in zip(luminance, opacity)
                                 for channel in (value, value, value, alpha))
                else:
                    expected = luminance
                    rgba = image.convert("RGBA").tobytes()
            yield (f"gray_{depth}_{int(transparent)}", data.hex(), width, height,
                   2 if transparent else 1, expected.hex(), rgba.hex())


def rgb_key_cases():
    ihdr = header(2, 1, 2, 0)
    pixels = bytes([17, 35, 53, 17, 35, 54])
    metadata = chunk(b"tRNS", bytes([0, 17, 0, 35, 0, 53]))
    data = png_bytes(ihdr, zlib.compress(b"\0" + pixels), prefix=metadata)
    with Image.open(io.BytesIO(data)) as image:
        rgba = image.convert("RGBA").tobytes()
    yield ("rgb_key", data.hex(), 2, 1, 4, rgba.hex(), rgba.hex())
    masked = chunk(b"tRNS", bytes([255, 17, 2, 35, 128, 53]))
    data = png_bytes(ihdr, zlib.compress(b"\0" + pixels), prefix=masked)
    # Compare with the canonical key above. The PNG specification masks
    # unused high bits independently of how Pillow handles them.
    yield ("rgb_mask_key", data.hex(), 2, 1, 4, rgba.hex(), rgba.hex())


def wide_cases():
    for color, channels, keyed in [(0, 1, False), (0, 1, True), (2, 3, False),
                                   (2, 3, True), (4, 2, False), (6, 4, False)]:
        for interlace in (0, 1):
            yield wide_case(color, channels, keyed, interlace, 9, 11)
    yield wide_case(4, 2, False, 1, 1, 1)
    yield wide_case(6, 4, False, 1, 2, 3)


def wide_case(color, channels, keyed, interlace, width, height):
    key = (0x1234, 0x5689, 0xABCD)[:channels]
    samples = [tuple((x * 7907 + y * 3529 + ch * 0x5381) % 65536 for ch in range(channels))
               for y in range(height) for x in range(width)]
    if keyed:
        # Only the exact key is transparent. Exercise matching high or low bytes
        # in every keyed channel independently.
        samples[0] = key
        for ch in range(channels):
            for index, delta in enumerate((1, 256)):
                pixel = list(key)
                pixel[ch] ^= delta
                samples[1 + ch * 2 + index] = tuple(pixel)
    if color in (4, 6) and len(samples) > 2:
        for index, alpha in enumerate((0, 1, 65535)):
            samples[index] = samples[index][:-1] + (alpha,)
    wire = b"".join(struct.pack(">" + "H" * channels, *p) for p in samples)
    ihdr = struct.pack(">IIBBBBB", width, height, 16, color, 0, 0, interlace)
    prefix = chunk(b"tRNS", struct.pack(">" + "H" * channels, *key)) if keyed else b""
    stream = zlib.compress(scanlines(width, height, 2 * channels, wire, interlace))
    data = png_bytes(ihdr, stream, split=interlace != 0, prefix=prefix)
    raw = bytearray()
    rgba = bytearray()
    for pixel in samples:
        alpha = pixel[-1] if color in (4, 6) else 0 if keyed and pixel == key else 65535
        output = pixel + (alpha,) if keyed else pixel
        rgb = (pixel[0],) * 3 if color in (0, 4) else pixel[:3]
        raw.extend(struct.pack(">" + "H" * len(output), *output))
        rgba.extend(struct.pack(">4H", *rgb, alpha))
    name = f"wide_{color}_{keyed}_{interlace}_{width}x{height}"
    return (name, data.hex(), width, height, 2 * (channels + keyed), raw.hex(), rgba.hex(), 16)


def invalid_wide_cases():
    def ihdr(color):
        return struct.pack(">IIBBBBB", 1, 1, 16, color, 0, 0, 0)

    row = zlib.compress(bytes([0, 0x12, 0x34]))
    return {
        "wide_indexed": png_bytes(ihdr(3), row, prefix=chunk(b"PLTE", bytes(3))),
        "wide_short_row": png_bytes(ihdr(0), zlib.compress(bytes([0, 0x12]))),
        "wide_long_row": png_bytes(ihdr(0), zlib.compress(bytes([0, 0x12, 0x34, 0]))),
        "wide_short_key": png_bytes(ihdr(0), row, prefix=chunk(b"tRNS", b"\x12")),
    }


def write_reference(path):
    reviews = []
    for mode, color, channels in [("L", 0, 1), ("LA", 4, 2), ("RGB", 2, 3), ("RGBA", 6, 4)]:
        for width, height, interlace in [(9, 9, 0), (9, 9, 1), (1, 9, 1), (7, 1, 1), (1, 1, 1)]:
            pixels = bytes((13 * i + 131 * (i // channels) + 37) % 256 for i in range(width * height * channels))
            raw = scanlines(width, height, channels, pixels, interlace)
            data = png_bytes(header(width, height, color, interlace), zlib.compress(raw), split=True)
            with Image.open(io.BytesIO(data)) as reference:
                assert reference.size == (width, height) and reference.mode == mode
                assert reference.tobytes() == pixels
                rgba = reference.convert("RGBA").tobytes()
            reviews.append((f"{mode}_{width}x{height}_{interlace}", data.hex(), width, height, channels, pixels.hex(), rgba.hex()))

    reviews.extend(palette_cases())
    reviews.extend(grayscale_cases())
    reviews.extend(rgb_key_cases())

    ihdr = header(1, 1, 6, 0)
    valid = zlib.compress(bytes([0, 255, 0, 45, 128]))
    trailing = png_bytes(ihdr, valid + b"\0\0")
    with Image.open(io.BytesIO(trailing)) as decoded:
        expected = decoded.tobytes().hex()
    reviews.append(("final_idat_padding", trailing.hex(), 1, 1, 4, expected, expected))

    damaged = {
        "bad_adler": png_bytes(ihdr, valid[:-1] + bytes([valid[-1] ^ 1])),
        "oversized_scanline": png_bytes(ihdr, zlib.compress(bytes([0, 255, 0, 45, 128, 255]))),
        "short_scanline": png_bytes(ihdr, zlib.compress(bytes([0, 255, 0, 45]))),
        "invalid_filter": png_bytes(ihdr, zlib.compress(bytes([5, 255, 0, 45, 128]))),
        "bad_window": png_bytes(ihdr, bytes([0x88, 0x1C]) + valid[2:]),
        "dictionary": png_bytes(ihdr, bytes([0x78, 0x20]) + valid[2:]),
        "bad_interlace": png_bytes(header(1, 1, 6, 2), valid),
        "short_header": png_bytes(ihdr[:-1], valid),
        "invalid_dimensions": png_bytes(header(2147483648, 1, 6, 0), valid),
        "nonconsecutive": SIGNATURE + chunk(b"IHDR", ihdr) + chunk(b"IDAT", valid[:2]) + chunk(b"tEXt", b"a\0b") + chunk(b"IDAT", valid[2:]) + chunk(b"IEND"),
        "unknown_critical": SIGNATURE + chunk(b"IHDR", ihdr) + chunk(b"ABCD", b"") + chunk(b"IDAT", valid) + chunk(b"IEND"),
        "bad_crc": png_bytes(ihdr, valid)[:-1] + b"\0",
        "missing_iend": png_bytes(ihdr, valid)[:-12],
        "after_iend": png_bytes(ihdr, valid) + b"\0",
        "late_empty_idat": SIGNATURE + chunk(b"IHDR", ihdr) + chunk(b"IDAT", valid + b"\0") + chunk(b"IDAT") + chunk(b"IEND"),
    }
    indexed = struct.pack(">IIBBBBB", 1, 1, 2, 3, 0, 0, 0)
    palette = chunk(b"PLTE", bytes([1, 2, 3, 4, 5, 6]))
    pixel0 = zlib.compress(bytes([0, 0]))
    damaged.update({
        "missing_palette": png_bytes(indexed, pixel0),
        "invalid_palette_index": png_bytes(indexed, zlib.compress(bytes([0, 128])), prefix=palette),
        "oversized_palette": png_bytes(indexed, pixel0, prefix=chunk(b"PLTE", bytes(15))),
        "oversized_transparency": png_bytes(indexed, pixel0, prefix=palette + chunk(b"tRNS", bytes(3))),
        "trns_before_palette": png_bytes(indexed, pixel0, prefix=chunk(b"tRNS", bytes(1)) + palette),
        "trns_with_alpha": png_bytes(ihdr, valid, prefix=chunk(b"tRNS", bytes(2))),
        "duplicate_palette": png_bytes(indexed, pixel0, prefix=palette + palette),
        "duplicate_trns": png_bytes(indexed, pixel0, prefix=palette + chunk(b"tRNS", b"\0") * 2),
        "trns_after_idat": SIGNATURE + chunk(b"IHDR", indexed) + palette + chunk(b"IDAT", pixel0) + chunk(b"tRNS", b"\0") + chunk(b"IEND"),
    })
    for name, data in damaged.items():
        reviews.append((name, data.hex(), 0, 0, 0, "", ""))
    reviews.extend(wide_cases())
    for name, data in invalid_wide_cases().items():
        reviews.append((name, data.hex(), 0, 0, 0, "", "", 16))
    path.write_text("".join("|".join(map(str, row)) + "\n" for row in reviews), encoding="ascii")
    tiny = path.parent / "fixtures" / "tiny4x4.png"
    tiny.parent.mkdir(exist_ok=True)
    pixels = bytes((i * 7) % 256 for i in range(64))
    tiny.write_bytes(png_bytes(header(4, 4, 6, 0), zlib.compress(scanlines(4, 4, 4, pixels, 0))))
    print(f"Pillow {__version__}: built 47 valid PNG vectors; generated {len(damaged)} rejection cases")
    print("PNG16: generated 14 valid vectors and 4 rejection cases")


if __name__ == "__main__":
    write_reference(Path(sys.argv[1]))
