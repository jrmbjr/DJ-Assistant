"""Pastas de músicas importadas direto do disco (independente do Rekordbox)."""
import hashlib
import json
import os
import string
from pathlib import Path

from .library import CAMELOT, norm_genre

DATA = Path(__file__).resolve().parent.parent / "data"
FOLDERS_FILE = DATA / "folders.json"
META_CACHE = DATA / "folder_meta.json"
AUDIO_EXT = {".mp3", ".wav", ".flac", ".aif", ".aiff", ".m4a", ".aac", ".ogg", ".opus", ".wma"}


def load_folders() -> list[str]:
    if FOLDERS_FILE.exists():
        return json.loads(FOLDERS_FILE.read_text(encoding="utf8"))
    return []


def _save_folders(items: list[str]) -> None:
    DATA.mkdir(exist_ok=True)
    FOLDERS_FILE.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf8")


def add_folder(path: str) -> list[str]:
    p = os.path.normpath(path)
    if not os.path.isdir(p):
        raise ValueError("pasta não encontrada")
    items = load_folders()
    if p not in items:
        items.append(p)
        _save_folders(items)
    return items


def remove_folder(path: str) -> list[str]:
    p = os.path.normpath(path)
    items = [x for x in load_folders() if x != p]
    _save_folders(items)
    return items


def browse(path: str = "") -> dict:
    """Lista subpastas para o seletor. Sem caminho: unidades de disco e atalhos do usuário."""
    if not path:
        home = Path.home()
        roots = [{"name": n, "path": str(home / n)}
                 for n in ("Music", "Downloads", "Desktop", "Documents") if (home / n).is_dir()]
        roots += [{"name": f"Disco {d}:", "path": f"{d}:\\"} for d in string.ascii_uppercase if os.path.exists(f"{d}:\\")]
        return {"path": "", "parent": None, "dirs": roots, "audio": 0}
    p = Path(path)
    if not p.is_dir():
        raise ValueError("pasta não encontrada")
    dirs, audio = [], 0
    try:
        for e in sorted(os.scandir(p), key=lambda e: e.name.lower()):
            try:
                if e.is_dir(follow_symlinks=False):
                    if not e.name.startswith((".", "$")):
                        dirs.append({"name": e.name, "path": e.path})
                elif os.path.splitext(e.name)[1].lower() in AUDIO_EXT:
                    audio += 1
            except OSError:
                continue
    except PermissionError:
        raise ValueError("sem permissão para abrir esta pasta")
    parent = str(p.parent) if p.parent != p else ""
    return {"path": str(p), "parent": parent, "dirs": dirs, "audio": audio}


def _tags(path: str) -> dict:
    meta = {}
    try:
        import mutagen
        f = mutagen.File(path, easy=True)
        if f is not None:
            g = lambda k: (f.get(k) or [None])[0]
            meta = {"title": g("title"), "artist": g("artist"), "genre": g("genre"),
                    "bpm": g("bpm"), "key": g("initialkey"),
                    "duration": int(getattr(f.info, "length", 0) or 0)}
    except Exception:
        pass
    return meta


def _num(v):
    try:
        return round(float(str(v).replace(",", ".")), 1) or None
    except (TypeError, ValueError):
        return None


def _save_cache(cache: dict) -> None:
    DATA.mkdir(exist_ok=True)
    META_CACHE.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf8")


def scan(progress=None) -> list[dict]:
    """Varre as pastas importadas; tags são lidas uma vez e guardadas em cache (por data de modificação).
    Roda em segundo plano; `progress(feitos, total)` informa o andamento e o cache é salvo aos poucos."""
    cache = json.loads(META_CACHE.read_text(encoding="utf8")) if META_CACHE.exists() else {}
    paths, seen = [], set()
    for folder in load_folders():
        for root, _, files in os.walk(folder):
            for name in files:
                full = os.path.join(root, name)
                if os.path.splitext(name)[1].lower() in AUDIO_EXT and full not in seen:
                    seen.add(full)
                    paths.append(full)
    out, dirty = [], 0
    if progress:
        progress(0, len(paths))
    for n, full in enumerate(paths, 1):
        name = os.path.basename(full)
        try:
            mt = os.path.getmtime(full)
        except OSError:
            continue
        c = cache.get(full)
        if not c or c.get("mt") != mt:
            c = {"mt": mt, **_tags(full)}
            cache[full] = c
            dirty += 1
            if dirty % 300 == 0:
                _save_cache(cache)
        if progress and n % 50 == 0:
            progress(n, len(paths))
        key = c.get("key")
        out.append({
            "id": "f" + hashlib.md5(full.lower().encode("utf8")).hexdigest()[:10],
            "title": c.get("title") or os.path.splitext(name)[0],
            "artist": c.get("artist") or "",
            "bpm": _num(c.get("bpm")),
            "key": key,
            "camelot": CAMELOT.get(key) if key else None,
            "genre_raw": c.get("genre"),
            "genre": norm_genre(c.get("genre")),
            "rating": 0,
            "duration": c.get("duration") or 0,
            "path": full.replace("\\", "/"),
            "anlz": None,
            "cues": [],
        })
    if dirty:
        _save_cache(cache)
    if progress:
        progress(len(paths), len(paths))
    return out
