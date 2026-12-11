"""Generate owned APNG vectors and compare reference canvases with FFmpeg."""

import argparse
from fractions import Fraction
from pathlib import Path
import struct
import subprocess
import zlib

from reference_png import SIGNATURE, chunk, scanlines


def control(seq, frame):
    w, h, x, y, delay_num, delay_den, dispose, blend, _ = frame
    return chunk(b"fcTL", struct.pack(">5I2H2B", seq, w, h, x, y, delay_num, delay_den, dispose, blend))


def rgba_samples(pixel, color, palette, alphas):
    if color == 3:
        index = pixel[0]
        return (*palette[index], alphas[index] if index < len(alphas) else 255)
    if color == 0:
        value = pixel[0]
        return (value,) * 3 + (255,)
    return pixel


def reference(width, height, color, depth, frames, palette, alphas):
    max_value = (1 << max(depth, 8)) - 1
    canvas = [(0, 0, 0, 0)] * (width * height)
    rendered = []
    for frame_index, frame in enumerate(frames):
        w, h, x, y, _, _, dispose, blend, pixels = frame
        previous = canvas[:]
        for dy in range(h):
            for dx in range(w):
                offset = (y + dy) * width + x + dx
                source = rgba_samples(pixels[dy * w + dx], color, palette, alphas)
                if blend == 0:
                    canvas[offset] = source
                elif source[3]:
                    dest = canvas[offset]
                    src_alpha = Fraction(source[3], max_value)
                    dst_alpha = Fraction(dest[3], max_value) * (1 - src_alpha)
                    alpha = src_alpha + dst_alpha
                    samples = [(source[i] * src_alpha + dest[i] * dst_alpha) / alpha for i in range(3)]
                    canvas[offset] = tuple(int(sample + Fraction(1, 2)) for sample in (*samples, alpha * max_value))
        rendered.extend(value for pixel in canvas for value in pixel)
        if dispose == 2 and frame_index:
            canvas = previous
        elif dispose:
            for dy in range(h):
                start = (y + dy) * width + x
                canvas[start:start + w] = [(0, 0, 0, 0)] * w
    return struct.pack(">" + ("H" if depth == 16 else "B") * len(rendered), *rendered)


def rgba(value, count):
    return [value] * count


def make_animation(name, width, height, color, depth, interlaced, plays, default_pixels,
                   included, frames, palette=(), alphas=()):
    def compressed(w, h, pixels):
        if depth == 16:
            raw = b"".join(struct.pack(">4H", *p) for p in pixels)
            return zlib.compress(scanlines(w, h, 8, raw, interlaced))
        raw = b"".join(bytes(p) for p in pixels)
        return zlib.compress(scanlines(w, h, len(pixels[0]), raw, interlaced, depth))

    ihdr = chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, depth, color, 0, 0, interlaced))
    actl = chunk(b"acTL", struct.pack(">2I", len(frames), plays))
    pieces = [ihdr, actl]
    if color == 3:
        pieces.extend([chunk(b"PLTE", bytes(v for p in palette for v in p)), chunk(b"tRNS", bytes(alphas))])
    sequence = 0
    if included:
        pieces.append(control(sequence, frames[0]))
        sequence += 1
    base = compressed(width, height, default_pixels)
    pieces.extend([chunk(b"IDAT", base[:3]), chunk(b"IDAT", base[3:])])
    for frame in frames[int(included):]:
        pieces.append(control(sequence, frame))
        sequence += 1
        data = compressed(frame[0], frame[1], frame[-1])
        for part in (data[:2], b"", data[2:]):
            pieces.append(chunk(b"fdAT", struct.pack(">I", sequence) + part))
            sequence += 1
    pieces.append(chunk(b"IEND"))
    delays = ",".join(f"{f[4]}/{f[5] or 100}" for f in frames)
    samples = reference(width, height, color, depth, frames, palette, alphas)
    return (name, width, height, max(8, depth), plays, delays, samples, pieces)


def cases():
    red = (170, 0, 0, 255)
    blue = (0, 0, 170, 255)
    green = (0, 170, 0, 255)
    base = rgba(red, 12)
    yield make_animation("included", 4, 3, 6, 8, 0, 3, base, True, [
        (4, 3, 0, 0, 1, 5, 0, 0, base),
        (2, 2, 1, 1, 1, 0, 2, 1, rgba((0, 0, 255, 128), 4)),
        (1, 2, 0, 0, 1, 5, 1, 0, rgba(blue, 2)),
        (1, 1, 3, 2, 1, 5, 0, 1, rgba(green, 1)),
    ])
    separate_frames = [
        (2, 1, 0, 0, 1, 5, 2, 1, rgba(blue, 2)),
        (2, 1, 1, 0, 1, 5, 0, 0, rgba(green, 2)),
        (1, 1, 3, 2, 2, 5, 0, 1, rgba((0, 0, 0, 0), 1)),
    ]
    yield make_animation("separate", 4, 3, 6, 8, 0, 0, base, False, separate_frames)
    transparent = rgba((0, 0, 0, 0), 12)
    yield make_animation("separate_reference", 4, 3, 6, 8, 0, 0, transparent, True,
                         [(4, 3, 0, 0, 1, 5, 0, 0, transparent), *separate_frames])
    wide = rgba((65535, 0, 0, 65535), 6)
    wide_frames = [
        (3, 2, 0, 0, 1, 2, 0, 0, wide),
        (2, 1, 1, 1, 2, 3, 1, 1, rgba((0, 65535, 4096, 32768), 2)),
        (1, 1, 0, 0, 1, 5, 0, 1, rgba((10000, 65535, 65535, 65535), 1)),
    ]
    yield make_animation("wide_adam7", 3, 2, 6, 16, 1, 1, wide, True, wide_frames)
    source_frames = [(*frame[:7], 0, frame[-1]) for frame in wide_frames]
    yield make_animation("wide_source", 3, 2, 6, 16, 1, 1, wide, True, source_frames)
    indexed = [(0,), (1,), (2,), (1,), (2,), (0,)]
    yield make_animation("indexed_adam7", 3, 2, 3, 2, 1, 2, indexed, True, [
        (3, 2, 0, 0, 1, 5, 0, 0, indexed),
        (1, 2, 1, 0, 1, 5, 0, 1, [(1,), (2,)]),
    ], [(0, 0, 0), (16, 160, 48), (255, 128, 0)], [0, 255])
    partially = rgba((152, 61, 23, 144), 4)
    yield make_animation("partial_alpha", 2, 2, 6, 8, 0, 1, partially, True, [
        (2, 2, 0, 0, 1, 4, 0, 0, partially),
        (1, 1, 1, 1, 1, 4, 0, 1, rgba((29, 130, 76, 127), 1)),
        (1, 1, 0, 1, 1, 4, 0, 1, rgba((255, 255, 255, 1), 1)),
    ])


def damaged(pieces):
    def replace(index, item):
        return pieces[:index] + [item] + pieces[index + 1:]

    fctl = pieces[2][8:-4]
    fdat = pieces[6][8:-4]
    last_fdat = pieces[8][8:-4]
    corrupt = pieces[6][:-1] + bytes([pieces[6][-1] ^ 1])
    return {
        "missing_actl": pieces[:1] + pieces[2:],
        "duplicate_actl": pieces[:2] + pieces[1:],
        "late_actl": pieces[:1] + pieces[3:5] + [pieces[1]] + pieces[5:],
        "zero_frames": replace(1, chunk(b"acTL", struct.pack(">2I", 0, 1))),
        "few_frames": replace(1, chunk(b"acTL", struct.pack(">2I", 3, 1))),
        "many_frames": replace(1, chunk(b"acTL", struct.pack(">2I", 5, 1))),
        "late_fdat_control": pieces[:5] + [pieces[6], pieces[5]] + pieces[7:],
        "bad_first_sequence": replace(2, chunk(b"fcTL", b"\0\0\0\x01" + fctl[4:])),
        "bad_fdat_sequence": replace(6, chunk(b"fdAT", fdat[4:] + fdat[:4])),
        "bad_fdat_crc": replace(6, corrupt),
        "bad_fdat_zlib": replace(6, chunk(b"fdAT", fdat[:4] + b"\0\0")),
        "short_fdat": replace(6, chunk(b"fdAT", fdat[:3])),
        "no_second_frame_data": [pieces[0], chunk(b"acTL", struct.pack(">2I", 2, 1)), *pieces[2:6], pieces[-1]],
        "bad_fdat_adler": replace(8, chunk(b"fdAT", last_fdat[:-1] + bytes([last_fdat[-1] ^ 1]))),
        "fdAT_after_zlib": replace(8, chunk(b"fdAT", last_fdat + b"\0")),
        "short_fctl": replace(2, chunk(b"fcTL", fctl[:-1])),
        "first_too_narrow": replace(2, chunk(b"fcTL", fctl[:4] + struct.pack(">I", 3) + fctl[8:])),
        "outside_canvas": replace(2, chunk(b"fcTL", fctl[:12] + struct.pack(">I", 1) + fctl[16:])),
        "bad_dispose": replace(2, chunk(b"fcTL", fctl[:-2] + b"\x03" + fctl[-1:])),
        "bad_blend": replace(2, chunk(b"fcTL", fctl[:-1] + b"\x02")),
    }


def make(directory):
    directory.mkdir(parents=True, exist_ok=True)
    contents = []
    first = None
    for name, w, h, depth, plays, delays, rgba, pieces in cases():
        data = SIGNATURE + b"".join(pieces)
        (directory / f"{name}.png").write_bytes(data)
        if name != "separate_reference":
            contents.append((name, data.hex(), w, h, depth, plays, delays, rgba.hex()))
        if first is None:
            first = pieces
    for name, pieces in damaged(first).items():
        contents.append((name, (SIGNATURE + b"".join(pieces)).hex()))
    (directory / "reference.txt").write_text("".join("|".join(map(str, r)) + "\n" for r in contents), encoding="ascii")


def verify(directory, ffmpeg):
    count = 0
    for row in (directory / "reference.txt").read_text(encoding="ascii").splitlines():
        fields = row.split("|")
        if len(fields) == 2:
            continue
        name, _, _, _, depth, _, delays, hex_rgba = fields
        if name == "wide_adam7":
            print("wide_adam7: 16-bit OVER checked against the rational reference (FFmpeg lacks rgba64be OVER)")
            continue
        wide = depth == "16"
        layout = "rgba64be" if wide else "rgba"
        expected = bytes.fromhex(hex_rgba)
        path = directory / f"{name}.png"
        if name == "separate":
            # FFmpeg's demuxer requires IDAT to participate in the animation.
            # Prepend a transparent IDAT frame in an equivalent reference stream.
            path = directory / "separate_reference.png"
            expected = bytes(4 * 3 * 4) + expected
        result = subprocess.run(
            [ffmpeg, "-v", "error", "-i", str(path), "-fps_mode", "passthrough",
             "-f", "rawvideo", "-pix_fmt", layout, "-"],
            check=True, capture_output=True).stdout
        assert len(result) == len(expected), (name, len(result), len(expected))
        if wide:
            want = struct.unpack(">" + "H" * (len(expected) // 2), expected)
            got = struct.unpack(">" + "H" * (len(result) // 2), result)
        else:
            want, got = expected, result
        error = max(abs(a - b) for a, b in zip(want, got))
        # FFmpeg truncates mixed-channel arithmetic where the fixture rounds.
        assert error <= 1, (name, error, next((i, a, b) for i, (a, b) in enumerate(zip(want, got)) if abs(a - b) > 1))
        count += len(delays.split(","))
        equivalent = " (equivalent stream with transparent first frame)" if name == "separate" else ""
        print(f"{name}: every RGBA sample within {error} of FFmpeg{equivalent}")
    print(f"FFmpeg: verified {count} APNG canvases")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--ffmpeg")
    args = parser.parse_args()
    if args.ffmpeg:
        verify(args.directory, args.ffmpeg)
    else:
        make(args.directory)
