"""(Ronda 50) Percursos «GPX - MANUAL CONVERTED»: um .gpx traduzido para as posições de um
aparelho manual (o nível do rolo ou a inclinação/velocidade da passadeira).

Já não sai um treino novo: sai uma **rota** (`routes.kind = 'manual'`), cópia do .gpx com o
mesmo perfil, que se escolhe numa sessão normal (livre) como qualquer outra. Durante a
sessão, a cada ponto do percurso, o ecrã diz a posição a pôr no aparelho («põe nível 6» /
«põe 4,5 % · 9,2 km/h») e a seguinte («daqui a 180 m: nível 8»): simulas o terreno à mão.

As contas são as do GPX Conversor (`gpx_convert`: média móvel da altitude, troços, fórmula).
Os troços ficam na tabela `route_manual` (um registo por rota convertida):

    route_manual(route_id PK → routes ON DELETE CASCADE, sport, source_id, params JSON,
                 sections JSON [[início_m, comprimento_m, inclinação_%, regulação,
                 velocidade_kmh | null, nível | null], …], created_at)

No ciclismo a regulação é a % da FTP e o nível (`nível`) é o do rolo (Definições →
Desportos → Sessões Não ERG: quantos níveis e os watts do primeiro e do último). Na corrida a
regulação é a inclinação da passadeira (no passo e até ao máximo das Definições).
"""
from __future__ import annotations

import json
from dataclasses import asdict
from datetime import datetime

from . import gpx_convert as gc
from . import workout_meta as wm

KIND = "manual"
LABEL = "GPX - MANUAL CONVERTED"

_SQL = """
CREATE TABLE IF NOT EXISTS route_manual (
  route_id   TEXT PRIMARY KEY REFERENCES routes(id) ON DELETE CASCADE,
  sport      TEXT NOT NULL,
  source_id  TEXT,
  params     TEXT NOT NULL DEFAULT '{}',
  sections   TEXT NOT NULL DEFAULT '[]',
  created_at TEXT NOT NULL
);
"""


def ensure(db) -> None:
    if getattr(db, "_manual_routes_ok", None) is db.conn:
        return
    db.conn.executescript(_SQL)
    db._manual_routes_ok = db.conn


def create(db, source_id: str, p: gc.Params, name: str | None = None) -> str | None:
    """Converte o .gpx `source_id` e grava a rota nova; devolve o id (None sem pontos)."""
    ensure(db)
    src = db.route(source_id)
    points = db.route_points(source_id)
    if src is None or len(points) < 2:
        return None
    secs = gc.sections(points, p)
    if not secs:
        return None
    cfg = wm.levels(db)
    rows = []
    for s in secs:
        level = wm.level_of(float(s.setting), p.ftp_w, cfg) if p.sport == "cycling" else None
        rows.append([round(s.start_m, 1), round(s.length_m, 1), round(s.grade_pct, 2),
                     float(s.setting), s.speed_kmh, level])
    sport_pt = "rolo" if p.sport == "cycling" else "passadeira"
    title = (name or f"{src['name']} · {LABEL} ({sport_pt})")[:80]
    rid = db.insert_route(title, points, db.climbs(source_id),
                          source_filename=src["source_filename"])
    db.set_route_kind(rid, KIND)
    db.conn.execute(
        "INSERT OR REPLACE INTO route_manual(route_id, sport, source_id, params, sections,"
        " created_at) VALUES (?,?,?,?,?,?)",
        (rid, p.sport, source_id, json.dumps(asdict(p)), json.dumps(rows),
         datetime.now().isoformat(timespec="seconds")))
    db.conn.commit()
    return rid


def get(db, route_id: str | None) -> dict | None:
    """{"sport", "source_id", "params", "sections"} de uma rota convertida (ou None)."""
    if not route_id:
        return None
    ensure(db)
    r = db.conn.execute("SELECT * FROM route_manual WHERE route_id = ?",
                        (route_id,)).fetchone()
    if r is None:
        return None
    try:
        secs = json.loads(r["sections"] or "[]")
        params = json.loads(r["params"] or "{}")
    except ValueError:
        return None
    return {"sport": r["sport"], "source_id": r["source_id"], "params": params,
            "sections": secs}


def is_manual(db, route_id: str | None) -> bool:
    row = db.route(route_id) if route_id else None
    return row is not None and (row["kind"] if "kind" in row.keys() else "") == KIND


def at(conv: dict, d: float) -> tuple[list, list | None, float]:
    """(troço de agora, troço seguinte ou None, metros até ao seguinte) a `d` metros."""
    secs = conv.get("sections") or []
    if not secs:
        return [0, 0, 0, 0, None, None], None, 0.0
    lo, hi = 0, len(secs) - 1
    while lo < hi:                                   # o último troço que começa ≤ d
        mid = (lo + hi + 1) // 2
        if secs[mid][0] <= d:
            lo = mid
        else:
            hi = mid - 1
    cur = secs[lo]
    nxt = secs[lo + 1] if lo + 1 < len(secs) else None
    left = (nxt[0] - d) if nxt is not None else max(0.0, cur[0] + cur[1] - d)
    return cur, nxt, max(0.0, left)


def setting_text(sport: str, sec: list) -> str:
    """«nível 6» (rolo) ou «4,5 % · 9,2 km/h» (passadeira)."""
    from .i18n import tr
    if sport == "cycling":
        if sec[5] is not None:
            return tr("nível {n}", "level {n}", n=int(sec[5]))
        return f"{sec[3]:.0f} % FTP"
    txt = f"{sec[3]:g} %"
    if sec[4]:
        txt += f" · {sec[4]:.1f} km/h"
    return txt


def line(db, conv: dict, d: float) -> str:
    """A linha da sessão: a posição de agora e a seguinte."""
    from .i18n import tr
    sport = conv.get("sport") or "running"
    cur, nxt, left = at(conv, d)
    out = tr("{l} · põe {s} (estrada {g} %)", "{l} · set {s} (road {g} %)", l=LABEL,
             s=setting_text(sport, cur), g=f"{cur[2]:+.1f}")
    if nxt is not None:
        out += tr(" · daqui a {m} m: {s}", " · in {m} m: {s}", m=f"{left:.0f}",
                  s=setting_text(sport, nxt))
    return out
