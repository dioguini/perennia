"""(Ronda 50) Os eventos nos calendários: os dias a destacar.

Três origens, todas com data:

* os eventos do **Treinador** (`coach_events`): de resistência, de força e os **Únicos** (o
  tipo novo, para todos os desportos: um evento com uma data a cumprir);
* os **Iron Challenges** e os **Perennia Games**, quando lhes dás uma **data** (opcional; fica
  na tabela `event_dates`, uma linha por evento).

`between(db, d0, d1, sport)` devolve {dia: [evento…]} — o calendário do ecrã inicial mostra
todos; o de cada desporto só os desse desporto. O ginásio (`gym`) recebe também os eventos
de Conditioning dos Perennia Games.

    event_dates(kind TEXT 'iron' | 'pgames', ref_id TEXT, day TEXT AAAA-MM-DD,
                PRIMARY KEY (kind, ref_id))
"""
from __future__ import annotations

from datetime import date

from .i18n import tr

KINDS = ("iron", "pgames")

_SQL = """
CREATE TABLE IF NOT EXISTS event_dates (
  kind   TEXT NOT NULL,
  ref_id TEXT NOT NULL,
  day    TEXT NOT NULL,
  PRIMARY KEY (kind, ref_id)
) WITHOUT ROWID;
"""


def ensure(db) -> None:
    if getattr(db, "_event_days_ok", None) is db.conn:
        return
    db.conn.executescript(_SQL)
    db._event_days_ok = db.conn


def get_date(db, kind: str, ref_id: str | None) -> str | None:
    if not ref_id:
        return None
    ensure(db)
    r = db.conn.execute("SELECT day FROM event_dates WHERE kind = ? AND ref_id = ?",
                        (kind, str(ref_id))).fetchone()
    return r[0] if r else None


def set_date(db, kind: str, ref_id: str, day: str | date | None) -> None:
    """Põe (ou tira, com None) a data de um Iron Challenge / Perennia Games."""
    if kind not in KINDS or not ref_id:
        return
    ensure(db)
    if not day:
        db.conn.execute("DELETE FROM event_dates WHERE kind = ? AND ref_id = ?",
                        (kind, str(ref_id)))
    else:
        d = day.isoformat() if isinstance(day, date) else str(day)[:10]
        date.fromisoformat(d)
        db.conn.execute("INSERT OR REPLACE INTO event_dates(kind, ref_id, day) VALUES (?,?,?)",
                        (kind, str(ref_id), d))
    db.conn.commit()


def kind_label(kind: str) -> str:
    return {"single": tr("Único", "Single"), "endurance": tr("Resistência", "Endurance"),
            "strength": tr("Força", "Strength"), "iron": "Iron Challenge",
            "pgames": "Perennia Games"}.get(kind, kind)


def _sport_ok(ev_sport: str | None, sport: str | None) -> bool:
    if not sport:
        return True
    ev_sport = "gym" if ev_sport in ("strength", "gym", "conditioning") else ev_sport
    return ev_sport == sport


def all_events(db) -> list[dict]:
    """Todos os eventos com data: {"kind", "id", "name", "sport", "day" (date), "priority"}."""
    out: list[dict] = []
    try:
        from . import coach
        for ev in coach.events(db):
            try:
                d = date.fromisoformat(str(ev["day"])[:10])
            except ValueError:
                continue
            out.append({"kind": ev["kind"], "id": ev["id"], "name": ev["name"],
                        "sport": ev.get("sport") or "cycling", "day": d,
                        "priority": ev.get("priority") or "medium"})
    except Exception:
        pass
    ensure(db)
    dated = {(r[0], r[1]): r[2] for r in db.conn.execute(
        "SELECT kind, ref_id, day FROM event_dates")}
    if dated:
        try:
            from . import iron
            for ch in iron.challenges(db):
                day = dated.get(("iron", str(ch["id"])))
                if day:
                    out.append({"kind": "iron", "id": ch["id"], "name": ch["name"],
                                "sport": ch["sport"], "day": date.fromisoformat(day),
                                "priority": "medium"})
        except Exception:
            pass
        try:
            from . import pgames as pg
            for ev in pg.events(db):
                day = dated.get(("pgames", str(ev["id"])))
                if day:
                    out.append({"kind": "pgames", "id": ev["id"], "name": ev["name"],
                                "sport": ev["sport"], "day": date.fromisoformat(day),
                                "priority": "medium"})
        except Exception:
            pass
    out.sort(key=lambda e: (e["day"], e["name"]))
    return out


def between(db, d0: date, d1: date, sport: str | None = None) -> dict[date, list[dict]]:
    out: dict[date, list[dict]] = {}
    for ev in all_events(db):
        if d0 <= ev["day"] <= d1 and _sport_ok(ev["sport"], sport):
            out.setdefault(ev["day"], []).append(ev)
    return out


def on(db, day: date, sport: str | None = None) -> list[dict]:
    return between(db, day, day, sport).get(day, [])


def upcoming(db, today: date | None = None, days: int = 365) -> list[dict]:
    """Os eventos de hoje para a frente (o Treinador e o agente sabem de todos)."""
    from datetime import timedelta
    today = today or date.today()
    return [e for e in all_events(db) if today <= e["day"] <= today + timedelta(days=days)]
