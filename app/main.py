from collections import Counter
from pathlib import Path

from fastapi import Body, FastAPI, HTTPException
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles

import os
import threading

from . import analysis, folders, genre_ai, gridtools, library, loudness, setbuilder, sets, waveform

app = FastAPI(title="DJ Assistant")
STATIC = Path(__file__).parent / "static"
_cache: list[dict] = []


_load_lock = threading.Lock()


_rb: list[dict] = []           # faixas do Rekordbox
_folder_tracks: list[dict] = []  # faixas das pastas importadas (lidas em segundo plano)
_scan = {"running": False, "again": False, "done": 0, "total": 0}
_scan_lock = threading.Lock()


def _merge() -> list[dict]:
    known = {t["path"].lower() for t in _rb}
    out = _rb + [t for t in _folder_tracks if t["path"].lower() not in known]
    genre_ai.apply_track_genres(out)   # gêneros que você aceitou faixa a faixa
    return out


def tracks(reload: bool = False) -> list[dict]:
    global _cache, _rb
    with _load_lock:  # a página pede várias rotas ao mesmo tempo; copiar/abrir o banco em paralelo trava
        if reload or not _cache:
            _rb = library.load_tracks(refresh=True)
            _cache = _merge()
        return _cache


def start_scan() -> None:
    """Lê as pastas importadas em segundo plano (pode ter milhares de arquivos) sem travar o app."""
    with _scan_lock:
        if _scan["running"]:
            _scan["again"] = True
            return
        _scan["running"] = True

    def run():
        global _folder_tracks, _cache
        try:
            while True:
                _scan["again"] = False
                res = folders.scan(lambda d, t: _scan.update(done=d, total=t))
                with _load_lock:
                    _folder_tracks = res
                    if _cache or _rb:
                        _cache = _merge()
                if not _scan["again"]:
                    break
        except Exception:
            pass
        finally:
            _scan["running"] = False

    threading.Thread(target=run, daemon=True).start()


@app.on_event("startup")
def _startup():
    if folders.load_folders():
        start_scan()


@app.get("/api/fs")
def api_fs(path: str = ""):
    try:
        return folders.browse(path)
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.get("/api/folders")
def api_folders():
    return folders.load_folders()


@app.post("/api/folders")
def api_folder_add(path: str = Body(..., embed=True)):
    try:
        folders.add_folder(path)
    except ValueError as e:
        raise HTTPException(400, str(e))
    start_scan()
    return {"folders": folders.load_folders(), "scan": dict(_scan)}


@app.delete("/api/folders")
def api_folder_del(path: str):
    folders.remove_folder(path)
    start_scan()
    return {"folders": folders.load_folders(), "scan": dict(_scan)}


@app.get("/api/folders/status")
def api_folders_status():
    return dict(_scan)


def enrich(ts: list[dict]) -> list[dict]:
    """Junta análise de áudio: energia, e BPM/tom estimados quando o Rekordbox não tem."""
    cache = analysis.load_cache()
    energy = analysis.energy_scores(cache)
    lc = loudness.load_cache()
    for t in ts:
        l = lc.get(t["path"]) or {}
        t["lufs"], t["peak"] = l.get("lufs"), l.get("peak")
        a = cache.get(t["path"], {})
        t["available"] = os.path.exists(t["path"])
        t["analyzed"] = bool(a) and "error" not in a
        t["energy"] = energy.get(t["path"])
        t["bpm_estimated"] = t["key_estimated"] = False
        if t["analyzed"]:
            if not t["bpm"]:
                t["bpm"], t["bpm_estimated"] = a["bpm_est"], True
            if not t["camelot"] and a.get("key_conf", 0) > 0.5:
                t["camelot"] = library.CAMELOT.get(a["key_est"])
                t["key"], t["key_estimated"] = a["key_est"], True
    return ts


@app.get("/api/tracks")
def api_tracks(reload: bool = False):
    return enrich(tracks(reload))


@app.get("/api/loudness/{tid}")
def api_loudness(tid: str):
    """LUFS integrado e pico da faixa (mede na hora se ainda não estiver no cache)."""
    return loudness.get(_track(tid)["path"])


@app.post("/api/loudness")
def api_loudness_all(force: bool = False):
    started = loudness.job.start([t["path"] for t in tracks()], force)
    return {"started": started, **loudness.job.status()}


@app.get("/api/loudness-status")
def api_loudness_status():
    return loudness.job.status()


@app.get("/api/playlists")
def api_playlists():
    tracks()  # garante a cópia do banco pronta antes de ler as playlists
    with _load_lock:
        return library.load_playlists()


@app.post("/api/analyze")
def api_analyze(force: bool = False):
    started = analysis.job.start([t["path"] for t in tracks()], force)
    return {"started": started, **analysis.job.status()}


@app.get("/api/analyze/status")
def api_analyze_status():
    return analysis.job.status()


@app.get("/api/summary")
def api_summary():
    t = enrich(tracks())
    return {
        "total": len(t),
        "offline": sum(1 for x in t if not x["available"]),
        "analisadas": sum(1 for x in t if x["analyzed"]),
        "sem_bpm": sum(1 for x in t if not x["bpm"]),
        "sem_tom": sum(1 for x in t if not x["camelot"]),
        "sem_genero": sum(1 for x in t if x["genre"] == "Sem gênero"),
        "generos": Counter(x["genre"] for x in t).most_common(),
    }


@app.get("/api/genres")
def api_genres():
    """Gêneros originais do Rekordbox, quantas faixas e para qual gênero estão mapeados."""
    c = Counter((x["genre_raw"] or "") for x in tracks())
    return [{"raw": r or "(vazio)", "count": n, "mapped": library.norm_genre(r or None)}
            for r, n in c.most_common()]


@app.post("/api/genres/map")
def api_genre_map(raw: str = Body(...), genre: str = Body("")):
    library.save_override(raw, genre)
    ov = library.load_overrides()
    for t in tracks():
        t["genre"] = library.norm_genre(t["genre_raw"], ov)
    genre_ai.apply_track_genres(tracks())
    return {"ok": True}


def _track(tid: str) -> dict:
    for t in tracks():
        if t["id"] == tid:
            if not os.path.exists(t["path"]):
                raise HTTPException(404, "arquivo offline")
            return t
    raise HTTPException(404, "faixa não encontrada")


@app.get("/api/waveform/{tid}")
def api_waveform(tid: str):
    return waveform.get_waveform(_track(tid)["path"])


SHARE = Path(os.environ["APPDATA"]) / "Pioneer" / "rekordbox" / "share"


@app.get("/api/rbinfo/{tid}")
def api_rbinfo(tid: str):
    """Beatgrid (do arquivo ANLZ do Rekordbox) e cues (do banco). Somente leitura."""
    t = next((x for x in tracks() if x["id"] == tid), None)
    if not t:
        raise HTTPException(404, "faixa não encontrada")
    beats = []
    if t.get("anlz"):
        dat = (SHARE / t["anlz"].lstrip("/")).with_suffix(".DAT")
        if dat.exists():
            from pyrekordbox.anlz import AnlzFile
            nums, bpms, times = AnlzFile.parse_file(str(dat)).get("beat_grid")
            beats = [{"n": int(n), "t": round(float(x), 3)} for n, x in zip(nums, times)]
    return {"beats": beats, "bpm": t["bpm"], "cues": t["cues"]}


@app.get("/api/edits/{tid}")
def api_get_edit(tid: str):
    return gridtools.load_edits().get(tid)


@app.post("/api/edits/{tid}")
def api_set_edit(tid: str, edit: dict | None = Body(None)):
    _track(tid)
    gridtools.save_edit(tid, edit)
    return {"ok": True}


@app.get("/api/suggest/{tid}")
def api_suggest(tid: str):
    """Grid e cues sugeridos a partir do áudio (nada é salvo até você confirmar)."""
    t = _track(tid)
    grid = gridtools.suggest_grid(t["path"], t["bpm"])
    return {"grid": grid, "cues": gridtools.suggest_cues(waveform.get_waveform(t["path"]), grid)}


@app.get("/api/export.xml")
def api_export():
    xml = gridtools.build_xml(tracks(), gridtools.load_edits())
    gridtools.EXPORT.write_text(xml, encoding="utf8")
    return Response(xml, media_type="application/xml",
                    headers={"Content-Disposition": "attachment; filename=rekordbox_export.xml"})


@app.post("/api/setbuilder")
def api_setbuilder(p: dict = Body(...)):
    return setbuilder.build_set(
        enrich(tracks()), minutes=float(p.get("minutes") or 60), curve=p.get("curve") or "subida",
        genres=p.get("genres") or None, bpm_min=p.get("bpm_min") or None, bpm_max=p.get("bpm_max") or None,
        start_id=p.get("start_id") or None, include_offline=bool(p.get("include_offline")),
        only_ids=p.get("ids") or None, energy_min=p.get("energy_min") or None, energy_max=p.get("energy_max") or None)


@app.get("/api/sets")
def api_sets():
    return sets.load()


@app.post("/api/sets")
def api_sets_save(p: dict = Body(...)):
    if not p.get("ids"):
        raise HTTPException(400, "set vazio")
    return sets.upsert(p)


@app.delete("/api/sets/{sid}")
def api_sets_delete(sid: str):
    if not sets.delete(sid):
        raise HTTPException(404, "set não encontrado")
    return {"ok": True}


@app.post("/api/setbuilder/evaluate")
def api_set_evaluate(p: dict = Body(...)):
    return setbuilder.evaluate(enrich(tracks()), [str(i) for i in p.get("ids", [])], p.get("curve") or "subida",
                               int(p.get("pool") or 0), p.get("scale_ids") or None)


@app.post("/api/setbuilder/replace")
def api_set_replace(p: dict = Body(...)):
    """Sugere faixas para substituir a da posição `index` do set."""
    return setbuilder.candidates(enrich(tracks()), [str(i) for i in p.get("ids", [])], int(p.get("index", 0)),
                                 p.get("curve") or "subida", p.get("allowed") or None,
                                 bool(p.get("include_offline")), int(p.get("limit") or 40))


@app.post("/api/setbuilder/export")
def api_set_export(p: dict = Body(...)):
    name, ids = (p.get("name") or "DJ Assistant Set"), [str(i) for i in p.get("ids", [])]
    xml = gridtools.build_xml(enrich(tracks()), gridtools.load_edits(), (name, ids))
    return Response(xml, media_type="application/xml",
                    headers={"Content-Disposition": "attachment; filename=set_rekordbox.xml"})


@app.post("/api/setbuilder/export-vdj")
def api_set_export_vdj(p: dict = Body(...)):
    """Playlist para o VirtualDJ: .m3u (universal) ou .vdjfolder (lista nativa)."""
    from xml.sax.saxutils import quoteattr
    by_id = {t["id"]: t for t in tracks()}
    ts = [by_id[str(i)] for i in p.get("ids", []) if str(i) in by_id]
    win = lambda t: t["path"].replace("/", "\\")
    if p.get("format") == "vdjfolder":
        body = "\n".join(f"  <song path={quoteattr(win(t))} idx=\"{n}\" />" for n, t in enumerate(ts))
        text = f'<?xml version="1.0" encoding="UTF-8"?>\n<VirtualFolder noDuplicates="no">\n{body}\n</VirtualFolder>\n'
        return Response(text, media_type="application/xml",
                        headers={"Content-Disposition": "attachment; filename=set.vdjfolder"})
    lines = ["#EXTM3U"]
    for t in ts:
        lines += [f"#EXTINF:{int(t.get('duration') or 0)},{t.get('artist') or ''} - {t.get('title') or ''}", win(t)]
    return Response("\n".join(lines) + "\n", media_type="audio/x-mpegurl; charset=utf-8",
                    headers={"Content-Disposition": "attachment; filename=set.m3u8"})


@app.get("/api/genre-ai")
def api_genre_ai():
    """Sugestões de gênero para as faixas sem gênero (ritmo + internet + pistas da biblioteca)."""
    return genre_ai.suggest(enrich(tracks()), library.GENRE_ALIASES)


@app.get("/api/genre-ai/status")
def api_genre_ai_status():
    return {"rhythm": genre_ai.rhythm_job.status(), "online": genre_ai.online_job.status()}


@app.post("/api/genre-ai/rhythm")
def api_genre_ai_rhythm(limit: int = 1500):
    """Analisa o ritmo (compasso em 16 passos) por lotes: primeiro as sem gênero, depois as classificadas (que ensinam o modelo)."""
    ts = [t for t in tracks() if os.path.exists(t["path"])]
    ordered = [t for t in ts if t["genre"] == "Sem gênero"] + [t for t in ts if t["genre"] != "Sem gênero"]
    done = genre_ai._read(genre_ai.RHYTHM)
    paths = [t["path"] for t in ordered if t["path"] not in done][:max(1, min(limit, 20000))]
    started = genre_ai.rhythm_job.start(paths) if paths else False
    return {"started": started, "queued": len(paths), "known": len(ts), "scanning": _scan["running"],
            "scan": dict(_scan), **genre_ai.rhythm_job.status()}


@app.post("/api/genre-ai/online")
def api_genre_ai_online(limit: int = 150):
    """Pesquisa artista + título no iTunes e MusicBrainz (só esses dois textos saem do computador)."""
    unl = [t for t in enrich(tracks()) if t["genre"] == "Sem gênero"]
    cache = genre_ai._read(genre_ai.ONLINE)
    queued = sum(1 for t in unl if t["path"] not in cache and genre_ai.query_for(t))
    started = genre_ai.online_job.start(unl, max(1, min(limit, 1000))) if queued else False
    return {"started": started, "queued": min(queued, limit), "pending": queued, "unlabeled": len(unl),
            "scanning": _scan["running"], **genre_ai.online_job.status()}


@app.post("/api/genre-ai/online/stop")
def api_genre_ai_online_stop():
    genre_ai.online_job.stop.set()
    return {"ok": True}


@app.post("/api/genre-ai/accept")
def api_genre_ai_accept(p: dict = Body(...)):
    by_id = {t["id"]: t for t in tracks()}
    items = [(by_id[str(i["id"])]["path"], (i.get("genre") or "").strip()) for i in p.get("items", []) if str(i.get("id")) in by_id]
    genre_ai.set_track_genres(items)
    for t in tracks():
        t["genre"] = library.norm_genre(t["genre_raw"])
    genre_ai.apply_track_genres(tracks())
    return {"ok": True, "applied": len(items)}


@app.get("/api/audio/{tid}")
def api_audio(tid: str):
    return FileResponse(_track(tid)["path"])  # suporta Range (seek no player)


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
