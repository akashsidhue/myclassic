"""Generate seamless 512x512 DirectX RGB normal maps (pure Python stdlib, no downloads).

Reuses periodic fBm & PNG writer from generate_surface_noise.py.
DirectX convention (matching UE5 TC_NORMALMAP with sRGB=False, flip_green_channel=False):
  nx = -dH/du * slope_scale   (R: +X right)
  ny = -dH/dv * slope_scale   (G: flipped vs OpenGL; dark green on top edge of a bump, bright on bottom)
  nz = 1.0                    (B: +Z out)

Run:
  python scripts/generate_normal_maps.py
"""

import math
import random
import struct
import zlib
from pathlib import Path

from generate_surface_noise import _fbm_field

ROOT = Path(__file__).resolve().parents[1]
SIZE = 512


def _write_png_rgb(path: Path, size: int, rgb_bytes: bytes) -> None:
    def chunk(ctype: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(ctype + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + ctype + data + struct.pack(">I", crc)

    stride = size * 3
    raw = bytearray()
    for y in range(size):
        raw.append(0)
        raw.extend(rgb_bytes[y * stride : (y + 1) * stride])

    ihdr = struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0)  # 8-bit RGB
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(bytes(raw), 6)) + chunk(b"IEND", b"")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(png)


def _periodic_cells(size: int, count: int, seed: int) -> list[float]:
    """Periodic cellular peak heightfield (pebbled leather grain)."""
    rng = random.Random(seed)
    pts = [[(rng.random(), rng.random()) for _ in range(count)] for _ in range(count)]
    field = [0.0] * (size * size)
    min_v, max_v = 1e9, -1e9
    for y in range(size):
        gy = (y / size) * count
        cy = int(gy)
        for x in range(size):
            gx = (x / size) * count
            cx = int(gx)
            d1 = 99.0
            d2 = 99.0
            for oy in (-1, 0, 1):
                ny = (cy + oy) % count
                for ox in (-1, 0, 1):
                    nx = (cx + ox) % count
                    px, py = pts[ny][nx]
                    dx = (cx + ox + px) - gx
                    dy = (cy + oy + py) - gy
                    d = math.sqrt(dx * dx + dy * dy)
                    if d < d1:
                        d2 = d1
                        d1 = d
                    elif d < d2:
                        d2 = d
            # Rounded raised pebble dome with crisp creases between cells
            val = max(0.0, min(1.0, (d2 - d1) * 1.4))
            val = math.pow(val, 0.55)
            field[y * size + x] = val
            if val < min_v:
                min_v = val
            if val > max_v:
                max_v = val
    span = max(1e-6, max_v - min_v)
    return [(v - min_v) / span for v in field]


def _stone_wall_height(size: int, seed: int) -> list[float]:
    """Coursed ashlar basalt retaining wall blocks with recessed mortar joints + stone face pitting."""
    fine = _fbm_field(size, [(16, 0.35), (32, 0.30), (64, 0.20), (128, 0.15)], seed=seed)
    coarse = _fbm_field(size, [(4, 0.50), (8, 0.30), (16, 0.20)], seed=seed + 17)
    rng = random.Random(seed + 99)
    rows = 4
    cols = 4
    row_h = size / rows
    col_w = size / cols
    block_bias = [[rng.uniform(0.76, 1.0) for _ in range(cols)] for _ in range(rows)]
    mortar = 6.0  # pixels half-width of recessed mortar bevel

    # Periodic weathered stone wobble damped smoothly at tile borders so wrap seam stays <1.15.
    wobble_x = _fbm_field(size, [(4, 0.55), (8, 0.30), (16, 0.15)], seed=seed + 41)
    wobble_y = _fbm_field(size, [(4, 0.55), (8, 0.30), (16, 0.15)], seed=seed + 63)
    field = [0.0] * (size * size)
    for y in range(size):
        vy = y / size
        damp_y = math.sin(math.pi * vy) ** 2
        for x in range(size):
            vx = x / size
            damp = damp_y * (math.sin(math.pi * vx) ** 2)
            i = y * size + x
            wy = (y + 0.5 * row_h + (wobble_y[i] - 0.5) * 14.0 * damp) % size
            r = int(wy // row_h) % rows
            ry = wy % row_h
            dy_edge = min(ry, row_h - ry)
            x_shift = (col_w * 0.5) if (r % 2 == 1) else 0.0
            sx = (x + 0.5 * col_w + x_shift + (wobble_x[i] - 0.5) * 16.0 * damp) % size
            c = int(sx // col_w) % cols
            rx = sx % col_w
            dx_edge = min(rx, col_w - rx)
            edge = min(dx_edge, dy_edge) - fine[i] * 3.0
            t = max(0.0, min(1.0, (edge - 2.0) / (mortar + 3.0)))
            bevel = t * t * (3.0 - 2.0 * t)
            stone_face = block_bias[r][c] * (0.58 + 0.28 * coarse[i] + 0.14 * fine[i])
            field[i] = 0.14 * fine[i] + bevel * stone_face
    return field


def _height_to_dx_normal_rgb(height: list[float], size: int, slope_scale: float) -> tuple[bytes, float, float]:
    """Convert periodic heightfield [0..1] to DirectX RGB normal map bytes + seam check metrics."""
    out = bytearray(size * size * 3)
    idx = 0
    for y in range(size):
        ym = (y - 1) % size
        yp = (y + 1) % size
        for x in range(size):
            xm = (x - 1) % size
            xp = (x + 1) % size
            dhdx = (height[y * size + xp] - height[y * size + xm]) * 0.5 * slope_scale
            dhdy = (height[yp * size + x] - height[ym * size + x]) * 0.5 * slope_scale
            # DirectX tangent normal: nx = -dH/du, ny = -dH/dv (green flipped vs OpenGL), nz = 1
            nx = -dhdx
            ny = -dhdy
            nz = 1.0
            inv_len = 1.0 / math.sqrt(nx * nx + ny * ny + nz * nz)
            out[idx] = max(0, min(255, int(round((nx * inv_len * 0.5 + 0.5) * 255.0))))
            out[idx + 1] = max(0, min(255, int(round((ny * inv_len * 0.5 + 0.5) * 255.0))))
            out[idx + 2] = max(0, min(255, int(round((nz * inv_len * 0.5 + 0.5) * 255.0))))
            idx += 3

    # Seam ratio: edge adjacent-pixel diff divided by interior adjacent-pixel diff (~1.0 means zero seam!)
    stride = size * 3
    dx_seam = sum(abs(out[y * stride + c] - out[y * stride + stride - 3 + c]) for y in range(size) for c in range(3)) / (size * 3 * 255.0)
    dx_mid = sum(abs(out[y * stride + (size // 2) * 3 + c] - out[y * stride + (size // 2 - 1) * 3 + c]) for y in range(size) for c in range(3)) / (size * 3 * 255.0)
    dy_seam = sum(abs(out[x * 3 + c] - out[(size - 1) * stride + x * 3 + c]) for x in range(size) for c in range(3)) / (size * 3 * 255.0)
    dy_mid = sum(abs(out[(size // 2) * stride + x * 3 + c] - out[(size // 2 - 1) * stride + x * 3 + c]) for x in range(size) for c in range(3)) / (size * 3 * 255.0)
    return bytes(out), dx_seam / max(1e-5, dx_mid), dy_seam / max(1e-5, dy_mid)


def _blend(a: list[float], b: list[float], wa: float) -> list[float]:
    wb = 1.0 - wa
    return [av * wa + bv * wb for av, bv in zip(a, b)]


def main() -> None:
    specs = [
        (
            ROOT / "Art" / "env" / "T_Nrm_Asphalt.png",
            _blend(
                _fbm_field(SIZE, [(16, 0.20), (32, 0.30), (64, 0.30), (128, 0.20)], seed=101),
                _fbm_field(SIZE, [(64, 0.35), (128, 0.40), (256, 0.25)], seed=102),
                0.55,
            ),
            11.0,
        ),
        (
            ROOT / "Art" / "env" / "T_Nrm_Ground.png",
            _blend(
                _fbm_field(SIZE, [(6, 0.40), (12, 0.30), (24, 0.20), (48, 0.10)], seed=201),
                _fbm_field(SIZE, [(32, 0.35), (64, 0.35), (128, 0.30)], seed=202),
                0.65,
            ),
            18.0,
        ),
        (
            ROOT / "Art" / "env" / "T_Nrm_StoneWall.png",
            _stone_wall_height(SIZE, seed=301),
            11.0,
        ),
        (
            ROOT / "Art" / "env" / "T_Nrm_Concrete.png",
            _blend(
                _periodic_cells(SIZE, count=14, seed=401),
                _fbm_field(SIZE, [(24, 0.35), (48, 0.35), (96, 0.30)], seed=402),
                0.28,
            ),
            7.0,
        ),
        (
            ROOT / "Art" / "classic_350" / "T_Nrm_Leather.png",
            _blend(
                _periodic_cells(SIZE, count=22, seed=501),
                _fbm_field(SIZE, [(32, 0.5), (64, 0.5)], seed=502),
                0.85,
            ),
            14.0,
        ),
        (
            ROOT / "Art" / "classic_350" / "T_Nrm_CastMetal.png",
            _fbm_field(SIZE, [(24, 0.20), (48, 0.30), (96, 0.30), (192, 0.20)], seed=601),
            20.0,
        ),
    ]

    for path, height, slope in specs:
        rgb, seam_rx, seam_ry = _height_to_dx_normal_rgb(height, SIZE, slope)
        _write_png_rgb(path, SIZE, rgb)
        assert seam_rx < 1.35 and seam_ry < 1.35, f"{path.name} seam ratio too high: rx={seam_rx:.2f} ry={seam_ry:.2f}"
        print(f"OK: {path.name} ({SIZE}x{SIZE} DX RGB, {path.stat().st_size} bytes, seam ratio x={seam_rx:.2f} y={seam_ry:.2f})")

    # Verify DirectX green-channel convention on a single centered peak: top edge must have G < 128, bottom G > 128
    bump = [math.exp(-(((x - 16) ** 2 + (y - 16) ** 2) / 18.0)) for y in range(32) for x in range(32)]
    b_rgb, _, _ = _height_to_dx_normal_rgb(bump, 32, 10.0)
    top_g = b_rgb[(12 * 32 + 16) * 3 + 1]
    bot_g = b_rgb[(20 * 32 + 16) * 3 + 1]
    left_r = b_rgb[(16 * 32 + 12) * 3]
    right_r = b_rgb[(16 * 32 + 20) * 3]
    assert top_g < 120 and bot_g > 136, f"DX green polarity wrong: top_g={top_g} bot_g={bot_g}"
    assert left_r < 120 and right_r > 136, f"DX red polarity wrong: left_r={left_r} right_r={right_r}"
    print(f"POLARITY OK (DirectX): top_g={top_g} bot_g={bot_g} left_r={left_r} right_r={right_r}")


if __name__ == "__main__":
    main()
