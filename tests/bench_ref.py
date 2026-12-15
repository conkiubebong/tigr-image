# Generates the 1920x1080 fixtures in work/ and prints Pillow / OpenCV timings (best of 3, ms).
#   python tests/bench_ref.py
import os, io, time
import numpy as np, cv2
from PIL import Image
here = os.path.dirname(os.path.abspath(__file__)); work = os.path.join(os.path.dirname(here), "work")
os.makedirs(work, exist_ok=True)
rng = np.random.default_rng(7)
small = rng.integers(0, 256, (54, 96, 3), dtype=np.uint8)
img = cv2.resize(small, (1920, 1080), interpolation=cv2.INTER_CUBIC).astype(np.int16)
img += rng.integers(-6, 7, img.shape, dtype=np.int16)
img = np.clip(img, 0, 255).astype(np.uint8)
rgba = np.dstack([img, np.clip(img[:, :, 0].astype(np.int16) + 40, 0, 255).astype(np.uint8)])
gray = np.ascontiguousarray(img[:, :, 1])
P = lambda a, m=None: Image.fromarray(a, m)
P(img).save(os.path.join(work, "bench_rgb.png"))
P(rgba).save(os.path.join(work, "bench_rgba.png"))
P(gray).save(os.path.join(work, "bench_gray.png"))
pal = P(img).quantize(256, dither=Image.NONE)
pal.save(os.path.join(work, "bench_pal.png")); pal.save(os.path.join(work, "bench.gif"))
P(img).save(os.path.join(work, "bench_raw.tif"), compression="raw")
P(img).save(os.path.join(work, "bench_deflate.tif"), compression="tiff_adobe_deflate")
open(os.path.join(work, "bench.rgb"), "wb").write(img.tobytes())
def best(f, n=3):
    r = 1e9
    for _ in range(n):
        t = time.perf_counter(); f(); r = min(r, time.perf_counter() - t)
    return round(r * 1000, 1)
def rd(n): return open(os.path.join(work, n), "rb").read()
def pil_dec(n):
    d = rd(n); return lambda: Image.open(io.BytesIO(d)).load()
def cv_dec(n):
    d = np.frombuffer(rd(n), np.uint8); return lambda: cv2.imdecode(d, cv2.IMREAD_UNCHANGED)
def pil_enc(im, fmt, **kw):
    def f(): b = io.BytesIO(); im.save(b, fmt, **kw)
    return f
bgr = np.ascontiguousarray(img[:, :, ::-1])
rows = {
 "png_decode_rgb": (pil_dec("bench_rgb.png"), cv_dec("bench_rgb.png")),
 "png_decode_rgba": (pil_dec("bench_rgba.png"), cv_dec("bench_rgba.png")),
 "png_decode_gray": (pil_dec("bench_gray.png"), cv_dec("bench_gray.png")),
 "png_decode_pal": (pil_dec("bench_pal.png"), None),
 "png_encode_stored": (pil_enc(P(img), "PNG", compress_level=0), lambda: cv2.imencode(".png", bgr, [cv2.IMWRITE_PNG_COMPRESSION, 0])),
 "png_encode_compressed": (pil_enc(P(img), "PNG", compress_level=6), lambda: cv2.imencode(".png", bgr, [cv2.IMWRITE_PNG_COMPRESSION, 6])),
 "gif_decode": (pil_dec("bench.gif"), None),
 "gif_encode": (pil_enc(P(img), "GIF"), None),
 "tiff_decode_raw": (pil_dec("bench_raw.tif"), None),
 "tiff_decode_deflate": (pil_dec("bench_deflate.tif"), None),
}
for k, (a, b) in rows.items():
    print("REF", k, "pil", best(a), "cv2", best(b) if b else "-")
