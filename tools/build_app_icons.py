"""Home screen icons (PNG) and the tab icon (SVG) from one shape: three rounded bars, the lowest one shorter and
pushed to the right (the Aether icon's shape, mirrored), in the orange on the ink background of the 3분커리 colours.

iOS and Android round or mask the corners themselves, so the PNGs are full squares. The bars span the middle 42% of
the square, well inside Android's maskable safe zone (the middle 80%). Standard library only.
    python3 tools/build_app_icons.py      # writes curri/static/brand/icon-{180,192,512}.png and favicon.svg
"""
import math
import struct
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INK, ORANGE = (0x1f, 0x1e, 0x1c), (0xf6, 0xa7, 0x00)
# On the 512 x 512 grid: (y, x_from, x_to) of each bar's centre line, and the round-capped stroke width.
BARS = [(175.36, 175.36, 336.64), (256.0, 175.36, 336.64), (336.64, 244.48, 336.64)]
STROKE = 43.78
SAMPLES = 4  # per pixel side; 16 samples smooth the round caps


def coverage(size):
    """Share of each pixel inside the bars, by scanline: a capsule's width at height dy is sqrt(r^2 - dy^2) past each end."""
    k, r = size / 512, STROKE / 2 * size / 512
    cover = [[0.0] * size for _ in range(size)]
    step = 1 / SAMPLES
    for row in range(size * SAMPLES):
        y = (row + .5) * step
        line = cover[row // SAMPLES]
        for cy, x0, x1 in BARS:
            dy = abs(y - cy * k)
            if dy >= r:
                continue
            w = math.sqrt(r * r - dy * dy)
            for col in range(max(0, int((x0 * k - w) * SAMPLES + .5)), min(size * SAMPLES, int((x1 * k + w) * SAMPLES + .5))):
                line[col // SAMPLES] += 1 / (SAMPLES * SAMPLES)
    return cover


def png(size):
    rows = bytearray()
    for line in coverage(size):
        rows.append(0)
        for c in line:
            c = min(1.0, c)
            rows += bytes(round(i + (o - i) * c) for i, o in zip(INK, ORANGE))
    chunk = lambda tag, data: struct.pack('>I', len(data)) + tag + data + struct.pack('>I', zlib.crc32(tag + data) & 0xffffffff)
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', size, size, 8, 2, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(bytes(rows), 9)) + chunk(b'IEND', b''))


def favicon():
    d = ' '.join(f'M{x0} {y}H{x1}' for y, x0, x1 in BARS)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" width="512" height="512" role="img" aria-label="3분커리"><title>3분커리</title>'
            f'<rect width="512" height="512" rx="128" fill="#1f1e1c"/><path d="{d}" fill="none" stroke="#f6a700" stroke-width="{STROKE}" stroke-linecap="round"/></svg>\n')


if __name__ == '__main__':
    out = ROOT / 'curri' / 'static' / 'brand'
    (out / 'favicon.svg').write_text(favicon())
    for size in (180, 192, 512):
        path = out / f'icon-{size}.png'
        path.write_bytes(png(size))
        print(path.relative_to(ROOT), path.stat().st_size, 'bytes')
