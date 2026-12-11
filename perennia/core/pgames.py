"""Perennia Games (ronda 45): o grande evento da Perennia.

Um **evento** tem um nome e um desporto, e é feito de vários **desafios** desse desporto:

- **ginásio** — cada desafio é um treino de Conditioning feito à mão no construtor (ou copiado
  de um dos teus); o resultado é o tempo da sessão;
- **ciclismo, corrida, remo, natação** — um treino do construtor (ou a cópia de um dos teus);
- **ciclismo e corrida** — também um ou vários .gpx: cada .gpx é uma etapa, ou um .gpx partido
  em etapas — como uma Volta a França: fazes as etapas e cada uma fica com o teu melhor tempo.

Cada desafio faz-se **quantas vezes quiseres**: o resultado é a melhor sessão (as outras ficam
como tentativas). Os treinos e os planos dos desafios ficam **escondidos** das listas (são do
evento). O evento fica completo quando todos os desafios estão feitos, e mostra o tempo total
(a soma dos melhores — a classificação geral).

Os resultados vêm das sessões (o que fizeste já está lá): ver `stages.sessions_for`.

Tabelas: `pg_events` e `pg_challenges` (criadas sozinhas da primeira vez).
"""
from __future__ import annotations

from .db import new_id, now_iso
from .i18n import tr
from . import stages as stg

SPORTS = ("cycling", "running", "rowing", "swimming", "gym")
WORKOUT, ROUTE, CONDITIONING = "workout", "route", "conditioning"


def ensure(db) -> None:
    if getattr(db, "_pg_ok", None) is db.conn:      # uma vez por base aberta
        return
    db.conn.executescript("""
    CREATE TABLE IF NOT EXISTS pg_events (
      id TEXT PRIMARY KEY, name TEXT NOT NULL, sport TEXT NOT NULL, notes TEXT,
      created_at TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'config');
    CREATE TABLE IF NOT EXISTS pg_challenges (
      id TEXT PRIMARY KEY,
      event_id TEXT NOT NULL REFERENCES pg_events(id) ON DELETE CASCADE,
      no INTEGER NOT NULL, name TEXT NOT NULL, kind TEXT NOT NULL, ref_id TEXT,
      length_m REAL, created_at TEXT NOT NULL);
    CREATE INDEX IF NOT EXISTS pg_challenges_event ON pg_challenges(event_id, no);
    """)
    stg.add_status(db, "pg_events")                      # (ronda 46) config → Pronto
    stg.mark_stage_routes(db, list(db.get(OWNED_KEY, []) or []))
    db.conn.commit()
    try:
        db._pg_ok = db.conn
    except AttributeError:
        pass


# ------------------------------------------------------------------ estado (ronda 46)


def is_ready(ev: dict | None) -> bool:
    return bool(ev) and ev.get("status") == stg.READY


def can_ready(db, eid: str) -> str | None:
    """O que falta para o evento ficar Pronto (None = pode)."""
    cs = challenges(db, eid)
    if not cs:
        return tr("Junta pelo menos um desafio.", "Add at least one challenge.")
    if any(not c.get("ref_id") for c in cs):
        return tr("Há desafios sem treino: abre-os e guarda o treino.",
                  "Some challenges have no workout: open them and save the workout.")
    return None


def set_ready(db, eid: str) -> bool:
    if can_ready(db, eid) is not None:
        return False
    db.conn.execute("UPDATE pg_events SET status = ? WHERE id = ?", (stg.READY, eid))
    db.conn.commit()
    return True


def can_reopen(db, eid: str) -> bool:
    """Voltar à configuração só enquanto nenhum desafio tiver sessões (depois é final)."""
    ev = event(db, eid)
    if ev is None:
        return False
    return not any(attempts(db, ev["sport"], c) for c in challenges(db, eid))


def reopen(db, eid: str) -> bool:
    if not can_reopen(db, eid):
        return False
    db.conn.execute("UPDATE pg_events SET status = ? WHERE id = ?", (stg.CONFIG, eid))
    db.conn.commit()
    return True


def editable(db, eid: str) -> bool:
    return not is_ready(event(db, eid))


# ------------------------------------------------------------------- eventos


def create_event(db, name: str, sport: str) -> str:
    ensure(db)
    eid = new_id()
    db.conn.execute("INSERT INTO pg_events(id, name, sport, created_at) VALUES (?,?,?,?)",
                    (eid, (name or "").strip()[:60] or "Perennia Games",
                     sport if sport in SPORTS else "cycling", now_iso()))
    db.conn.commit()
    return eid


def event(db, eid: str) -> dict | None:
    ensure(db)
    r = db.conn.execute("SELECT * FROM pg_events WHERE id = ?", (eid,)).fetchone()
    return dict(r) if r is not None else None


def events(db, sport: str | None = None) -> list[dict]:
    ensure(db)
    if sport:
        rows = db.conn.execute("SELECT * FROM pg_events WHERE sport = ? ORDER BY created_at DESC",
                               (sport,))
    else:
        rows = db.conn.execute("SELECT * FROM pg_events ORDER BY created_at DESC")
    return [dict(r) for r in rows]


def rename_event(db, eid: str, name: str) -> None:
    name = (name or "").strip()[:60]
    if name:
        db.conn.execute("UPDATE pg_events SET name = ? WHERE id = ?", (name, eid))
        db.conn.commit()


def delete_event(db, eid: str) -> None:
    """Apaga o evento e os desafios (os treinos escondidos e as rotas das etapas também; as
    sessões feitas ficam no histórico)."""
    for c in challenges(db, eid):
        _drop_ref(db, event(db, eid) or {}, c)
    db.conn.execute("DELETE FROM pg_challenges WHERE event_id = ?", (eid,))
    db.conn.execute("DELETE FROM pg_events WHERE id = ?", (eid,))
    from . import event_days                      # (ronda 50) a data, se a tinha
    event_days.set_date(db, "pgames", eid, None)
    db.conn.commit()


# ------------------------------------------------------------------ desafios


def challenges(db, eid: str) -> list[dict]:
    ensure(db)
    return [dict(r) for r in db.conn.execute(
        "SELECT * FROM pg_challenges WHERE event_id = ? ORDER BY no", (eid,))]


def challenge(db, cid: str) -> dict | None:
    ensure(db)
    r = db.conn.execute("SELECT * FROM pg_challenges WHERE id = ?", (cid,)).fetchone()
    return dict(r) if r is not None else None


def add_challenge(db, eid: str, name: str, kind: str, ref_id: str | None,
                  length_m: float | None = None) -> str | None:
    ensure(db)
    if not editable(db, eid):                     # Pronto: já não se mexe
        return None
    no = 1 + (db.conn.execute("SELECT COALESCE(MAX(no), 0) AS m FROM pg_challenges"
                              " WHERE event_id = ?", (eid,)).fetchone()["m"] or 0)
    cid = new_id()
    db.conn.execute("INSERT INTO pg_challenges(id, event_id, no, name, kind, ref_id, length_m,"
                    " created_at) VALUES (?,?,?,?,?,?,?,?)",
                    (cid, eid, no, (name or "").strip()[:60] or
                     tr("Desafio {n}", "Challenge {n}", n=no), kind, ref_id, length_m,
                     now_iso()))
    db.conn.commit()
    return cid


def set_ref(db, cid: str, ref_id: str, name: str | None = None) -> None:
    """Liga o desafio ao treino (ou plano) que acabou de ser gravado no construtor."""
    if name:
        db.conn.execute("UPDATE pg_challenges SET ref_id = ?, name = ? WHERE id = ?",
                        (ref_id, name.strip()[:60], cid))
    else:
        db.conn.execute("UPDATE pg_challenges SET ref_id = ? WHERE id = ?", (ref_id, cid))
    db.conn.commit()


def remove_challenge(db, cid: str) -> None:
    c = challenge(db, cid)
    if c is None or not editable(db, c["event_id"]):
        return
    _drop_ref(db, event(db, c["event_id"]) or {}, c)
    db.conn.execute("DELETE FROM pg_challenges WHERE id = ?", (cid,))
    rest = challenges(db, c["event_id"])
    for k, x in enumerate(rest, 1):                    # renumera 1…N
        db.conn.execute("UPDATE pg_challenges SET no = ? WHERE id = ?", (k, x["id"]))
    db.conn.commit()


def _drop_ref(db, ev: dict, c: dict) -> None:
    """O que era só do desafio sai também: a rota da etapa; o treino escondido fica apagado
    (as sessões guardam a sua cópia)."""
    ref = c.get("ref_id")
    if not ref:
        return
    if c["kind"] == ROUTE:
        if _owned_route(db, ref):
            stg.drop_route(db, ref)
    elif c["kind"] == CONDITIONING:
        db.conn.execute("UPDATE lap_plans SET hidden = 1 WHERE id = ?", (ref,))
    elif c["kind"] == WORKOUT and ev.get("sport") in ("cycling", "rowing", "running",
                                                      "swimming"):
        from . import session_workouts as sw
        try:
            sw.set_status(db, ev["sport"], ref, sw.DELETED)
        except Exception:
            pass


OWNED_KEY = "pg_owned_routes"


def _owned_route(db, rid: str) -> bool:
    return rid in set(db.get(OWNED_KEY, []) or [])


def own_route(db, rid: str) -> None:
    """Marca uma rota como do evento (uma etapa cortada de um .gpx): sai com o desafio."""
    owned = list(db.get(OWNED_KEY, []) or [])
    if rid not in owned:
        owned.append(rid)
        db.set(OWNED_KEY, owned)
    db.set_route_kind(rid, "stage")             # (ronda 46) fora das listas de .gpx
    db.conn.commit()


def add_route_stages(db, eid: str, route_id: str, cuts: list[float], name: str) -> list[str]:
    """Um .gpx partido em etapas (como uma Volta): um desafio por etapa."""
    r = db.route(route_id)
    if r is None or not editable(db, eid):
        return []
    spans = stg.spans(float(r["distance_m"]), cuts)
    if len(spans) <= 1:                      # sem cortes: o .gpx inteiro é um desafio
        c = add_challenge(db, eid, name or r["name"], ROUTE, route_id, float(r["distance_m"]))
        return [c] if c else []
    out = []
    for k, (a, b) in enumerate(spans, 1):
        label = f"{name or r['name']} · {tr('Etapa', 'Stage')} {k}"
        rid = stg.stage_route(db, route_id, a, b, label)
        if rid is None:
            continue
        own_route(db, rid)
        c = add_challenge(db, eid, label, ROUTE, rid, b - a)
        if c:
            out.append(c)
    return out


# ---------------------------------------------------------------- resultados


def attempts(db, sport: str, c: dict) -> list[dict]:
    """As sessões concluídas desse desafio (as mais recentes primeiro)."""
    ref = c.get("ref_id")
    if not ref:
        return []
    if c["kind"] == ROUTE:
        rows = stg.sessions_for(db, sport, route_id=ref)
        return [r for r in rows if stg.done_on_route(r, float(c.get("length_m") or 0.0))]
    if c["kind"] == CONDITIONING:
        return stg.sessions_for(db, "gym", plan_id=ref)
    return stg.sessions_for(db, sport, workout_id=ref)


def result(db, sport: str, c: dict) -> dict | None:
    return stg.best(attempts(db, sport, c))


def standings(db, eid: str) -> dict:
    """{"challenges", "done", "seconds" (soma dos melhores), "complete", "rows": [(c, best,
    tentativas)]}."""
    ev = event(db, eid)
    if ev is None:
        return {"challenges": 0, "done": 0, "seconds": 0.0, "complete": False, "rows": []}
    rows, done, secs = [], 0, 0.0
    for c in challenges(db, eid):
        tries = attempts(db, ev["sport"], c)
        best = stg.best(tries)
        if best is not None:
            done += 1
            secs += float(best.get("seconds") or 0.0)
        rows.append((c, best, len(tries)))
    return {"challenges": len(rows), "done": done, "seconds": secs,
            "complete": bool(rows) and done == len(rows), "rows": rows}
