"""Process downloaded Freesound CC0/CC-BY audio into 44.1 kHz 16-bit mono -3 dBFS WAVs (A4-A6).

Never uses tanh or overdrive. Keeps existing Art/classic_350/SFX_Classic350_Idle.wav intact.
Writes Art/audio/*.wav and a rev-sweep preview WAV for human ear testing.
"""
from pathlib import Path
import subprocess
import wave
import numpy as np

SR = 44100
TARGET_PEAK = 10.0 ** (-3.0 / 20.0)  # -3.0 dBFS (~0.7079)

ROOT = Path(__file__).resolve().parents[1]
DL = Path(r"C:\Users\supar\Downloads")
OUT_DIR = ROOT / "Art" / "audio"
PREVIEW_WAV = Path(r"C:\Users\supar\.gemini\antigravity\brain\4ece200c-ba2b-463f-9fd7-118bff887106\rev_sweep_preview.wav")


def load_via_ffmpeg(src: Path, ss: float = 0.0, dur: float | None = None, af: str | None = None) -> np.ndarray:
    cmd = ["ffmpeg", "-v", "error", "-y"]
    if ss > 0:
        cmd += ["-ss", f"{ss:.3f}"]
    cmd += ["-i", str(src)]
    if dur is not None:
        cmd += ["-t", f"{dur:.3f}"]
    filters = []
    if af:
        filters.append(af)
    if filters:
        cmd += ["-af", ",".join(filters)]
    cmd += ["-ac", "1", "-ar", str(SR), "-f", "s16le", "-"]
    res = subprocess.run(cmd, capture_output=True, check=True)
    return np.frombuffer(res.stdout, dtype=np.int16).astype(np.float32) / 32768.0


def normalize(x: np.ndarray, peak: float = TARGET_PEAK) -> np.ndarray:
    x = x - float(np.mean(x))
    m = float(np.max(np.abs(x)))
    if m < 1e-6:
        return np.zeros_like(x)
    return (x / m) * peak


def equal_power_loop(x: np.ndarray, xfade_sec: float = 0.35) -> np.ndarray:
    n_xf = min(int(xfade_sec * SR), len(x) // 4)
    if n_xf <= 16:
        return x
    t = np.linspace(0.0, np.pi * 0.5, n_xf, dtype=np.float32)
    head = x[:n_xf]
    body = x[n_xf:-n_xf]
    tail = x[-n_xf:]
    seam = tail * np.cos(t) + head * np.sin(t)
    return np.concatenate([seam, body])


def save_wav(path: Path, x: np.ndarray) -> dict:
    x = np.clip(x, -1.0, 1.0)
    pcm = (x * 32767.0).astype(np.int16)
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())
    peak_db = 20.0 * np.log10(max(1e-9, float(np.max(np.abs(x)))))
    rms_db = 20.0 * np.log10(max(1e-9, float(np.sqrt(np.mean(x * x)))))
    clipped = int(np.sum(np.abs(x) >= 0.999))
    seam = float(abs(x[0] - x[-1])) if len(x) > 1 else 0.0
    return {"name": path.name, "dur": len(x) / SR, "peak_db": peak_db, "rms_db": rms_db, "clip": clipped, "seam": seam}


def pitch_resample(x: np.ndarray, ratio: float) -> np.ndarray:
    n_out = max(1, int(len(x) / ratio))
    idx = np.linspace(0.0, len(x) - 1, n_out, dtype=np.float64)
    return np.interp(idx, np.arange(len(x), dtype=np.float64), x).astype(np.float32)


def make_pink_placeholder(dur_sec: float, cutoff_hz: float, hp_hz: float, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    n = int(dur_sec * SR)
    white = rng.standard_normal(n).astype(np.float32)
    spec = np.fft.rfft(white)
    freqs = np.fft.rfftfreq(n, 1.0 / SR)
    pink = 1.0 / np.sqrt(np.maximum(freqs, 20.0))
    bp = np.clip((freqs - hp_hz) / max(hp_hz * 0.5, 1.0), 0.0, 1.0) * np.exp(-((freqs / cutoff_hz) ** 2))
    out = np.fft.irfft(spec * pink * bp, n=n).astype(np.float32)
    return normalize(equal_power_loop(out, 0.5), TARGET_PEAK * 0.55)


def main():
    stats = []
    bullet = DL / "158738__calcuttan__bulletjuneedited192012.wav"

    # Keep existing Art/classic_350/SFX_Classic350_Idle.wav untouched (A4).
    idle_existing = ROOT / "Art" / "classic_350" / "SFX_Classic350_Idle.wav"
    assert idle_existing.exists(), "Missing existing SFX_Classic350_Idle.wav"

    # Derived single-cyl placeholder layers from real 1986 RE Bullet 350 recording (A5/A6: labeled placeholders).
    base_mid = load_via_ffmpeg(bullet, ss=10.0, dur=7.5, af="highpass=f=45,lowpass=f=2800")
    stats.append(save_wav(OUT_DIR / "SFX_Classic350_Low.wav", normalize(equal_power_loop(pitch_resample(base_mid, 1.18), 0.25))))
    stats.append(save_wav(OUT_DIR / "SFX_Classic350_Mid.wav", normalize(equal_power_loop(pitch_resample(base_mid, 1.50), 0.22))))
    stats.append(save_wav(OUT_DIR / "SFX_Classic350_High.wav", normalize(equal_power_loop(pitch_resample(base_mid, 1.92), 0.20))))
    decel_raw = load_via_ffmpeg(bullet, ss=16.0, dur=6.0, af="highpass=f=42,lowpass=f=1450")
    stats.append(save_wav(OUT_DIR / "SFX_Classic350_Decel.wav", normalize(equal_power_loop(pitch_resample(decel_raw, 1.10), 0.28), TARGET_PEAK * 0.85)))

    # Processed EQ/level exhaust variants (A5: clearly documented as processed variants, zero tanh/overdrive).
    ex_stock = load_via_ffmpeg(idle_existing, af="highpass=f=48,lowpass=f=2600")
    ex_tour = load_via_ffmpeg(idle_existing, af="highpass=f=45,equalizer=f=120:t=q:w=1.2:g=2.5,lowpass=f=3200")
    ex_free = load_via_ffmpeg(idle_existing, af="highpass=f=42,equalizer=f=180:t=q:w=1.0:g=3.0,equalizer=f=1100:t=q:w=1.2:g=2.0,lowpass=f=3800")
    stats.append(save_wav(OUT_DIR / "SFX_Exhaust_Stock.wav", normalize(equal_power_loop(ex_stock, 0.25), TARGET_PEAK * 0.90)))
    stats.append(save_wav(OUT_DIR / "SFX_Exhaust_Touring.wav", normalize(equal_power_loop(ex_tour, 0.25), TARGET_PEAK * 0.95)))
    stats.append(save_wav(OUT_DIR / "SFX_Exhaust_FreeFlow.wav", normalize(equal_power_loop(ex_free, 0.25), TARGET_PEAK)))

    # Real downloaded CC0 / CC BY 4.0 SFX layers
    gravel = load_via_ffmpeg(DL / "251661__obxjohn__tires-on-gravel-road-1.mp3", ss=1.5, dur=8.0, af="highpass=f=80,lowpass=f=4200")
    stats.append(save_wav(OUT_DIR / "SFX_Tyre_Gravel.wav", normalize(equal_power_loop(gravel, 0.35), TARGET_PEAK * 0.82)))

    impact = load_via_ffmpeg(DL / "237375__squareal__car-crash.wav", ss=0.0, dur=2.2, af="highpass=f=40,lowpass=f=4800")
    stats.append(save_wav(OUT_DIR / "SFX_Crash_Impact.wav", normalize(impact)))

    metal = load_via_ffmpeg(DL / "422438__behansean__metallic-crash.wav", ss=0.0, dur=2.0, af="highpass=f=60,lowpass=f=5000")
    stats.append(save_wav(OUT_DIR / "SFX_Crash_Metal.wav", normalize(metal, TARGET_PEAK * 0.92)))

    scrape = load_via_ffmpeg(DL / "587443__samsterbirdies__scrap-metal-dropping-crashing.flac", ss=2.0, dur=6.0, af="highpass=f=180,lowpass=f=4600")
    stats.append(save_wav(OUT_DIR / "SFX_Scrape_Loop.wav", normalize(equal_power_loop(scrape, 0.25), TARGET_PEAK * 0.78)))

    glass = load_via_ffmpeg(DL / "41348__datasoundsample__glass-shatter.wav", ss=0.0, dur=1.0, af="highpass=f=300,lowpass=f=6000")
    stats.append(save_wav(OUT_DIR / "SFX_Crash_Glass.wav", normalize(glass, TARGET_PEAK * 0.88)))

    night = load_via_ffmpeg(DL / "683091__orlandorizo__urban-street-ambiance-at-night.wav", ss=30.0, dur=14.0, af="highpass=f=60,lowpass=f=3500")
    stats.append(save_wav(OUT_DIR / "SFX_Ambience_Night.wav", normalize(equal_power_loop(night, 0.6), TARGET_PEAK * 0.60)))

    # Placeholder ambience/surface loops (A6: marked placeholder until dedicated Freesound clips are downloaded)
    stats.append(save_wav(OUT_DIR / "SFX_Wind_Placeholder.wav", make_pink_placeholder(6.0, 900.0, 90.0, 101)))
    stats.append(save_wav(OUT_DIR / "SFX_Tyre_Tarmac_Placeholder.wav", make_pink_placeholder(6.0, 620.0, 65.0, 202)))
    stats.append(save_wav(OUT_DIR / "SFX_Rain_Placeholder.wav", make_pink_placeholder(6.0, 2800.0, 280.0, 303)))

    # Build 14-second rev-sweep preview WAV for user listening (idle -> low -> mid -> high -> decel -> idle)
    def read_wav(p: Path) -> np.ndarray:
        with wave.open(str(p), "rb") as wf:
            return np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0

    def tile_len(x: np.ndarray, secs: float) -> np.ndarray:
        n = int(secs * SR)
        reps = (n // len(x)) + 1
        return np.tile(x, reps)[:n]

    segs = [
        tile_len(read_wav(idle_existing), 2.5),
        tile_len(read_wav(OUT_DIR / "SFX_Classic350_Low.wav"), 2.5),
        tile_len(read_wav(OUT_DIR / "SFX_Classic350_Mid.wav"), 2.5),
        tile_len(read_wav(OUT_DIR / "SFX_Classic350_High.wav"), 2.2),
        tile_len(read_wav(OUT_DIR / "SFX_Classic350_Decel.wav"), 2.3),
        tile_len(read_wav(idle_existing), 2.0),
    ]
    xf = int(0.45 * SR)
    out = segs[0]
    t = np.linspace(0.0, np.pi * 0.5, xf, dtype=np.float32)
    for seg in segs[1:]:
        blend = out[-xf:] * np.cos(t) + seg[:xf] * np.sin(t)
        out = np.concatenate([out[:-xf], blend, seg[xf:]])
    stats.append(save_wav(PREVIEW_WAV, normalize(out, TARGET_PEAK)))

    for s in stats:
        print(f"{s['name']:34s} {s['dur']:5.2f}s peak={s['peak_db']:6.2f}dB rms={s['rms_db']:6.2f}dB clip={s['clip']} seam={s['seam']:.4f}")


if __name__ == "__main__":
    main()
