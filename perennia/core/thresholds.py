"""(Ronda 55) Sugestões de limiares: FTP, LTHR, FC máxima, FTP do remo, ritmo de limiar e CSS.

A Perennia olha para duas coisas e propõe valores novos (nunca os muda sozinha):

* **os testes de aptidão** (o modo teste) dos últimos `thr_test_days` dias — o mais recente de
  cada métrica conta e pode **subir ou descer** o valor (é uma medição);
* **as atividades** dos últimos `thr_activity_days` dias (as da Perennia e as importadas) — dão
  um **mínimo**: quem aguentou 300 W durante 20 min tem uma FTP de pelo menos 95 % disso. Por isso
  as atividades só **sobem** um valor; para o baixar é preciso um teste.

Quando há as duas, fica a maior (um teste de 240 W não apaga um esforço que prova 250 W).

As contas (todas com o fator nas opções, grupo «Sugestões de limiares»):

* **FTP**: o valor do teste (20 min, rampa, 2 × 8 min); das atividades, os melhores 20 min ×
  `thr_ftp_20min_pct` e a melhor hora × 100 %; nas importadas, a NP (ou a média) da atividade
  inteira (× 100 % com 1 h ou mais, × o mesmo % entre a duração mínima e 1 h);
* **LTHR**: do teste de 20 min, a melhor FC de 20 min × `thr_lthr_20min_pct` (Joe Friel); das
  atividades, o mesmo e a melhor hora × 100 % (só ciclismo, ou todos os desportos —
  `thr_lthr_sports`);
* **FC máxima**: a maior FC das atividades do período (até `thr_maxhr_cap`, por causa dos picos);
* **FTP do remo**: o teste de 2000 m × `thr_row_2000_pct` e o de 30 min × `thr_row_30min_pct` (a
  potência da sessão, ou pela fórmula da Concept2 a partir do tempo/distância); das sessões, a
  média como na FTP;
* **ritmo de limiar (corrida)**: um teste (1, 3, 5 km, Cooper) ou uma corrida levados a 1 hora
  pela fórmula de Riegel (T₂ = T₁ × (D₂/D₁)^`thr_riegel_exp`);
* **CSS (natação)**: (T400 − T200) / 2 com os dois testes, ou o ritmo do teste de 30 min (T30).

Uma sugestão vira notificação uma vez (`thr_notified`); «Ignorar» esconde-a (`thr_dismissed`).
Aceitar muda o valor e fica no histórico (`threshold_changes`). As contas pesadas (os picos das
atividades) só correm depois de uma atividade, de um teste ou de uma importação (`mark_dirty`) e
uma vez por arranque; o resto lê o que ficou guardado.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from . import options
from .db import Database, now_iso
from .i18n import tr
from .units import hms

CAND_SETTING = "thr_candidates"         # o que as contas deram (cache; não vai no backup)
DIRTY_SETTING = "thr_dirty"
CHECKED_SETTING = "thr_checked_at"
DISMISSED_SETTING = "thr_dismissed"
NOTIFIED_SETTING = "thr_notified"
KEEP_IDS = 60                           # quantas sugestões ignoradas / avisadas se lembram


@dataclass(frozen=True)
class Metric:
    key: str
    pt: str
    en: str
    kind: str          # "power" · "hr" · "pace"
    unit: str
    lower_better: bool = False      # ritmos: menos segundos é melhor


METRICS: tuple[Metric, ...] = (
    Metric("ftp", "FTP (ciclismo)", "FTP (cycling)", "power", "W"),
    Metric("lthr", "LTHR (FC de limiar)", "LTHR (threshold HR)", "hr", "bpm"),
    Metric("max_hr", "FC máxima", "Max HR", "hr", "bpm"),
    Metric("row_ftp", "FTP do remo", "Rowing FTP", "power", "W"),
    Metric("run_pace", "Ritmo de limiar (corrida)", "Threshold pace (running)", "pace", "/km",
           lower_better=True),
    Metric("swim_css", "CSS (natação)", "CSS (swimming)", "pace", "/100 m", lower_better=True),
)
BY_KEY = {m.key: m for m in METRICS}
LIMITS = {"ftp": (50, 2000), "lthr": (80, 220), "max_hr": (100, 240), "row_ftp": (50, 800),
          "run_pace": (150, 600), "swim_css": (50, 300)}

# os testes do catálogo que dão um ritmo: nome → (distância m ou None, tempo s ou None)
RUN_TESTS = {"5 km": (5000.0, None), "1 km": (1000.0, None), "3 km": (3000.0, None),
             "Cooper — 12 minutos": (None, 720.0)}
SWIM_T30 = "Distância em 30 minutos"
ROW_TEST_NAMES = {"2000 m": "row_2000", "Distância em 30 minutos": "row_30min"}


def _opt(db: Database, key: str):
    return options.get(db, key)


def name(key: str) -> str:
    m = BY_KEY[key]
    return tr(m.pt, m.en)


def fmt(key: str, value: float | None) -> str:
    if value is None:
        return "—"
    m = BY_KEY[key]
    if m.kind == "pace":
        return f"{hms(float(value))} {m.unit}"
    return f"{int(round(value))} {m.unit}"


def ensure(db: Database) -> None:
    db.conn.execute("""CREATE TABLE IF NOT EXISTS threshold_changes (
      id INTEGER PRIMARY KEY, key TEXT NOT NULL, old_value REAL, new_value REAL NOT NULL,
      source TEXT NOT NULL, basis TEXT, changed_at TEXT NOT NULL)""")
    db.conn.commit()


_ensure = ensure


# ------------------------------------------------------------ valores atuais


def current(db: Database, key: str) -> float | None:
    a = db.athlete()
    if key == "ftp":
        return float(a.ftp_w)
    if key == "lthr":
        return float(a.lthr) if a.lthr else None
    if key == "max_hr":
        return float(a.max_hr) if a.max_hr else None
    if key == "row_ftp":
        from .rowing import row_ftp
        return float(row_ftp(db))
    if key == "run_pace":
        return float(db.get("run_threshold_pace_s", 300))
    if key == "swim_css":
        return float(db.get("swim_css_s", 120))
    raise KeyError(key)


def _clean(key: str, value: float) -> float:
    lo, hi = LIMITS[key]
    return float(max(lo, min(hi, int(round(value)))))


def apply(db: Database, key: str, value: float, *, source: str = "manual",
          basis: str = "") -> None:
    """Muda o valor (aceitar uma sugestão) e guarda-o no histórico."""
    _ensure(db)
    value = _clean(key, value)
    old = current(db, key)
    if key == "ftp":
        db.save_ftp_test("sugestão", value, int(value), None, accepted=True)
    elif key in ("lthr", "max_hr"):
        a = db.athlete()
        setattr(a, key, int(value))
        db.save_athlete(a)
    elif key == "row_ftp":
        db.set("row_ftp_w", int(value))
    elif key == "run_pace":
        db.set("run_threshold_pace_s", float(value))
    elif key == "swim_css":
        db.set("swim_css_s", float(value))
    db.conn.execute("INSERT INTO threshold_changes(key, old_value, new_value, source, basis,"
                    " changed_at) VALUES (?,?,?,?,?,?)",
                    (key, old, value, source, basis[:300], now_iso()))
    db.conn.commit()


def history(db: Database, limit: int = 30) -> list[dict]:
    _ensure(db)
    return [dict(r) for r in db.conn.execute(
        "SELECT * FROM threshold_changes ORDER BY changed_at DESC, id DESC LIMIT ?",
        (int(limit),))]


# ------------------------------------------------------------ as contas


def riegel_pace(distance_m: float, time_s: float, exp: float) -> float | None:
    """O ritmo (s/km) que se aguenta 1 hora, a partir de uma distância feita num tempo."""
    if not distance_m or not time_s or distance_m <= 0 or time_s <= 0:
        return None
    d60 = distance_m * (3600.0 / time_s) ** (1.0 / exp)
    return 3600.0 / (d60 / 1000.0)


def css(t400: float, t200: float) -> float | None:
    """Ritmo crítico de natação (s/100 m) pelos testes de 400 m e 200 m."""
    if not t400 or not t200 or t400 <= t200:
        return None
    return (t400 - t200) / 2.0


def _day(iso: str | None) -> str:
    return str(iso or "")[:10]


def _cand(key: str, value: float | None, source: str, day: str, pt: str, en: str) -> dict | None:
    if value is None or value <= 0:
        return None
    return {"key": key, "value": _clean(key, value), "source": source, "date": day,
            "basis_pt": pt, "basis_en": en}


def _best(key: str, cands: list) -> dict | None:
    cands = [c for c in cands if c]
    if not cands:
        return None
    lower = BY_KEY[key].lower_better
    return min(cands, key=lambda c: c["value"]) if lower else max(cands, key=lambda c: c["value"])


def _test_rows(db: Database, since: str, where: str, args: tuple = ()) -> list:
    from . import fitness_tests as ft
    ft.ensure(db)
    return db.conn.execute(
        "SELECT r.*, t.name AS tname, t.sport AS tsport, t.protocol AS tproto FROM test_results r"
        " JOIN fitness_tests t ON t.id = r.test_id WHERE r.done_on >= ? AND " + where +
        " ORDER BY r.done_on DESC, r.id DESC", (since,) + args).fetchall()


def _extra(r) -> dict:
    try:
        return json.loads(r["extra"]) if r["extra"] else {}
    except (ValueError, TypeError):
        return {}


def _tests(db: Database, today: date) -> dict:
    """{chave: candidata do teste mais recente}."""
    since = (today - timedelta(days=int(_opt(db, "thr_test_days")))).isoformat()
    out: dict = {}
    from . import ftp as ftp_mod
    from . import peaks
    q = ",".join("?" * len(ftp_mod.PROTOCOLS))
    rows = _test_rows(db, since, f"t.protocol IN ({q})", tuple(ftp_mod.PROTOCOLS))
    if rows:
        r = rows[0]
        out["ftp"] = _cand("ftp", r["value"], "test", r["done_on"],
                           f"teste «{r['tname']}» de {r['done_on']}",
                           f"test “{r['tname']}” on {r['done_on']}")
    for r in _test_rows(db, since, "t.protocol = '20min' AND r.ride_id IS NOT NULL"):
        hr20 = peaks.ride_peaks(db, r["ride_id"]).get("hr_bpm", {}).get(1200)
        if hr20:
            pct = float(_opt(db, "thr_lthr_20min_pct"))
            out["lthr"] = _cand("lthr", hr20 * pct / 100, "test", r["done_on"],
                                f"FC média de 20 min ({hr20:.0f}) × {pct:g} % no teste de "
                                f"{r['done_on']}", f"20-min average HR ({hr20:.0f}) × "
                                f"{pct:g} % in the test on {r['done_on']}")
            break
    # remo
    from .rowing import watts_from_pace
    for r in _test_rows(db, since, "t.sport = 'rowing'"):
        proto = r["tproto"] or ROW_TEST_NAMES.get(r["tname"])
        if proto not in ("row_2000", "row_30min"):
            continue
        sess = _extra(r).get("row_session")
        watts = None
        if sess:
            s = db.conn.execute("SELECT avg_power_w FROM row_sessions WHERE id = ?",
                                (sess,)).fetchone()
            watts = s["avg_power_w"] if s else None
        if not watts:
            pace500 = r["value"] / 4.0 if proto == "row_2000" else \
                (1800.0 / (r["value"] / 500.0) if r["value"] else None)
            watts = watts_from_pace(pace500)
        if not watts:
            continue
        pct = float(_opt(db, "thr_row_2000_pct" if proto == "row_2000" else "thr_row_30min_pct"))
        out["row_ftp"] = _cand("row_ftp", watts * pct / 100, "test", r["done_on"],
                               f"teste «{r['tname']}» de {r['done_on']}: {watts:.0f} W × {pct:g} %",
                               f"test “{r['tname']}” on {r['done_on']}: {watts:.0f} W × {pct:g} %")
        break
    # corrida
    exp = float(_opt(db, "thr_riegel_exp"))
    for r in _test_rows(db, since, "t.sport = 'running' AND t.custom = 0"):
        spec = RUN_TESTS.get(r["tname"])
        if not spec:
            continue
        dist, secs = spec
        p = riegel_pace(dist, r["value"], exp) if dist else riegel_pace(r["value"], secs, exp)
        if p:
            out["run_pace"] = _cand("run_pace", p, "test", r["done_on"],
                                    f"teste «{r['tname']}» de {r['done_on']}, levado a 1 hora "
                                    f"(Riegel)", f"test “{r['tname']}” on {r['done_on']}, "
                                    f"taken to 1 hour (Riegel)")
            break
    # natação: 400 + 200, ou o T30
    swim = _test_rows(db, since, "t.sport = 'swimming' AND t.custom = 0")
    t400 = next((r for r in swim if r["tname"] == "400 m"), None)
    t200 = next((r for r in swim if r["tname"] == "200 m"), None)
    t30 = next((r for r in swim if r["tname"] == SWIM_T30), None)
    cands = []
    if t400 and t200:
        v = css(t400["value"], t200["value"])
        day = max(t400["done_on"], t200["done_on"])
        cands.append((day, _cand("swim_css", v, "test", day,
                                 f"testes de 400 m ({t400['done_on']}) e 200 m "
                                 f"({t200['done_on']}): (T400 − T200) / 2",
                                 f"400 m ({t400['done_on']}) and 200 m ({t200['done_on']}) "
                                 f"tests: (T400 − T200) / 2")))
    if t30 and t30["value"]:
        cands.append((t30["done_on"], _cand("swim_css", 1800.0 / (t30["value"] / 100.0), "test",
                                            t30["done_on"], f"teste T30 de {t30['done_on']}",
                                            f"T30 test on {t30['done_on']}")))
    cands = [c for c in cands if c[1]]
    if cands:
        out["swim_css"] = max(cands, key=lambda c: c[0])[1]
    return {k: v for k, v in out.items() if v}


def _synced(db: Database, since: str, sports: tuple, min_s: float) -> list:
    try:
        from . import ai_guard                   # (ronda 60) a montar para a IA
        extra, xa = ai_guard.synced_where()
        q = ",".join("?" * len(sports))
        return db.conn.execute(
            f"SELECT * FROM synced_activities WHERE sport IN ({q}) AND started_at >= ?"
            " AND COALESCE(moving_s, elapsed_s, 0) >= ?" + extra,
            tuple(sports) + (since, min_s) + xa).fetchall()
    except Exception:              # (a tabela nasce na primeira sincronização)
        return []


def _rows(db: Database, sql: str, args: tuple) -> list:
    try:
        return db.conn.execute(sql, args).fetchall()
    except Exception:              # tabela que ainda não existe
        return []


def _activities(db: Database, today: date) -> dict:
    """{chave: o melhor mínimo das atividades do período}."""
    since = (today - timedelta(days=int(_opt(db, "thr_activity_days")))).isoformat()
    min_s = int(_opt(db, "thr_activity_min_min")) * 60
    pct = float(_opt(db, "thr_ftp_20min_pct"))
    hpct = float(_opt(db, "thr_lthr_20min_pct"))

    def factor(secs: float, p: float) -> float:
        return 1.0 if secs >= 3600 else p / 100

    from . import peaks
    best = peaks.all_peaks(db, since)
    out: dict = {}
    # FTP
    c: list = []
    pw = best.get("power_w", {})
    for d, f in ((1200, pct / 100), (3600, 1.0)):
        p = pw.get(d)
        if p:
            c.append(_cand("ftp", p["value"] * f, "activities", p["date"],
                           f"{p['value']:.0f} W em {d // 60} min ({p['name'] or 'sessão'}, "
                           f"{p['date']}) × {f * 100:g} %",
                           f"{p['value']:.0f} W over {d // 60} min ({p['name'] or 'session'}, "
                           f"{p['date']}) × {f * 100:g} %"))
    for r in _synced(db, since, ("cycling",), min_s):
        w = r["np_w"] or r["avg_power_w"]
        secs = r["moving_s"] or r["elapsed_s"] or 0
        if w:
            f = factor(secs, pct)
            c.append(_cand("ftp", w * f, "activities", _day(r["started_at"]),
                           f"{w:.0f} W em {secs / 60:.0f} min ({r['name'] or 'importada'}, "
                           f"{_day(r['started_at'])}) × {f * 100:g} %",
                           f"{w:.0f} W over {secs / 60:.0f} min ({r['name'] or 'imported'}, "
                           f"{_day(r['started_at'])}) × {f * 100:g} %"))
    out["ftp"] = _best("ftp", c)
    # LTHR
    c = []
    hr = best.get("hr_bpm", {})
    for d, f in ((1200, hpct / 100), (3600, 1.0)):
        p = hr.get(d)
        if p:
            c.append(_cand("lthr", p["value"] * f, "activities", p["date"],
                           f"FC média de {d // 60} min ({p['value']:.0f}, {p['date']}) × "
                           f"{f * 100:g} %", f"{d // 60}-min average HR ({p['value']:.0f}, "
                           f"{p['date']}) × {f * 100:g} %"))
    sports = ("cycling",) if _opt(db, "thr_lthr_sports") == "cycling" else \
        ("cycling", "running", "rowing", "swimming")
    longs = [(r["avg_hr"], r["moving_s"] or r["elapsed_s"] or 0, r["started_at"], r["name"])
             for r in _synced(db, since, sports, min_s)]
    if len(sports) > 1:
        for tbl in ("row_sessions", "endurance_sessions"):
            longs += [(r["avg_hr"], r["moving_s"] or 0, r["started_at"], r["name"]) for r in _rows(
                db, f"SELECT * FROM {tbl} WHERE status='completed' AND started_at >= ?"
                " AND COALESCE(moving_s, 0) >= ?", (since, min_s))]
    for avg, secs, started, nm in longs:
        if avg:
            f = factor(secs, hpct)
            c.append(_cand("lthr", avg * f, "activities", _day(started),
                           f"FC média {avg:.0f} em {secs / 60:.0f} min ({nm or 'atividade'}, "
                           f"{_day(started)}) × {f * 100:g} %",
                           f"average HR {avg:.0f} over {secs / 60:.0f} min ({nm or 'activity'}, "
                           f"{_day(started)}) × {f * 100:g} %"))
    out["lthr"] = _best("lthr", c)
    # FC máxima: a maior do período (sem os picos acima do teto)
    cap = int(_opt(db, "thr_maxhr_cap"))
    c = []
    for tbl, sport in (("rides", "ciclismo"), ("row_sessions", "remo"),
                       ("endurance_sessions", "corrida/natação")):
        for r in _rows(db, f"SELECT max_hr, started_at, name FROM {tbl} WHERE status='completed'"
                       " AND started_at >= ? AND max_hr IS NOT NULL AND max_hr <= ?"
                       " ORDER BY max_hr DESC LIMIT 1", (since, cap)):
            c.append(_cand("max_hr", r["max_hr"], "activities", _day(r["started_at"]),
                           f"{r['max_hr']} bpm em «{r['name'] or sport}» ({_day(r['started_at'])})",
                           f"{r['max_hr']} bpm in “{r['name'] or sport}” "
                           f"({_day(r['started_at'])})"))
    from . import ai_guard                       # (ronda 60) a montar para a IA
    extra, xa = ai_guard.synced_where()
    for r in _rows(db, "SELECT max_hr, started_at, name FROM synced_activities WHERE "
                   "started_at >= ? AND max_hr IS NOT NULL AND max_hr <= ?" + extra +
                   " ORDER BY max_hr DESC LIMIT 1", (since, cap) + xa):
        c.append(_cand("max_hr", r["max_hr"], "activities", _day(r["started_at"]),
                       f"{r['max_hr']:.0f} bpm em «{r['name'] or 'importada'}» "
                       f"({_day(r['started_at'])})",
                       f"{r['max_hr']:.0f} bpm in “{r['name'] or 'imported'}” "
                       f"({_day(r['started_at'])})"))
    out["max_hr"] = _best("max_hr", c)
    # FTP do remo
    c = []
    rows = [(r["avg_power_w"], r["moving_s"] or 0, r["started_at"], r["name"]) for r in _rows(
        db, "SELECT * FROM row_sessions WHERE status='completed' AND started_at >= ?"
        " AND COALESCE(moving_s, 0) >= ? AND (protocol IS NULL OR protocol = '')",
        (since, min_s))]
    rows += [(r["np_w"] or r["avg_power_w"], r["moving_s"] or r["elapsed_s"] or 0,
              r["started_at"], r["name"]) for r in _synced(db, since, ("rowing",), min_s)]
    for w, secs, started, nm in rows:
        if w:
            f = factor(secs, pct)
            c.append(_cand("row_ftp", w * f, "activities", _day(started),
                           f"{w:.0f} W em {secs / 60:.0f} min ({nm or 'remo'}, {_day(started)})"
                           f" × {f * 100:g} %", f"{w:.0f} W over {secs / 60:.0f} min "
                           f"({nm or 'rowing'}, {_day(started)}) × {f * 100:g} %"))
    out["row_ftp"] = _best("row_ftp", c)
    # ritmo de limiar (corrida), por Riegel
    exp = float(_opt(db, "thr_riegel_exp"))
    c = []
    runs = [(r["distance_m"], r["moving_s"], r["started_at"], r["name"]) for r in _rows(
        db, "SELECT * FROM endurance_sessions WHERE status='completed' AND sport='running'"
        " AND started_at >= ? AND COALESCE(moving_s, 0) >= ?", (since, min_s))]
    runs += [(r["distance_m"], r["moving_s"] or r["elapsed_s"], r["started_at"], r["name"])
             for r in _synced(db, since, ("running",), min_s)]
    for dist, secs, started, nm in runs:
        p = riegel_pace(dist or 0, secs or 0, exp)
        if p:
            c.append(_cand("run_pace", p, "activities", _day(started),
                           f"{(dist or 0) / 1000:.1f}".replace(".", ",") + f" km em {hms(secs)} ({nm or 'corrida'}, "
                           f"{_day(started)}), levado a 1 hora (Riegel)",
                           f"{(dist or 0) / 1000:.1f} km in {hms(secs)} ({nm or 'run'}, "
                           f"{_day(started)}), taken to 1 hour (Riegel)"))
    out["run_pace"] = _best("run_pace", c)
    return {k: v for k, v in out.items() if v}


# ------------------------------------------------------------ cache e sugestões


def mark_dirty(db: Database) -> None:
    """Uma atividade, um teste ou uma importação: as contas refazem-se na próxima vez."""
    try:
        db.set(DIRTY_SETTING, True)
    except Exception:
        pass


def refresh(db: Database, today: date | None = None) -> dict:
    """Refaz as contas (os testes e as atividades) e guarda-as."""
    today = today or date.today()
    _ensure(db)
    cands = {"test": _tests(db, today), "activities": _activities(db, today)}
    from . import ai_guard
    if ai_guard.active() and ai_guard.needs_cleaning(db):
        return cands                  # (ronda 60) as contas para a IA não se guardam
    db.set(CAND_SETTING, cands)
    db.set(DIRTY_SETTING, False)
    db.set(CHECKED_SETTING, datetime.now().isoformat(timespec="seconds"))
    return cands


def candidates(db: Database) -> dict:
    from . import ai_guard
    if ai_guard.active() and ai_guard.needs_cleaning(db):
        # (ronda 60) para a IA: as contas de novo, sem as atividades do ficheiro do Strava
        return refresh(db)
    v = db.get(CAND_SETTING, None)
    return v if isinstance(v, dict) else {"test": {}, "activities": {}}


def sid(s: dict) -> str:
    return f"{s['key']}:{s['value']:g}:{s['source']}:{s['date']}"


def _enough(key: str, new: float, cur: float | None, db: Database) -> bool:
    if cur is None:
        return True
    if BY_KEY[key].kind == "hr":
        return abs(new - cur) >= int(_opt(db, "thr_min_change_bpm"))
    return abs(new - cur) >= abs(cur) * float(_opt(db, "thr_min_change_pct")) / 100


def _better(key: str, a: float, b: float) -> bool:
    return a < b if BY_KEY[key].lower_better else a > b


def suggestions(db: Database, include_dismissed: bool = False) -> list[dict]:
    """As sugestões de agora: [{key, value, current, source, date, basis_pt, basis_en, id}]."""
    cands = candidates(db)
    dismissed = set(db.get(DISMISSED_SETTING, []) or [])
    out = []
    for m in METRICS:
        test = (cands.get("test") or {}).get(m.key)
        act = (cands.get("activities") or {}).get(m.key)
        cur = current(db, m.key)
        if test:                 # um teste manda, mas as atividades provam um mínimo
            pick = act if act and _better(m.key, act["value"], test["value"]) else test
        elif act and (cur is None or _better(m.key, act["value"], cur)):
            pick = act
        else:
            continue
        if not _enough(m.key, pick["value"], cur, db):
            continue
        s = dict(pick, current=cur)
        s["id"] = sid(s)
        if s["id"] in dismissed and not include_dismissed:
            continue
        out.append(s)
    return out


def basis(s: dict) -> str:
    return tr(s.get("basis_pt", ""), s.get("basis_en", ""))


def line(s: dict) -> str:
    """«FTP (ciclismo): 250 W → 262 W»."""
    return f"{name(s['key'])}: {fmt(s['key'], s.get('current'))} → {fmt(s['key'], s['value'])}"


def _remember(db: Database, setting: str, ids: list[str]) -> None:
    keep = [i for i in (db.get(setting, []) or []) if i not in ids] + list(ids)
    db.set(setting, keep[-KEEP_IDS:])


def accept(db: Database, s: dict) -> None:
    src = "teste" if s["source"] == "test" else "atividades"
    apply(db, s["key"], s["value"], source=src, basis=s.get("basis_pt", ""))
    _remember(db, NOTIFIED_SETTING, [s["id"]])


def dismiss(db: Database, s: dict) -> None:
    _remember(db, DISMISSED_SETTING, [s["id"]])
    _remember(db, NOTIFIED_SETTING, [s["id"]])


def to_notify(db: Database, checked_this_run: bool = True) -> list[dict]:
    """As sugestões que ainda não foram avisadas. Refaz as contas se houve atividades novas
    (ou se ainda não se fez neste arranque: `checked_this_run=False`)."""
    if not bool(_opt(db, "thr_notify")):
        return []
    if not checked_this_run or db.get(DIRTY_SETTING, False) or db.get(CAND_SETTING) is None:
        refresh(db)
    told = set(db.get(NOTIFIED_SETTING, []) or [])
    return [s for s in suggestions(db) if s["id"] not in told]


def mark_notified(db: Database, items: list[dict]) -> None:
    _remember(db, NOTIFIED_SETTING, [s["id"] for s in items])


def summary(db: Database) -> dict:
    """Para o Treinador / agente: os valores atuais e as sugestões."""
    return {"atuais": {m.key: fmt(m.key, current(db, m.key)) for m in METRICS},
            "sugestoes": [{"metrica": name(s["key"]), "de": fmt(s["key"], s["current"]),
                           "para": fmt(s["key"], s["value"]), "porque": s.get("basis_pt", "")}
                          for s in suggestions(db)]}
