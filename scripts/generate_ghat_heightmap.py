"""Generate a 2017x2017 16-bit Western Ghats heightmap shaped around the 14-point road.

Matches UE 5.4 OpenWorld World Partition Landscape exactly:
  origin = (-100800, -100800, 100) cm, scale = (100, 100, 100) cm -> 2016 x 2016 m
  world_z_m = 1.0 + (h_u16 - 32768) * (1.0 / 128.0)   [-255 m .. +257 m]

Shaping:
  - -Y (north/left) side of road: rising forested Sahyadri hills + rocky cliff faces (up to ~+135 m)
  - +Y (south/right, parapet) side of road: valley drop (~-55 m) with rolling distant ridges across valley
  - Road corridor (|d| <= 5.8 m): carved strictly 0.55 m below road surface (never pokes through)
  - Chai Tapri pull-out pad (172 m, 6.2 m): flat solid ground at 8.58 m (under stall base at 8.60 m)

Outputs:
  - Art/western_ghats/T_GhatsHeightmap_2017.png (canonical 16-bit grayscale PNG)

Run:
  python scripts/generate_ghat_heightmap.py
"""

import math
import random
import struct
import zlib
from pathlib import Path

OUT_DIR = Path(__file__).resolve().parents[1] / "Art" / "western_ghats"
RES = 2017
HALF_M = 1008.0  # 2016 x 2016 m total span
ACTOR_Z_M = 1.0
Z_SCALE_M = 1.0 / 128.0  # UE5 Landscape Z scale=100 cm -> 1/128 m per uint16 step

# Exact 14-point road spline from L_WesternGhats (in meters, world space)
ROAD_PTS_M = [
    (0.0, 0.0, 0.80),
    (36.0, 1.2, 1.60),
    (72.0, 9.5, 3.00),
    (106.0, 23.0, 5.00),
    (140.0, 26.0, 7.00),
    (172.0, 14.0, 9.00),
    (206.0, -2.0, 11.00),
    (242.0, -14.5, 12.90),
    (278.0, -12.0, 14.80),
    (312.0, 3.5, 16.60),
    (348.0, 19.0, 18.30),
    (386.0, 22.0, 19.80),
    (424.0, 10.5, 21.00),
    (462.0, -2.5, 21.80),
]
TAPRI_XY_M = (172.0, 6.2)
TAPRI_Z_M = 8.58


def _smoothstep(t: float) -> float:
    t = 0.0 if t < 0.0 else (1.0 if t > 1.0 else t)
    return t * t * (3.0 - 2.0 * t)


def _catmull_rom_samples(pts, per_seg: int = 16):
    """Dense polyline approximating UE5 spline smoothly in XY and Z."""
    out = []
    n = len(pts)
    for i in range(n - 1):
        p0 = pts[max(0, i - 1)]
        p1 = pts[i]
        p2 = pts[i + 1]
        p3 = pts[min(n - 1, i + 2)]
        for s in range(per_seg):
            t = s / per_seg
            t2 = t * t
            t3 = t2 * t
            row = []
            for k in range(3):
                v = 0.5 * (
                    (2.0 * p1[k])
                    + (-p0[k] + p2[k]) * t
                    + (2.0 * p0[k] - 5.0 * p1[k] + 4.0 * p2[k] - p3[k]) * t2
                    + (-p0[k] + 3.0 * p1[k] - 3.0 * p2[k] + p3[k]) * t3
                )
                row.append(v)
            out.append((row[0], row[1], row[2]))
    out.append(pts[-1])
    return out


def _make_fbm_grid(grid_res: int, octaves: list[tuple[int, float]], seed: int):
    rng = random.Random(seed)
    layers = [([[rng.random() for _ in range(p)] for _ in range(p)], p, w) for p, w in octaves]
    inv_w = 1.0 / sum(w for _, w in octaves)
    data = [[0.0] * grid_res for _ in range(grid_res)]
    for j in range(grid_res):
        v = j / (grid_res - 1)
        row = data[j]
        for i in range(grid_res):
            u = i / (grid_res - 1)
            val = 0.0
            for g, p, w in layers:
                x = u * (p - 1)
                y = v * (p - 1)
                x0 = int(x)
                y0 = int(y)
                x1 = min(p - 1, x0 + 1)
                y1 = min(p - 1, y0 + 1)
                fx = x - x0
                fy = y - y0
                fx = fx * fx * (3.0 - 2.0 * fx)
                fy = fy * fy * (3.0 - 2.0 * fy)
                a = g[y0][x0]
                b = g[y0][x1]
                c = g[y1][x0]
                d = g[y1][x1]
                val += ((a + (b - a) * fx) + ((c + (d - c) * fx) - (a + (b - a) * fx)) * fy) * w
            row[i] = val * inv_w
    return data


def _sample_grid(grid, g_max: int, u: float, v: float) -> float:
    x = max(0.0, min(1.0, u)) * g_max
    y = max(0.0, min(1.0, v)) * g_max
    x0 = int(x)
    y0 = int(y)
    x1 = g_max if x0 >= g_max else x0 + 1
    y1 = g_max if y0 >= g_max else y0 + 1
    fx = x - x0
    fy = y - y0
    r0 = grid[y0]
    r1 = grid[y1]
    a = r0[x0] + (r0[x1] - r0[x0]) * fx
    b = r1[x0] + (r1[x1] - r1[x0]) * fx
    return a + (b - a) * fy


def _nearest_road(px: float, py: float, poly):
    """Return (abs_dist_m, signed_dist_m (+ = valley/+Y, - = hill/-Y), road_z_m)."""
    best_d2 = 1e18
    best_z = 0.8
    best_side = 1.0
    for i in range(len(poly) - 1):
        ax, ay, az = poly[i]
        bx, by, bz = poly[i + 1]
        dx = bx - ax
        dy = by - ay
        seg_l2 = dx * dx + dy * dy
        t = 0.0 if seg_l2 < 1e-8 else ((px - ax) * dx + (py - ay) * dy) / seg_l2
        if t < 0.0:
            t = 0.0
        elif t > 1.0:
            t = 1.0
        cx = ax + dx * t
        cy = ay + dy * t
        ex = px - cx
        ey = py - cy
        d2 = ex * ex + ey * ey
        if d2 < best_d2:
            best_d2 = d2
            best_z = az + (bz - az) * t
            # Cross product of road tangent (+X general) with offset: positive on +Y side (valley)
            cross = dx * ey - dy * ex
            best_side = 1.0 if cross >= 0.0 else -1.0
    d = math.sqrt(best_d2)
    return d, d * best_side, best_z


def _write_png(path: Path, width: int, height: int, bit_depth: int, color_type: int, raw_rows: bytes) -> None:
    def chunk(ctype: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + ctype + data + struct.pack(">I", zlib.crc32(ctype + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", width, height, bit_depth, color_type, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw_rows, 6)) + chunk(b"IEND", b"")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(png)


def _interp_road_by_x(wx: float):
    """Smooth monotonic centerline Y(x), Z(x) along the 14-point climb road (zero Voronoi seams!)."""
    if wx <= ROAD_PTS_M[0][0]:
        return ROAD_PTS_M[0][1], ROAD_PTS_M[0][2]
    if wx >= ROAD_PTS_M[-1][0]:
        return ROAD_PTS_M[-1][1], ROAD_PTS_M[-1][2]
    for i in range(len(ROAD_PTS_M) - 1):
        x0, y0, z0 = ROAD_PTS_M[i]
        x1, y1, z1 = ROAD_PTS_M[i + 1]
        if wx <= x1:
            t = _smoothstep((wx - x0) / max(1e-6, x1 - x0))
            return y0 + (y1 - y0) * t, z0 + (z1 - z0) * t
    return ROAD_PTS_M[-1][1], ROAD_PTS_M[-1][2]


def eval_macro_height_m(wx: float, wy: float, fbm, ridge, g_max: int) -> float:
    u = (wx + HALF_M) / (2.0 * HALF_M)
    v = (wy + HALF_M) / (2.0 * HALF_M)
    n_macro = _sample_grid(fbm, g_max, u, v)
    n_ridge = _sample_grid(ridge, g_max, u, v)
    # Softened ridge power (1.25 vs 2.0) removes steep faceted ridge walls near the far border.
    ridge_shape = math.pow(max(0.0, 1.0 - abs(2.0 * n_ridge - 1.0)), 1.25)

    # Broad mountain/valley macro relief uses smooth Y(x), Z(x) -> zero Voronoi cliff lines anywhere!
    ry_s, rz_s = _interp_road_by_x(wx)
    dy_s = wy - ry_s  # negative = north/hillside (-Y), positive = south/valley (+Y)
    abs_dy = abs(dy_s)

    t_hill = _smoothstep((abs_dy - 8.0) / 150.0)
    far_hill = _smoothstep((abs_dy - 8.0) / 480.0)
    hill_z = rz_s - 0.55 + t_hill * (40.0 + 34.0 * ridge_shape) + far_hill * (48.0 * n_macro + 20.0 * ridge_shape)

    drop_t = _smoothstep((abs_dy - 8.0) / 115.0)
    valley_z = rz_s - 0.55 - drop_t * (50.0 + 18.0 * n_macro)
    far_ridge_t = _smoothstep((abs_dy - 220.0) / 420.0)
    valley_z += far_ridge_t * (72.0 * n_macro + 38.0 * ridge_shape)

    side_blend = _smoothstep((dy_s + 26.0) / 52.0)  # 0 = hill (-Y), 1 = valley (+Y)
    target = hill_z + (valley_z - hill_z) * side_blend

    end_x = max(0.0, -wx, wx - 462.0)
    if end_x > 0.0:
        et = _smoothstep(end_x / 240.0)
        neutral_z = rz_s - 0.55 + 32.0 * n_macro + 30.0 * ridge_shape
        target = target + (neutral_z - target) * et

    # Taper outer 120 m border smoothly to eliminate cliff walls at the map edge.
    edge_d = min(HALF_M - abs(wx), HALF_M - abs(wy))
    if edge_d < 120.0:
        eb = _smoothstep(edge_d / 120.0)
        edge_base = 12.0 + 18.0 * n_macro
        target = edge_base + (target - edge_base) * eb

    return max(-120.0, min(215.0, target))


def apply_corridor_and_tapri(wx: float, wy: float, macro_z: float, poly) -> float:
    """Full 1.0 m resolution road corridor with asymmetric berm + Chai Tapri terrace."""
    target = macro_z
    dist, signed_d, rz = _nearest_road(wx, wy, poly)
    if dist < 28.0:
        if dist <= 4.30:
            # Strictly under roadbed deck so terrain never pokes through asphalt.
            target = rz - 0.52
        elif signed_d < 0.0:
            # Hillside (-Y, unguarded): ramp flush to rz-0.06 m at shoulder edge (4.90 m) -> zero 30 deg wheelie!
            if dist <= 4.90:
                bt = _smoothstep((dist - 4.30) / 0.60)
                target = (rz - 0.52) + ((rz - 0.06) - (rz - 0.52)) * bt
            else:
                blend = _smoothstep((dist - 4.90) / 23.1)
                berm_z = rz - 0.06
                target = berm_z + (max(target, berm_z) - berm_z) * blend
        else:
            # Valley (+Y, parapet-guarded): keep <= rz-0.48 m past shoulder edge, then drop smoothly.
            if dist <= 6.20:
                target = min(target, rz - 0.48)
            else:
                blend = _smoothstep((dist - 6.20) / 21.8)
                target = (rz - 0.48) + (target - (rz - 0.48)) * blend

    # Flat solid pull-out terrace for Chai Tapri (172 m, 6.2 m)
    td = math.hypot(wx - TAPRI_XY_M[0], wy - TAPRI_XY_M[1])
    if td < 14.0:
        tb = _smoothstep((td - 6.0) / 8.0)
        target = TAPRI_Z_M + (target - TAPRI_Z_M) * tb

    return max(-120.0, min(215.0, target))


def eval_world_height_m(wx: float, wy: float, poly, fbm, ridge, g_max: int) -> float:
    return apply_corridor_and_tapri(wx, wy, eval_macro_height_m(wx, wy, fbm, ridge, g_max), poly)


def main() -> None:
    poly = _catmull_rom_samples(ROAD_PTS_M, per_seg=10)
    g_res = 257
    g_max = g_res - 1
    fbm = _make_fbm_grid(g_res, [(4, 0.45), (8, 0.28), (16, 0.16), (32, 0.08), (64, 0.03)], seed=2026)
    ridge = _make_fbm_grid(g_res, [(5, 0.50), (11, 0.30), (23, 0.20)], seed=7331)

    # Compute macro hills on a 505x505 lattice (fast & smooth); carve road corridor at full 2017x2017 (1.0 m)!
    coarse_n = 505
    step_c = (2.0 * HALF_M) / (coarse_n - 1)
    coarse = [[0.0] * coarse_n for _ in range(coarse_n)]
    for j in range(coarse_n):
        wy = -HALF_M + j * step_c
        row = coarse[j]
        for i in range(coarse_n):
            wx = -HALF_M + i * step_c
            row[i] = eval_macro_height_m(wx, wy, fbm, ridge, g_max)

    # Upsample macro to 2017x2017, apply full-res road corridor only inside AABB, pack 16-bit grayscale
    px_min = min(p[0] for p in ROAD_PTS_M) - 32.0
    px_max = max(p[0] for p in ROAD_PTS_M) + 32.0
    py_min = min(p[1] for p in ROAD_PTS_M) - 32.0
    py_max = max(p[1] for p in ROAD_PTS_M) + 32.0
    raw16 = bytearray()
    min_z, max_z = 1e9, -1e9
    c_max = coarse_n - 1
    for j in range(RES):
        wy = -HALF_M + (j / (RES - 1)) * (2.0 * HALF_M)
        in_y = py_min <= wy <= py_max
        gy = (j / (RES - 1)) * c_max
        y0 = int(gy)
        y1 = c_max if y0 >= c_max else y0 + 1
        fy = gy - y0
        r0 = coarse[y0]
        r1 = coarse[y1]
        raw16.append(0)
        row16 = bytearray(RES * 2)
        for i in range(RES):
            gx = (i / (RES - 1)) * c_max
            x0 = int(gx)
            x1 = c_max if x0 >= c_max else x0 + 1
            fx = gx - x0
            a = r0[x0] + (r0[x1] - r0[x0]) * fx
            b = r1[x0] + (r1[x1] - r1[x0]) * fx
            z = a + (b - a) * fy
            if in_y:
                wx = -HALF_M + (i / (RES - 1)) * (2.0 * HALF_M)
                if px_min <= wx <= px_max:
                    z = apply_corridor_and_tapri(wx, wy, z, poly)
            if z < min_z:
                min_z = z
            if z > max_z:
                max_z = z
            h = int(round(32768.0 + (z - ACTOR_Z_M) / Z_SCALE_M))
            h = 0 if h < 0 else (65535 if h > 65535 else h)
            row16[i * 2] = (h >> 8) & 0xFF
            row16[i * 2 + 1] = h & 0xFF
        raw16.extend(row16)

    p16 = OUT_DIR / "T_GhatsHeightmap_2017.png"
    _write_png(p16, RES, RES, 16, 0, bytes(raw16))

    # Self-checks: road deck clear, asymmetric berm flush on hill (-Y) & recessed on valley (+Y), Chai Tapri solid
    for idx, (rx, ry, rz) in enumerate(ROAD_PTS_M):
        hz = eval_world_height_m(rx, ry, poly, fbm, ridge, g_max)
        assert hz <= rz - 0.35, f"Terrain pokes too close at road pt {idx}: terrain={hz:.2f}m road={rz:.2f}m"
    # Verify hillside shoulder edge (dist=4.90m, -Y) is gentle, valley edge stays recessed
    rx_t, ry_t, rz_t = ROAD_PTS_M[0]
    hz_hill_edge = eval_world_height_m(rx_t, ry_t - 4.90, poly, fbm, ridge, g_max)
    hz_val_edge = eval_world_height_m(rx_t, ry_t + 4.90, poly, fbm, ridge, g_max)
    assert abs(hz_hill_edge - (rz_t - 0.06)) < 0.08, f"Hillside berm not flush: {hz_hill_edge:.2f} vs {rz_t - 0.06:.2f}"
    assert hz_val_edge <= rz_t - 0.45, f"Valley edge too high: {hz_val_edge:.2f} vs {rz_t - 0.48:.2f}"
    tz = eval_world_height_m(TAPRI_XY_M[0], TAPRI_XY_M[1], poly, fbm, ridge, g_max)
    assert abs(tz - TAPRI_Z_M) < 0.10, f"Chai Tapri pad off: {tz:.2f}m vs {TAPRI_Z_M:.2f}m"
    hill_sample = eval_world_height_m(180.0, -180.0, poly, fbm, ridge, g_max)
    valley_sample = eval_world_height_m(180.0, 140.0, poly, fbm, ridge, g_max)
    assert hill_sample > 35.0, f"Hillside too low: {hill_sample:.1f}m"
    assert valley_sample < -25.0, f"Valley not deep enough: {valley_sample:.1f}m"
    # Check smooth continuity across y=0 beyond road endpoints (no vertical cliff wall!)
    seam_start = abs(eval_world_height_m(-150.0, -2.0, poly, fbm, ridge, g_max) - eval_world_height_m(-150.0, 2.0, poly, fbm, ridge, g_max))
    seam_end = abs(eval_world_height_m(620.0, -2.0, poly, fbm, ridge, g_max) - eval_world_height_m(620.0, 2.0, poly, fbm, ridge, g_max))
    assert seam_start < 1.5 and seam_end < 1.5, f"Endpoint cliff detected: start={seam_start:.2f}m end={seam_end:.2f}m"

    print(
        f"OK: {p16.name} ({p16.stat().st_size} B) | "
        f"z=[{min_z:.1f}m .. {max_z:.1f}m] | hill={hill_sample:.1f}m valley={valley_sample:.1f}m tapri={tz:.2f}m"
    )


if __name__ == "__main__":
    main()
