"""Análise de áudio (energia, e BPM/tom quando o Rekordbox não tem). Cache em data/analysis.json."""
import json
import os
import shutil
import threading
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

CACHE = Path(__file__).resolve().parent.parent / "data" / "analysis.json"
SEG_START, SEG_LEN = 30.0, 75.0  # analisa 75s a partir dos 30s (evita intro vazia)

# Perfis Krumhansl-Schmuckler
_MAJ = [6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88]
_MIN = [6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17]
_NOTES = ["C", "Db", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"]


def _load_ffmpeg(path: str):
    import subprocess
    import numpy as np

    ff = shutil.which("ffmpeg")
    if not ff:
        raise RuntimeError("ffmpeg não encontrado")
    cmd = [ff, "-v", "error", "-ss", str(SEG_START), "-t", str(SEG_LEN), "-i", path,
           "-f", "f32le", "-ac", "1", "-ar", "22050", "-"]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32), 22050


def analyze_file(path: str) -> dict:
    """Roda em processo separado. Devolve features cruas (energia é normalizada depois)."""
    import numpy as np
    import librosa

    try:
        try:
            dur = librosa.get_duration(path=path)
            off = SEG_START if dur > SEG_START + SEG_LEN else max(0.0, dur * 0.2)
            y, sr = librosa.load(path, sr=22050, mono=True, offset=off, duration=SEG_LEN)
        except Exception:
            y, sr = _load_ffmpeg(path)  # m4a/aac e outros que o libsndfile não abre
        if len(y) < sr * 5:
            return {"error": "áudio muito curto"}
        rms = float(np.mean(librosa.feature.rms(y=y)))
        loud_db = float(20 * np.log10(rms + 1e-9))
        centroid = float(np.mean(librosa.feature.spectral_centroid(y=y, sr=sr)))
        onset_env = librosa.onset.onset_strength(y=y, sr=sr)
        onset = float(np.mean(onset_env))
        tempo = librosa.feature.tempo(onset_envelope=onset_env, sr=sr)[0]
        chroma = librosa.feature.chroma_cqt(y=y, sr=sr).mean(axis=1)
        best, key = -2.0, None
        for i in range(12):
            for prof, suf in ((_MAJ, ""), (_MIN, "m")):
                c = float(np.corrcoef(chroma, np.roll(prof, i))[0, 1])
                if c > best:
                    best, key = c, _NOTES[i] + suf
        return {"loud_db": loud_db, "centroid": centroid, "onset": onset,
                "bpm_est": round(float(tempo), 1), "key_est": key, "key_conf": round(best, 2)}
    except Exception as e:  # arquivo corrompido, codec, etc.
        return {"error": f"{type(e).__name__}: {e}"[:200]}


def load_cache() -> dict:
    return json.loads(CACHE.read_text(encoding="utf8")) if CACHE.exists() else {}


def _save(cache: dict) -> None:
    CACHE.parent.mkdir(exist_ok=True)
    tmp = CACHE.with_suffix(".tmp")
    tmp.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf8")
    tmp.replace(CACHE)


def energy_scores(cache: dict) -> dict[str, int]:
    """Energia 1-10 por ranking relativo na sua biblioteca (loudness + brilho + densidade de ataques)."""
    ok = {p: v for p, v in cache.items() if "error" not in v}
    if not ok:
        return {}

    def ranks(field):
        order = sorted(ok, key=lambda p: ok[p][field])
        return {p: i / max(1, len(order) - 1) for i, p in enumerate(order)}

    r1, r2, r3 = ranks("loud_db"), ranks("centroid"), ranks("onset")
    return {p: max(1, min(10, 1 + round(9 * (0.4 * r1[p] + 0.3 * r2[p] + 0.3 * r3[p])))) for p in ok}


class Job:
    def __init__(self):
        self.running = False
        self.total = self.done = 0
        self.errors = 0
        self.lock = threading.Lock()

    def status(self):
        return {"running": self.running, "total": self.total, "done": self.done, "errors": self.errors}

    def start(self, paths: list[str], force: bool = False):
        with self.lock:
            if self.running:
                return False
            self.running = True
        threading.Thread(target=self._run, args=(paths, force), daemon=True).start()
        return True

    def _run(self, paths, force):
        try:
            cache = load_cache()
            todo = [p for p in paths if os.path.exists(p) and (force or p not in cache or "error" in cache[p])]
            self.total, self.done, self.errors = len(todo), 0, 0
            workers = max(1, (os.cpu_count() or 2) - 1)
            with ProcessPoolExecutor(max_workers=workers) as ex:
                futs = {ex.submit(analyze_file, p): p for p in todo}
                for f in as_completed(futs):
                    res = f.result()
                    cache[futs[f]] = res
                    self.done += 1
                    self.errors += "error" in res
                    if self.done % 10 == 0:
                        _save(cache)
            _save(cache)
        finally:
            self.running = False


job = Job()
