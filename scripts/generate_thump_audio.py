"""Generate a seamless looping 350cc single-cylinder Classic 'thump' WAV (pure Python stdlib).

Produces Art/classic_350/SFX_Classic350_Idle.wav (44.1 kHz, 16-bit mono, exact integer cycles).
"""

import math
import random
import struct
import wave
from pathlib import Path

SAMPLE_RATE = 44100
FIRINGS_PER_SEC = 9.0  # ~1080 RPM 4-stroke single (fires every 2 revs)
BEATS = 8              # exact loop length ~0.889s
OUT_PATH = Path(__file__).resolve().parents[1] / "Art" / "classic_350" / "SFX_Classic350_Idle.wav"


def main() -> None:
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    beat_samples = int(round(SAMPLE_RATE / FIRINGS_PER_SEC))
    total_samples = beat_samples * BEATS
    rng = random.Random(350)

    raw = [0.0] * total_samples
    for b in range(BEATS):
        # Tiny natural timing/level variation across firings keeps idle organic
        amp = 0.92 + rng.uniform(-0.06, 0.08)
        f0 = 64.0 + rng.uniform(-2.0, 2.5)
        start = b * beat_samples
        for i in range(beat_samples):
            t = i / SAMPLE_RATE
            # Deep long-stroke boom (pitch drops slightly across the exhaust pulse)
            env_low = math.exp(-t * 21.0) * (1.0 - math.exp(-t * 320.0))
            boom = math.sin(2.0 * math.pi * (f0 * t + 0.14 * (1.0 - math.exp(-t * 30.0))))
            # Punchy mid harmonic ("dug-dug" chest thump)
            env_mid = math.exp(-t * 36.0) * (1.0 - math.exp(-t * 400.0))
            mid = 0.42 * math.sin(2.0 * math.pi * (f0 * 2.0) * t) + 0.18 * math.sin(2.0 * math.pi * (f0 * 3.0) * t)
            # Short exhaust bark transient
            puff = 0.16 * rng.uniform(-1.0, 1.0) * math.exp(-t * 55.0)
            idx = (start + i) % total_samples
            raw[idx] += amp * (boom * env_low + mid * env_mid + puff)

    # Gentle circular 1-pole low-pass for warm muffler tone + seamless loop wrap
    filtered = [0.0] * total_samples
    alpha = 0.24
    y = 0.0
    for _ in range(2):
        for i in range(total_samples):
            y += alpha * (raw[i] - y)
            filtered[i] = y

    # Soft saturation + normalize to -1.5 dBFS
    shaped = [math.tanh(s * 1.45) for s in filtered]
    peak = max(abs(s) for s in shaped) or 1.0
    gain = 0.84 / peak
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
