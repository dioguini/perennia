"""Iron Challenges (ronda 45): completar uma rota .gpx enorme — a N2 de Chaves a Faro, por
exemplo — por etapas, quando quiseres.

Um desafio tem um **nome**, um **desporto** (ciclismo ou corrida) e a **rota** importada. As
etapas traçam-se depois (iguais, de X em X km ou nos km que escreveres); cada etapa é uma rota
própria que se faz numa sessão normal. Uma etapa fica **feita** quando uma sessão nela chega ao
fim da rota (ou a ≥ 95 % da distância); o tempo é o da melhor. O desafio fica completo quando
todas as etapas estão feitas.

Tabelas: `iron_challenges` e `iron_stages` (criadas sozinhas da primeira vez).
"""
from __future__ import annotations

from .db import new_id, now_iso
from .i18n import tr
from . import stages as stg


def ensure(db) -> None:
    if getattr(db, "_iron_ok", None) is db.conn:      # uma vez por base aberta
        return
    db.conn.executescript("""
    CREATE TABLE IF NOT EXISTS iron_challenges (
      id TEXT PRIMARY KEY, name TEXT NOT NULL, sport TEXT NOT NULL DEFAULT 'cycling',
      route_id TEXT, distance_m REAL, notes TEXT, created_at TEXT NOT NULL,
      status TEXT NOT NULL DEFAULT 'config');
    CREATE TABLE IF NOT EXISTS iron_stages (
      challenge_id TEXT NOT NULL REFERENCES iron_challenges(id) ON DELETE CASCADE,
      no INTEGER NOT NULL, start_m REAL NOT NULL, end_m REAL NOT NULL, route_id TEXT,
      ascent_m REAL, PRIMARY KEY (challenge_id, no)) WITHOUT ROWID;
    """)
    stg.add_status(db, "iron_challenges")               # (ronda 46) config → Pronto
    stg.mark_stage_routes(db, [r[0] for r in db.conn.execute(
        "SELECT route_id FROM iron_stages")])
    db.conn.commit()
    try:
        db._iron_ok = db.conn
    except AttributeError:
        pass


# ------------------------------------------------------------------ estado (ronda 46)


def is_ready(ch: dict | None) -> bool:
    return bool(ch) and ch.get("status") == stg.READY


def can_ready(db, cid: str) -> str | None:
    """O que falta para ficar Pronto (None = pode)."""
    if not stages(db, cid):
        return tr("Traça as etapas primeiro.", "Set the stages first.")
    return None


def set_ready(db, cid: str) -> bool:
    if can_ready(db, cid) is not None:
        return False
    db.conn.execute("UPDATE iron_challenges SET status = ? WHERE id = ?", (stg.READY, cid))
    db.conn.commit()
    return True


def can_reopen(db, cid: str) -> bool:
    """Voltar à configuração só enquanto nenhuma etapa tiver sessões (depois é final)."""
    ch = get(db, cid)
    if ch is None:
        return False
    return not any(stg.sessions_for(db, ch["sport"], route_id=s["route_id"])
                   for s in stages(db, cid))


def reopen(db, cid: str) -> bool:
    if not can_reopen(db, cid):
        return False
    db.conn.execute("UPDATE iron_challenges SET status = ? WHERE id = ?", (stg.CONFIG, cid))
    db.conn.commit()
    return True


def set_route(db, cid: str, route_id: str) -> bool:
    """(Ronda 46, separador GPX) Troca o .gpx de um desafio em configuração; as etapas
    recomeçam (as rotas das antigas saem)."""
    ch = get(db, cid)
    r = db.route(route_id)
    if ch is None or r is None or is_ready(ch):
        return False
    for st in stages(db, cid):
        stg.drop_route(db, st.get("route_id"))
    db.conn.execute("DELETE FROM iron_stages WHERE challenge_id = ?", (cid,))
    db.conn.execute("UPDATE iron_challenges SET route_id = ?, distance_m = ? WHERE id = ?",
                    (route_id, float(r["distance_m"]), cid))
    db.conn.commit()
    return True


def create(db, name: str, sport: str, route_id: str) -> str:
    ensure(db)
    r = db.route(route_id)
    cid = new_id()
    db.conn.execute("INSERT INTO iron_challenges(id, name, sport, route_id, distance_m,"
                    " created_at) VALUES (?,?,?,?,?,?)",
                    (cid, (name or "").strip()[:60] or (r["name"] if r else "Iron"),
                     sport if sport in stg.ROUTE_SPORTS else "cycling", route_id,
                     float(r["distance_m"]) if r is not None else 0.0, now_iso()))
    db.conn.commit()
    return cid


def get(db, cid: str) -> dict | None:
    ensure(db)
    r = db.conn.execute("SELECT * FROM iron_challenges WHERE id = ?", (cid,)).fetchone()
    return dict(r) if r is not None else None


def challenges(db, sport: str | None = None) -> list[dict]:
    ensure(db)
    if sport:
        rows = db.conn.execute("SELECT * FROM iron_challenges WHERE sport = ?"
                               " ORDER BY created_at DESC", (sport,))
    else:
        rows = db.conn.execute("SELECT * FROM iron_challenges ORDER BY created_at DESC")
    return [dict(r) for r in rows]


def stages(db, cid: str) -> list[dict]:
    ensure(db)
    return [dict(r) for r in db.conn.execute(
        "SELECT * FROM iron_stages WHERE challenge_id = ? ORDER BY no", (cid,))]


def rename(db, cid: str, name: str) -> None:
    name = (name or "").strip()[:60]
    if name:
        db.conn.execute("UPDATE iron_challenges SET name = ? WHERE id = ?", (name, cid))
        for st in stages(db, cid):               # as rotas das etapas mudam de nome também
            db.conn.execute("UPDATE routes SET name = ? WHERE id = ?",
                            (f"{name} · {tr('Etapa', 'Stage')} {st['no']}", st["route_id"]))
        db.conn.commit()


def set_stages(db, cid: str, cuts: list[float]) -> list[dict]:
    """Traça (ou volta a traçar) as etapas. Uma etapa que fica igual (mesmo início e fim)
    guarda a rota — e o que já fizeste nela; as outras são novas (as rotas antigas saem das
    Rotas, as sessões ficam no histórico)."""
    ch = get(db, cid)
    if ch is None or not ch.get("route_id") or is_ready(ch):     # Pronto: já não se mexe
        return []
    r = db.route(ch["route_id"])
    if r is None:
        return []
    old = {(round(s["start_m"]), round(s["end_m"])): s for s in stages(db, cid)}
    made, kept = [], set()
    for k, (a, b) in enumerate(stg.spans(float(r["distance_m"]), cuts), 1):
        prev = old.get((round(a), round(b)))
        if prev is not None and prev.get("route_id") and db.route(prev["route_id"]) is not None:
            rid = prev["route_id"]
            kept.add(rid)
            db.conn.execute("UPDATE routes SET name = ? WHERE id = ?",
                            (f"{ch['name']} · {tr('Etapa', 'Stage')} {k}", rid))
            made.append({"no": k, "start_m": a, "end_m": b, "route_id": rid,
                         "ascent_m": prev.get("ascent_m") or 0.0})
            continue
        rid = stg.stage_route(db, ch["route_id"], a, b,
                              f"{ch['name']} · {tr('Etapa', 'Stage')} {k}")
        if rid is None:
            continue
        sr = db.route(rid)
        made.append({"no": k, "start_m": a, "end_m": b, "route_id": rid,
                     "ascent_m": float(sr["ascent_m"]) if sr is not None else 0.0})
    for s in old.values():
        if s.get("route_id") not in kept:
            stg.drop_route(db, s.get("route_id"))
    db.conn.execute("DELETE FROM iron_stages WHERE challenge_id = ?", (cid,))
    db.conn.executemany(
        "INSERT INTO iron_stages(challenge_id, no, start_m, end_m, route_id, ascent_m)"
        " VALUES (?,?,?,?,?,?)",
        [(cid, s["no"], s["start_m"], s["end_m"], s["route_id"], s["ascent_m"]) for s in made])
    db.conn.commit()
    return made


def cuts_of(db, cid: str) -> list[float]:
    """Os cortes atuais (o fim de cada etapa menos a última)."""
    return [s["end_m"] for s in stages(db, cid)][:-1]


def delete(db, cid: str) -> None:
    """Apaga o desafio e as rotas das etapas (a rota original e as sessões ficam)."""
    for st in stages(db, cid):
        stg.drop_route(db, st.get("route_id"))
    db.conn.execute("DELETE FROM iron_stages WHERE challenge_id = ?", (cid,))
    db.conn.execute("DELETE FROM iron_challenges WHERE id = ?", (cid,))
    from . import event_days                      # (ronda 50) a data, se a tinha
    event_days.set_date(db, "iron", cid, None)
    db.conn.commit()


def stage_result(db, ch: dict, st: dict) -> dict | None:
    """A melhor sessão que fez a etapa (ou None)."""
    rows = stg.sessions_for(db, ch["sport"], route_id=st.get("route_id"))
    done = [r for r in rows if stg.done_on_route(r, st["end_m"] - st["start_m"])]
    return stg.best(done)


def progress(db, cid: str) -> dict:
    """{"stages", "done", "km_done", "km_total", "seconds", "complete"}."""
    ch = get(db, cid)
    if ch is None:
        return {"stages": 0, "done": 0, "km_done": 0.0, "km_total": 0.0, "seconds": 0.0,
                "complete": False}
    sts = stages(db, cid)
    done, km, secs = 0, 0.0, 0.0
    for st in sts:
        r = stage_result(db, ch, st)
        if r is not None:
            done += 1
            km += (st["end_m"] - st["start_m"]) / 1000.0
            secs += float(r.get("seconds") or 0.0)
    total = float(ch.get("distance_m") or 0.0) / 1000.0
    return {"stages": len(sts), "done": done, "km_done": km, "km_total": total,
            "seconds": secs, "complete": bool(sts) and done == len(sts)}
