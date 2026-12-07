"""Etapas de uma rota e resultados de sessões (ronda 45) — a base dos **Iron Challenges** e dos
**Perennia Games**.

- `cut_route` parte uma rota (.gpx importado) em etapas: cada etapa é uma rota própria («Desafio
  · Etapa N», do tipo «stage»: não aparece no separador GPX nem nas listas de escolha), que se
  faz numa sessão normal de ciclismo ou de corrida, a partir do evento.
- `sessions_for` lê as sessões concluídas de um treino, de uma rota ou de um plano de
  Conditioning — é daí que vêm os resultados (nada a registar à parte: o que fizeste está nas
  sessões, e o desafio só olha para elas).
"""
from __future__ import annotations

from dataclasses import replace

DONE_PCT = 95.0          # uma etapa conta como feita com ≥ 95 % da distância (opção)
MIN_STAGE_KM = 1.0       # nenhuma etapa com menos do que isto (opção)
MAX_STAGES = 60          # no máximo, etapas por desafio (opção)

ROUTE_SPORTS = ("cycling", "running")      # os desportos que se fazem numa rota (.gpx)

# (ronda 46) o estado de um evento (Iron Challenge ou Perennia Games): em configuração pode
# mudar-se tudo; «Pronto» é o estado final — só então se fazem as sessões
CONFIG, READY = "config", "ready"


def mark_stage_routes(db, ids) -> None:
    """As rotas das etapas que já existiam (ronda 45) passam a ser do tipo «stage»."""
    ids = [i for i in ids if i]
    if ids:
        db.conn.executemany("UPDATE routes SET kind = 'stage' WHERE id = ? AND kind != 'stage'",
                            [(i,) for i in ids])


def add_status(db, table: str) -> None:
    """A coluna `status` (config/ready) numa tabela de eventos que já existia."""
    cols = {r["name"] for r in db.conn.execute(f"PRAGMA table_info({table})")}
    if cols and "status" not in cols:
        db.conn.execute(f"ALTER TABLE {table} ADD COLUMN status TEXT NOT NULL DEFAULT 'config'")


# --------------------------------------------------------------------- cortes


def even_cuts(total_m: float, n: int) -> list[float]:
    """Os pontos de corte (em metros) para `n` etapas iguais."""
    n = max(1, min(MAX_STAGES, int(n)))
    return [total_m * k / n for k in range(1, n)]


def km_cuts(total_m: float, km: float) -> list[float]:
    """Cortes de `km` em `km` (a última etapa fica com o resto, ou junta-se à anterior se for
    curta demais)."""
    step = max(MIN_STAGE_KM, float(km)) * 1000.0
    out, x = [], step
    while x < total_m - MIN_STAGE_KM * 1000.0 and len(out) < MAX_STAGES - 1:
        out.append(x)
        x += step
    return out


def parse_cuts(text: str, total_m: float) -> list[float]:
    """«110, 230, 405» (km) → cortes em metros, por ordem, sem repetidos e dentro da rota."""
    vals = []
    for bit in text.replace(";", " ").replace(",", " ").split():
        try:
            v = float(bit.replace("km", "")) * 1000.0
        except ValueError:
            continue
        if MIN_STAGE_KM * 1000.0 <= v <= total_m - MIN_STAGE_KM * 1000.0:
            vals.append(v)
    out: list[float] = []
    for v in sorted(set(vals)):
        if not out or v - out[-1] >= MIN_STAGE_KM * 1000.0:
            out.append(v)
    return out[:MAX_STAGES - 1]


def spans(total_m: float, cuts: list[float]) -> list[tuple[float, float]]:
    edges = [0.0] + [c for c in cuts if 0 < c < total_m] + [total_m]
    return [(a, b) for a, b in zip(edges, edges[1:]) if b - a > 1.0]


# ---------------------------------------------------------------- uma etapa


def slice_points(points: list, start_m: float, end_m: float) -> list:
    """Os pontos da rota entre `start_m` e `end_m`, a contar de 0 (distância e x/y)."""
    seg = [p for p in points if start_m - 1e-6 <= p.dist_m <= end_m + 1e-6]
    if len(seg) < 2:                  # uma etapa curta entre dois pontos: os dois vizinhos
        before = [p for p in points if p.dist_m <= start_m]
        after = [p for p in points if p.dist_m >= end_m]
        seg = ([before[-1]] if before else []) + seg + ([after[0]] if after else [])
    if len(seg) < 2:
        return []
    d0, x0, y0 = seg[0].dist_m, seg[0].x_m, seg[0].y_m
    return [replace(p, dist_m=p.dist_m - d0, x_m=p.x_m - x0, y_m=p.y_m - y0) for p in seg]


def stage_route(db, route_id: str, start_m: float, end_m: float, name: str) -> str | None:
    """Grava a etapa como uma rota (com as subidas dela) e devolve o id."""
    from . import climbs as climbs_mod
    pts = slice_points(db.route_points(route_id), start_m, end_m)
    if len(pts) < 2:
        return None
    rid = db.insert_route(name, pts, climbs_mod.detect(pts))
    db.set_route_kind(rid, "stage")       # (ronda 46) fora do separador GPX e das escolhas
    db.conn.commit()
    return rid


def cut_route(db, route_id: str, cuts: list[float], prefix: str) -> list[dict]:
    """Parte a rota em etapas: [{"no", "start_m", "end_m", "route_id", "ascent_m"}]."""
    r = db.route(route_id)
    if r is None:
        return []
    out = []
    for k, (a, b) in enumerate(spans(float(r["distance_m"]), cuts), 1):
        rid = stage_route(db, route_id, a, b, f"{prefix} · {k}")
        if rid is None:
            continue
        sr = db.route(rid)
        out.append({"no": k, "start_m": a, "end_m": b, "route_id": rid,
                    "ascent_m": float(sr["ascent_m"]) if sr is not None else 0.0})
    return out


def drop_route(db, route_id: str | None) -> None:
    """Apaga uma rota de etapa (as sessões ficam; só perdem a ligação à rota)."""
    if route_id:
        db.conn.execute("DELETE FROM routes WHERE id = ?", (route_id,))


# ------------------------------------------------------------------- sessões


def _rows(db, sql: str, args: tuple) -> list[dict]:
    try:
        return [dict(r) for r in db.conn.execute(sql, args)]
    except Exception:                     # a tabela ainda não existe (desporto nunca usado)
        return []


def sessions_for(db, sport: str, *, route_id: str | None = None,
                 workout_id: str | None = None, plan_id: str | None = None,
                 since: str | None = None) -> list[dict]:
    """As sessões concluídas desse treino / rota / plano (as mais recentes primeiro):
    [{"id", "started_at", "seconds", "distance_m", "completed_route"}]."""
    since = since or ""
    if sport == "cycling":
        col, val = ("route_id", route_id) if route_id else ("workout_id", workout_id)
        rows = _rows(db, "SELECT id, started_at, COALESCE(moving_s, elapsed_s) AS seconds,"
                     " distance_m, completed_route FROM rides WHERE status='completed'"
                     f" AND {col} = ? AND started_at >= ? ORDER BY started_at DESC",
                     (val, since))
    elif sport in ("running", "swimming"):
        col, val = ("route_id", route_id) if route_id else ("workout_id", workout_id)
        rows = _rows(db, "SELECT id, started_at, COALESCE(moving_s, elapsed_s) AS seconds,"
                     " distance_m, 0 AS completed_route FROM endurance_sessions"
                     f" WHERE status='completed' AND {col} = ? AND started_at >= ?"
                     " ORDER BY started_at DESC", (val, since))
    elif sport == "rowing":
        rows = _rows(db, "SELECT id, started_at, COALESCE(moving_s, elapsed_s) AS seconds,"
                     " distance_m, 0 AS completed_route FROM row_sessions"
                     " WHERE status='completed' AND workout_id = ? AND started_at >= ?"
                     " ORDER BY started_at DESC", (workout_id, since))
    else:                                 # ginásio: as sessões de Conditioning desse plano
        rows = _rows(db, "SELECT id, started_at, elapsed_s AS seconds,"
                     " distance_km * 1000.0 AS distance_m, 0 AS completed_route"
                     " FROM strength_sessions WHERE status='completed' AND plan_id = ?"
                     " AND started_at >= ? ORDER BY started_at DESC", (plan_id, since))
    return [r for r in rows if (route_id or workout_id or plan_id)]


def done_on_route(row: dict, length_m: float) -> bool:
    """Uma sessão fez a etapa? A rota até ao fim, ou ≥ `DONE_PCT` % da distância."""
    return bool(row.get("completed_route")) or \
        float(row.get("distance_m") or 0.0) >= length_m * DONE_PCT / 100.0


def best(rows: list[dict]) -> dict | None:
    """A melhor (a mais rápida) de uma lista de sessões."""
    ok = [r for r in rows if r.get("seconds")]
    return min(ok, key=lambda r: r["seconds"]) if ok else None
