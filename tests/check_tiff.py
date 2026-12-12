# SPDX-License-Identifier: MIT OR Apache-2.0
"""Compare TIFF decoding with independent TIFF writers and raster values."""

import argparse
from io import BytesIO
from itertools import product
from pathlib import Path
import struct
import subprocess
import zlib
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image
import tifffile


def _write(pixels, **kwargs):
    output = BytesIO()
    tifffile.imwrite(output, pixels, metadata=None, **kwargs)
    return output.getvalue()


def _network(pixels):
    return pixels.astype(pixels.dtype.newbyteorder(">"), copy=False).tobytes()


def _simple(width, height, bits, pixels, extra=(), photometric=1, compression=1):
    fields = [(256, 3, width), (257, 3, height), (258, 3, bits), (259, 3, compression),
              (262, 3, photometric), (273, 4, 0), (277, 3, 1), (278, 4, height),
              (279, 4, len(pixels)), *extra]
    fields.sort()
    offset = 8 + 2 + 12 * len(fields) + 4
    entries = b"".join(
        struct.pack("<HHI", tag, kind, 1) + (
            struct.pack("<I", offset) if tag == 273 else
            struct.pack("<I", value) if kind == 4 else struct.pack("<H", value) + b"\x00\x00"
        )
        for tag, kind, value in fields
    )
    return b"II\x2a\x00\x08\x00\x00\x00" + struct.pack("<H", len(fields)) + entries + bytes(4) + pixels


def _field_offset(data, tag):
    count = struct.unpack_from("<H", data, 8)[0]
    return next(at for at in range(10, 10 + count * 12, 12)
                if struct.unpack_from("<H", data, at)[0] == tag)


def _set_value(data, tag, value):
    mutable = bytearray(data)
    struct.pack_into("<I", mutable, _field_offset(data, tag) + 8, value)
    return bytes(mutable)


def verify(driver, directory, ffmpeg):
    source = directory / "ảnh nguồn.tiff"
    output = directory / "pixels.raw"

    def run(mode, data, page=0, budget=16777216):
        source.write_bytes(data)
        output.unlink(missing_ok=True)
        return subprocess.run([driver, mode, source, str(page), str(budget), output],
                              capture_output=True, check=False)

    def compare(data, expected, name, page=0, big=False, orientation=1):
        result = run("decode", data, page)
        channels = expected.shape[2] if expected.ndim == 3 else 1
        depth = expected.dtype.itemsize * 8
        geometry = (expected.shape[1], expected.shape[0], channels, depth)
        assert result.returncode == 0 and not result.stderr, (name, result)
        assert tuple(map(int, result.stdout.split())) == geometry, name
        actual = output.read_bytes()
        assert actual == _network(expected), name
        head = run("probe", data, page)
        assert head.returncode == 0 and not head.stderr, (name, head)
        fields = tuple(map(int, head.stdout.split()))
        assert fields[:2] == geometry[:2] and fields[-2:] == (orientation, int(big)), (name, fields)

    trials = 0
    for dtype, big, order, separate, compression, tiled in product(
        ("u1", "u2"), (False, True), ("<", ">"), (False, True), (None, "packbits", "lzw", "deflate"), (False, True)
    ):
        rng = np.random.default_rng(4)
        channels = 4
        pixels = rng.integers(0, 1 << (np.dtype(dtype).itemsize * 8), (23, 41, channels), dtype=dtype)
        opts = dict(photometric="rgb", compression=compression, byteorder=order, bigtiff=big,
                    planarconfig="separate" if separate else "contig", extrasamples=["unassalpha"])
        if tiled:
            opts["tile"] = (16, 16)
        else:
            opts["rowsperstrip"] = 5
        if compression in ("lzw", "deflate"):
            opts["predictor"] = 2
        encoded = _write(pixels.transpose(2, 0, 1) if separate else pixels, **opts)
        compare(encoded, pixels, (dtype, big, order, separate, compression, tiled), big=big)
        trials += 1

    # A large strip with noisy data must exercise the full LZW dictionary.
    pixels = np.random.default_rng(9).integers(0, 256, (79, 521, 3), dtype="u1")
    for comp in ("lzw", "deflate", 32946, "packbits", None):
        blob = _write(pixels, photometric="rgb", compression=comp, rowsperstrip=pixels.shape[0])
        compare(blob, pixels, ("large-strip", comp))
    if ffmpeg:
        answer = subprocess.run(
            [ffmpeg, "-v", "error", "-i", source, "-frames:v", "1", "-pix_fmt", "rgb24",
             "-f", "rawvideo", "pipe:1"], capture_output=True, check=True,
        )
        assert answer.stdout == pixels.tobytes()

    # Directory selection permits different page shapes and stored orientation.
    gray = np.arange(35, dtype="u2").reshape(7, 5) * 1801
    for big in (False, True):
        output_data = BytesIO()
        with tifffile.TiffWriter(output_data, bigtiff=big, byteorder=">") as writer:
            writer.write(pixels, photometric="rgb", compression="packbits", metadata=None)
            writer.write(gray, photometric="miniswhite", compression="deflate", metadata=None,
                         extratags=[(274, "H", 1, 6, False)])
        blob = output_data.getvalue()
        compare(blob, pixels, "first-page", big=big)
        compare(blob, 65535 - gray, "second-page", page=1, big=big, orientation=6)
        missing = run("decode", blob, page=2)
        assert missing.returncode == 1 and b"page index" in missing.stderr and not output.exists()

    # Paletted 8 bpp uses the top eight bits of the TIFF 16-bit color map.
    cmap = np.array([[i * 257 for i in range(256)], [65535 - i * 241 for i in range(256)],
                     [i * 193 for i in range(256)]], dtype="u2")
    palette_pixels = np.arange(35, dtype="u1").reshape(7, 5)
    blob = _write(palette_pixels, photometric="palette", colormap=cmap, compression="lzw", rowsperstrip=3)
    expected_palette = (cmap[:, palette_pixels].transpose(1, 2, 0) >> 8).astype("u1")
    compare(blob, expected_palette, "palette")
    with Image.open(BytesIO(blob)) as image:
        assert image.convert("RGB").tobytes() == expected_palette.tobytes()

    # FillOrder 2 puts the leftmost bilevel sample at the least significant bit.
    packed = _simple(9, 2, 1, b"\x55\x01\xaa\x00", extra=[(266, 3, 2)])
    expected = np.array([[255, 0] * 4 + [255], [0, 255] * 4 + [0]], dtype="u1")
    compare(packed, expected, "lsb-fill")
    mwhite = _simple(3, 1, 4, b"\x08\xf0", photometric=0)
    compare(mwhite, np.array([[255, 119, 0]], dtype="u1"), "miniswhite-nibbles")

    # Associated alpha must be removed before exporting straight-alpha PAM.
    rgba = np.array([[[32, 64, 96, 128], [0, 0, 0, 0], [7, 9, 21, 255]]], dtype="u1")
    expected_rgba = np.array([[[64, 128, 191, 128], [0, 0, 0, 0], [7, 9, 21, 255]]], dtype="u1")
    compare(_write(rgba, photometric="rgb", extrasamples=["assocalpha"]), expected_rgba,
            "associated-rgba")

    valid = _simple(3, 2, 8, bytes(range(6)))
    rejected = []
    rejected.extend((f"truncated-{i}", valid[:i], 0) for i in range(len(valid)))
    tail = 10 + struct.unpack_from("<H", valid, 8)[0] * 12
    cyclic = valid[:tail] + b"\x08\x00\x00\x00" + valid[tail + 4:]
    wrapped = zlib.compress(bytes(range(6)))
    rejected.extend([
        ("cyclic", cyclic, 1),
        ("negative-page", valid, -1),
        ("segment-offset", _set_value(valid, 273, 0xFFFFFFFF), 0),
        ("segment-count", _set_value(valid, 279, 17), 0),
        ("duplicate-tag", _simple(3, 2, 8, bytes(6), extra=[(256, 3, 3)]), 0),
        ("unsupported-photometric", _simple(3, 2, 8, bytes(6), photometric=5), 0),
        ("unsupported-depth", _simple(3, 2, 3, bytes(6)), 0),
        ("unsupported-sample-form", _simple(3, 2, 8, bytes(6), extra=[(339, 3, 2)]), 0),
        ("invalid-compression", _simple(3, 2, 8, bytes(6), compression=7), 0),
        ("invalid-planar", _simple(3, 2, 8, bytes(6), extra=[(284, 3, 3)]), 0),
        ("short-packbits", _simple(3, 2, 8, b"\x01\x00", compression=32773), 0),
        ("oversize-packbits", _simple(3, 2, 8, b"\xf0\x00", compression=32773), 0),
        ("invalid-lzw", _simple(3, 2, 8, b"\x80\x7f\x00", compression=5), 0),
        ("invalid-adler", _simple(3, 2, 8, wrapped[:-1] + bytes((wrapped[-1] ^ 1,)), compression=8), 0),
        ("invalid-bigtiff-header", b"II+\x00\x04\x00\x00\x00" + bytes(8), 0),
    ])
    for name, blob, page in rejected:
        result = run("decode", blob, page=page)
        assert result.returncode == 1 and result.stderr and not result.stdout and not output.exists(), (name, result)
    excess = run("decode", valid, budget=5)
    assert excess.returncode == 1 and b"pixel budget" in excess.stderr
    just_enough = run("decode", valid, budget=6)
    assert just_enough.returncode == 0 and output.read_bytes() == bytes(range(6))
    print(f"PASS {trials} TIFF configuration combinations, 13 additional rasters, {len(rejected)} invalid inputs")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("driver", type=Path)
    parser.add_argument("--ffmpeg", type=Path)
    parser.add_argument("--work", type=Path)
    args = parser.parse_args()
    with TemporaryDirectory(dir=args.work, prefix="tiff-conformance-") as work:
        verify(args.driver.resolve(), Path(work), args.ffmpeg)
