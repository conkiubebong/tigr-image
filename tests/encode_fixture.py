"""Generate encoder inputs, then verify PNG chunks and the zlib stream."""

import argparse
import random
import struct
import zlib
from pathlib import Path

PASSES = [(0, 0, 8, 8), (4, 0, 8, 8), (0, 4, 4, 8), (2, 0, 4, 4),
          (0, 2, 2, 4), (1, 0, 2, 2), (0, 1, 1, 2)]


def samples_hex(samples):
    return struct.pack(">" + "H" * len(samples), *samples).hex()


def make_case(color, depth, interlaced, width=9, height=7, noise=False):
    channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[color]
    limit = (1 << depth) - 1
    palette = [(250, 4, 71), (72, 3, 254), (32, 204, 111)][:limit + 1] if color == 3 else []
    max_sample = len(palette) - 1 if palette else limit
    pixels = [tuple((i * 239 + c * 1203) % (max_sample + 1) for c in range(channels))
              for i in range(width * height)]
    if noise:
        source = random.Random(537).randbytes(width * height * channels)
        pixels = [source[offset:offset + channels] for offset in range(0, len(source), channels)]
    key = ()
    if color in (0, 2) and height > 1:
        key = pixels[1]
    elif color == 3:
        key = (0, 131)
    rgba = []
    for pixel in pixels:
        if color == 3:
            index = pixel[0]
            rgba.extend(value * 257 for value in (*palette[index], key[index] if index < len(key) else 255))
        else:
            gray = color in (0, 4)
            rgb = (pixel[0],) * 3 if gray else pixel[:3]
            alpha = pixel[-1] if color in (4, 6) else 0 if pixel == key else limit
            rgba.extend(value * 65535 // limit for value in (*rgb, alpha))
    name = f"encode_{color}_{depth}_{interlaced}_{width}x{height}"
    return (name, width, height, color, depth, interlaced,
            samples_hex([sample for pixel in pixels for sample in pixel]),
            bytes(sample for rgb in palette for sample in rgb).hex(),
            samples_hex(key), samples_hex(rgba))


def make_manifest(path):
    depths = {0: (1, 2, 4, 8, 16), 2: (8, 16), 3: (1, 2, 4, 8), 4: (8, 16), 6: (8, 16)}
    cases = [make_case(color, depth, interlaced)
             for color, options in depths.items() for depth in options for interlaced in (0, 1)]
    cases.extend(make_case(0, 8, 0, width, 1) for width in (65533, 65534, 65535))
    cases.append(make_case(6, 16, 1, 1, 1))
    cases.append(make_case(6, 8, 0, 320, 75, noise=True))
    path.write_text("".join("|".join(map(str, row)) + "\n" for row in cases), encoding="ascii")


def chunks(data):
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    pos = 8
    while pos < len(data):
        length = struct.unpack_from(">I", data, pos)[0]
        end = pos + length + 8
        kind = data[pos + 4:pos + 8]
        expected = struct.unpack_from(">I", data, end)[0]
        assert zlib.crc32(data[pos + 4:end]) == expected
        yield kind, data[pos + 8:end]
        pos = end + 4
    assert pos == len(data)


def check_structure(data, width, height, color, depth, interlaced, palette, key, compressed):
    pieces = list(chunks(data))
    assert pieces[0] == (b"IHDR", struct.pack(">IIBBBBB", width, height, depth, color, 0, 0, interlaced))
    assert pieces[-1] == (b"IEND", b"")
    prefix = []
    if palette:
        prefix.append((b"PLTE", palette))
    if key:
        prefix.append((b"tRNS", key))
    assert pieces[1:1 + len(prefix)] == prefix
    blocks = pieces[1 + len(prefix):-1]
    assert blocks and all(kind == b"IDAT" for kind, _ in blocks)
    stream = b"".join(body for _, body in blocks)
    decoder = zlib.decompressobj()
    raw = decoder.decompress(stream)
    assert decoder.eof and not decoder.unused_data and not decoder.unconsumed_tail
    passes = PASSES if interlaced else [(0, 0, 1, 1)]
    channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[color]
    stride = [(len(range(x, width, dx)) * depth * channels + 7) // 8 + 1
              for x, y0, dx, dy in passes if x < width for _ in range(y0, height, dy)]
    assert len(raw) == sum(stride)
    filters = set()
    offset = 0
    for length in stride:
        filters.add(raw[offset])
        offset += length
    assert filters <= set(range(5))
    assert int.from_bytes(stream[-4:], "big") == zlib.adler32(raw)
    if compressed:
        assert all(0 < len(body) <= 65535 for _, body in blocks)
        return filters, len(blocks), (stream[2] >> 1) & 3
    assert filters == {0}
    assert len(blocks) == (len(raw) + 65534) // 65535
    pos = 2
    for index, _ in enumerate(blocks):
        final = index == len(blocks) - 1
        flag, count, inverse = struct.unpack_from("<BHH", stream, pos)
        assert flag == int(final) and inverse == count ^ 65535
        assert count == (len(raw) - 65535 * index if final else 65535)
        pos += count + 5
    assert pos + 4 == len(stream)
    return filters, len(blocks), 0


def verify(manifest, directory, oracle):
    lines = []
    filters = set()
    for line in manifest.read_text(encoding="ascii").splitlines():
        name, width, height, color, depth, interlaced, _, palette, key, rgba = line.split("|")
        data = (directory / f"{name}.png").read_bytes()
        key_bytes = bytes.fromhex(key)
        if int(color) == 3:
            key_bytes = key_bytes[1::2]
        geometry = tuple(map(int, (width, height, color, depth, interlaced)))
        check_structure(data, *geometry, bytes.fromhex(palette), key_bytes, False)
        lines.append("|".join((name, data.hex(), width, height, "", "", rgba, "16")))
        packed = (directory / f"{name}_compressed.png").read_bytes()
        modes, blocks, block_type = check_structure(packed, *geometry, bytes.fromhex(palette), key_bytes, True)
        lines.append("|".join((name + "_compressed", packed.hex(), width, height, "", "", rgba, "16")))
        filters.update(modes)
        if width == "65535":
            assert block_type in (1, 2) and len(packed) < len(data) // 10
            print(f"Repetitive grayscale PNG: {len(data)} -> {len(packed)} bytes")
        if width == "320":
            assert blocks >= 2 and block_type == 0
            print(f"Random RGBA PNG: {len(packed)} bytes across {blocks} compressed-mode IDAT chunks")
    oracle.write_text("\n".join(lines) + "\n", encoding="ascii")
    assert filters == set(range(5))
    print(f"PNG chunk and zlib structure matched in {len(lines)} files with filters {sorted(filters)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--verify", type=Path, nargs=2, metavar=("PNG_DIR", "GO_MANIFEST"))
    args = parser.parse_args()
    if args.verify:
        verify(args.manifest, *args.verify)
    else:
        make_manifest(args.manifest)
