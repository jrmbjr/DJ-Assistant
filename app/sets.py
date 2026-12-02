"""Sets salvos pelo usuário (ordem das faixas + metadados). Arquivo: data/sets.json. Não toca no banco do Rekordbox."""
import json
import threading
import time
import uuid
from pathlib import Path

FILE = Path(__file__).resolve().parent.parent / "data" / "sets.json"
_lock = threading.Lock()


def load() -> list[dict]:
    return json.loads(FILE.read_text(encoding="utf8")) if FILE.exists() else []


def _save(items: list[dict]) -> None:
    FILE.parent.mkdir(exist_ok=True)
    tmp = FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(items, ensure_ascii=False, indent=1), encoding="utf8")
    tmp.replace(FILE)


def upsert(d: dict) -> dict:
    """Cria (sem id) ou atualiza (com id) um set. Devolve o item salvo."""
    name = (str(d.get("name") or "").strip() or "Set sem nome")[:120]
    ids = [str(i) for i in d.get("ids", [])]
    fields = {"name": name, "ids": ids, "curve": d.get("curve") or "subida",
              "minutes": d.get("minutes"), "quality": d.get("quality"), "updated": int(time.time())}
    with _lock:
        items = load()
        cur = next((s for s in items if s["id"] == d.get("id")), None) if d.get("id") else None
        if cur:
            cur.update(fields)
        else:
            cur = {"id": uuid.uuid4().hex[:8], "created": int(time.time()), **fields}
            items.append(cur)
        _save(items)
    return cur


def delete(sid: str) -> bool:
    with _lock:
        items = load()
        rest = [s for s in items if s["id"] != sid]
        if len(rest) == len(items):
            return False
        _save(rest)
    return True
