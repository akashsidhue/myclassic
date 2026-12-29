"""Generate a clean, speaker-safe dual-tone motorcycle horn WAV (no clipping/overdrive).

Output: Art/classic_350/SFX_Classic350_Horn.wav (44.1 kHz, 16-bit mono, ~0.55 s).
Follows myclassic-checks #11: gentle sine + soft 2nd harmonic, peak <= 0.35.
"""

import math
import struct
import wave
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "Art" / "classic_350" / "SFX_Classic350_Horn.wav"
SR = 44100
DUR = 0.55


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    n = int(SR * DUR)
    samples = bytearray()
    peak = 0.0
    for i in range(n):
        t = i / SR
        # Smooth attack/release envelope (no click on start/stop)
        att = min(1.0, t / 0.018)
        rel = min(1.0, (DUR - t) / 0.045)
        env = att * rel
        # Classic Indian dual-tone road horn (~392 Hz G4 + ~494 Hz B4, gentle 2nd harmonic)
        w1 = math.sin(math.tau * 392.0 * t) + 0.22 * math.sin(math.tau * 784.0 * t)
        w2 = math.sin(math.tau * 494.0 * t) + 0.18 * math.sin(math.tau * 988.0 * t)
        val = 0.145 * env * (w1 + w2)
        val = max(-0.35, min(0.35, val))
        peak = max(peak, abs(val))
        samples.extend(struct.pack("<h", int(val * 32767.0)))

    with wave.open(str(OUT), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(bytes(samples))
    print(f"OK: {OUT.name} ({OUT.stat().st_size} B) peak={peak:.3f}")


if __name__ == "__main__":
    main()
