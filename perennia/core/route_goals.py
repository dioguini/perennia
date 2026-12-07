"""O separador GPX (ronda 46): quantas vezes um .gpx foi **completado**, a última vez, e os
**objetivos** de cada .gpx — completá-lo até uma data, ou completá-lo em X tempo (ou os dois:
em X tempo até à data).

Um .gpx conta como completado numa sessão que foi até ao fim da rota (ou a ≥ `stages.DONE_PCT`
% da distância), no ciclismo ou na corrida. Nada se regista à parte: vem das sessões.

Tabela: `route_goals` (criada sozinha da primeira vez): um objetivo por .gpx e por desporto.
"""
from __future__ import annotations

from datetime import date

from .db import now_iso
from . import stages as stg

SPORTS = stg.ROUTE_SPORTS


def ensure(db) -> None:
    if getattr(db, "_route_goals_ok", None) is db.conn:
        return
    db.conn.execute(
        "CREATE TABLE IF NOT EXISTS route_goals (route_id TEXT NOT NULL REFERENCES routes(id)"
        " ON DELETE CASCADE, sport TEXT NOT NULL, deadline TEXT, target_s REAL,"
        " created_at TEXT NOT NULL, PRIMARY KEY (route_id, sport)) WITHOUT ROWID")
    db.conn.commit()
    try:
        db._route_goals_ok = db.conn
    except AttributeError:
        pass


# ---------------------------------------------------------------- completado


def completions(db, route_id: str, sport: str | None = None) -> list[dict]:
    """As sessões que completaram o .gpx (as mais recentes primeiro), com "sport"."""
    r = db.route(route_id)
    if r is None:
        return []
    length = float(r["distance_m"])
    out = []
    for s in ((sport,) if sport else SPORTS):
        for row in stg.sessions_for(db, s, route_id=route_id):
            if stg.done_on_route(row, length):
                out.append(dict(row, sport=s))
    out.sort(key=lambda x: str(x.get("started_at") or ""), reverse=True)
    return out


def summary(db, route_id: str) -> dict:
    """{"count", "last" (data AAAA-MM-DD ou None), "best": {desporto: segundos}}."""
    rows = completions(db, route_id)
    best: dict[str, float] = {}
    for x in rows:
        sec = float(x.get("seconds") or 0.0)
        if sec and (x["sport"] not in best or sec < best[x["sport"]]):
            best[x["sport"]] = sec
    return {"count": len(rows), "last": str(rows[0]["started_at"])[:10] if rows else None,
            "best": best}


# ---------------------------------------------------------------- objetivos


def goal(db, route_id: str, sport: str) -> dict | None:
    ensure(db)
    r = db.conn.execute("SELECT * FROM route_goals WHERE route_id = ? AND sport = ?",
                        (route_id, sport)).fetchone()
    return dict(r) if r is not None else None


def goals(db, route_id: str) -> list[dict]:
    ensure(db)
    return [dict(r) for r in db.conn.execute(
        "SELECT * FROM route_goals WHERE route_id = ? ORDER BY sport", (route_id,))]


def set_goal(db, route_id: str, sport: str, deadline: str | None,
             target_s: float | None) -> None:
    """Grava (ou tira, se não houver data nem tempo) o objetivo do .gpx nesse desporto."""
    ensure(db)
    if sport not in SPORTS:
        return
    if deadline:
        date.fromisoformat(deadline)                 # só datas a sério (AAAA-MM-DD)
    target_s = float(target_s) if target_s and float(target_s) > 0 else None
    if not deadline and target_s is None:
        db.conn.execute("DELETE FROM route_goals WHERE route_id = ? AND sport = ?",
                        (route_id, sport))
    else:
        db.conn.execute(
            "INSERT INTO route_goals(route_id, sport, deadline, target_s, created_at)"
            " VALUES (?,?,?,?,?) ON CONFLICT(route_id, sport) DO UPDATE SET"
            " deadline = excluded.deadline, target_s = excluded.target_s",
            (route_id, sport, deadline or None, target_s, now_iso()))
    db.conn.commit()


def status(db, g: dict, today: date | None = None) -> str:
    """«done» (cumprido), «failed» (a data passou), «open» (em curso)."""
    today = today or date.today()
    rows = completions(db, g["route_id"], g["sport"])
    dl = g.get("deadline")
    tgt = g.get("target_s")
    for x in rows:
        if dl and str(x.get("started_at") or "")[:10] > dl:
            continue
        if tgt and not (x.get("seconds") and float(x["seconds"]) <= float(tgt)):
            continue
        return "done"
    if dl and today.isoformat() > dl:
        return "failed"
    return "open"
