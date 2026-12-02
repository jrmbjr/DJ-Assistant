"""Sugestão de beatgrid e cues a partir do áudio, edições do usuário e exportação rekordbox.xml."""
import json
import os
from pathlib import Path
from urllib.parse import quote
from xml.sax.saxutils import quoteattr

EDITS = Path(__file__).resolve().parent.parent / "data" / "edits.json"
EXPORT = Path(__file__).resolve().parent.parent / "data" / "rekordbox_export.xml"

KINDS = {".mp3": "MP3 File", ".wav": "WAV File", ".flac": "FLAC File", ".m4a": "M4A File",
         ".aif": "AIFF File", ".aiff": "AIFF File"}


# ---------- edições (JSON local; nunca toca no Rekordbox) ----------
def load_edits() -> dict:
    return json.loads(EDITS.read_text(encoding="utf8")) if EDITS.exists() else {}


def save_edit(tid: str, edit: dict | None) -> None:
    all_ = load_edits()
    if edit:
        all_[tid] = edit
    else:
        all_.pop(tid, None)
    EDITS.parent.mkdir(exist_ok=True)
    EDITS.write_text(json.dumps(all_, ensure_ascii=False, indent=1), encoding="utf8")


# ---------- sugestão de grid ----------
def suggest_grid(path: str, bpm_hint: float | None) -> dict:
    """Refina o BPM e acha a fase (1º beat) que melhor casa com os ataques do áudio (primeiros 90s)."""
    import numpy as np
    import librosa

    sr, hop = 22050, 256
    y, _ = librosa.load(path, sr=sr, mono=True, duration=90)
    env = librosa.onset.onset_strength(y=y, sr=sr, hop_length=hop)
    env = (env - env.mean()) / (env.std() + 1e-9)
    ft = hop / sr  # segundos por frame
    times = np.arange(len(env)) * ft
    if not bpm_hint:
        bpm_hint = float(librosa.feature.tempo(onset_envelope=env, sr=sr, hop_length=hop)[0])

    best = (-1e9, bpm_hint, 0.0)
    for bpm in np.arange(bpm_hint - 1.0, bpm_hint + 1.001, 0.05):
        period = 60.0 / bpm
        for off in np.arange(0, period, 0.005):
            ks = np.arange(0, int((times[-1] - off) / period))
            score = float(np.interp(off + ks * period, times, env).sum()) / max(1, len(ks))
            if score > best[0]:
                best = (score, float(bpm), float(off))
    return {"bpm": round(best[1], 2), "first": round(best[2], 3), "down": 0}


def suggest_cues(wave: dict, grid: dict) -> list[dict]:
    """Início / breakdown / drop / saída a partir da curva de energia, ajustados ao compasso."""
    import numpy as np

    e = np.array(wave["energy"], dtype=float)
    dur = wave["duration"]
    dt = dur / len(e)
    bar = 4 * 60.0 / grid["bpm"]
    first = grid["first"]

    def snap(sec):  # cola no início de compasso mais próximo
        return round(first + round((sec - first) / bar) * bar, 3) if bar > 0 else sec

    w = max(1, int(8 * bar / dt))  # janela ~8 compassos... limitada pelo tamanho da faixa
    w = min(w, max(1, len(e) // 8))
    sm = np.convolve(e, np.ones(w) / w, mode="same")
    loud = sm > 0.35 * sm.max()
    if not loud.any():
        return []
    start_i, end_i = int(np.argmax(loud)), len(loud) - 1 - int(np.argmax(loud[::-1]))
    cues = [{"ms": int(snap(max(0, start_i * dt)) * 1000), "label": "A", "name": "Início"}]

    step = max(1, int(4 * bar / dt))  # compara blocos de 4 compassos
    rise, rise_i = 0.0, None
    for i in range(start_i + step, end_i - step):
        d = sm[i + step // 2: i + step].mean() - sm[i - step: i - step // 2].mean()
        if d > rise:
            rise, rise_i = d, i
    if rise_i is not None and rise > 0.08:
        drop = snap(rise_i * dt)
        cues.append({"ms": int(drop * 1000), "label": "B", "name": "Drop"})
        a, b = start_i + step, rise_i - step // 2  # só depois do início e antes do drop
        if b > a:
            lo_i = int(np.argmin(sm[a:b]) + a)
            if sm[lo_i] < 0.7 * sm[start_i:end_i].mean():
                cues.append({"ms": int(snap(lo_i * dt) * 1000), "label": "C", "name": "Breakdown"})
    cues.append({"ms": int(snap(end_i * dt) * 1000), "label": "D", "name": "Saída"})
    return sorted(cues, key=lambda c: c["ms"])


# ---------- exportação rekordbox.xml ----------
def _hot_num(label: str) -> int:
    return -1 if label in ("Mem", "", None) else ord(label.upper()) - 65  # A=0 … H=7


def build_xml(tracks: list[dict], edits: dict, playlist: tuple[str, list[str]] | None = None) -> str:
    """Faixas editadas (grid/cues) + opcionalmente uma playlist (nome, ids em ordem)."""
    want = set(edits) | (set(playlist[1]) if playlist else set())
    items = []
    for t in tracks:
        if t["id"] not in want:
            continue
        ed = edits.get(t["id"]) or {}
        ext = os.path.splitext(t["path"])[1].lower()
        loc = "file://localhost/" + quote(t["path"], safe="/:")
        g = ed.get("grid")
        bpm = g["bpm"] if g else (t["bpm"] or 0)
        attrs = (f'TrackID="{t["id"]}" Name={quoteattr(t["title"] or "")} Artist={quoteattr(t["artist"] or "")} '
                 f'Genre={quoteattr(t["genre"] if t["genre"] != "Sem gênero" else "")} '
                 f'Kind="{KINDS.get(ext, "MP3 File")}" TotalTime="{int(t["duration"] or 0)}" '
                 f'AverageBpm="{bpm:.2f}" Tonality="{t["camelot"] or ""}" Location="{loc}"')
        body = []
        if g:
            # Battito = nº do beat (1-4) em que o grid começa; 'down' desloca onde cai o "1"
            body.append(f'<TEMPO Inizio="{g["first"]:.3f}" Bpm="{g["bpm"]:.2f}" Metro="4/4" Battito="{1 + int(g.get("down", 0)) % 4}"/>')
        for c in ed.get("cues", []):
            body.append(f'<POSITION_MARK Name={quoteattr(c.get("name") or "")} Type="0" '
                        f'Start="{c["ms"] / 1000:.3f}" Num="{_hot_num(c["label"])}"/>')
        if body:
            items.append(f"    <TRACK {attrs}>\n      " + "\n      ".join(body) + "\n    </TRACK>")
        else:
            items.append(f"    <TRACK {attrs}/>")
    if playlist:
        name, ids = playlist
        keys = "\n".join(f'        <TRACK Key="{i}"/>' for i in ids)
        pl = ('  <PLAYLISTS>\n    <NODE Type="0" Name="ROOT" Count="1">\n'
              f'      <NODE Name={quoteattr(name)} Type="1" KeyType="0" Entries="{len(ids)}">\n{keys}\n      </NODE>\n'
              '    </NODE>\n  </PLAYLISTS>\n')
    else:
        pl = '  <PLAYLISTS>\n    <NODE Type="0" Name="ROOT" Count="0"/>\n  </PLAYLISTS>\n'
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<DJ_PLAYLISTS Version="1.0.0">\n'
            '  <PRODUCT Name="rekordbox" Version="7.2.16" Company="AlphaTheta"/>\n'
            f'  <COLLECTION Entries="{len(items)}">\n' + "\n".join(items) + "\n  </COLLECTION>\n" + pl
            + '</DJ_PLAYLISTS>\n')
