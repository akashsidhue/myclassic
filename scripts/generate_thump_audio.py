"""Generate a punchy, laptop-speaker-friendly 350cc single-cylinder 'thump' WAV (pure Python stdlib).

Produces Art/classic_350/SFX_Classic350_Idle.wav (44.1 kHz, 16-bit mono, exact integer cycles).
"""

import math
import random
import struct
import wave
from pathlib import Path

SAMPLE_RATE = 44100
FIRINGS_PER_SEC = 8.5  # classic lazy ~1020 RPM 4-stroke single idle ("dug-dug-dug")
BEATS = 8              # exact loop length ~0.941s
OUT_PATH = Path(__file__).resolve().parents[1] / "Art" / "classic_350" / "SFX_Classic350_Idle.wav"


def main() -> None:
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    beat_samples = int(round(SAMPLE_RATE / FIRINGS_PER_SEC))
    total_samples = beat_samples * BEATS
    rng = random.Random(350)

    raw = [0.0] * total_samples
    for b in range(BEATS):
        amp = 0.90 + rng.uniform(-0.07, 0.10)
        f0 = 84.0 + rng.uniform(-2.5, 3.0)  # audible fundamental + strong 168/252/336 Hz harmonics
        start = b * beat_samples
        for i in range(beat_samples):
            t = i / SAMPLE_RATE
            # Deep exhaust pulse with downward pitch sweep
            env_low = math.exp(-t * 17.0) * (1.0 - math.exp(-t * 480.0))
            boom = math.sin(2.0 * math.pi * (f0 * t + 0.22 * (1.0 - math.exp(-t * 38.0))))
            # Strong 2nd/3rd/4th harmonics so small laptop speakers actually thump
            env_mid = math.exp(-t * 26.0) * (1.0 - math.exp(-t * 620.0))
            mid = (
                0.72 * math.sin(2.0 * math.pi * (f0 * 2.0) * t)
                + 0.45 * math.sin(2.0 * math.pi * (f0 * 3.0) * t)
                + 0.22 * math.sin(2.0 * math.pi * (f0 * 4.0) * t)
            )
            # Crisp exhaust bark transient + subtle tappet tick
            bark = 0.34 * rng.uniform(-1.0, 1.0) * math.exp(-t * 48.0) * (1.0 - math.exp(-t * 700.0))
            tick = 0.12 * math.sin(2.0 * math.pi * 1350.0 * t) * math.exp(-t * 260.0)
            idx = (start + i) % total_samples
            raw[idx] += amp * (boom * env_low + mid * env_mid + bark + tick)

    # Light circular low-pass keeps bark audible while rounding harsh aliasing
    filtered = [0.0] * total_samples
    alpha = 0.42
    y = 0.0
    for _ in range(2):
        for i in range(total_samples):
            y += alpha * (raw[i] - y)
            filtered[i] = y

    # Warm overdrive saturation + normalize to -1 dBFS
    shaped = [math.tanh(s * 2.1) for s in filtered]
    peak = max(abs(s) for s in shaped) or 1.0
    gain = 0.89 / peak
    pcm = [int(max(-1.0, min(1.0, s * gain)) * 32767) for s in shaped]

    with wave.open(str(OUT_PATH), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(struct.pack(f"<{len(pcm)}h", *pcm))

    assert OUT_PATH.exists() and OUT_PATH.stat().st_size > 10000
    print(f"OK: {OUT_PATH.name} ({total_samples / SAMPLE_RATE:.3f}s, {OUT_PATH.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
