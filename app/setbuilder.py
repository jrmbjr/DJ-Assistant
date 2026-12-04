"""Montador de sets: beam search sobre a biblioteca combinando tom (Camelot), BPM, energia e gênero."""
import math

W_KEY, W_BPM, W_ENERGY, W_GENRE = 0.30, 0.25, 0.35, 0.10

# forma da curva de energia ao longo do set (0..1 -> 0..1)
CURVES = {
    "subida": lambda p: 0.15 + 0.85 * p,
    "platô": lambda p: 0.7,
    "onda": lambda p: 0.55 + 0.4 * math.sin(p * 4 * math.pi - math.pi / 2) * (0.6 + 0.4 * p),
    "pico": lambda p: 0.2 + 0.8 * (1 - abs(2 * p - 1.2) / 1.2) if p < 0.85 else 0.6,
}


def key_relation(a: str | None, b: str | None) -> tuple[float, str]:
    """Compatibilidade harmônica Camelot entre dois tons."""
    if not a or not b:
        return 0.3, "tom desconhecido"
    na, la, nb, lb = int(a[:-1]), a[-1], int(b[:-1]), b[-1]
    d = min((na - nb) % 12, (nb - na) % 12)
    if d == 0 and la == lb:
        return 1.0, "mesmo tom"
    if d == 0:
        return 0.85, "relativo (A↔B)"
    if la == lb and d == 1:
        return 0.9, "±1 (compatível)"
    if la == lb and d == 2:
        return 0.5, "±2 (sobe energia)"
    if d == 1:
        return 0.35, "diagonal"
    return 0.0, "choque harmônico"


def bpm_relation(a: float | None, b: float | None) -> tuple[float, str]:
    if not a or not b:
        return 0.3, "BPM desconhecido"
    cands = [(abs(b - a) / a, ""), (abs(b - 2 * a) / (2 * a), "dobro"), (abs(2 * b - a) / a, "metade")]
    d, tag = min(cands)
    note = f"{b - a:+.1f} BPM" if not tag else f"meio/dobro ({tag})"
    return max(0.0, 1 - d / 0.08), note  # 8% de diferença = score 0


def transition(a: dict, b: dict, target: float) -> tuple[float, dict]:
    ks, kn = key_relation(a["camelot"], b["camelot"])
    bs, bn = bpm_relation(a["bpm"], b["bpm"])
    es = 0.5 if b["energy"] is None else 1 - abs(b["energy"] - target) / 9
    gs = 1.0 if a["genre"] == b["genre"] else 0.0
    score = W_KEY * ks + W_BPM * bs + W_ENERGY * es + W_GENRE * gs
    if ks == 0:
        score -= 0.25  # penaliza forte choque harmônico
    return score, {"key": kn, "bpm": bn, "key_score": ks, "bpm_score": round(bs, 2)}


def build_set(tracks: list[dict], *, minutes: float = 60, curve: str = "subida",
              genres: list[str] | None = None, bpm_min: float | None = None, bpm_max: float | None = None,
              start_id: str | None = None, include_offline: bool = False, beam: int = 10,
              only_ids: list[str] | None = None, energy_min: float | None = None,
              energy_max: float | None = None) -> dict:
    pool = [t for t in tracks if t["bpm"]]
    steps = [f"{len(pool)} com BPM"]
    if only_ids:                                   # origem = uma playlist / set salvo
        keep = {str(i) for i in only_ids}
        pool = [t for t in pool if t["id"] in keep]
        steps.append(f"{len(pool)} na lista escolhida")
    if not include_offline:
        pool = [t for t in pool if t.get("available")]
        steps.append(f"{len(pool)} online")
    if genres:
        pool = [t for t in pool if t["genre"] in genres]
        steps.append(f"{len(pool)} em {', '.join(genres)}")
    if bpm_min:
        pool = [t for t in pool if t["bpm"] >= bpm_min]
        steps.append(f"{len(pool)} com BPM ≥ {bpm_min:g}")
    if bpm_max:
        pool = [t for t in pool if t["bpm"] <= bpm_max]
        steps.append(f"{len(pool)} com BPM ≤ {bpm_max:g}")
    if energy_min or energy_max:                   # faixas sem energia (não analisadas) ficam de fora
        pool = [t for t in pool if t["energy"] is not None and (not energy_min or t["energy"] >= energy_min)
                and (not energy_max or t["energy"] <= energy_max)]
        steps.append(f"{len(pool)} com energia {energy_min or 1:g}–{energy_max or 10:g}")
    start = next((t for t in tracks if start_id and t["id"] == start_id and t["bpm"]), None)
    if start and start not in pool:                # a faixa de abertura entra mesmo que os filtros a excluam
        pool = [start] + pool
        steps.append("+ faixa de abertura")
    if len(pool) < 3:
        return {"error": f"poucas faixas elegíveis ({len(pool)}). Funil dos filtros: {' → '.join(steps)}. "
                         "Dica: desmarque o gênero ou inclua faixas offline.", "tracks": []}

    avg = sum(t["duration"] or 300 for t in pool) / len(pool)
    n = max(3, min(len(pool), round(minutes * 60 / avg)))
    en = [t["energy"] for t in pool if t["energy"] is not None]
    lo, hi = (min(en), max(en)) if en else (1, 10)
    shape = CURVES.get(curve, CURVES["subida"])
    target = lambda i: lo + (hi - lo) * max(0.0, min(1.0, shape(i / max(1, n - 1))))

    # estados iniciais
    if start_id:
        starts = [t for t in pool if t["id"] == start_id] or pool[:1]
    else:
        starts = sorted(pool, key=lambda t: abs((t["energy"] if t["energy"] is not None else target(0)) - target(0)))[:beam]
    states = [(0.0, [s]) for s in starts]

    for i in range(1, n):
        nxt = []
        for score, seq in states:
            used = {t["id"] for t in seq}
            scored = sorted(((transition(seq[-1], c, target(i))[0], c) for c in pool if c["id"] not in used),
                            key=lambda x: -x[0])[:beam]
            nxt += [(score + s, seq + [c]) for s, c in scored]
        states = sorted(nxt, key=lambda x: -x[0])[:beam]

    score, seq = max(states, key=lambda x: x[0])
    return _pack(seq, target, score, len(pool))


def _pack(seq: list[dict], target, score: float, pool: int) -> dict:
    out = []
    for i, t in enumerate(seq):
        info = transition(seq[i - 1], t, target(i))[1] if i else {"key": "—", "bpm": "—", "key_score": 1, "bpm_score": 1}
        out.append({"id": t["id"], "title": t["title"], "artist": t["artist"], "genre": t["genre"], "bpm": t["bpm"],
                    "camelot": t["camelot"], "energy": t["energy"], "duration": t["duration"],
                    "available": t.get("available"), "target": round(target(i), 1), "transition": info})
    return {"tracks": out, "minutes": round(sum(t["duration"] or 0 for t in seq) / 60, 1),
            "pool": pool, "avg_transition": round(score / max(1, len(seq) - 1), 2)}


def evaluate(tracks: list[dict], ids: list[str], curve: str = "subida", pool: int = 0,
             scale_ids: list[str] | None = None) -> dict:
    """Reavalia as transições de uma ordem escolhida à mão (mesma pontuação do montador)."""
    by = {t["id"]: t for t in tracks}
    seq = [by[i] for i in ids if i in by]
    if not seq:
        return {"tracks": [], "minutes": 0, "pool": pool, "avg_transition": 0}
    keep = {str(i) for i in scale_ids} if scale_ids else None   # a curva escala pelo conjunto elegível, como no montador
    en = [t["energy"] for t in tracks if t["energy"] is not None and (keep is None or t["id"] in keep)]
    lo, hi = (min(en), max(en)) if en else (1, 10)
    shape = CURVES.get(curve, CURVES["subida"])
    n = len(seq)
    target = lambda i: lo + (hi - lo) * max(0.0, min(1.0, shape(i / max(1, n - 1))))
    score = sum(transition(seq[i - 1], seq[i], target(i))[0] for i in range(1, n))
    return _pack(seq, target, score, pool)


def candidates(tracks: list[dict], ids: list[str], index: int, curve: str = "subida",
               allowed: list[str] | None = None, include_offline: bool = False, limit: int = 40) -> list[dict]:
    """Melhores faixas para ocupar a posição `index` do set: nota da transição vinda da faixa anterior
    e indo para a seguinte (mesma pontuação do montador), sem repetir faixas que já estão no set."""
    by = {t["id"]: t for t in tracks}
    seq = [by[i] for i in ids if i in by]
    if not seq or not 0 <= index < len(seq):
        return []
    keep = {str(i) for i in allowed} if allowed else None
    en = [t["energy"] for t in tracks if t["energy"] is not None and (keep is None or t["id"] in keep)]
    lo, hi = (min(en), max(en)) if en else (1, 10)
    shape = CURVES.get(curve, CURVES["subida"])
    n = len(seq)
    target = lambda i: lo + (hi - lo) * max(0.0, min(1.0, shape(i / max(1, n - 1))))
    prev = seq[index - 1] if index > 0 else None
    nxt = seq[index + 1] if index + 1 < n else None
    used = {t["id"] for t in seq}
    pool = [by[i] for i in allowed if i in by] if allowed else tracks
    out = []
    for c in pool:
        if c["id"] in used or not c.get("bpm") or (not include_offline and not c.get("available")):
            continue
        s, parts = 0.0, 0
        if prev:
            s += transition(prev, c, target(index))[0]; parts += 1
        if nxt:
            s += transition(c, nxt, target(index + 1))[0]; parts += 1
        info = transition(prev, c, target(index))[1] if prev else {"key": "—", "bpm": "—"}
        out.append({"id": c["id"], "title": c["title"], "artist": c["artist"], "genre": c["genre"], "bpm": c["bpm"],
                    "camelot": c["camelot"], "energy": c["energy"], "duration": c["duration"],
                    "available": c.get("available"), "score": round(s / max(1, parts), 2), "transition": info})
    out.sort(key=lambda x: -x["score"])
    return out[:limit]
