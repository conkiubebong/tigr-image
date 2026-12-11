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


def scanlines(width, height, channels, pixels, interlace):
    result = bytearray()
    passes = PASSES if interlace else [(0, 0, 1, 1)]
    for number, (x0, y0, dx, dy) in enumerate(passes):
        xs = range(x0, width, dx)
        if not xs:
            continue
        previous = bytes(len(xs) * channels)
        for row, y in enumerate(range(y0, height, dy)):
            data = b"".join(pixels[(y * width + x) * channels:(y * width + x + 1) * channels] for x in xs)
            mode = (row + number) % 5
            result.append(mode)
            for index, value in enumerate(data):
                left = data[index - channels] if index >= channels else 0
                above = previous[index]
                upper_left = previous[index - channels] if index >= channels else 0
                predictor = (0, left, above, (left + above) // 2, paeth(left, above, upper_left))[mode]
                result.append((value - predictor) % 256)
            previous = data
    return bytes(result)


def png_bytes(ihdr, stream, split=False):
    chunks = [stream] if not split else [stream[:1], b"", stream[1:-2], stream[-2:]]
    return SIGNATURE + chunk(b"IHDR", ihdr) + b"".join(chunk(b"IDAT", part) for part in chunks) + chunk(b"IEND")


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
    for name, data in damaged.items():
        reviews.append((name, data.hex(), 0, 0, 0, "", ""))
    path.write_text("".join("|".join(map(str, row)) + "\n" for row in reviews), encoding="ascii")
    tiny = path.parent / "fixtures" / "tiny4x4.png"
    tiny.parent.mkdir(exist_ok=True)
    pixels = bytes((i * 7) % 256 for i in range(64))
    tiny.write_bytes(png_bytes(header(4, 4, 6, 0), zlib.compress(scanlines(4, 4, 4, pixels, 0))))
    print(f"Pillow {__version__}: verified 21 valid PNGs; generated {len(damaged)} rejection cases")


if __name__ == "__main__":
    write_reference(Path(sys.argv[1]))
