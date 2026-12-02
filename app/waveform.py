"""Forma de onda + curva de energia por faixa (cache em data/waves/)."""
import hashlib
import json
from pathlib import Path

WAVES = Path(__file__).resolve().parent.parent / "data" / "waves"
BUCKETS = 1600
SR = 11025


def _cache_file(path: str) -> Path:
    h = hashlib.sha1(path.encode("utf8")).hexdigest()[:16]
    return WAVES / f"{h}.json"


def get_waveform(path: str) -> dict:
    cf = _cache_file(path)
    mtime = Path(path).stat().st_mtime
    if cf.exists():
        d = json.loads(cf.read_text(encoding="utf8"))
        if d.get("mtime") == mtime:
            return d

    import numpy as np
    import librosa
    from .analysis import _load_ffmpeg  # noqa: F401  (fallback para m4a)

    try:
        y, sr = librosa.load(path, sr=SR, mono=True)
    except Exception:
        import shutil
        import subprocess

        raw = subprocess.run([shutil.which("ffmpeg"), "-v", "error", "-i", path, "-f", "f32le",
                              "-ac", "1", "-ar", str(SR), "-"], capture_output=True, check=True).stdout
        y, sr = np.frombuffer(raw, dtype=np.float32), SR

    n = len(y)
    edges = np.linspace(0, n, BUCKETS + 1, dtype=int)
    peaks, rms = [], []
    for a, b in zip(edges[:-1], edges[1:]):
        seg = y[a:max(b, a + 1)]
        peaks.append(round(float(np.max(np.abs(seg))), 3))
        rms.append(float(np.sqrt(np.mean(seg ** 2))))
    top = max(rms) or 1.0
    d = {"mtime": mtime, "duration": round(n / sr, 2), "peaks": peaks,
         "energy": [round(r / top, 3) for r in rms]}
    WAVES.mkdir(parents=True, exist_ok=True)
    cf.write_text(json.dumps(d), encoding="utf8")
    return d
