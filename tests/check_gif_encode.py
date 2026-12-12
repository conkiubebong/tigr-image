# SPDX-License-Identifier: MIT OR Apache-2.0
"""Check the Tigr GIF encoder with independent RGBA references."""

import argparse
from io import BytesIO
import math
from pathlib import Path
import random
import subprocess
from tempfile import TemporaryDirectory

from PIL import Image

from check_gif import _visible


def read_pillow(encoded):
    frames = []
    delays = []
    with Image.open(BytesIO(encoded)) as image:
        size = image.size
        loops = image.info.get("loop", -1)
        for index in range(image.n_frames):
            image.seek(index)
            delays.append(image.info.get("duration", 0) // 10)
            frames.append(_visible(image.convert("RGBA").tobytes()))
    return size, loops, delays, frames


def sample(width, height, channels, colors, padding):
    rng = random.Random(width * height + colors + channels)
    palette = [rng.randbytes(channels) for _ in range(colors)]
    if channels == 4:
        palette = [rgb[:3] + bytes([alpha]) for rgb, alpha in
                   zip(palette, ([0, 127, 128, 255] * colors)[:colors])]
    rows = []
    rgba = bytearray()
    for _ in range(height):
        row = [palette[rng.randrange(colors)] for _ in range(width)]
        rows.append(b"".join(row) + bytes([191]) * padding)
        for pixel in row:
            if channels == 1:
                rgba += pixel * 3 + b"\xff"
            elif channels == 3 or pixel[3] >= 128:
                rgba += pixel[:3] + b"\xff"
            else:
                rgba += bytes(4)
    return b"".join(rows), bytes(rgba)


def verify(encoder, decoder, directory, ffmpeg):
    source = directory / "ảnh nguồn.raw"
    target = directory / "ảnh xuất.gif"
    output = directory / "frames.rgba"

    def encode(data, width, height, channels, stride, count=1, repeats=-1, mode="raster", valid=True):
        source.write_bytes(data)
        target.unlink(missing_ok=True)
        args = [encoder, mode, source, target, str(width), str(height), str(channels),
                str(stride), str(count), str(repeats)]
        result = subprocess.run(args, capture_output=True, check=False)
        if not valid:
            assert result.returncode == 1 and b"GIF" in result.stderr and not target.exists(), result
            return b""
        assert result.returncode == 0 and not result.stderr, result
        encoded = target.read_bytes()
        assert encoded[:6] == b"GIF89a" and encoded[-1] == 0x3B
        return encoded

    def compare_tigr(width, height, loops, delays, frames):
        result = subprocess.run([decoder, "stream", target, output, str(width * height)],
                                capture_output=True, check=True)
        assert not result.stderr
        lines = result.stdout.splitlines()
        assert tuple(map(int, lines[-1].split())) == (width, height, loops)
        assert list(map(int, lines[:-1])) == delays
        assert output.read_bytes() == b"".join(frames)

    def compare_ffmpeg(frames):
        if not ffmpeg:
            return
        result = subprocess.run(
            [ffmpeg, "-v", "error", "-ignore_loop", "1", "-i", target, "-fps_mode", "passthrough",
             "-pix_fmt", "rgba", "-f", "rawvideo", "pipe:1"], check=True, capture_output=True,
        )
        assert _visible(result.stdout) == b"".join(frames)

    exact = 0
    for width, height in ((1, 1), (3, 7), (9, 17), (41, 29), (321, 179)):
        for channels in (1, 3, 4):
            for colors in (2, 17, 254 if channels == 4 else 256):
                padding = (width + height) % 5
                stride = width * channels + padding
                data, expected = sample(width, height, channels, colors, padding)
                encoded = encode(data, width, height, channels, stride)
                size, loops, delays, frames = read_pillow(encoded)
                assert size == (width, height) and loops == -1 and delays == [0]
                assert frames == [expected], (width, height, channels, colors)
                compare_tigr(width, height, loops, delays, frames)
                if channels != 1 and (width, colors) in ((9, 17), (321, 256)):
                    compare_ffmpeg(frames)
                exact += 1

    # Exact 256-entry RGB palette, with every value present even if random
    # generation does not happen to use all entries.
    ramp = bytes(range(256))
    rgb = bytes(channel for value in ramp for channel in (value, value ^ 27, value * 7 & 255))
    size, loops, delays, frames = read_pillow(encode(rgb, 256, 1, 3, 768))
    assert frames[0] == bytes(value for i in range(256) for value in (*rgb[3 * i:3 * i + 3], 255))
    assert size == (256, 1) and loops == -1 and delays == [0]
    exact += 1

    quantized = 0
    for channels in (3, 4):
        width, height = 65, 49
        palette = [(255 * x // (width - 1), 5 * y, (x * 13 + y * 7) % 256)
                   for y in range(height) for x in range(width)]
        data = bytes(value for index, pixel in enumerate(palette)
                     for value in (pixel if channels == 3 else (*pixel, 127 if index % 7 == 0 else 255)))
        encoded = encode(data, width, height, channels, width * channels)
        assert encode(data, width, height, channels, width * channels) == encoded
        size, loops, delays, frames = read_pillow(encoded)
        assert size == (width, height) and loops == -1
        assert len(frames) == 1
        error = []
        for index, rgb in enumerate(palette):
            pixel = frames[0][index * 4:index * 4 + 4]
            if channels == 4 and index % 7 == 0:
                assert pixel == bytes(4)
            else:
                assert pixel[3] == 255
                error.extend((a - b) ** 2 for a, b in zip(pixel, rgb))
        psnr = 10 * math.log10(255 ** 2 / (sum(error) / len(error)))
        assert psnr >= 22, (channels, psnr)
        compare_tigr(width, height, loops, delays, frames)
        compare_ffmpeg(frames)
        quantized += 1

    # Binary-alpha frames intentionally remove pixels that were opaque before.
    # This catches incorrect use of retain-previous in the high-level encoder.
    width, height = 27, 19
    rgba_frames = [
        bytes(value for y in range(height) for x in range(width)
              for value in ((x // 3, y // 3, frame * 45, 255)
                            if (x + frame) % 4 else (0, 0, 0, 0)))
        for frame in range(3)
    ]
    encoded = encode(b"".join(rgba_frames), width, height, 4, width * 4, 3, 0)
    size, loops, delays, frames = read_pillow(encoded)
    assert size == (width, height) and loops == 0 and delays == [2, 5, 8]
    assert frames == rgba_frames
    compare_tigr(width, height, loops, delays, frames)
    compare_ffmpeg(frames)

    data = encode(b"", 0, 0, 0, 0, 0, 0, mode="indexed")
    size, loops, delays, frames = read_pillow(data)
    assert size == (17, 13) and loops == 2 and delays == [3, 9, 17]
    palette = [bytes.fromhex(color + "ff") for color in ("c01829", "05561a", "122aac", "faf4ea")]
    base = b"".join(palette[(x + y) & 3] for y in range(13) for x in range(17))
    expected = [base]
    indices = [3, 2, 1, 1, 3, 2]
    for x, y, transparent in ((3, 7, 2), (10, 4, -1)):
        canvas = bytearray(base)
        for index, value in enumerate(indices):
            if value != transparent:
                offset = ((y + index // 3) * 17 + x + index % 3) * 4
                canvas[offset:offset + 4] = palette[value]
        expected.append(bytes(canvas))
    assert frames == expected
    compare_tigr(17, 13, loops, delays, frames)
    compare_ffmpeg(frames)

    invalid = [
        (0, 1, 1, 1, 1, -1), (1, 0, 1, 1, 1, -1), (65536, 1, 1, 1, 1, -1),
        (1, 1, 2, 2, 1, -1), (1, 1, 5, 2, 1, -1), (1, 1, 3, 2, 1, -1),
        (1, 3, 1, 1, 1, -1), (1, 1, 1, 9223372036854775807, 1, -1),
        (1, 1, 1, 1, 0, -1), (1, 1, 1, 1, 3, -1), (1, 1, 1, 2, 1, -2),
        (1, 1, 1, 2, 1, 65536),
    ]
    for case in invalid:
        encode(b"\x01\x04", *case, valid=False)
    print(f"PASS {exact} exact GIF rasters, {quantized} quantized rasters, "
          f"2 animations, {len(invalid)} argument rejections")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("encoder", type=Path)
    parser.add_argument("decoder", type=Path)
    parser.add_argument("--ffmpeg", type=Path)
    parser.add_argument("--work", type=Path)
    args = parser.parse_args()
    with TemporaryDirectory(prefix="gif-encode-", dir=args.work) as work:
        verify(args.encoder.resolve(), args.decoder.resolve(), Path(work), args.ffmpeg)
