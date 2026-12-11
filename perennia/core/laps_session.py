"""Treino livre e Conditioning: uma sessão feita de voltas.

Não há plano. Abre-se uma volta de um tipo — força, descanso, passadeira ou
outro cardio —, preenchem-se os dados dela, e abre-se a seguinte (o que fecha
a anterior). A frequência cardíaca vem da banda ou do relógio, como na força.

- Força: exercício, repetições, carga e RPE (também contam para as
  estatísticas da força e para a 1RM estimada).
- Passadeira (uma passadeira «burra», sem ligação): o total que o visor
  mostra no fim do intervalo, a velocidade e a inclinação. A distância da
  volta calcula-se sozinha (total agora − total no fim da volta anterior).
- Cardio: outro aparelho ou exercício, com distância opcional.
- Descanso: só o tempo e a FC.

O Conditioning é o mesmo motor, com a passadeira como primeira escolha — e é um
**agregador** (ronda 25): uma sessão feita de blocos de remo, passadeira e ginásio. No fim
gravam-se vários .fit: o total e um por desporto (o da passadeira junta todas as voltas de
passadeira, mesmo separadas no tempo), e uma «parte» por desporto na base de dados
(`conditioning_parts`), para se contar o conditioning e, ao mesmo tempo, a corrida, o remo e o
ginásio que lá se fizeram. Tags: `Conditioning` (sempre) e uma por desporto feito.
"""
from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from . import block_log, index_hooks, naming, physics
from . import strength as st
from .db import Athlete, Database, new_id, now_iso

KINDS = ("strength", "rest", "treadmill", "cardio", "rowing", "bike")
MODES = ("free", "conditioning")
HR_FLUSH_EVERY = 5

# ---- Conditioning: de que desporto é cada volta (o descanso fica com o bloco de antes)
PART_SPORT = {"treadmill": "running", "rowing": "rowing", "strength": "gym", "cardio": "gym",
              "bike": "cycling"}
PART_ORDER = ("cycling", "running", "rowing", "gym")
PART_TAG = {"cycling": "Cycling", "running": "Running", "rowing": "Rowing", "gym": "Gym"}
# (sport, sub_sport) do .fit de cada parte: rolo (indoor cycling), passadeira, remo indoor,
# treino de força
PART_FIT = {"cycling": (2, 6), "running": (1, 1), "rowing": (15, 14), "gym": (10, 20)}


def gym_queue(struct: dict | None) -> list[dict]:
    """(Ronda 41) As séries de um bloco de ginásio da Conditioning, pela ordem em que se fazem
    (supersets e circuitos incluídos): [{exercise_id, name, set, sets, reps, load_kg, measure,
    rest_s}]. Cada série vira uma volta de força na sessão (com o exercício, as repetições e a
    carga), e o descanso entre elas uma volta de descanso."""
    if not struct or not (struct.get("blocks") or []):
        return []
    from . import strength_builder as sb
    try:
        struct = sb.normalize(struct)
        flat = [e for b in struct["blocks"] for e in b["exercises"]]
        notes = [" ".join(str(b.get("notes") or "").split()) for b in struct["blocks"]
                 for _e in b["exercises"]]             # (ronda 43) as notas do bloco
        targets = sb.set_targets(struct)
        seq = sb.sequence(struct)
    except Exception:
        return []
    total = {}
    for i, _s in seq:
        total[i] = total.get(i, 0) + 1
    seen: dict[int, int] = {}
    out = []
    for k, (i, s) in enumerate(seq):
        if i >= len(flat):
            continue
        e = flat[i]
        seen[i] = seen.get(i, 0) + 1
        tg_list = targets[i] if i < len(targets) else []
        tg = tg_list[seen[i] - 1] if seen[i] - 1 < len(tg_list) else (tg_list[-1] if tg_list
                                                                     else {})
        timed = "time" in e["params"] and "reps" not in e["params"]
        try:
            rest = sb.set_rest(struct, i, s) if k < len(seq) - 1 else 0
        except Exception:
            rest = 60
        out.append({"exercise_id": e["exercise_id"], "name": e.get("name") or "",
                    "set": seen[i], "sets": total[i], "reps": tg.get("reps"),
                    "load_kg": tg.get("load_kg"), "measure": "time" if timed else "reps",
                    "rest_s": int(rest or 0), "note": notes[i] if i < len(notes) else "",
                    "rounds": bool(e.get("parts"))})
    return out


def ensure(db: Database) -> None:
    db.conn.execute(
        "CREATE TABLE IF NOT EXISTS strength_laps (id INTEGER PRIMARY KEY,"
        " session_id TEXT NOT NULL REFERENCES strength_sessions(id) ON DELETE CASCADE,"
        " lap_no INTEGER NOT NULL, kind TEXT NOT NULL, start_t_s INTEGER NOT NULL,"
        " end_t_s INTEGER, exercise_id INTEGER REFERENCES exercises(id), reps INTEGER,"
        " load_kg REAL, rpe REAL, odometer_km REAL, distance_km REAL, speed_kmh REAL,"
        " incline_pct REAL, notes TEXT, avg_hr REAL, max_hr INTEGER, set_id INTEGER)")
    cols = {r["name"] for r in db.conn.execute("PRAGMA table_info(strength_sessions)")}
    if "mode" not in cols:
        db.conn.execute("ALTER TABLE strength_sessions ADD COLUMN mode TEXT NOT NULL"
                        " DEFAULT 'plan'")
    if "distance_km" not in cols:
        db.conn.execute("ALTER TABLE strength_sessions ADD COLUMN distance_km REAL")
    if "plan_id" not in cols:          # (ronda 45) o plano de Conditioning (Perennia Games)
        db.conn.execute("ALTER TABLE strength_sessions ADD COLUMN plan_id TEXT")
    db.conn.execute(
        "CREATE TABLE IF NOT EXISTS lap_plans (id TEXT PRIMARY KEY, name TEXT NOT NULL,"
        " mode TEXT NOT NULL DEFAULT 'conditioning', items TEXT NOT NULL,"
        " hidden INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL)")
    lcols = {r["name"] for r in db.conn.execute("PRAGMA table_info(strength_laps)")}
    for c, decl in (("row_spm", "REAL"), ("row_pace_s", "REAL"), ("row_resistance", "INTEGER")):
        if c not in lcols:
            db.conn.execute(f"ALTER TABLE strength_laps ADD COLUMN {c} {decl}")
    db.conn.execute(
        "CREATE TABLE IF NOT EXISTS conditioning_parts (session_id TEXT NOT NULL"
        " REFERENCES strength_sessions(id) ON DELETE CASCADE, sport TEXT NOT NULL,"
        " seq INTEGER NOT NULL, blocks INTEGER NOT NULL DEFAULT 0, laps INTEGER NOT NULL"
        " DEFAULT 0, timer_s REAL, span_s REAL, start_t_s REAL, distance_km REAL, avg_hr REAL,"
        " max_hr INTEGER, sets INTEGER, reps INTEGER, load REAL, fit_path TEXT,"
        " PRIMARY KEY (session_id, sport))")
    db.conn.commit()


# ----------------------------------------------- Conditioning: as partes por desporto


def lap_sports(laps) -> list[str]:
    """O desporto de cada volta: passadeira → corrida, remo → remo, força e outro cardio →
    ginásio; um descanso conta para o bloco de antes (ou, no início, para o de depois)."""
    out: list[str | None] = [PART_SPORT.get(lp.kind) for lp in laps]
    prev = None
    for i, s in enumerate(out):
        if s is None:
            out[i] = prev
        else:
            prev = s
    nxt = None
    for i in range(len(out) - 1, -1, -1):
        if out[i] is None:
            out[i] = nxt
        else:
            nxt = out[i]
    return [s or "gym" for s in out]


def split_parts(laps) -> dict[str, list]:
    """{desporto: [voltas…]} pela ordem em que apareceram na sessão."""
    parts: dict[str, list] = {}
    for lap, s in zip(laps, lap_sports(laps)):
        parts.setdefault(s, []).append(lap)
    return parts


def part_summaries(laps, total_load: float | None = None) -> list[dict]:
    """Um resumo por desporto: voltas, blocos (corridas seguidas do mesmo desporto), tempo
    (a soma das voltas), distância, FC (média pesada pelo tempo), séries/repetições e a
    carga — a da sessão repartida pelo tempo, para que a soma das partes dê o total."""
    laps = list(laps)
    sports = lap_sports(laps)
    total = sum(max(0.0, lp.seconds) for lp in laps) or 0.0
    out = []
    for seq, (sport, mine) in enumerate(split_parts(laps).items()):
        secs = sum(max(0.0, lp.seconds) for lp in mine)
        blocks = sum(1 for i, s in enumerate(sports) if s == sport
                     and (i == 0 or sports[i - 1] != sport))
        hr_w = [(lp.avg_hr, lp.seconds) for lp in mine if lp.avg_hr and lp.seconds > 0]
        wsum = sum(w for _h, w in hr_w)
        strength = [lp for lp in mine if lp.kind == "strength" and lp.reps is not None]
        dist = sum(lp.distance_km or 0.0 for lp in mine
                   if lp.kind in ("treadmill", "cardio", "rowing", "bike"))
        out.append({
            "sport": sport, "tag": PART_TAG[sport], "seq": seq, "laps": len(mine),
            "blocks": blocks, "timer_s": secs,
            "start_t_s": min(lp.start_t for lp in mine),
            "span_s": max((lp.end_t if lp.end_t is not None else lp.start_t) for lp in mine)
            - min(lp.start_t for lp in mine),
            "distance_km": round(dist, 3) if dist else None,
            "avg_hr": sum(h * w for h, w in hr_w) / wsum if wsum else None,
            "max_hr": max((lp.max_hr for lp in mine if lp.max_hr), default=None),
            "sets": len(strength) or None, "reps": sum(lp.reps for lp in strength) or None,
            "load": (total_load * secs / total) if total_load and total else None,
            "fit_path": None, "laps_list": mine})
    return out


def save_parts(db: Database, sid: str, parts: list[dict]) -> None:
    ensure(db)
    db.conn.execute("DELETE FROM conditioning_parts WHERE session_id = ?", (sid,))
    for p in parts:
        db.conn.execute(
            "INSERT INTO conditioning_parts(session_id, sport, seq, blocks, laps, timer_s,"
            " span_s, start_t_s, distance_km, avg_hr, max_hr, sets, reps, load, fit_path)"
            " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (sid, p["sport"], p["seq"], p["blocks"], p["laps"], p["timer_s"], p["span_s"],
             p["start_t_s"], p["distance_km"], p["avg_hr"], p["max_hr"], p["sets"], p["reps"],
             p["load"], p.get("fit_path")))
    db.conn.commit()


def parts(db: Database, sid: str) -> list[dict]:
    """As partes por desporto de uma sessão de Conditioning (vazio nas outras)."""
    ensure(db)
    out = []
    for r in db.conn.execute("SELECT * FROM conditioning_parts WHERE session_id = ?"
                             " ORDER BY seq", (sid,)):
        d = dict(r)
        d["tag"] = PART_TAG.get(d["sport"], d["sport"])
        out.append(d)
    return out


def all_parts(db: Database) -> dict[str, list[dict]]:
    """{id da sessão: [partes…]} numa só consulta (a Análise AdHoc usa-o)."""
    ensure(db)
    out: dict[str, list[dict]] = {}
    for r in db.conn.execute("SELECT * FROM conditioning_parts ORDER BY session_id, seq"):
        d = dict(r)
        d["tag"] = PART_TAG.get(d["sport"], d["sport"])
        out.setdefault(d["session_id"], []).append(d)
    return out


def sessions_with_part(db: Database, sport: str | None = None, limit: int = 200) -> list[dict]:
    """As sessões de Conditioning (as mais recentes primeiro) com a parte de `sport`
    (`running`, `rowing`, `gym`); sem `sport`, todas com as suas partes em `parts`."""
    ensure(db)
    out = []
    for r in db.conn.execute(
            "SELECT * FROM strength_sessions WHERE status = 'completed' AND mode ="
            " 'conditioning' ORDER BY started_at DESC LIMIT ?", (limit,)):
        ps = parts(db, r["id"])
        if sport is not None:
            ps = [p for p in ps if p["sport"] == sport]
            if not ps:
                continue
        d = dict(r)
        d["parts"] = ps
        out.append(d)
    return out


class _LapRow:
    """Uma volta lida da base de dados, com os nomes do `LapEntry`."""

    def __init__(self, r):
        self.kind = r["kind"]
        self.start_t = float(r["start_t_s"] or 0)
        self.end_t = None if r["end_t_s"] is None else float(r["end_t_s"])
        self.distance_km = r["distance_km"]
        self.avg_hr = r["avg_hr"]
        self.max_hr = r["max_hr"]
        self.reps = r["reps"]
        self.load_kg = r["load_kg"]

    @property
    def seconds(self) -> float:
        return (self.end_t if self.end_t is not None else self.start_t) - self.start_t


def rebuild_parts(db: Database, sid: str) -> list[dict]:
    """As partes de uma sessão de Conditioning já gravada, a partir das voltas (sessões de
    antes da ronda 25; não há .fit por desporto)."""
    ensure(db)
    laps = [_LapRow(r) for r in db.conn.execute(
        "SELECT * FROM strength_laps WHERE session_id = ? ORDER BY lap_no", (sid,))]
    if not laps:
        return []
    row = db.conn.execute("SELECT load FROM strength_sessions WHERE id = ?", (sid,)).fetchone()
    ps = part_summaries(laps, row["load"] if row else None)
    save_parts(db, sid, ps)
    return ps


@dataclass
class LapEntry:
    id: int
    no: int
    kind: str
    start_t: float
    end_t: float | None = None
    exercise_id: int | None = None
    name: str = ""
    measure: str = "reps"
    bodyweight: float = 0.0
    fit_category: int | None = None
    reps: int | None = None
    load_kg: float | None = None
    rpe: float | None = None
    odometer_km: float | None = None
    distance_km: float | None = None
    speed_kmh: float | None = None
    incline_pct: float | None = None
    notes: str | None = None
    avg_hr: float | None = None
    max_hr: int | None = None
    set_id: int | None = None
    spm: float | None = None              # remo: voga média
    pace_s: float | None = None           # remo: ritmo médio por 500 m
    resistance: int | None = None         # remo: nível 1–15
    hr: list = field(default_factory=list)
    row: dict = field(default_factory=lambda: {"m": 0.0, "spm": 0.0, "n": 0, "auto": False})

    @property
    def seconds(self) -> float:
        return (self.end_t if self.end_t is not None else self.start_t) - self.start_t

    @property
    def open(self) -> bool:
        return self.end_t is None


# ------------------------------------------------------------------ planos
#
# Um plano de voltas: [{"kind", "seconds"?, "km"?, "exercise_id"?, "name"?, "reps"?,
# "load_kg"?, "measure"?}]. O treino livre e o Conditioning fazem-se a partir
# de um plano (montado antes de começar), que se pode guardar.


def save_plan(db: Database, pid: str | None, name: str, mode: str, items: list[dict],
              hidden: bool = False) -> str:
    ensure(db)
    from .db import new_id as _nid
    pid = pid or _nid()
    db.conn.execute(
        "INSERT INTO lap_plans(id, name, mode, items, hidden, created_at) VALUES (?,?,?,?,?,?)"
        " ON CONFLICT(id) DO UPDATE SET name=excluded.name, items=excluded.items,"
        " hidden=excluded.hidden", (pid, name.strip() or "Plano", mode, json.dumps(items),
                                    int(hidden), now_iso()))
    db.conn.commit()
    return pid


def plans(db: Database, mode: str | None = None) -> list[dict]:
    ensure(db)
    sql = "SELECT * FROM lap_plans WHERE hidden = 0"
    args: list = []
    if mode:
        sql += " AND mode = ?"
        args.append(mode)
    out = []
    for r in db.conn.execute(sql + " ORDER BY created_at DESC", args):
        d = dict(r)
        d["items"] = json.loads(d["items"] or "[]")
        out.append(d)
    return out


def plan(db: Database, pid: str) -> dict | None:
    ensure(db)
    r = db.conn.execute("SELECT * FROM lap_plans WHERE id = ?", (pid,)).fetchone()
    if r is None:
        return None
    d = dict(r)
    d["items"] = json.loads(d["items"] or "[]")
    return d


def delete_plan(db: Database, pid: str) -> None:
    ensure(db)
    db.conn.execute("DELETE FROM lap_plans WHERE id = ?", (pid,))
    db.conn.commit()


def _item_seconds(it: dict) -> float:
    if it.get("seconds"):
        return float(it["seconds"])
    if it.get("km"):
        return it["km"] * 360            # ~10 km/h
    if it.get("kind") == "strength":
        return (it.get("reps") or 10) * 3 + 10
    return 0.0


def plan_seconds(items: list[dict]) -> float:
    return sum(_item_seconds(it) for it in items)


class _PlanLap:
    def __init__(self, kind: str):
        self.kind = kind


def plan_by_sport(items: list[dict]) -> dict[str, float]:
    """{desporto: segundos ≈} de um plano de Conditioning, pela ordem em que aparecem
    (o descanso conta para o bloco de antes, como na sessão)."""
    sports = lap_sports([_PlanLap(it.get("kind") or "rest") for it in items])
    out: dict[str, float] = {}
    for it, s in zip(items, sports):
        out[s] = out.get(s, 0.0) + _item_seconds(it)
    return out


def surprise_plan(db: Database, seed: int | None = None, rounds: int = 3) -> list[dict]:
    """Conditioning surpresa: voltas de máquina e de força alternadas."""
    import random as _r
    from . import gym
    rng = _r.Random(seed)
    strength = [e for e in gym.exercises(db, "hiit") + gym.exercises(db, "kettlebell")
                if e["measure"] == "reps" or "hiit" in e["modalities"]]
    rng.shuffle(strength)
    machines = ["treadmill", "rowing"]
    items: list[dict] = []
    for i in range(rounds):
        m = machines[i % 2] if rng.random() < 0.7 else rng.choice(machines)
        items.append({"kind": m, "seconds": rng.choice((180, 240, 300))})
        ex = strength[i % max(1, len(strength))] if strength else None
        if ex:
            items.append({"kind": "strength", "exercise_id": ex["id"], "name": ex["name"],
                          "measure": ex["measure"], "reps": 15 if ex["measure"] == "reps"
                          else 40})
        items.append({"kind": "rest", "seconds": 60})
    return items


class LapSession:
    def __init__(self, db: Database, athlete: Athlete, mode: str = "free", *,
                 sensors: Any = None, out_dir: str | Path = "strength", rower: Any = None,
                 clock: Callable[[], float] = time.monotonic, resume: dict | None = None,
                 plan: list[dict] | None = None, autolap: dict | None = None,
                 plan_id: str | None = None, challenge: str | None = None):
        ensure(db)
        st.seed(db)
        self.db = db
        self.athlete = athlete
        self.mode = mode if mode in MODES else "free"
        self.sensors = sensors
        self.rower = rower                 # máquina de remo ligada (voltas de remo)
        self.out_dir = Path(out_dir)
        from .ride import estimate_lthr
        self.lthr = estimate_lthr(athlete)
        self.hr_bounds = list(db.get("hr_zones_pct_lthr", [68, 83, 94, 105]))
        self.hr_zone_s = [0.0] * (len(self.hr_bounds) + 1)
        self.t = 0.0
        self.paused = False
        self.paused_s = 0.0
        self.hr_bpm: int | None = None
        self.laps: list[LapEntry] = []
        self.finished = False
        self.events: list[tuple[str, dict]] = []
        self._accum = 0.0
        self._pending: list[tuple[int, int | None]] = []
        self._hr_all: list[int | None] = []
        self.plan: list[dict] = list(plan or [])
        self.plan_id = plan_id            # o plano guardado de que vem (as suas tags)
        self.challenge = challenge        # um formato do menu Challenge (EMOM, Tabata…)
        self.plan_idx = 0
        self._lap_plan: dict | None = None
        self._block_t0 = 0.0              # quando começou o bloco do plano em curso
        self._erg_step: tuple | None = None  # o passo cuja potência já foi posta no rolo
        # (ronda 41) um bloco de ginásio da Conditioning faz-se série a série: a fila das séries,
        # a que está a decorrer e se está no descanso a seguir a ela
        self.gym_q: list[dict] = []
        self.gym_pos = 0
        self.gym_rest = False
        from .sports import AutoLap
        self.autolap = AutoLap(autolap)
        self.started = True
        if resume is not None:
            self.session_id = resume["session_id"]
            self.mode = resume["config"].get("mode", self.mode)
            self.plan = list(resume["config"].get("plan") or self.plan)
            self.plan_id = resume["config"].get("plan_id") or self.plan_id
            self.challenge = resume["config"].get("challenge") or self.challenge
            self.autolap = AutoLap(resume["config"].get("autolap"))
            self.start_unix = float(resume["config"].get("start_unix") or time.time())
            self._restore(resume["state"])
        else:
            self.session_id = new_id()
            self.start_unix = time.time()
            db.conn.execute(
                "INSERT INTO strength_sessions(id, workout_id, name, status, started_at,"
                " lthr_at_session, weight_at_session_kg, mode) VALUES (?,?,?,'recording',?,?,?,?)",
                (self.session_id, None, self.title, now_iso(), self.lthr, athlete.weight_kg,
                 self.mode))
            try:
                db.conn.execute("UPDATE strength_sessions SET modality = ? WHERE id = ?",
                                ("conditioning" if self.mode == "conditioning" else "strength",
                                 self.session_id))
            except Exception:
                pass
            if self.plan_id:                 # (ronda 45) de que plano veio (resultados)
                db.conn.execute("UPDATE strength_sessions SET plan_id = ? WHERE id = ?",
                                (self.plan_id, self.session_id))
            db.conn.commit()
            self.started = False      # o relógio só arranca com a primeira volta
            self.checkpoint()

    @property
    def title(self) -> str:
        from .i18n import t
        return t(f"laps.mode.{self.mode}")

    # compatível com o fecho da aplicação (fecha e guarda se houver voltas)
    @property
    def sets(self) -> list[LapEntry]:
        return self.laps

    @property
    def current(self) -> LapEntry | None:
        return self.laps[-1] if self.laps and self.laps[-1].open else None

    @property
    def last(self) -> LapEntry | None:
        return self.laps[-1] if self.laps else None

    # -------------------------------------------------------------- ciclo

    def update(self, dt: float) -> None:
        if self.finished or dt <= 0:
            return
        if self.sensors is not None:
            try:
                r = self.sensors.reading()
                self.hr_bpm = getattr(r, "hr_bpm", None) if r is not None else None
            except Exception:
                self.hr_bpm = None
        if not self.started:
            return
        if self.paused:
            self.paused_s += dt
            return
        self.t += dt
        self._track_rower(dt)
        self._drive_erg()
        self._apply_step_targets()
        cur = self.current
        lp = self._lap_plan
        if self.gym_q:
            pass                 # o bloco de ginásio acaba quando acabam as séries (não o tempo)
        elif cur is not None and lp is not None and lp.get("seconds") and \
                self.t - self._block_t0 >= lp["seconds"]:
            nxt = self.next_planned
            if nxt is not None:
                self.events.append(("plan_next", {"kind": nxt["kind"]}))
                self.start_planned()
            else:
                self.close_lap()
                self._lap_plan = None
                self.events.append(("plan_done", {}))
        elif cur is not None and self.autolap.on and self.autolap.mode == "time" and \
                cur.kind != "rest" and self.t - cur.start_t >= self.autolap.value:
            self.start_lap(cur.kind)              # auto lap: nova volta do mesmo tipo
        self._accum += dt
        while self._accum >= 1.0:
            self._accum -= 1.0
            self._sample()

    def _track_rower(self, dt: float) -> None:
        """Numa volta de remo com a máquina ligada, os dados enchem-se sozinhos."""
        cur = self.current
        if cur is None or cur.kind != "rowing" or self.rower is None:
            return
        try:
            self.rower.tick(dt)
            d = self.rower.data()
        except Exception:
            d = None
        if d is None:
            return
        acc = cur.row
        acc["auto"] = True
        if d.pace_s:
            acc["m"] += 500.0 / d.pace_s * dt
        if d.spm:
            acc["spm"] += d.spm * dt
            acc["n"] += dt
        cur.distance_km = round(acc["m"] / 1000.0, 3)
        cur.spm = round(acc["spm"] / acc["n"], 1) if acc["n"] else cur.spm
        if d.resistance:
            cur.resistance = d.resistance
        secs = self.t - cur.start_t
        cur.pace_s = secs / acc["m"] * 500.0 if acc["m"] > 10 else None

    def _sample(self) -> None:
        hr = self.hr_bpm
        self._pending.append((int(self.t), hr))
        self._hr_all.append(hr)
        if hr:
            if self.lthr:
                z = physics.zone_of(hr, self.hr_bounds, self.lthr)
                self.hr_zone_s[min(z, len(self.hr_zone_s)) - 1] += 1.0
            cur = self.current
            if cur is not None:
                cur.hr.append(hr)
                cur.avg_hr = sum(cur.hr) / len(cur.hr)
                cur.max_hr = max(cur.hr)
        if len(self._pending) >= HR_FLUSH_EVERY:
            self.flush()

    def flush(self) -> None:
        if self._pending:
            self.db.conn.executemany(
                "INSERT OR REPLACE INTO strength_hr(session_id, t_s, hr_bpm) VALUES (?,?,?)",
                [(self.session_id, t, h) for t, h in self._pending])
            self.db.conn.commit()
            self._pending.clear()
        cur = self.current
        if cur is not None:
            self._save(cur)
        if not self.finished:
            self.checkpoint()

    def drain_events(self) -> list[tuple[str, dict]]:
        out, self.events = self.events, []
        return out

    @property
    def hr_zone(self) -> int | None:
        if not self.hr_bpm or not self.lthr:
            return None
        return physics.zone_of(self.hr_bpm, self.hr_bounds, self.lthr)

    @property
    def avg_hr(self) -> float | None:
        vals = [h for h in self._hr_all if h]
        return sum(vals) / len(vals) if vals else None

    # ------------------------------------------------------------- voltas

    def _prev(self, kind: str, before: LapEntry | None = None) -> LapEntry | None:
        for lap in reversed(self.laps):
            if lap is before:
                continue
            if lap.kind == kind and (before is None or lap.no < before.no):
                return lap
        return None

    def start_lap(self, kind: str, exercise: dict | None = None) -> LapEntry:
        """Fecha a volta aberta (se houver) e abre uma nova do tipo pedido."""
        if kind not in KINDS:
            raise ValueError(kind)
        self.started = True
        # um bloco do plano com tempo (ex.: 15 min de ginásio) continua a contar se abrires
        # voltas do mesmo desporto lá dentro (outro exercício, um descanso); outro desporto
        # deixa o plano à espera da volta seguinte
        keep = self._lap_plan
        if keep is not None and not (kind == "rest" or PART_SPORT.get(kind) ==
                                     PART_SPORT.get(keep.get("kind"))):
            keep = None
        self._lap_plan = None
        self.close_lap()
        lap = LapEntry(0, len(self.laps) + 1, kind, self.t)
        if kind == "strength":
            prev = self._prev("strength")
            ex = exercise
            if ex is None and prev is not None:
                ex = {"id": prev.exercise_id, "name": prev.name, "measure": prev.measure,
                      "bodyweight": prev.bodyweight, "fit_category": prev.fit_category}
            if ex is not None:
                self._apply_exercise(lap, ex)
            if prev is not None and prev.exercise_id == lap.exercise_id:
                lap.reps, lap.load_kg, lap.rpe = prev.reps, prev.load_kg, None
        elif kind == "treadmill":
            prev = self._prev("treadmill")
            if prev is not None:
                lap.speed_kmh, lap.incline_pct = prev.speed_kmh, prev.incline_pct
        elif kind == "rowing":
            prev = self._prev("rowing")
            if prev is not None:
                lap.resistance = prev.resistance
        cur = self.db.conn.execute(
            "INSERT INTO strength_laps(session_id, lap_no, kind, start_t_s) VALUES (?,?,?,?)",
            (self.session_id, lap.no, kind, int(lap.start_t)))
        lap.id = int(cur.lastrowid)
        self.laps.append(lap)
        self._save(lap)
        self.paused = False
        self._lap_plan = keep
        self.events.append(("lap_start", {"no": lap.no, "kind": kind}))
        self.checkpoint()
        return lap

    def close_lap(self) -> LapEntry | None:
        cur = self.current
        if cur is None:
            return None
        cur.end_t = self.t
        self._save(cur)
        self.checkpoint()
        return cur

    # ------------------------------------------------------------ plano

    @property
    def next_planned(self) -> dict | None:
        return self.plan[self.plan_idx] if self.plan_idx < len(self.plan) else None

    def start(self) -> None:
        if not self.started:
            self.started = True
            self.events.append(("started", {}))
            self.checkpoint()

    # ---- (ronda 41) o bloco de ginásio, série a série

    @property
    def gym_set(self) -> dict | None:
        """A série do bloco de ginásio em curso (ou a seguinte, durante o descanso)."""
        if not self.gym_q:
            return None
        return self.gym_q[min(self.gym_pos, len(self.gym_q) - 1)]

    def _start_gym_set(self) -> LapEntry:
        g = self.gym_q[self.gym_pos]
        ex = {"id": g["exercise_id"], "name": g["name"], "measure": g["measure"],
              "bodyweight": 0.0, "fit_category": None}
        full = st.exercise(self.db, g["exercise_id"])
        if full:
            ex.update(bodyweight=full.get("bodyweight") or 0.0,
                      fit_category=full.get("fit_category"))
        lap = self.start_lap("strength", ex)
        lap.reps = g.get("reps")
        lap.load_kg = g.get("load_kg")
        self.gym_rest = False
        self._save(lap)
        return lap

    def gym_next(self) -> LapEntry | None:
        """Espaço num bloco de ginásio: acaba a série (e começa o descanso), ou acaba o
        descanso (e começa a série seguinte). Depois da última série, o bloco seguinte."""
        if not self.gym_q:
            return None
        if not self.gym_rest:
            last = self.gym_pos >= len(self.gym_q) - 1
            if last:
                self.gym_q, self.gym_pos, self.gym_rest = [], 0, False
                self.events.append(("gym_done", {}))
                if self.next_planned is not None:
                    return self.start_planned()
                self.close_lap()
                self._lap_plan = None
                self.events.append(("plan_done", {}))
                return self.last
            rest = self.gym_q[self.gym_pos].get("rest_s") or 0
            self.gym_pos += 1
            if rest > 0:
                lap = self.start_lap("rest")
                self.gym_rest = True
                return lap
            return self._start_gym_set()
        return self._start_gym_set()

    # ---- (ronda 42) saltar uma parte do bloco, ou o bloco inteiro

    def _next_exercise_pos(self) -> int | None:
        """A primeira série do exercício seguinte, no bloco de ginásio em curso."""
        if not self.gym_q:
            return None
        cur = self.gym_q[min(self.gym_pos, len(self.gym_q) - 1)]["exercise_id"]
        for j in range(self.gym_pos + 1, len(self.gym_q)):
            if self.gym_q[j]["exercise_id"] != cur:
                return j
        return None

    def can_skip_part(self) -> bool:
        """O bloco em curso está dividido (exercícios do ginásio, passos com tempo) e ainda há
        uma parte a seguir?"""
        if self.gym_q:
            return self._next_exercise_pos() is not None
        cur = self.current_step()
        if cur is None:
            return False
        steps = [x for x in ((self._lap_plan or {}).get("steps") or []) if x.get("seconds")]
        return cur[0] + 1 < len(steps)

    def skip_part(self) -> bool:
        """«Saltar bloco»: passa à parte seguinte do bloco — o exercício seguinte (ginásio) ou
        o passo seguinte (ciclismo, passadeira, remo). False se não há."""
        if self.gym_q:
            j = self._next_exercise_pos()
            if j is None:
                return False
            self.gym_pos = j
            self._start_gym_set()
            self.events.append(("part_skipped", {}))
            self.checkpoint()
            return True
        if not self.can_skip_part():
            return False
        _i, _step, left = self.current_step()
        self._block_t0 -= max(0.0, left)          # o tempo do bloco passa ao passo seguinte
        self._erg_step = None
        self.events.append(("part_skipped", {}))
        return True

    def skip_whole_block(self) -> bool:
        """«Saltar bloco completo»: o bloco do treino em curso acaba já; começa o seguinte (ou,
        no último, o plano fica cumprido)."""
        if self._lap_plan is None and not self.gym_q:
            return False
        self.gym_q, self.gym_pos, self.gym_rest = [], 0, False
        if self.next_planned is not None:
            self.start_planned()
        else:
            self.close_lap()
            self._lap_plan = None
            self.events.append(("plan_done", {}))
        self.events.append(("block_skipped", {}))
        self.checkpoint()
        return True

    def start_planned(self) -> LapEntry | None:
        it = self.next_planned
        if it is None:
            return None
        self.gym_q, self.gym_pos, self.gym_rest = [], 0, False
        cond = it.get("cond") if isinstance(it.get("cond"), dict) else {}
        queue = gym_queue(cond.get("struct")) if it.get("kind") == "strength" else []
        if queue:                      # um bloco de ginásio com exercícios: série a série
            self.plan_idx += 1
            self.gym_q = queue
            lap = self._start_gym_set()
            self._lap_plan = it
            self._block_t0 = lap.start_t
            self.checkpoint()
            return lap
        ex = None
        if it.get("exercise_id"):
            ex = {"id": it["exercise_id"], "name": it.get("name") or "",
                  "measure": it.get("measure") or "reps", "bodyweight": 0.0,
                  "fit_category": None}
            full = st.exercise(self.db, it["exercise_id"])
            if full:
                ex.update(bodyweight=full.get("bodyweight") or 0.0,
                          fit_category=full.get("fit_category"))
        lap = self.start_lap(it["kind"], ex)
        self.plan_idx += 1
        self._lap_plan = it
        self._block_t0 = lap.start_t
        if it.get("reps") is not None and lap.kind == "strength":
            lap.reps = it["reps"]
        if it.get("load_kg") is not None:
            lap.load_kg = it["load_kg"]
        if it.get("km") and lap.kind in ("cardio",):
            lap.distance_km = it["km"]
        self._save(lap)
        return lap

    def toggle(self) -> LapEntry:
        """Espaço: com plano, a volta seguinte do plano; sem plano, de trabalho
        para descanso e de volta ao último trabalho."""
        if self.gym_q:                           # num bloco de ginásio: série ↔ descanso
            return self.gym_next()
        if self.next_planned is not None:
            return self.start_planned()
        cur = self.current or self.last
        if cur is None:
            return self.start_lap("treadmill" if self.mode == "conditioning" else "strength")
        if cur.kind == "rest" or not cur.open:
            work = next((x for x in reversed(self.laps) if x.kind != "rest"), None)
            return self.start_lap(work.kind if work else "strength")
        return self.start_lap("rest")

    def _apply_exercise(self, lap: LapEntry, ex: dict) -> None:
        lap.exercise_id = ex.get("id")
        lap.name = ex.get("name") or ""
        lap.measure = ex.get("measure") or "reps"
        lap.bodyweight = ex.get("bodyweight") or 0.0
        lap.fit_category = ex.get("fit_category")

    def set_exercise(self, ex: dict, lap: LapEntry | None = None) -> None:
        lap = lap or self.current or self.last
        if lap is None or lap.kind != "strength":
            return
        self._apply_exercise(lap, ex)
        self._save(lap)

    def editable(self) -> LapEntry | None:
        """A volta que os campos mudam: a aberta, ou a última fechada."""
        return self.current or self.last

    def set_field(self, name: str, value, lap: LapEntry | None = None) -> None:
        lap = lap or self.editable()
        if lap is None:
            return
        if name in ("reps", "resistance"):
            value = None if value is None else max(0, int(round(value)))
            if name == "resistance" and value is not None:
                value = max(1, min(15, value))
                if self.rower is not None and lap.kind == "rowing" and lap.open:
                    try:
                        self.rower.set_resistance(value)
                    except Exception:
                        pass
        elif value is not None and name != "notes":
            value = max(0.0, float(value))
            if name == "rpe":
                value = min(10.0, max(1.0, value))
        setattr(lap, name, value)
        if name == "odometer_km":
            self._recompute_distances()
        if lap.kind == "rowing" and name == "distance_km":
            secs = (lap.end_t if lap.end_t is not None else self.t) - lap.start_t
            lap.pace_s = secs / (value * 1000) * 500 if value and secs else None
        self._save(lap)

    def adjust(self, name: str, steps: int, big: bool = False) -> None:
        lap = self.editable()
        if lap is None:
            return
        cur = getattr(lap, name)
        step = {"reps": 5 if big else 1, "load_kg": 10.0 if big else 2.5,
                "rpe": 1.0 if big else 0.5, "speed_kmh": 1.0 if big else 0.1,
                "incline_pct": 1.0 if big else 0.5,
                "odometer_km": 0.1 if big else 0.01,
                "distance_km": 0.1 if big else 0.01,
                "resistance": 3 if big else 1, "spm": 2 if big else 1}[name]
        if cur is None and name == "resistance":
            prev = self._prev("rowing", lap)
            cur = prev.resistance if prev and prev.resistance else 5
        if cur is None and name == "spm":
            cur = 22
        base = cur if cur is not None else (6.5 if name == "rpe" else (
            self._guess_odometer(lap) if name == "odometer_km" else 0))
        self.set_field(name, (base or 0) + steps * step, lap)

    def _guess_odometer(self, lap: LapEntry) -> float:
        prev = self._prev("treadmill", lap)
        base = prev.odometer_km if prev and prev.odometer_km else 0.0
        if lap.speed_kmh:
            base += lap.speed_kmh * lap.seconds / 3600.0
        return round(base, 2)

    def _recompute_distances(self) -> None:
        """Distância de cada volta de passadeira = total no visor − total anterior."""
        prev_total = 0.0
        for lap in self.laps:
            if lap.kind != "treadmill":
                continue
            if lap.odometer_km is not None:
                lap.distance_km = round(max(0.0, lap.odometer_km - prev_total), 3)
                prev_total = lap.odometer_km
                self._save(lap)

    def _save(self, lap: LapEntry) -> None:
        if lap.kind == "strength" and lap.exercise_id is not None and (
                lap.reps is not None or lap.load_kg is not None):
            set_no = sum(1 for x in self.laps if x.kind == "strength"
                         and x.exercise_id == lap.exercise_id and x.no <= lap.no)
            vals = (lap.reps or 0, lap.load_kg, lap.rpe, int(lap.start_t),
                    int(lap.end_t if lap.end_t is not None else self.t), lap.avg_hr, lap.max_hr)
            if lap.set_id is None:
                cur = self.db.conn.execute(
                    "INSERT INTO strength_sets(session_id, item_idx, exercise_id, set_no, reps,"
                    " load_kg, rpe, start_t_s, end_t_s, avg_hr, max_hr) VALUES"
                    " (?,?,?,?,?,?,?,?,?,?,?)",
                    (self.session_id, None, lap.exercise_id, set_no) + vals)
                lap.set_id = int(cur.lastrowid)
            else:
                self.db.conn.execute(
                    "UPDATE strength_sets SET exercise_id=?, set_no=?, reps=?, load_kg=?, rpe=?,"
                    " start_t_s=?, end_t_s=?, avg_hr=?, max_hr=? WHERE id = ?",
                    (lap.exercise_id, set_no) + vals + (lap.set_id,))
        self.db.conn.execute(
            "UPDATE strength_laps SET kind=?, start_t_s=?, end_t_s=?, exercise_id=?, reps=?,"
            " load_kg=?, rpe=?, odometer_km=?, distance_km=?, speed_kmh=?, incline_pct=?,"
            " notes=?, avg_hr=?, max_hr=?, set_id=?, row_spm=?, row_pace_s=?, row_resistance=?"
            " WHERE id = ?",
            (lap.kind, int(lap.start_t), None if lap.end_t is None else int(lap.end_t),
             lap.exercise_id, lap.reps, lap.load_kg, lap.rpe, lap.odometer_km,
             lap.distance_km, lap.speed_kmh, lap.incline_pct, lap.notes, lap.avg_hr,
             lap.max_hr, lap.set_id, lap.spm, lap.pace_s, lap.resistance, lap.id))
        self.db.conn.commit()

    def delete_last(self) -> None:
        lap = self.last
        if lap is None:
            return
        if lap.set_id:
            self.db.conn.execute("DELETE FROM strength_sets WHERE id = ?", (lap.set_id,))
        self.db.conn.execute("DELETE FROM strength_laps WHERE id = ?", (lap.id,))
        self.db.conn.commit()
        self.laps.pop()
        self.checkpoint()

    def toggle_pause(self) -> None:
        self.paused = not self.paused
        self.checkpoint()

    def pause(self) -> None:
        if not self.paused:
            self.toggle_pause()

    def resume(self) -> None:
        if self.paused:
            self.toggle_pause()

    def skip_block(self) -> dict | None:
        """Salta a próxima volta do plano (sem a começar). Devolve o que foi saltado."""
        if self.gym_q:                 # a meio de um bloco de ginásio: salta o resto dele
            self.gym_q, self.gym_pos, self.gym_rest = [], 0, False
            self.close_lap()
            self._lap_plan = None
            self.checkpoint()
            return {"kind": "strength", "name": "gym"}
        it = self.next_planned
        if it is None:
            return None
        block_log.safely(block_log.record_skip, self.db, "strength", self.session_id,
                         self.plan_idx, float(it.get("seconds") or 0), 0.0, "s", self.t)
        self.plan_idx += 1
        self.checkpoint()
        return it

    # -------------------------------------------------------- recuperação

    def checkpoint(self) -> None:
        try:
            self.db.save_checkpoint(self.session_id, "strength_laps",
                                    {"mode": self.mode, "start_unix": self.start_unix,
                                     "name": self.title, "plan": self.plan,
                                     "plan_id": self.plan_id, "challenge": self.challenge,
                                     "autolap": self.autolap.as_dict()},
                                    {"t": self.t, "paused_s": self.paused_s,
                                     "hr_zone_s": self.hr_zone_s, "plan_idx": self.plan_idx,
                                     "started": self.started, "gym_q": self.gym_q,
                                     "gym_pos": self.gym_pos, "gym_rest": self.gym_rest})
        except Exception:
            pass

    def _restore(self, snap: dict) -> None:
        self.plan_idx = int(snap.get("plan_idx", 0))
        self.gym_q = list(snap.get("gym_q") or [])
        self.gym_pos = int(snap.get("gym_pos", 0))
        self.gym_rest = bool(snap.get("gym_rest", False))
        self.t = float(snap.get("t", 0.0))
        self.paused_s = float(snap.get("paused_s", 0.0))
        z = snap.get("hr_zone_s")
        if z and len(z) == len(self.hr_zone_s):
            self.hr_zone_s = [float(v) for v in z]
        exs = {e["id"]: e for e in st.exercises(self.db)}
        for r in self.db.conn.execute(
                "SELECT * FROM strength_laps WHERE session_id = ? ORDER BY lap_no",
                (self.session_id,)):
            ex = exs.get(r["exercise_id"]) or {}
            self.laps.append(LapEntry(
                r["id"], r["lap_no"], r["kind"], float(r["start_t_s"]),
                None if r["end_t_s"] is None else float(r["end_t_s"]),
                r["exercise_id"], ex.get("name", ""), ex.get("measure") or "reps",
                ex.get("bodyweight") or 0.0, ex.get("fit_category"), r["reps"], r["load_kg"],
                r["rpe"], r["odometer_km"], r["distance_km"], r["speed_kmh"],
                r["incline_pct"], r["notes"], r["avg_hr"], r["max_hr"], r["set_id"],
                r["row_spm"], r["row_pace_s"], r["row_resistance"]))
        for r in self.db.conn.execute(
                "SELECT t_s, hr_bpm FROM strength_hr WHERE session_id = ? ORDER BY t_s",
                (self.session_id,)):
            self._hr_all.append(r["hr_bpm"])
            self.t = max(self.t, float(r["t_s"]))
        # a volta que estava aberta fecha-se no último instante gravado
        if self.laps and self.laps[-1].open:
            self.laps[-1].end_t = max(self.laps[-1].start_t, self.t)
            self._save(self.laps[-1])
        self.paused = True
        self.events.append(("recovered", {"t_s": self.t, "laps": len(self.laps)}))

    def suspend(self) -> None:
        if not self.finished:
            try:
                self.flush()
            except Exception:
                pass

    # ---------------------------------------------------------------- fim

    # ---------------------------------------- os passos de um bloco (Conditioning, ronda 26)

    def current_step(self) -> tuple[int, dict, float] | None:
        """(índice, passo, segundos que faltam) do passo em curso no bloco do plano — os passos
        com tempo (ciclismo, passadeira, remo); None se o bloco não os tem."""
        lp = self._lap_plan
        steps = (lp or {}).get("steps") or []
        timed = [s for s in steps if s.get("seconds")]
        if not timed:
            return None
        done = self.t - self._block_t0
        acc = 0.0
        for i, s in enumerate(timed):
            acc += float(s["seconds"])
            if done < acc:
                return i, s, acc - done
        return len(timed) - 1, timed[-1], 0.0

    _target_step = None

    def _apply_step_targets(self) -> None:
        """(Ronda 43) Num bloco de passadeira, a velocidade e a inclinação de cada passo (as do
        bloco do construtor, ou a do ritmo): põem-se sozinhas quando o passo começa — tu podes
        mudá-las depois com os seletores."""
        cur = self.current
        lp = self._lap_plan
        if cur is None or lp is None or cur.kind != "treadmill":
            return
        found = self.current_step()
        if found is None:
            return
        key = (self.plan_idx, found[0])
        if key == self._target_step:
            return
        self._target_step = key
        step = found[1]
        if step.get("speed_kmh"):
            cur.speed_kmh = float(step["speed_kmh"])
        if step.get("incline_pct") is not None:
            cur.incline_pct = float(step["incline_pct"])
        self._save(cur)

    def _drive_erg(self) -> None:
        """Num bloco de ciclismo ERG: põe no rolo a potência do passo em curso (uma vez por
        passo). Sem rolo que aceite comandos, não faz nada."""
        lp = self._lap_plan
        if not lp or lp.get("control") != "erg" or lp.get("kind") != "bike":
            return
        cur = self.current_step()
        if cur is None:
            return
        key = (self.plan_idx, cur[0])
        watts = cur[1].get("watts")
        if key == self._erg_step or not watts:
            return
        self._erg_step = key
        fn = getattr(self.sensors, "set_target_power", None)
        if callable(fn):
            try:
                fn(int(watts))
                self.events.append(("erg", {"watts": int(watts)}))
            except Exception:
                pass

    def tag_activity(self) -> tuple:
        """(tipo, nome[, "conditioning"]) da sessão para as etiquetas: sessão livre, ou treino
        (um plano de voltas); no Conditioning, também a tag `Conditioning`."""
        from . import tags as tags_mod
        kind = tags_mod.kind_of(workout_id="plan" if self.plan else None,
                                game_key=self.challenge)
        return kind + (("conditioning",) if self.mode == "conditioning" else ())

    def tag_sports(self) -> list[str] | None:
        """As tags dos desportos: no Conditioning, uma por desporto feito (pela ordem); nas
        outras, None (a do ginásio)."""
        if self.mode != "conditioning":
            return None
        return [PART_TAG[s] for s in split_parts(self.laps)] or [PART_TAG["gym"]]

    def summary(self) -> dict:
        body = self.athlete.weight_kg
        by_kind = {k: 0.0 for k in KINDS}
        volume = 0.0
        sets = reps = 0
        dist = 0.0
        rpes = []
        for lap in self.laps:
            by_kind[lap.kind] += lap.seconds
            if lap.kind == "strength" and lap.reps is not None:
                sets += 1
                reps += lap.reps
                volume += st.set_volume(lap.load_kg, lap.reps, lap.bodyweight, body, lap.measure)
                if lap.rpe:
                    rpes.append(lap.rpe)
            if lap.kind in ("treadmill", "cardio", "rowing", "bike") and lap.distance_km:
                dist += lap.distance_km
        avg_rpe = sum(rpes) / len(rpes) if rpes else None
        load = st.hr_load(self._hr_all, self.lthr)
        source = "hr"
        hr_n = sum(1 for h in self._hr_all if h)
        if load is None or hr_n < 0.5 * max(1, len(self._hr_all)):
            alt = st.rpe_load(self.t, avg_rpe)
            if alt is not None:
                load, source = alt, "rpe"
        vals = [h for h in self._hr_all if h]
        return {"elapsed_s": int(self.t), "paused_s": int(self.paused_s),
                "laps": list(self.laps), "time_by_kind": by_kind, "total_sets": sets,
                "total_reps": reps, "volume_kg": volume, "distance_km": dist,
                "avg_rpe": avg_rpe, "avg_hr": sum(vals) / len(vals) if vals else None,
                "max_hr": max(vals) if vals else None, "load": load,
                "load_source": source if load is not None else None,
                "hr_zone_s": list(self.hr_zone_s), "mode": self.mode}

    def finish(self) -> dict:
        if self.finished:
            return {}
        self.close_lap()
        self.flush()
        self.finished = True
        summ = self.summary()
        base = naming.activity_name(self.start_unix, workout_name=self.title,
                                    kind=self.mode)
        self.out_dir.mkdir(parents=True, exist_ok=True)
        path, name = naming.unique_path(self.out_dir, base)
        fit_path = None
        from . import tags as tags_mod
        tag_info = tags_mod.resolve(
            self.db, "strength", self.session_id, getattr(self, "tags_chosen", None),
            workout_id=self.plan_id, activity=self.tag_activity(), sports=self.tag_sports(),
            summary={"load": summ.get("load"), "elapsed_s": summ.get("elapsed_s")})
        cond = self.mode == "conditioning"
        hr = []
        try:
            from . import fit
            hr_rows = self.db.conn.execute(
                "SELECT t_s, hr_bpm FROM strength_hr WHERE session_id = ? ORDER BY t_s",
                (self.session_id,)).fetchall()
            hr = [(r["t_s"], r["hr_bpm"]) for r in hr_rows]
            fit.write_lap_session(path, self.athlete, hr, self.laps, summ,
                                  start_unix=self.start_unix, name=name,
                                  tags=tags_mod.fit_text(tag_info),
                                  sub_sport=fit.SUB_SPORT_CARDIO_TRAINING if cond
                                  else fit.SUB_SPORT_STRENGTH)
            fit_path = str(path)
        except Exception as e:
            self.events.append(("fit_error", {"message": str(e)}))
        parts_out: list[dict] = []
        if cond and self.laps:
            parts_out = self._write_parts(path, name, hr, summ, tag_info)
        self.db.conn.execute(
            "UPDATE strength_sessions SET status='completed', ended_at=?, elapsed_s=?,"
            " paused_s=?, total_sets=?, total_reps=?, volume_kg=?, avg_rpe=?, avg_hr=?,"
            " max_hr=?, load=?, load_source=?, hr_zone_s=?, fit_path=?, name=?, distance_km=?"
            " WHERE id = ?",
            (now_iso(), summ["elapsed_s"], summ["paused_s"], summ["total_sets"],
             summ["total_reps"], summ["volume_kg"], summ["avg_rpe"], summ["avg_hr"],
             summ["max_hr"], summ["load"], summ["load_source"], json.dumps(summ["hr_zone_s"]),
             fit_path, name, summ["distance_km"], self.session_id))
        self.db.conn.commit()
        self.db.delete_checkpoint(self.session_id)
        summ.update(session_id=self.session_id, name=name, fit_path=fit_path,
                    title=self.title, tags=tag_info,
                    parts=[{k: v for k, v in p.items() if k != "laps_list"} for p in parts_out])
        index_hooks.activity_done(self.db)       # (ronda 50) o índice de longevidade, já
        return summ

    def _write_parts(self, path: Path, name: str, hr: list, summ: dict, tag_info: dict
                     ) -> list[dict]:
        """Conditioning: um .fit por desporto (ao lado do total, com o nome do desporto no fim)
        e uma linha por desporto em `conditioning_parts`."""
        from . import fit
        from . import tags as tags_mod
        ps = part_summaries(self.laps, summ.get("load"))
        for p in ps:
            ppath = path.with_name(f"{path.stem}_{p['sport']}{path.suffix}")
            info = dict(tag_info, sport=[p["tag"]])
            sport, sub = PART_FIT[p["sport"]]
            try:
                fit.write_lap_session(ppath, self.athlete, hr, p["laps_list"], p,
                                      start_unix=self.start_unix,
                                      name=f"{name} · {p['tag']}",
                                      tags=tags_mod.fit_text(info), sport=sport,
                                      sub_sport=sub, part=True)
                p["fit_path"] = str(ppath)
            except Exception as e:
                self.events.append(("fit_error", {"message": f"{p['tag']}: {e}"}))
        save_parts(self.db, self.session_id, ps)
        return ps

    def abort(self) -> None:
        self.finished = True
        self.db.conn.execute("UPDATE strength_sessions SET status='aborted', ended_at=?"
                             " WHERE id = ?", (now_iso(), self.session_id))
        self.db.conn.commit()
        self.db.delete_checkpoint(self.session_id)
