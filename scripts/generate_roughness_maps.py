"""Generate seamless 512x512 grayscale roughness wear maps (pure Python stdlib, no downloads).

Reuses periodic fBm & cellular generators from generate_surface_noise.py / generate_normal_maps.py.
Output values are normalized [0..255] grayscale masks (sRGB=False, TC_MASKS) meant to drive
Lerp(RoughnessMin, RoughnessMax, mask) inside UE5 materials.

Run:
  python scripts/generate_roughness_maps.py
"""

import struct
import zlib
from pathlib import Path

from generate_normal_maps import _blend, _periodic_cells
from generate_surface_noise import _fbm_field

ROOT = Path(__file__).resolve().parents[1]
SIZE = 512


def _write_png_gray(path: Path, size: int, values: list[float]) -> tuple[float, float]:
    def chunk(ctype: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(ctype + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + ctype + data + struct.pack(">I", crc)

    raw = bytearray()
    for y in range(size):
        raw.append(0)
        row = values[y * size : (y + 1) * size]
        raw.extend(max(0, min(255, int(round(v * 255.0)))) for v in row)

    ihdr = struct.pack(">IIBBBBB", size, size, 8, 0, 0, 0, 0)  # 8-bit grayscale
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(bytes(raw), 6)) + chunk(b"IEND", b"")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(png)

    dx_seam = sum(abs(values[y * size] - values[y * size + size - 1]) for y in range(size)) / size
    dx_mid = sum(abs(values[y * size + size // 2] - values[y * size + size // 2 - 1]) for y in range(size)) / size
    dy_seam = sum(abs(values[x] - values[(size - 1) * size + x]) for x in range(size)) / size
    dy_mid = sum(abs(values[(size // 2) * size + x] - values[(size // 2 - 1) * size + x]) for x in range(size)) / size
    return dx_seam / max(1e-5, dx_mid), dy_seam / max(1e-5, dy_mid)


def _contrast(vals: list[float], power: float = 1.0) -> list[float]:
    return [max(0.0, min(1.0, v ** power)) for v in vals]


def main() -> None:
    specs = [
        # Asphalt: macro worn patches + aggregate micro sparkle contrast
        (
            ROOT / "Art" / "env" / "T_Rgh_Asphalt.png",
            _contrast(
                _blend(
                    _fbm_field(SIZE, [(4, 0.45), (8, 0.30), (16, 0.25)], seed=701),
                    _fbm_field(SIZE, [(32, 0.40), (64, 0.35), (128, 0.25)], seed=702),
                    0.55,
                ),
                1.05,
            ),
        ),
        # Garage concrete: broad troweled sheen variation + subtle fine scuff
        (
            ROOT / "Art" / "env" / "T_Rgh_Concrete.png",
            _blend(
                _fbm_field(SIZE, [(4, 0.55), (8, 0.30), (16, 0.15)], seed=711),
                _fbm_field(SIZE, [(24, 0.50), (64, 0.50)], seed=712),
                0.70,
            ),
        ),
        # Stone walls & ground: organic dry/damp patches + matte mineral grit
        (
            ROOT / "Art" / "env" / "T_Rgh_GroundStone.png",
            _blend(
                _fbm_field(SIZE, [(6, 0.45), (12, 0.30), (24, 0.25)], seed=721),
                _fbm_field(SIZE, [(32, 0.45), (64, 0.35), (128, 0.20)], seed=722),
                0.60,
            ),
        ),
        # Tank paint: very subtle clearcoat swirl / micro variation (tight [0.35..0.65] -> Lerp 0.14..0.24, zero cow spots)
        (
            ROOT / "Art" / "classic_350" / "T_Rgh_Paint.png",
            [0.35 + 0.30 * v for v in _blend(
                _fbm_field(SIZE, [(12, 0.50), (24, 0.50)], seed=731),
                _fbm_field(SIZE, [(48, 0.55), (96, 0.45)], seed=732),
                0.45,
            )],
        ),
        # Seat leather: slightly smoother pebble peaks (inverted cellular height) & matte creases
        (
            ROOT / "Art" / "classic_350" / "T_Rgh_Leather.png",
            [1.0 - v for v in _blend(
                _periodic_cells(SIZE, count=22, seed=501),
                _fbm_field(SIZE, [(4, 0.60), (16, 0.40)], seed=741),
                0.70,
            )],
        ),
        # Engine cast metal: bead-blasted matte valleys vs burnished high-spots
        (
            ROOT / "Art" / "classic_350" / "T_Rgh_CastMetal.png",
            _blend(
                _fbm_field(SIZE, [(8, 0.40), (16, 0.35), (32, 0.25)], seed=751),
                _fbm_field(SIZE, [(48, 0.40), (96, 0.35), (192, 0.25)], seed=752),
                0.55,
            ),
        ),
    ]

    for path, vals in specs:
        rx, ry = _write_png_gray(path, SIZE, vals)
        assert rx < 1.35 and ry < 1.35, f"{path.name} seam ratio too high: rx={rx:.2f} ry={ry:.2f}"
        print(f"OK: {path.name} ({SIZE}x{SIZE} Gray, {path.stat().st_size} bytes, seam ratio x={rx:.2f} y={ry:.2f}, range={min(vals):.2f}..{max(vals):.2f})")


if __name__ == "__main__":
    main()
