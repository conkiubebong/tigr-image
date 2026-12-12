# SPDX-License-Identifier: MIT OR Apache-2.0
"""Verify BMP modes against exact fixtures, Pillow and FFmpeg."""

import argparse
from pathlib import Path
from struct import pack, pack_into
from subprocess import run
from tempfile import TemporaryDirectory

from PIL import Image


def file_record(dib, pixels, extra=b"", palette=b""):
    offset = 14 + len(dib) + len(extra) + len(palette)
    return pack("<2sIHHI", b"BM", offset + len(pixels), 0, 0, offset) + dib + extra + palette + pixels


def bitmap(width, height, depth, pixels, *, compression=0, masks=(), colors=(), header=40):
    assert header in (12, 40, 52, 56, 108, 124)
    if header == 12:
        dib = pack("<IHHHH", header, width, height, 1, depth)
    else:
        dib = pack("<IiiHHIIiiII", header, width, height, 1, depth, compression, len(pixels), 0, 0, len(colors), 0)
    mask_bytes = pack("<" + "I" * len(masks), *masks)
    if header > 40:
        dib += mask_bytes + bytes(header - 40 - len(mask_bytes))
        mask_bytes = b""
    palette = b"".join(bytes(reversed(rgb)) + (b"" if header == 12 else b"\x7f") for rgb in colors)
    return file_record(dib, pixels, mask_bytes, palette)


def rgb_bytes(colors, indices):
    return bytes(channel for index in indices for channel in colors[index])


def windows_fixtures():
    palette = [(0, 0, 0), (201, 51, 127), (25, 220, 89), (111, 52, 13)]
    expected = rgb_bytes(palette, [3, 2, 1, 1, 0, 3])
    for depth, raster in ((4, b"\x10\x30\0\0\x32\x10\0\0"), (8, b"\x01\0\x03\0\x03\x02\x01\0")):
        yield f"indexed{depth}", bitmap(3, 2, depth, raster, colors=palette), expected, (3, 2, depth, 3, 0, 0)
    cores = palette[:2]
    yield "core1", bitmap(3, 2, 1, b"\x60\0\0\0\xa0\0\0\0", colors=cores, header=12), (
        rgb_bytes(cores, [1, 0, 1, 0, 1, 1])), (3, 2, 1, 3, 0, 0)
    yield "core24", bitmap(1, 2, 24, b"\x04\x05\x06\xee\x01\x02\x03\xee", header=12), (
        b"\x03\x02\x01\x06\x05\x04"), (1, 2, 24, 3, 0, 0)
    top = b"\x01\x02\x03\x04\x05\x06\x07\x08\x09\xfe\xfe\xfe"
    bottom = bytes(reversed(top[:9])) + b"\xfe\xfe\xfe"
    expected = b"\x03\x02\x01\x06\x05\x04\x09\x08\x07\x07\x08\x09\x04\x05\x06\x01\x02\x03"
    yield "top24", bitmap(3, -2, 24, top + bottom), expected, (3, 2, 24, 3, 0, 1)
    yield "bottom24", bitmap(3, 2, 24, bottom + top), expected, (3, 2, 24, 3, 0, 0)
    yield "rgb555", bitmap(3, 1, 16, pack("<4H", 0x7c00, 0x03e0, 0x001f, 0)), (
        b"\xff\0\0\0\xff\0\0\0\xff"), (3, 1, 16, 3, 0, 0)
    yield "rgb565", bitmap(3, 1, 16, pack("<4H", 0xf800, 0x07e0, 0x001f, 0), compression=3,
                          masks=(0xf800, 0x07e0, 0x001f)), b"\xff\0\0\0\xff\0\0\0\xff", (3, 1, 16, 3, 3, 0)
    yield "rgbx32", bitmap(2, -1, 32, b"\x11\x12\x13\x01\x21\x22\x23\xff", header=108), (
        b"\x13\x12\x11\x23\x22\x21"), (2, 1, 32, 3, 0, 1)
    masks = (0x00ff0000, 0x0000ff00, 0x000000ff, 0xff000000)
    yield "alpha32", bitmap(2, 1, 32, b"\x01\x02\x03\x00\x05\x06\x07\x82", header=124, compression=3,
                            masks=masks), b"\x03\x02\x01\x00\x07\x06\x05\x82", (2, 1, 32, 4, 3, 0)
    yield "alpha32-external", bitmap(1, 1, 32, b"\x01\x02\x03\x5c", compression=6,
                                     masks=(255, 65280, 16711680, 4278190080)), (
        b"\x01\x02\x03\x5c"), (1, 1, 32, 4, 6, 0)
    yield "rgb101010", bitmap(1, 1, 32, pack("<I", (512 << 20) | (1023 << 10) | 1), compression=3,
                              masks=(0x3ff00000, 0xffc00, 0x3ff)), b"\x80\xff\0", (1, 1, 32, 3, 3, 0)
    yield "rle8", bitmap(5, 3, 8, b"\x02\x01\0\x03\x02\x03\x02\0\0\0\0\x02\x01\x01\x04\x03\0\x01",
                         compression=1, colors=palette), rgb_bytes(palette, [0, 3, 3, 3, 3] + [0] * 5 + [1, 1, 2, 3, 2]), (
        5, 3, 8, 3, 1, 0)
    yield "rle4", bitmap(5, 2, 4, b"\x05\x12\0\0\0\x05\x32\x10\x30\xee\0\x01",
                         compression=2, colors=palette), rgb_bytes(palette, [3, 2, 1, 0, 3, 1, 2, 1, 2, 1]), (5, 2, 4, 3, 2, 0)


def execute(driver, *args, code=0):
    result = run([driver, *map(str, args)], capture_output=True, timeout=25, check=False)
    assert result.returncode == code, (args, result.returncode, result.stderr)
    return result


def compare_pillow(path, mode, expected):
    with Image.open(path) as image:
        assert image.convert(mode).tobytes() == expected, path.name


def compare_ffmpeg(ffmpeg, source, mode, expected):
    result = execute(ffmpeg, "-v", "error", "-nostdin", "-i", source, "-frames:v", "1", "-threads", "1",
                     "-pix_fmt", "rgb24" if mode == "RGB" else "rgba", "-f", "rawvideo", "-")
    assert result.stdout == expected, (source.name, result.stdout.hex(), expected.hex())


def check_decoding(driver, root, ffmpeg):
    source = root / "fixture.bmp"
    output = root / "decoded.raw"
    for name, raw, expected, info in windows_fixtures():
        target = root / f"{name}.bmp"
        target.write_bytes(raw)
        header = tuple(map(int, execute(driver, "decode", target, output, info[0] * info[1]).stdout.split()))
        assert header == info and output.read_bytes() == expected, (name, header, output.read_bytes().hex())
        source.write_bytes(raw[:int.from_bytes(raw[10:14], "little")])
        assert tuple(map(int, execute(driver, "probe", source).stdout.split())) == info
        execute(driver, "decode", target, output, info[0] * info[1] - 1, code=1)
        if name in {"top24", "bottom24", "core24", "core1", "rgbx32", "indexed4", "indexed8"}:
            compare_pillow(target, "RGB", expected)
        if ffmpeg and name in {"top24", "bottom24", "core24", "core1", "indexed4", "indexed8", "alpha32", "rle4", "rle8"}:
            compare_ffmpeg(ffmpeg, target, "RGBA" if info[3] == 4 else "RGB", expected)

    for mode in ("1", "L", "P", "RGB"):
        base = Image.frombytes("L", (11, 7), bytes((i * 59) % 256 for i in range(77)))
        sample = base.convert(mode)
        target = root / f"pillow-{mode}.bmp"
        sample.save(target)
        execute(driver, "decode", target, output, 77)
        assert output.read_bytes() == sample.convert("RGB").tobytes()

    for _, good, _, _ in windows_fixtures():
        for size in (2, len(good) // 2, len(good) - 1):
            source.write_bytes(good[:size])
            output.unlink(missing_ok=True)
            execute(driver, "decode", source, output, 100, code=1)
            assert not output.exists()


def check_malformed(driver, root):
    source = root / "malformed.bmp"
    output = root / "invalid.raw"
    palette = [(0, 0, 0), (255, 255, 255)]
    malformed = [
        (bitmap(2, 1, 32, bytes(8), compression=3, masks=(0x00ff0000, 0x00ff0000, 255)), b"overlapping"),
        (bitmap(2, 1, 16, bytes(4), compression=3, masks=(0x5000, 0x3e0, 31)), b"contiguous"),
        (bitmap(2, 1, 4, b"\x20\0\0\0", colors=palette), b"missing palette"),
        (bitmap(2, 1, 8, b"\x03\0\0\x01", compression=1, colors=palette), b"crosses the scanline"),
        (bitmap(2, 1, 8, b"\0\x02\x03\0\0\x01", compression=1, colors=palette), b"delta leaves"),
        (bitmap(3, 1, 8, b"\0\x03\0\x01\0", compression=1, colors=palette), b"absolute data"),
        (bitmap(2, 1, 4, b"\x02\x11\0\0", compression=2, colors=palette), b"end marker"),
        (bitmap(2, -1, 8, b"\x02\x01\0\x01", compression=1, colors=palette), b"unsupported BMP"),
    ]
    oversized = bytearray(bitmap(1, 1, 24, b"\0" * 4))
    pack_into("<i", oversized, 18, 2**31 - 1)
    malformed.append((oversized, b"pixel budget"))
    for raw, reason in malformed:
        source.write_bytes(raw)
        result = execute(driver, "decode", source, output, 100, code=1)
        assert reason in result.stderr and not output.exists(), result.stderr


def check_encoding(driver, root, ffmpeg):
    source, output = root / "raster.raw", root / "decoded.raw"
    width, height = 3, 2
    for mode in ("L", "LA", "RGB", "RGBA"):
        channels = len(mode)
        stride = width * channels + 5
        row_bytes = width * channels
        raw = bytes((i * 71) % 256 for i in range(stride * height - 5))
        samples = raw[:row_bytes] + raw[stride:stride + row_bytes]
        reference = Image.frombytes(mode, (width, height), samples).convert("RGBA" if "A" in mode else "RGB")
        target = root / f"encoded-{mode}.bmp"
        source.write_bytes(raw)
        execute(driver, "encode", source, target, width, height, channels, stride, width * height)
        if "A" not in mode:
            compare_pillow(target, reference.mode, reference.tobytes())
        execute(driver, "decode", target, output, width * height)
        assert output.read_bytes() == reference.tobytes()
        if ffmpeg:
            compare_ffmpeg(ffmpeg, target, reference.mode, reference.tobytes())
        source.write_bytes(raw[:-1])
        execute(driver, "encode", source, root / "invalid.bmp", width, height, channels, stride, width * height, code=1)
        assert not (root / "invalid.bmp").exists()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("driver", type=Path)
    parser.add_argument("--ffmpeg", type=Path)
    args = parser.parse_args()
    with TemporaryDirectory(prefix="tigr-bmp-") as directory:
        folder = Path(directory)
        check_decoding(args.driver.resolve(), folder, args.ffmpeg)
        check_malformed(args.driver.resolve(), folder)
        check_encoding(args.driver.resolve(), folder, args.ffmpeg)
    print("PASS BMP headers, palettes, bitfields, RLE, alpha, malformed inputs and encoding")
