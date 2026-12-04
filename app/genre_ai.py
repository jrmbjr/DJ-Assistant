"""Ajuda para identificar gêneros das faixas "sem gênero".

Três fontes, combinadas em uma sugestão com a origem de cada voto:
  1. ritmo do áudio (padrão de kick/caixa/hi-hat em 16 passos + BPM) comparado, por vizinhos mais próximos,
     com as faixas que VOCÊ já classificou;
  2. busca online (iTunes Search e MusicBrainz) por artista + título;
  3. pistas da própria biblioteca: hashtags no título, outras faixas do mesmo artista e da mesma pasta.

Nada é gravado sem você aceitar. Os gêneros aceitos ficam em data/track_genres.json (por faixa).
"""
import json
import math
import os
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
RHYTHM = DATA / "rhythm.json"
ONLINE = DATA / "online_genres.json"
TRACK_GENRES = DATA / "track_genres.json"
NO_GENRE = "Sem gênero"
SEG_START, SEG_LEN = 30.0, 60.0
UA = "DJAssistant/0.2 (app local de biblioteca de DJ)"   # genérico: não envia dados pessoais


def _read(p: Path) -> dict:
    return json.loads(p.read_text(encoding="utf8")) if p.exists() else {}


def _write(p: Path, data: dict) -> None:
    DATA.mkdir(exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf8")
    tmp.replace(p)


def _key(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def fold_bpm(b: float) -> float:
    while b < 87.5:
        b *= 2
    while b >= 175:
        b /= 2
    return b


# ---------------------------------------------------------------- gêneros por faixa (aceitos por você)
def load_track_genres() -> dict:
    return _read(TRACK_GENRES)


def set_track_genres(items: list[tuple[str, str]]) -> None:
    tg = load_track_genres()
    for path, genre in items:
        if genre and genre != NO_GENRE:
            tg[path.lower()] = genre
        else:
            tg.pop(path.lower(), None)
    _write(TRACK_GENRES, tg)


def apply_track_genres(tracks: list[dict]) -> None:
    tg = load_track_genres()
    if tg:
        for t in tracks:
            g = tg.get(t["path"].lower())
            if g:
                t["genre"] = g


# ---------------------------------------------------------------- 1) ritmo do áudio
def rhythm_features(path: str) -> dict:
    """Roda em processo separado. Padrão rítmico de um compasso (16 passos) por faixa de frequência."""
    import numpy as np
    import librosa

    try:
        try:
            dur = librosa.get_duration(path=path)
            off = SEG_START if dur > SEG_START + SEG_LEN else max(0.0, dur * 0.2)
            y, sr = librosa.load(path, sr=22050, mono=True, offset=off, duration=SEG_LEN)
        except Exception:
            from .analysis import _load_ffmpeg
            y, sr = _load_ffmpeg(path)
        if len(y) < sr * 8:
            return {"error": "áudio muito curto"}
        hop = 512
        S = np.abs(librosa.stft(y, n_fft=2048, hop_length=hop))
        f = librosa.fft_frequencies(sr=sr, n_fft=2048)

        def band(lo, hi):
            b = np.log1p(10 * S[(f >= lo) & (f < hi)].sum(axis=0))
            return np.maximum(0, np.diff(b, prepend=b[0]))

        low, mid, high = band(30, 150), band(150, 2500), band(5000, 11000)
        full = librosa.onset.onset_strength(y=y, sr=sr, hop_length=hop)
        tempo, beats = librosa.beat.beat_track(onset_envelope=full, sr=sr, hop_length=hop, units="frames")
        tempo = float(np.atleast_1d(tempo)[0])
        if len(beats) < 16:
            return {"error": "poucas batidas detectadas"}
        n = len(low)

        def sample(env):                       # 4 posições por batida (semicolcheias)
            out = []
            for i in range(len(beats) - 1):
                a, b = beats[i], beats[i + 1]
                for k in range(4):
                    c = int(round(a + (b - a) * k / 4))
                    w = env[max(0, c - 1):min(n, c + 2)]
                    out.append(float(w.max()) if len(w) else 0.0)
            return np.array(out)

        L, M, H = sample(low), sample(mid), sample(high)

        def fold(v, ph):
            v = v[ph * 4:]
            m = len(v) // 16
            return v[:m * 16].reshape(m, 16).mean(axis=0) if m >= 2 else None

        best = None                            # qual batida é a "1": onde o kick é mais forte
        for ph in range(4):
            k = fold(L, ph)
            if k is not None:
                sc = k[0] / (k.mean() + 1e-9)
                if best is None or sc > best[0]:
                    best = (sc, ph)
        if best is None:
            return {"error": "faixa curta demais para medir o compasso"}
        ph = best[1]
        nrm = lambda v: v / (v.max() + 1e-9)
        kick, snare, hat = nrm(fold(L, ph)), nrm(fold(M, ph)), nrm(fold(H, ph))
        strong, weak = [0, 4, 8, 12], [2, 6, 10, 14]
        odd = list(range(1, 16, 2))
        beat_env = L[::4] + M[::4]
        beat_env = beat_env[:len(beat_env)]

        def ac(lag):
            return float(np.corrcoef(beat_env[:-lag], beat_env[lag:])[0, 1]) if len(beat_env) > lag + 8 else 0.0

        ternary = ac(3) - ac(4)
        return {
            "bpm": round(tempo, 1),
            "kick": [round(float(x), 3) for x in kick], "snare": [round(float(x), 3) for x in snare],
            "hat": [round(float(x), 3) for x in hat],
            "four_floor": round(float(kick[strong].mean() / (kick.mean() + 1e-9)), 3),
            "sync": round(float(kick[odd].mean() / (kick.mean() + 1e-9)), 3),
            "offbeat_hat": round(float(hat[weak].mean() / (hat[strong].mean() + 1e-9)), 3),
            "meter": "3/4" if ternary > 0.15 else "4/4",
        }
    except Exception as e:
        return {"error": f"{type(e).__name__}: {e}"[:200]}


def describe(f: dict) -> str:
    """Resumo em palavras do padrão rítmico (descritivo, não é uma classificação)."""
    k, s = f["kick"], f["snare"]
    parts = []
    if f["four_floor"] >= 1.5 and f["sync"] < 0.8:
        parts.append("kick 4 por 4")
    elif f["sync"] >= 1.0:
        parts.append("kick sincopado")
    else:
        parts.append("kick misto")
    if s[4] >= 0.5 and s[12] >= 0.5 and k[4] < 0.4:
        parts.append("caixa no 2 e no 4 (breakbeat)")
    if f["offbeat_hat"] >= 1.3:
        parts.append("hi-hat no contratempo")
    if f.get("meter") == "3/4":
        parts.append("compasso ternário")
    return ", ".join(parts)


def _vec(f: dict, bpm: float) -> list[float]:
    b = (math.log2(fold_bpm(bpm)) - math.log2(87.5)) * 4.0     # 1 oitava de BPM = 4 unidades
    return ([b] + [x for x in f["kick"]] + [x * 0.6 for x in f["snare"]] + [x * 0.6 for x in f["hat"]]
            + [min(f["four_floor"], 3) * 0.5, min(f["sync"], 3) * 0.5])


class Model:
    """Vizinhos mais próximos entre as faixas que você já classificou (com ritmo analisado)."""

    def __init__(self, labeled: list[tuple[list[float], str]], min_support: int = 3):
        import numpy as np
        cnt = Counter(g for _, g in labeled)
        keep = [(v, g) for v, g in labeled if cnt[g] >= min_support]
        self.n = len(keep)
        self.X = np.array([v for v, _ in keep]) if keep else np.zeros((0, 1))
        self.y = [g for _, g in keep]
        self.classes = sorted(set(self.y))

    def predict(self, v, k: int = 7, skip: int | None = None):
        import numpy as np
        if self.n < 2:
            return [], 9.0
        d = np.sqrt(((self.X - np.array(v)) ** 2).sum(axis=1))
        if skip is not None:
            d[skip] = np.inf
        idx = np.argsort(d)[:k]
        votes = defaultdict(float)
        for i in idx:
            if np.isfinite(d[i]):
                votes[self.y[i]] += 1.0 / (d[i] + 0.05)
        tot = sum(votes.values()) or 1.0
        out = sorted(((g, w / tot) for g, w in votes.items()), key=lambda x: -x[1])
        return out, float(d[idx[0]])

    def loo_accuracy(self) -> dict:
        if self.n < 20:
            return {"n": self.n, "acc": None, "baseline": None}
        hit = 0
        for i in range(self.n):
            pred, _ = self.predict(list(self.X[i]), skip=i)
            hit += bool(pred) and pred[0][0] == self.y[i]
        base = Counter(self.y).most_common(1)[0][1] / self.n
        return {"n": self.n, "acc": round(hit / self.n, 3), "baseline": round(base, 3)}


# ---------------------------------------------------------------- 2) busca online
def _clean(s: str) -> str:
    s = s or ""
    for _ in range(3):                      # parênteses/colchetes, inclusive aninhados como [[X]]
        s = re.sub(r"[\(\[][^\(\)\[\]]*[\)\]]", " ", s)
    s = re.sub(r"[\(\)\[\]]", " ", s)
    s = re.sub(r"#\w+", " ", s)
    s = re.sub(r"(?i)\b(free\s*d(ownload|l)|original mix|extended mix|prod\.? by)\b", " ", s)
    return re.sub(r"\s+", " ", s).strip(" -–—_.")


def query_for(t: dict):
    artist, title = t.get("artist") or "", t.get("title") or ""
    if not artist and " - " in title:
        artist, title = title.split(" - ", 1)
    artist, title = _clean(artist), _clean(title)
    return (artist, title) if len(title) >= 3 else None


def _toks(s: str) -> set:
    return set(re.findall(r"\w+", (s or "").lower()))


def _overlap(a: str, b: str) -> float:
    ta, tb = _toks(a), _toks(b)
    return len(ta & tb) / len(ta) if ta else 0.0


def _get(url: str):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    for attempt in range(3):               # 429/503 = serviço pedindo calma: espera e tenta de novo
        try:
            with urllib.request.urlopen(req, timeout=12) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code in (429, 503) and attempt < 2:
                time.sleep(4 * (attempt + 1))
                continue
            raise


def lookup(artist: str, title: str, pause=time.sleep) -> dict:
    """iTunes Search + MusicBrainz. Só o artista e o título saem do computador."""
    res = {"q": f"{artist} - {title}".strip(" -"), "itunes": None, "mb": [], "match": None}
    d = _get("https://itunes.apple.com/search?" + urllib.parse.urlencode(
        {"term": f"{artist} {title}".strip(), "media": "music", "entity": "song", "limit": 5}))
    for r in d.get("results", []):
        if _overlap(title, r.get("trackName", "")) >= 0.6 and (not artist or _overlap(artist, r.get("artistName", "")) >= 0.5):
            res["itunes"], res["match"] = r.get("primaryGenreName"), f'{r.get("artistName")} - {r.get("trackName")}'
            break
    pause(1.1)
    q = f'recording:"{title}"' + (f' AND artist:"{artist}"' if artist else "")
    d = _get("https://musicbrainz.org/ws/2/recording?" + urllib.parse.urlencode({"query": q, "fmt": "json", "limit": 3}))
    for r in d.get("recordings", []):
        ac = (r.get("artist-credit") or [{}])[0]
        if _overlap(title, r.get("title", "")) >= 0.6 and (not artist or _overlap(artist, ac.get("name", "")) >= 0.5):
            tags = sorted(r.get("tags") or [], key=lambda x: -x.get("count", 0))
            res["match"] = res["match"] or f'{ac.get("name")} - {r.get("title")}'
            if not tags and ac.get("artist", {}).get("id"):
                pause(1.1)
                a = _get(f'https://musicbrainz.org/ws/2/artist/{ac["artist"]["id"]}?inc=tags&fmt=json')
                tags = sorted(a.get("tags") or [], key=lambda x: -x.get("count", 0))
            res["mb"] = [t["name"] for t in tags[:4]]
            break
    return res


class OnlineJob:
    def __init__(self):
        self.running = False
        self.total = self.done = self.found = 0
        self.message = ""
        self.stop = threading.Event()
        self.lock = threading.Lock()

    def status(self):
        return {"running": self.running, "total": self.total, "done": self.done, "found": self.found, "message": self.message}

    def start(self, tracks: list[dict], limit: int) -> bool:
        with self.lock:
            if self.running:
                return False
            self.running = True
            self.stop.clear()
        threading.Thread(target=self._run, args=(tracks, limit), daemon=True).start()
        return True

    def _run(self, tracks, limit):
        try:
            cache = _read(ONLINE)
            todo = [(t, q) for t in tracks if t["path"] not in cache and (q := query_for(t))][:limit]
            self.total, self.done, self.found, self.message = len(todo), 0, 0, ""
            for t, (artist, title) in todo:
                if self.stop.is_set():
                    self.message = "interrompido"
                    break
                try:
                    r = lookup(artist, title)
                except urllib.error.HTTPError as e:
                    self.message = f"o serviço recusou o pedido (HTTP {e.code}); tente de novo mais tarde"
                    break
                except Exception as e:
                    self.message = f"sem acesso à internet ou serviço fora do ar ({type(e).__name__})"
                    break
                cache[t["path"]] = r
                self.done += 1
                self.found += bool(r["itunes"] or r["mb"])
                _write(ONLINE, cache)
                time.sleep(2.5)                # iTunes aceita ~20 pedidos por minuto
        finally:
            self.running = False


online_job = OnlineJob()


# ---------------------------------------------------------------- análise de ritmo em lote
class RhythmJob:
    def __init__(self):
        self.running = False
        self.total = self.done = self.errors = 0
        self.lock = threading.Lock()

    def status(self):
        return {"running": self.running, "total": self.total, "done": self.done, "errors": self.errors}

    def start(self, paths: list[str]) -> bool:
        with self.lock:
            if self.running:
                return False
            self.running = True
        threading.Thread(target=self._run, args=(paths,), daemon=True).start()
        return True

    def _run(self, paths):
        try:
            cache = _read(RHYTHM)
            todo = [p for p in paths if os.path.exists(p) and p not in cache]
            self.total, self.done, self.errors = len(todo), 0, 0
            with ProcessPoolExecutor(max_workers=max(1, (os.cpu_count() or 2) - 1)) as ex:
                futs = {ex.submit(rhythm_features, p): p for p in todo}
                for f in as_completed(futs):
                    res = f.result()
                    cache[futs[f]] = res
                    self.done += 1
                    self.errors += "error" in res
                    if self.done % 10 == 0:
                        _write(RHYTHM, cache)
            _write(RHYTHM, cache)
        finally:
            self.running = False


rhythm_job = RhythmJob()


# ---------------------------------------------------------------- combinação das fontes
def _norm_artist(a):
    return _key(re.sub(r"(?i)\b(feat|ft|x|&|vs)\b.*", "", a or ""))


def suggest(tracks: list[dict], aliases: dict) -> dict:
    labeled = [t for t in tracks if t["genre"] != NO_GENRE]
    unl = [t for t in tracks if t["genre"] == NO_GENRE]
    vocab = {_key(g): g for g in {t["genre"] for t in labeled}}
    vocab.update({k: v for k, v in aliases.items() if _key(v) not in vocab or True})

    def canon(name):
        k = _key(name)
        if k in vocab:
            return vocab[k], False
        return name.strip().title(), True

    by_artist, by_dir = defaultdict(Counter), defaultdict(Counter)
    for t in labeled:
        if t.get("artist"):
            by_artist[_norm_artist(t["artist"])][t["genre"]] += 1
        by_dir[os.path.dirname(t["path"])][t["genre"]] += 1

    rc, oc = _read(RHYTHM), _read(ONLINE)
    feats = lambda t: (lambda f: f if f and "error" not in f else None)(rc.get(t["path"]))
    bpm_of = lambda t, f: t.get("bpm") or (f or {}).get("bpm")
    train = [(_vec(f, bpm_of(t, f)), t["genre"]) for t in labeled if (f := feats(t)) and bpm_of(t, f)]
    model = Model(train)
    stats = {"unlabeled": len(unl), "labeled": len(labeled), "rhythm_cached": sum(1 for t in tracks if feats(t)),
             "rhythm_unlabeled": sum(1 for t in unl if feats(t)), "online_cached": sum(1 for t in unl if t["path"] in oc),
             "online_found": sum(1 for t in unl if (oc.get(t["path"]) or {}).get("itunes") or (oc.get(t["path"]) or {}).get("mb")),
             "model_n": model.n, "model_genres": len(model.classes), "loo": model.loo_accuracy() if model.n else None}

    out = []
    for t in unl:
        votes: dict[str, dict] = {}

        def vote(genre, w, src, text, new=False):
            v = votes.setdefault(genre, {"genre": genre, "score": 0.0, "new": new, "why": []})
            v["score"] += w
            v["why"].append({"src": src, "text": text})

        for h in re.findall(r"#(\w+)", f'{t["title"]} {os.path.basename(t["path"])}'):
            if _key(h) in vocab:
                vote(vocab[_key(h)], 0.6, "hashtag", f"#{h} no título")
                break
        o = oc.get(t["path"]) or {}
        for i, tag in enumerate(o.get("mb") or []):
            g, new = canon(tag)
            if not new or i == 0:
                vote(g, 0.5 if i == 0 else 0.3, "online", f"MusicBrainz: {tag}", new)
                break
        if o.get("itunes") and _key(o["itunes"]) not in ("music", "musica"):
            g, new = canon(o["itunes"])
            vote(g, 0.3, "online", f'iTunes: {o["itunes"]}', new)
        if t.get("artist"):
            c = by_artist.get(_norm_artist(t["artist"]))
            if c:
                g, n = c.most_common(1)[0]
                share = n / sum(c.values())
                vote(g, (0.55 if sum(c.values()) >= 2 else 0.35) * share, "artista", f'{sum(c.values())} faixa(s) de {t["artist"]} já classificadas')
        c = by_dir.get(os.path.dirname(t["path"]))
        if c and sum(c.values()) >= 3:
            g, n = c.most_common(1)[0]
            if n / sum(c.values()) >= 0.6:
                vote(g, 0.25 * n / sum(c.values()), "pasta", f"{n} de {sum(c.values())} faixas classificadas da pasta")
        f = feats(t)
        r_text = describe(f) if f else None
        if f and model.n >= 30 and bpm_of(t, f):
            pred, dnn = model.predict(_vec(f, bpm_of(t, f)))
            if pred and pred[0][1] >= 0.4:
                conf = pred[0][1] / (1 + max(0.0, dnn - 1.5))
                vote(pred[0][0], 0.6 * conf, "ritmo", f"ritmo e BPM parecidos com faixas {pred[0][0]} ({round(pred[0][1] * 100)}% dos vizinhos)")
        sug = sorted(votes.values(), key=lambda v: -v["score"])[:3]
        for s in sug:
            s["score"] = round(min(1.0, s["score"]), 2)
        if sug or r_text:
            out.append({"id": t["id"], "title": t["title"], "artist": t.get("artist"), "bpm": t.get("bpm"), "energy": t.get("energy"),
                        "available": t.get("available"), "rhythm": r_text, "suggestions": sug})
    out.sort(key=lambda x: -(x["suggestions"][0]["score"] if x["suggestions"] else 0))
    stats["with_suggestion"] = sum(1 for x in out if x["suggestions"])
    return {"stats": stats, "items": out, "genres": sorted({t["genre"] for t in labeled})}
