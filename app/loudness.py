"""Medição de loudness (LUFS integrado, ITU-R BS.1770 via pyloudnorm) + pico. Cache em data/loudness.json."""
import json
import os
import shutil
import subprocess
import threading
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

CACHE = Path(__file__).resolve().parent.parent / "data" / "loudness.json"
SR = 48000
_lock = threading.Lock()


def _load(path: str):
    import numpy as np
    try:
        import librosa
        y, _ = librosa.load(path, sr=SR, mono=False)
    except Exception:
        ff = shutil.which("ffmpeg")  # m4a/aac e outros que o libsndfile não abre
        if not ff:
            raise
        raw = subprocess.run([ff, "-v", "error", "-i", path, "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"],
                             capture_output=True, check=True).stdout
        y = np.frombuffer(raw, dtype=np.float32).reshape(-1, 2).T
    return np.atleast_2d(y)  # (canais, amostras)


def measure(path: str) -> dict:
    """Roda em processo separado. LUFS integrado (com gating) e pico de amostra em dBFS."""
    import numpy as np
    import pyloudnorm as pyln
    try:
        y = _load(path)
        if y.shape[1] < SR:
            return {"error": "áudio muito curto"}
        lufs = float(pyln.Meter(SR).integrated_loudness(y.T))
        if not np.isfinite(lufs):
            return {"error": "silêncio"}
        peak = float(np.max(np.abs(y)))
        return {"lufs": round(lufs, 1), "peak": round(20 * float(np.log10(peak + 1e-12)), 1),
                "mtime": os.path.getmtime(path)}
    except Exception as e:
        return {"error": f"{type(e).__name__}: {e}"[:200]}


def load_cache() -> dict:
    return json.loads(CACHE.read_text(encoding="utf8")) if CACHE.exists() else {}


def _save(cache: dict) -> None:
    CACHE.parent.mkdir(exist_ok=True)
    tmp = CACHE.with_suffix(".tmp")
    tmp.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf8")
    tmp.replace(CACHE)


def fresh(entry: dict | None, path: str) -> bool:
    """Entrada válida no cache e arquivo não mudou desde a medição."""
    return bool(entry) and "error" not in entry and entry.get("mtime") == os.path.getmtime(path)


def get(path: str) -> dict:
    """Medição de uma faixa (usa o cache; mede na hora se preciso)."""
    cache = load_cache()
    if fresh(cache.get(path), path):
        return cache[path]
    res = measure(path)
    with _lock:
        cache = load_cache()
        cache[path] = res
        _save(cache)
    return res


class Job:
    def __init__(self):
        self.running = False
        self.total = self.done = self.errors = 0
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
            todo = [p for p in paths if os.path.exists(p) and (force or not fresh(cache.get(p), p))]
            self.total, self.done, self.errors = len(todo), 0, 0
            workers = max(1, (os.cpu_count() or 2) - 1)
            with ProcessPoolExecutor(max_workers=workers) as ex:
                futs = {ex.submit(measure, p): p for p in todo}
                for f in as_completed(futs):
                    res = f.result()
                    cache[futs[f]] = res
                    self.done += 1
                    self.errors += "error" in res
                    if self.done % 10 == 0:
                        with _lock:
                            _save({**load_cache(), **cache})
            with _lock:
                _save({**load_cache(), **cache})
        finally:
            self.running = False


job = Job()
