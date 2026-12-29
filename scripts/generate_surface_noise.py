"""Generate one seamless, tileable 512x512 RGBA surface noise texture (pure Python stdlib).

Channels (linear, sRGB=False):
  R: low-frequency periodic fBm patches (macro color variation)
  G: high-frequency periodic grain fBm (fine roughness variation)
  B: wrapped dG/dx slope encoded to [0..1] (subtle world-space normal X)
  A: wrapped dG/dy slope encoded to [0..1] (subtle world-space normal Y)

Run:
  python scripts/generate_surface_noise.py
"""

import math
import random
import struct
import zlib
from pathlib import Path

OUT_PATH = Path(__file__).resolve().parents[1] / "Art" / "env" / "T_SurfaceNoise.png"
SIZE = 512


def _make_grid(period: int, rng: random.Random):
    return [[rng.random() for _ in range(period)] for _ in range(period)]


def _smoothstep(t: float) -> float:
    return t * t * (3.0 - 2.0 * t)


def _sample_periodic(grid, period: int, u: float, v: float) -> float:
    x = (u * period) % period
    y = (v * period) % period
    x0 = int(x) % period
    y0 = int(y) % period
    x1 = (x0 + 1) % period
    y1 = (y0 + 1) % period
    fx = _smoothstep(x - math.floor(x))
    fy = _smoothstep(y - math.floor(y))
    a = grid[y0][x0]
    b = grid[y0][x1]
    c = grid[y1][x0]
    d = grid[y1][x1]
    ab = a + (b - a) * fx
    cd = c + (d - c) * fx
    return ab + (cd - ab) * fy


def _fbm_field(size: int, octaves: list[tuple[int, float]], seed: int) -> list[float]:
    rng = random.Random(seed)
    grids = [(_make_grid(p, rng), p, w) for p, w in octaves]
    inv_w = 1.0 / sum(w for _, w in octaves)
    field = [0.0] * (size * size)
    min_v, max_v = 1e9, -1e9
    for y in range(size):
        v = y / size
        row_off = y * size
        for x in range(size):
            u = x / size
            val = 0.0
            for g, p, w in grids:
                val += _sample_periodic(g, p, u, v) * w
            val *= inv_w
            field[row_off + x] = val
            if val < min_v:
                min_v = val
            if val > max_v:
                max_v = val
    span = max(1e-6, max_v - min_v)
    return [(val - min_v) / span for val in field]


def _write_png_rgba(path: Path, size: int, rgba_bytes: bytes) -> None:
    def chunk(ctype: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(ctype + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + ctype + data + struct.pack(">I", crc)

    stride = size * 4
    raw = bytearray()
    for y in range(size):
        raw.append(0)  # filter type None
        raw.extend(rgba_bytes[y * stride : (y + 1) * stride])

    ihdr = struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)  # 8-bit RGBA
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(bytes(raw), 6)) + chunk(b"IEND", b"")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(png)


def main() -> None:
    # R: large soft patches (period 4 -> 16); G: fine mineral grain (period 16 -> 128)
    macro = _fbm_field(SIZE, [(4, 0.50), (8, 0.30), (16, 0.20)], seed=1337)
    fine = _fbm_field(SIZE, [(16, 0.30), (32, 0.30), (64, 0.25), (128, 0.15)], seed=4242)

    out = bytearray(SIZE * SIZE * 4)
    idx = 0
    for y in range(SIZE):
        ym = (y - 1) % SIZE
        yp = (y + 1) % SIZE
        for x in range(SIZE):
            xm = (x - 1) % SIZE
            xp = (x + 1) % SIZE
            i = y * SIZE + x
            dx = (fine[y * SIZE + xp] - fine[y * SIZE + xm]) * 6.0
            dy = (fine[yp * SIZE + x] - fine[ym * SIZE + x]) * 6.0
            out[idx] = max(0, min(255, int(round(macro[i] * 255.0))))
            out[idx + 1] = max(0, min(255, int(round(fine[i] * 255.0))))
            out[idx + 2] = max(0, min(255, int(round((0.5 + 0.5 * dx) * 255.0))))
            out[idx + 3] = max(0, min(255, int(round((0.5 + 0.5 * dy) * 255.0))))
            idx += 4

    _write_png_rgba(OUT_PATH, SIZE, bytes(out))

    # Self-check: verify seamless wrap edges and healthy channel spread
    edge_dx = sum(abs(macro[y * SIZE] - macro[y * SIZE + SIZE - 1]) for y in range(SIZE)) / SIZE
    edge_dy = sum(abs(macro[x] - macro[(SIZE - 1) * SIZE + x]) for x in range(SIZE)) / SIZE
    assert edge_dx < 0.08 and edge_dy < 0.08, f"Seam discontinuity too high: dx={edge_dx:.3f} dy={edge_dy:.3f}"
    print(f"OK: {OUT_PATH.name} ({SIZE}x{SIZE} RGBA, {OUT_PATH.stat().st_size} bytes, seam dx={edge_dx:.4f} dy={edge_dy:.4f})")


if __name__ == "__main__":
    main()
