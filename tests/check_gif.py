# SPDX-License-Identifier: MIT OR Apache-2.0
"""GIF LZW and animation conformance against independent pixels and Pillow."""

import argparse
from io import BytesIO
from pathlib import Path
import random
import struct
import subprocess
from tempfile import TemporaryDirectory

from PIL import Image


RED = bytes((189, 17, 32, 255))
GREEN = bytes((3, 211, 84, 255))
BLUE = bytes((6, 39, 181, 255))
WHITE = bytes((255, 244, 231, 255))
CLEAR = bytes(4)
TABLE = [RED, GREEN, BLUE, WHITE]
TRAILER = b"\x3b"


def _blocks(data, size=255):
    return b"".join(bytes((len(data[i:i + size]),)) + data[i:i + size]
                    for i in range(0, len(data), size)) + b"\0"


def _palette(colors):
    return b"".join(color[:3] for color in colors)


def _gif(width, height, palette=TABLE, background=0, version=b"GIF89a"):
    flags = 0 if not palette else 0x80 | (len(palette).bit_length() - 2)
    return version + struct.pack("<HHBBB", width, height, flags, background, 0) + _palette(palette)


def _gce(delay, disposal, transparent=None):
    flag = disposal << 2
    if transparent is not None:
        flag |= 1
    return b"\x21\xf9\x04" + struct.pack("<BHB", flag, delay, transparent or 0) + b"\x00"


def _loop(count, ident=b"NETSCAPE2.0"):
    return b"\x21\xff\x0b" + ident + b"\x03\x01" + struct.pack("<H", count) + b"\0"


def _pack_codes(codes, minimum):
    """Write the specified GIF codes with their LSB-first code widths."""
    clear = 1 << minimum
    width = minimum + 1
    next_entry = clear + 2
    used = 0
    pending = 0
    previous = False
    result = bytearray()
    for code in codes:
        assert 0 <= code < 1 << width
        pending |= code << used
        used += width
        while used >= 8:
            result.append(pending & 255)
            pending >>= 8
            used -= 8
        if code == clear:
            width = minimum + 1
            next_entry = clear + 2
            previous = False
        elif code != clear + 1:
            if previous and next_entry < 4096:
                next_entry += 1
                if next_entry == 1 << width and width < 12:
                    width += 1
            previous = True
    if used:
        result.append(pending)
    return bytes(result)


def _frame(x, y, width, height, values=(), *, codes=None, minimum=2,
           interlace=False, local=(), subblock=255):
    flags = 64 if interlace else 0
    if local:
        flags |= 0x80 | (len(local).bit_length() - 2)
    if codes is None:
        clear = 1 << minimum
        codes = [clear, *values, clear + 1]
    payload = _blocks(_pack_codes(codes, minimum), subblock)
    return (b"\x2c" + struct.pack("<HHHHB", x, y, width, height, flags) +
            _palette(local) + bytes((minimum,)) + payload)


def golden():
    yield "87a-single", _gif(1, 1, version=b"GIF87a") + _frame(0, 0, 1, 1, [1]) + TRAILER, [GREEN], [0], -1
    data = _gif(7, 1) + _frame(0, 0, 7, 1, codes=[4, 0, 6, 7, 1, 5], subblock=1) + TRAILER
    yield "kwkwk", data, [RED * 6 + GREEN], [0], -1

    # Keep the dictionary full beyond code 4095 before issuing another clear.
    codes = [4, *([0] * 4200), 4095, 4, 2, 5]
    data = _gif(4203, 1) + _frame(0, 0, 4203, 1, codes=codes, subblock=19) + TRAILER
    yield "deferred-clear", data, [RED * 4202 + BLUE], [0], -1

    width, height = 9, 13
    rows = [range(start, height, step) for start, step in ((0, 8), (4, 8), (2, 4), (1, 2))]
    encoded = [(x + y) % 4 for stage in rows for y in stage for x in range(width)]
    data = _gif(width, height, []) + _frame(0, 0, width, height, encoded, interlace=True,
                                           local=TABLE, subblock=1) + TRAILER
    display = b"".join(TABLE[(x + y) % 4] for y in range(height) for x in range(width))
    yield "interlace-local-only", data, [display], [0], -1

    data = (_gif(4, 2) + _loop(0) + _gce(2, 1) + _frame(0, 0, 4, 2, [0] * 8)
            + _gce(7, 3, 2) + b"\x21\xfe" + _blocks(b"comment")
            + _frame(1, 0, 2, 1, [1, 2])
            + _gce(9, 2, 2) + _frame(0, 1, 3, 1, [3, 3, 2])
            + _frame(3, 0, 1, 1, [1]) + TRAILER)
    expected = [RED * 8, RED + GREEN + RED * 6,
                RED * 4 + WHITE * 2 + RED * 2, RED * 3 + GREEN + CLEAR * 3 + RED]
    yield "partial-disposal", data, expected, [2, 7, 9, 0], 0

    data = (_gif(4, 2, background=2) + _loop(3, b"ANIMEXTS1.0")
            + _gce(4, 2) + _frame(1, 0, 1, 1, [1])
            + _frame(2, 1, 1, 1, [0], local=[WHITE, RED]) + TRAILER)
    yield "opaque-background", data, [BLUE + GREEN + BLUE * 6, BLUE * 6 + WHITE + BLUE], [4, 0], 3

    skip_text = b"\x21\x01\x0c" + bytes(12) + _blocks(b"label")
    data = _gif(1, 1) + _gce(21, 3, 1) + skip_text + _frame(0, 0, 1, 1, [1]) + TRAILER
    yield "control-scope", data, [GREEN], [0], -1


def generated():
    for size in ((1, 1), (9, 15), (31, 17), (128, 129), (257, 253)):
        width, height = size
        for bits in (2, 4, 8):
            rng = random.Random(width * 100 + height + bits)
            palette = rng.randbytes(768)
            sample = bytes(rng.randrange(1 << bits) for _ in range(width * height))
            for interlace in (False, True):
                image = Image.frombytes("P", size, sample)
                image.putpalette(palette)
                output = BytesIO()
                image.save(output, "GIF", interlace=interlace, optimize=False)
                yield f"static-{width}-{height}-{bits}-{interlace}", output.getvalue()

    for transparency in (None, 0):
        for disposal in (1, 2, 3, [1, 2, 3, 1]):
            for optimize in (False, True):
                images = []
                rng = random.Random(28)
                for index in range(4):
                    image = Image.new("P", (73, 61), index)
                    image.putpalette(_palette(TABLE) + bytes(756))
                    for y in range(10 + index, 40 + index):
                        for x in range(14 + index * 4, 33 + index * 4):
                            image.putpixel((x, y), rng.randrange(4))
                    images.append(image)
                output = BytesIO()
                options = {} if transparency is None else {"transparency": transparency}
                images[0].save(output, "GIF", save_all=True, append_images=images[1:], disposal=disposal,
                               optimize=optimize, loop=2, duration=[10, 30, 50, 80], **options)
                yield f"animation-{transparency}-{disposal}-{optimize}", output.getvalue()


def malformed():
    valid = _gif(4, 2) + _loop(0) + _gce(2, 1) + _frame(0, 0, 4, 2, [0] * 8) + TRAILER
    for end in range(len(valid)):
        yield f"truncated-{end}", valid[:end]
    yield "no-image", _gif(2, 2) + TRAILER
    yield "missing-palette", _gif(2, 2, []) + _frame(0, 0, 2, 2, [1] * 4) + TRAILER
    yield "invalid-background", _gif(1, 1, background=4) + TRAILER
    yield "invalid-dimensions", _gif(0, 1) + TRAILER
    yield "version", _gif(1, 1, version=b"GIF99a") + TRAILER
    yield "bounds", _gif(1, 1) + _frame(0, 0, 2, 1, [1, 2]) + TRAILER
    yield "unknown-block", _gif(1, 1) + b"\x22" + TRAILER
    yield "invalid-control", _gif(1, 1) + _gce(1, 7) + TRAILER
    yield "unconsumed-control", valid[:-1] + _gce(6, 2) + TRAILER
    yield "duplicate-control", _gif(1, 1) + _gce(1, 1) + _gce(2, 2) + TRAILER
    yield "malformed-application", _gif(1, 1) + b"\x21\xff\x01x\x00" + TRAILER
    yield "short-indices", _gif(2, 2) + _frame(0, 0, 2, 2, [1] * 3) + TRAILER
    yield "long-indices", _gif(2, 2) + _frame(0, 0, 2, 2, [1] * 5) + TRAILER
    yield "first-entry", _gif(1, 1) + _frame(0, 0, 1, 1, codes=[4, 6, 5]) + TRAILER
    yield "future-entry", _gif(1, 1) + _frame(0, 0, 1, 1, codes=[4, 0, 7, 5]) + TRAILER
    yield "missing-eoi", _gif(1, 1) + _frame(0, 0, 1, 1, codes=[4, 0]) + TRAILER
    yield "invalid-minimum-width", _gif(1, 1) + _frame(0, 0, 1, 1, [0], minimum=1) + TRAILER
    yield "bad-color-index", _gif(1, 1, [RED, GREEN]) + _frame(0, 0, 1, 1, [2]) + TRAILER


def _visible(data):
    return b"".join(data[i:i + 4] if data[i + 3] else CLEAR for i in range(0, len(data), 4))


def verify(driver, directory, ffmpeg):
    source = directory / "ảnh nguồn.gif"
    output = directory / "frames.rgba"

    def run(mode, data, limit=16777216):
        source.write_bytes(data)
        output.unlink(missing_ok=True)
        return subprocess.run([driver, mode, source, output, str(limit)],
                              capture_output=True, check=False)

    def compare(data, name, width, height, pixels, delays, loops):
        for mode in ("stream", "all"):
            result = run(mode, data)
            assert result.returncode == 0 and not result.stderr, (name, mode, result)
            lines = result.stdout.splitlines()
            assert tuple(map(int, lines[-1].split())) == (width, height, loops), (name, mode, lines)
            assert list(map(int, lines[:-1])) == delays, (name, mode, lines)
            actual = output.read_bytes()
            assert actual == pixels, (name, mode, len(actual), len(pixels))

    independent = 0
    for name, data, frames, delays, loops in golden():
        width, height = struct.unpack_from("<HH", data, 6)
        compare(data, name, width, height, b"".join(frames), delays, loops)
        independent += 1
    reference = 0
    ffmpeg_count = 0
    restore_previous = {"animation-None-3-True", "animation-None-[1, 2, 3, 1]-True"}
    for name, data in generated():
        frames = []
        delays = []
        with Image.open(BytesIO(data)) as image:
            width, height = image.size
            count = image.n_frames
            loops = image.info.get("loop", -1)
            for index in range(count):
                image.seek(index)
                frames.append(_visible(image.convert("RGBA").tobytes()))
                delays.append(image.info.get("duration", 0) // 10)
        expected = b"".join(frames)
        if ffmpeg:
            source.write_bytes(data)
            reference_output = subprocess.run(
                [ffmpeg, "-v", "error", "-ignore_loop", "1", "-i", source,
                 "-fps_mode", "passthrough", "-pix_fmt", "rgba", "-f", "rawvideo", "pipe:1"],
                check=True, capture_output=True,
            ).stdout
            ffmpeg_pixels = _visible(reference_output)
            # Pillow and FFmpeg differ on restore-previous after an optimized
            # transparent delta in these fixtures. GIF89a restores the rectangle
            # to its pre-frame samples, as in the scripted disposal test.
            if name in restore_previous:
                expected = ffmpeg_pixels
            else:
                assert ffmpeg_pixels == expected, (name, "FFmpeg")
            ffmpeg_count += 1
        if name not in restore_previous or ffmpeg:
            compare(data, name, width, height, expected, delays, loops)
        if name not in restore_previous:
            reference += 1

    rejected = 0
    for name, data in malformed():
        result = run("all", data)
        assert result.returncode == 1 and b"GIF" in result.stderr and not output.exists(), (name, result)
        rejected += 1

    data = _gif(1, 1) + _frame(0, 0, 1, 1, [1]) + _frame(0, 0, 1, 1, [2]) + TRAILER
    result = run("all", data, 1)
    assert result.returncode == 1 and b"output pixel budget" in result.stderr
    assert run("all", data, 2).returncode == 0
    assert run("stream", data, 1).returncode == 0
    assert run("stream", data, 0).returncode == 1
    probe = run("probe", _gif(2, 3, TABLE, background=1))
    assert probe.returncode == 0 and probe.stdout.split() == [b"2", b"3", b"89a", b"4", b"1"]
    print(f"PASS {independent} scripted GIFs, {reference} Pillow fixtures, "
          f"{ffmpeg_count} FFmpeg comparisons, {rejected} malformed inputs")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("driver", type=Path)
    parser.add_argument("--ffmpeg", type=Path)
    parser.add_argument("--work", type=Path)
    args = parser.parse_args()
    with TemporaryDirectory(prefix="gif-conformance-", dir=args.work) as work:
        verify(args.driver.resolve(), Path(work), args.ffmpeg)
