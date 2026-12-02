"""Leitura SOMENTE LEITURA da biblioteca do Rekordbox 7 (trabalha numa cópia do master.db)."""
import json
import os
import re
import shutil
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")

from pyrekordbox import Rekordbox6Database  # noqa: E402

SRC_DB = Path(os.environ["APPDATA"]) / "Pioneer" / "rekordbox" / "master.db"
COPY_DB = Path(__file__).resolve().parent.parent / "data" / "master_copy.db"

# Tom do Rekordbox -> notação Camelot
CAMELOT = {
    "Abm": "1A", "G#m": "1A", "B": "1B", "Ebm": "2A", "D#m": "2A", "F#": "2B", "Gb": "2B",
    "Bbm": "3A", "A#m": "3A", "Db": "3B", "C#": "3B", "Fm": "4A", "Ab": "4B", "G#": "4B",
    "Cm": "5A", "Eb": "5B", "D#": "5B", "Gm": "6A", "Bb": "6B", "A#": "6B",
    "Dm": "7A", "F": "7B", "Am": "8A", "C": "8B", "Em": "9A", "G": "9B",
    "Bm": "10A", "D": "10B", "F#m": "11A", "Gbm": "11A", "A": "11B",
    "C#m": "12A", "Dbm": "12A", "E": "12B",
}

# Normalização de gêneros (chave = minúsculas sem espaços/símbolos)
GENRE_ALIASES = {
    "jerseyclub": "Jersey Club", "jersey": "Jersey Club",
    "hardtechno": "Hard Techno", "techno": "Techno",
    "drumnbass": "Drum & Bass", "drumandbass": "Drum & Bass", "dnb": "Drum & Bass",
    "breakbeat": "Breakbeat", "breaks": "Breakbeat", "breakcore": "Breakcore",
    "jungle": "Jungle", "electro": "Electro", "grime": "Grime", "funk": "Funk",
    "gabber": "Gabber", "hardcore": "Hardcore", "frenchcore": "Frenchcore",
}


MAP_FILE = Path(__file__).resolve().parent.parent / "data" / "genre_map.json"


def _key(g: str) -> str:
    return re.sub(r"[^a-z0-9]", "", g.lower())


def load_overrides() -> dict:
    """Mapeamentos definidos por você na interface (chave normalizada -> gênero)."""
    if MAP_FILE.exists():
        return json.loads(MAP_FILE.read_text(encoding="utf8"))
    return {}


def save_override(raw: str, genre: str) -> None:
    m = load_overrides()
    if genre.strip():
        m[_key(raw)] = genre.strip()
    else:
        m.pop(_key(raw), None)
    MAP_FILE.parent.mkdir(exist_ok=True)
    MAP_FILE.write_text(json.dumps(m, ensure_ascii=False, indent=2), encoding="utf8")


def norm_genre(g: str | None, overrides: dict | None = None) -> str:
    if not g:
        return "Sem gênero"
    k = _key(g)
    ov = load_overrides() if overrides is None else overrides
    return ov.get(k) or GENRE_ALIASES.get(k) or g.strip()


def refresh_copy() -> None:
    COPY_DB.parent.mkdir(exist_ok=True)
    shutil.copy2(SRC_DB, COPY_DB)


def load_playlists() -> list[dict]:
    """Playlists/pastas do Rekordbox (da cópia já feita por load_tracks). attr: 0=playlist, 1=pasta, 4=smart."""
    if not COPY_DB.exists():
        return []
    db = Rekordbox6Database(path=str(COPY_DB))
    out = []
    for p in sorted(db.get_playlist().all(), key=lambda p: (p.Seq or 0)):
        songs = sorted(db.get_playlist_songs(PlaylistID=p.ID).all(), key=lambda s: s.TrackNo or 0)
        out.append({"id": str(p.ID), "name": p.Name, "attr": p.Attribute or 0,
                    "parent": None if str(p.ParentID) == "root" else str(p.ParentID),
                    "tracks": [str(s.ContentID) for s in songs]})
    return out


def load_tracks(refresh: bool = True) -> list[dict]:
    if not SRC_DB.exists() and not COPY_DB.exists():
        return []  # conta sem Rekordbox: só as pastas importadas
    if SRC_DB.exists() and (refresh or not COPY_DB.exists()):
        refresh_copy()
    db = Rekordbox6Database(path=str(COPY_DB))
    cues: dict[str, list] = {}
    for c in db.get_cue().all():
        kind = c.Kind or 0
        cues.setdefault(str(c.ContentID), []).append({
            "ms": c.InMsec, "end_ms": c.OutMsec if (c.OutMsec or 0) > 0 else None,
            "label": "Mem" if kind == 0 else chr(64 + kind) if 1 <= kind <= 8 else str(kind),
            "name": c.Comment})
    out = []
    for t in db.get_content().all():
        path = (t.FolderPath or "").replace("\\", "/")
        if "/Sampler/" in path or "/rekordbox/Sampler" in path:
            continue  # samples internos do Rekordbox
        key = t.KeyName
        out.append({
            "id": str(t.ID),
            "title": t.Title,
            "artist": t.ArtistName,
            "bpm": round(t.BPM / 100, 1) if t.BPM else None,
            "key": key,
            "camelot": CAMELOT.get(key) if key else None,
            "genre_raw": t.GenreName,
            "genre": norm_genre(t.GenreName),
            "rating": t.Rating or 0,
            "duration": t.Length or 0,
            "path": path,
            "anlz": t.AnalysisDataPath,
            "cues": sorted(cues.get(str(t.ID), []), key=lambda c: c["ms"] or 0),
        })
    return out
