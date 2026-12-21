"""Calendário mensal, ao estilo do intervals.icu.

Cada mês é uma grelha de semanas (segunda a domingo). Em cada dia: as
sessões feitas (de todos os desportos) e os treinos planeados para esse
dia; ao lado de cada semana, o resumo: tempo, distância, carga e o estado
de forma no fim da semana (fitness, fadiga, forma).

O plano é simples: um treino guardado num dia (`training_plan`). Fica
«feito» quando há nesse dia uma sessão desse treino.
"""
from __future__ import annotations

import calendar as _cal
from dataclasses import dataclass
from datetime import date, timedelta

from . import ai_guard, stats
from .db import new_id, now_iso
from .i18n import tr

# As cores por desporto (ronda 39): o traço de cada treino no calendário. Escolhem-se em
# Definições → Avançado → «Calendário» (uma lista de cores com nome); por omissão, a do
# pedido — ciclismo preto, corrida vermelho… As opções põem o nome em COLOR_<DESPORTO>.
PALETTE: dict[str, tuple[tuple[int, int, int], str, str]] = {
    "black": ((30, 30, 34), "preto", "black"),
    "red": ((214, 40, 40), "vermelho", "red"),
    "blue": ((30, 110, 220), "azul", "blue"),
    "cyan": ((0, 160, 200), "azul-claro", "light blue"),
    "green": ((40, 160, 70), "verde", "green"),
    "teal": ((0, 140, 130), "verde-água", "teal"),
    "orange": ((240, 130, 20), "laranja", "orange"),
    "yellow": ((222, 186, 0), "amarelo", "yellow"),
    "purple": ((130, 70, 190), "roxo", "purple"),
    "pink": ((222, 80, 150), "rosa", "pink"),
    "brown": ((140, 90, 50), "castanho", "brown"),
    "grey": ((128, 134, 144), "cinzento", "grey"),
}
COLOR_SPORTS = ("cycling", "running", "swimming", "rowing", "gym", "other")
COLOR_CYCLING = "black"
COLOR_RUNNING = "red"
COLOR_SWIMMING = "blue"
COLOR_ROWING = "green"
COLOR_GYM = "purple"
COLOR_OTHER = "grey"


def color_name(sport: str) -> str:
    key = sport if sport in COLOR_SPORTS else "other"
    return globals().get("COLOR_" + key.upper(), "grey")


def sport_color(sport: str) -> tuple[int, int, int]:
    """A cor do traço de um desporto (a das opções)."""
    return PALETTE.get(color_name(sport), PALETTE["grey"])[0]


def palette_label(name: str) -> str:
    c = PALETTE.get(name)
    return tr(c[1], c[2]) if c else name


class _Colors(dict):
    """Compatível com o antigo `SPORT_COLORS[desporto]`: lê sempre as opções atuais."""

    def get(self, k, default=None):
        return sport_color(k)

    def __getitem__(self, k):
        return sport_color(k)


SPORT_COLORS = _Colors()


def legend() -> list[tuple[str, tuple[int, int, int], str]]:
    """(desporto, cor, nome da cor) para a legenda do calendário."""
    return [(s, sport_color(s), palette_label(color_name(s))) for s in COLOR_SPORTS]

MONTHS = (("janeiro", "January"), ("fevereiro", "February"), ("março", "March"),
          ("abril", "April"), ("maio", "May"), ("junho", "June"), ("julho", "July"),
          ("agosto", "August"), ("setembro", "September"), ("outubro", "October"),
          ("novembro", "November"), ("dezembro", "December"))
WEEKDAYS = (("Seg", "Mon"), ("Ter", "Tue"), ("Qua", "Wed"), ("Qui", "Thu"), ("Sex", "Fri"),
            ("Sáb", "Sat"), ("Dom", "Sun"))


def month_name(m: int) -> str:
    return tr(*MONTHS[m - 1])


def weekday_name(i: int) -> str:
    return tr(*WEEKDAYS[i])


@dataclass
class Entry:
    day: date
    kind: str                     # ride | row | endurance | strength | imported | plan
    id: str
    sport: str                    # cycling | rowing | running | swimming | gym
    title: str
    seconds: float = 0.0
    distance_m: float | None = None
    load: float | None = None
    workout_id: str | None = None
    planned: bool = False
    done: bool = False            # planeado e feito
    verdict: str = ""
    tone: str = ""
    useful: str | None = None

    @property
    def color(self) -> tuple[int, int, int]:
        return SPORT_COLORS.get(self.sport, (120, 128, 140))


def weeks_of(year: int, month: int) -> list[list[date]]:
    """As semanas (segunda a domingo) que cobrem o mês."""
    first = date(year, month, 1)
    start = first - timedelta(days=first.weekday())
    last = date(year, month, _cal.monthrange(year, month)[1])
    end = last + timedelta(days=6 - last.weekday())
    out, cur = [], start
    while cur <= end:
        out.append([cur + timedelta(days=i) for i in range(7)])
        cur += timedelta(days=7)
    return out


def shift_month(year: int, month: int, step: int) -> tuple[int, int]:
    m = month - 1 + step
    return year + m // 12, m % 12 + 1


# ================================================================== sessões


def _rows(db, sql: str, args: tuple = ()):
    try:
        return db.conn.execute(sql, args).fetchall()
    except Exception:
        return []


def imported_source(r: dict) -> str:
    """De onde veio uma atividade importada («Garmin», «TrainingPeaks», «upload manual»…)."""
    from .i18n import tr
    src = str(r.get("source") or "")
    return {"garmindb": "Garmin", "garmin": "Garmin Connect", "strava": "Strava",
            "trainingpeaks": "TrainingPeaks",
            "upload": tr("upload manual", "manual upload")}.get(
        src, tr("histórico", "history") if src else tr("importada", "imported"))


def sessions_between(db, d0: date, d1: date) -> list[Entry]:
    """As sessões concluídas entre d0 e d1 (inclusive), de todos os desportos."""
    from .naming import pretty
    lo = (d0 - timedelta(days=1)).isoformat()
    hi = (d1 + timedelta(days=2)).isoformat()
    out: list[Entry] = []

    def add(kind, sport, r, secs, dist, load, title):
        day = stats._local_date(r["started_at"])
        if day is None or not (d0 <= day <= d1):
            return
        out.append(Entry(day, kind, r["id"], sport, pretty(title or ""), float(secs or 0),
                         dist, load, r["workout_id"] if "workout_id" in r.keys() else None))

    for r in _rows(db, "SELECT id, started_at, name, moving_s, elapsed_s, distance_m, tss,"
                   " workout_id FROM rides WHERE status='completed' AND started_at >= ?"
                   " AND started_at < ?", (lo, hi)):
        add("ride", "cycling", r, r["moving_s"] or r["elapsed_s"], r["distance_m"], r["tss"],
            r["name"])
    for r in _rows(db, "SELECT id, started_at, name, moving_s, elapsed_s, distance_m, load,"
                   " workout_id FROM row_sessions WHERE status='completed' AND started_at >= ?"
                   " AND started_at < ?", (lo, hi)):
        add("row", "rowing", r, r["moving_s"] or r["elapsed_s"], r["distance_m"], r["load"],
            r["name"])
    for r in _rows(db, "SELECT id, sport, started_at, name, moving_s, elapsed_s, distance_m,"
                   " load, workout_id FROM endurance_sessions WHERE status='completed'"
                   " AND started_at >= ? AND started_at < ?", (lo, hi)):
        add("endurance", r["sport"], r, r["moving_s"] or r["elapsed_s"], r["distance_m"],
            r["load"], r["name"])
    for r in _rows(db, "SELECT id, started_at, name, elapsed_s, load, workout_id"
                   " FROM strength_sessions WHERE status='completed' AND started_at >= ?"
                   " AND started_at < ?", (lo, hi)):
        add("strength", "gym", r, r["elapsed_s"], None, r["load"], r["name"])
    # as atividades importadas (Garmin, TrainingPeaks, histórico, upload manual): também são
    # treinos teus. Uma que seja a mesma de uma sessão da Perennia (o mesmo dia e desporto,
    # duração parecida, ± 25 %) não aparece duas vezes.
    own: dict = {}
    for e in out:
        own.setdefault((e.day, e.sport), []).append(e.seconds)
    try:
        lthr = db.athlete().lthr
    except Exception:
        lthr = None
    for r in _rows(db, "SELECT * FROM synced_activities WHERE substr(started_at, 1, 10) >= ?"
                   " AND substr(started_at, 1, 10) < ?", (lo, hi)):
        r = dict(r)
        if not ai_guard.keep_synced(r):            # (ronda 60) a montar para a IA
            continue
        day = stats.synced_day(r)
        if day is None or not (d0 <= day <= d1):
            continue
        secs = float(r.get("moving_s") or r.get("elapsed_s") or 0)
        sport = r.get("sport") or "other"
        if any(stats.same_activity(secs, x) for x in own.get((day, sport), [])):
            continue
        out.append(Entry(day, "imported", r["id"], sport,
                         pretty(r.get("name") or "") or imported_source(r), secs,
                         r.get("distance_m"), stats.synced_load(r, lthr)))
    # o veredito do feedback, se houver
    try:
        from . import feedback as fbm
        fbm.ensure(db)
        fb = {(r["kind"], r["session_id"]): r for r in db.conn.execute(
            "SELECT kind, session_id, verdict, useful, analysis FROM session_feedback")}
        import json
        for e in out:
            r = fb.get((e.kind, e.id))
            if r is not None:
                e.verdict, e.useful = r["verdict"] or "", r["useful"]
                try:
                    e.tone = json.loads(r["analysis"] or "{}").get("tone", "")
                except ValueError:
                    e.tone = ""
    except Exception:
        pass
    out.sort(key=lambda e: (e.day, e.kind))
    return out


def conditioning_parts_between(db, d0: date, d1: date, sport: str) -> list[Entry]:
    """(Ronda 50) No calendário de um desporto, as partes desse desporto das sessões de
    Conditioning: uma entrada por sessão com os blocos juntos (3 blocos de corrida → uma
    corrida com o tempo e os km somados). A sessão em si aparece uma vez no Ginásio."""
    if sport in (None, "gym", "other"):
        return []
    lo = (d0 - timedelta(days=1)).isoformat()
    hi = (d1 + timedelta(days=2)).isoformat()
    out: list[Entry] = []
    rows = _rows(db, "SELECT p.session_id, p.blocks, p.timer_s, p.distance_km, p.load,"
                 " s.started_at, s.name FROM conditioning_parts p JOIN strength_sessions s"
                 " ON s.id = p.session_id WHERE p.sport = ? AND s.status = 'completed'"
                 " AND s.started_at >= ? AND s.started_at < ?", (sport, lo, hi))
    for r in rows:
        day = stats._local_date(r["started_at"])
        if day is None or not (d0 <= day <= d1):
            continue
        n = int(r["blocks"] or 0)
        title = tr("Conditioning · {n} blocos", "Conditioning · {n} blocks", n=n) if n != 1 \
            else tr("Conditioning · 1 bloco", "Conditioning · 1 block")
        dist = float(r["distance_km"] or 0.0) * 1000.0
        out.append(Entry(day, "cond_part", r["session_id"], sport, title,
                         float(r["timer_s"] or 0.0), dist or None, r["load"]))
    return out


# ==================================================================== plano


def ensure(db) -> None:
    db.conn.execute(
        "CREATE TABLE IF NOT EXISTS training_plan (id TEXT PRIMARY KEY, day TEXT NOT NULL,"
        " sport TEXT NOT NULL, workout_id TEXT, title TEXT, notes TEXT, created_at TEXT)")
    db.conn.commit()


def plan_add(db, day: date, sport: str, workout_id: str | None, title: str,
             notes: str = "") -> str:
    ensure(db)
    pid = new_id()
    db.conn.execute("INSERT INTO training_plan (id, day, sport, workout_id, title, notes,"
                    " created_at) VALUES (?,?,?,?,?,?,?)",
                    (pid, day.isoformat(), sport, workout_id, title, notes, now_iso()))
    db.conn.commit()
    return pid


def plan_remove(db, pid: str) -> None:
    ensure(db)
    db.conn.execute("DELETE FROM training_plan WHERE id = ?", (pid,))
    db.conn.commit()


def plan_move(db, pid: str, day: date) -> None:
    ensure(db)
    db.conn.execute("UPDATE training_plan SET day = ? WHERE id = ?", (day.isoformat(), pid))
    db.conn.commit()


def planned_between(db, d0: date, d1: date, done_sessions: list[Entry] | None = None
                    ) -> list[Entry]:
    ensure(db)
    rows = db.conn.execute("SELECT * FROM training_plan WHERE day >= ? AND day <= ?"
                           " ORDER BY day, created_at", (d0.isoformat(), d1.isoformat()))
    done = {(e.day, e.workout_id) for e in (done_sessions or []) if e.workout_id}
    out = []
    for r in rows:
        day = date.fromisoformat(r["day"])
        e = Entry(day, "plan", r["id"], r["sport"], r["title"] or "", planned=True,
                  workout_id=r["workout_id"])
        e.done = (day, r["workout_id"]) in done
        try:
            from . import objectives as ob
            b = ob.workout_brief(db, r["sport"], r["workout_id"])
            if b is not None:
                e.seconds, e.load = b.display_seconds, b.tss or None
        except Exception:
            pass
        out.append(e)
    return out


def planned_for(db, day: date) -> list[Entry]:
    return planned_between(db, day, day, sessions_between(db, day, day))


# ================================================================== resumos


@dataclass
class WeekSummary:
    seconds: float = 0.0
    distance_m: float = 0.0
    load: float = 0.0
    sessions: int = 0
    planned_s: float = 0.0
    ctl: float | None = None
    atl: float | None = None
    tsb: float | None = None
    by_sport: dict | None = None        # desporto → segundos (ronda 39: a divisão do tempo)

    def split(self) -> list[tuple[str, float]]:
        """[(desporto, segundos)] do que mais tempo levou para o que menos."""
        return sorted(((k, v) for k, v in (self.by_sport or {}).items() if v > 0),
                      key=lambda kv: -kv[1])


def sport_key(sport: str | None) -> str | None:
    """O desporto do calendário: o ginásio grava-se como «gym» (as sessões de força)."""
    return "gym" if sport in ("strength", "gym") else sport


def matches(e: Entry, sport: str | None) -> bool:
    """O filtro do calendário: None = todos; «other» = os que não têm cor própria."""
    if not sport:
        return True
    if sport == "other":
        return e.sport not in COLOR_SPORTS or e.sport == "other"
    return e.sport == sport


def month_data(db, year: int, month: int, sport: str | None = None) -> dict:
    """Tudo o que o ecrã do mês precisa, de uma vez. `sport`: só os treinos desse desporto
    (a forma — CTL/ATL — é a de todos os treinos: é o corpo que a sente)."""
    weeks = weeks_of(year, month)
    d0, d1 = weeks[0][0], weeks[-1][-1]
    done = [e for e in sessions_between(db, d0, d1) if matches(e, sport)]
    if sport:                                  # (ronda 50) os blocos do Conditioning
        done += conditioning_parts_between(db, d0, d1, sport)
    plan = [e for e in planned_between(db, d0, d1, done) if matches(e, sport)]
    by_day: dict[date, list[Entry]] = {}
    for e in done + [p for p in plan if not p.done]:
        by_day.setdefault(e.day, []).append(e)
    for p in plan:
        if p.done:
            for e in by_day.get(p.day, []):
                if e.workout_id == p.workout_id and not e.planned:
                    e.done = True                     # feito como estava planeado
    today = date.today()
    fit = {f["date"]: f for f in stats.fitness(db, max(1, (min(d1, today) - d0).days + 60),
                                                today=min(d1, today))} if d0 <= today else {}
    summaries = []
    for wk in weeks:
        s = WeekSummary(by_sport={})
        for d in wk:
            for e in by_day.get(d, []):
                if e.planned:
                    s.planned_s += e.seconds
                    continue
                s.seconds += e.seconds
                s.by_sport[e.sport] = s.by_sport.get(e.sport, 0.0) + e.seconds
                s.distance_m += e.distance_m or 0.0
                s.load += e.load or 0.0
                s.sessions += 1
        end = min(wk[-1], today)
        f = fit.get(end)
        if f is not None and end >= wk[0]:
            s.ctl, s.atl, s.tsb = f["ctl"], f["atl"], f["tsb"]
        summaries.append(s)
    try:                                       # (ronda 50) os eventos a destacar
        from . import event_days
        events = event_days.between(db, d0, d1, sport)
    except Exception:
        events = {}
    return {"weeks": weeks, "by_day": by_day, "summaries": summaries, "events": events}
