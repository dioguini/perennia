"""(Ronda 57) Exportar para o cofre do Obsidian (o «vault» do agente de conhecimento).

A Perennia escreve notas markdown numa pasta própria do cofre, `<cofre>/Perennia/`, só num
sentido: a base de dados continua a ser a fonte da verdade e a exportação nunca lê do cofre.

    Perennia/
      Leia-me.md                     o que significa cada propriedade e cada unidade
      Recordes.md                    melhores marcas por desporto e por exercício
      Sessões/AAAA/AAAA-MM-DD hhmm <Desporto>.md   uma nota por sessão (números nas propriedades)
      Semanas/AAAA-Www.md            totais da semana, por desporto, e as sessões
      Meses/AAAA-MM.md               totais do mês, por semana e por desporto
      Exercícios/<nome>.md           cada exercício que fizeste: sessões e evolução da carga
      Saúde/AAAA-MM.md               o diário de saúde do mês (opcional; suplementação à parte)
      Saúde/Análises/AAAA-MM-DD.md   as análises clínicas (opcional, desligado por omissão)
      Anexos/fit/AAAA/…fit           o .fit original de cada sessão (opcional)

Regras:

* **Idempotente**: cada nota tem `perennia_id`; reexportar reescreve a mesma nota e só toca nos
  ficheiros cujo conteúdo mudou (escrita atómica: ficheiro temporário + rename).
* **Só dentro de `<cofre>/Perennia/`** e nunca com git (o agente do cofre é que sincroniza).
* **Nada do Strava**: o acordo da API do Strava proíbe usar os dados dele em sistemas de IA, e o
  cofre é lido por um agente de IA. As atividades importadas do Strava não entram.
* Uma atividade importada que é a mesma de uma sessão da Perennia (mesmo dia e desporto, duração
  parecida) não aparece duas vezes.
* As notas são **geradas**: o que escreveres à mão fica noutras notas. Na exportação completa, as
  notas que deixaram de existir (uma sessão apagada) saem, mas só se ninguém lhes mexeu.

Depois de cada atividade (`index_hooks.activity_done`) exporta-se o período recente; o botão
«Exportar tudo» (Backups) e `python main.py --cofre` exportam tudo. Sem janela nem pyglet.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import tempfile
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

from . import options
from .db import Database, now_iso
from .i18n import tr

PASTA = "Perennia"
RECENT_DAYS = 40                # depois de uma atividade: o mês atual e o anterior
MANIFEST_KEY = "vault_manifest"
LAST_KEY = "vault_last_export"
SPORT_PT = {"cycling": ("Ciclismo", "Cycling"), "rowing": ("Remo", "Rowing"),
            "running": ("Corrida", "Running"), "swimming": ("Natação", "Swimming"),
            "gym": ("Ginásio", "Gym"), "other": ("Outro", "Other")}
MONTHS_PT = ("janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto",
             "setembro", "outubro", "novembro", "dezembro")
MONTHS_EN = ("January", "February", "March", "April", "May", "June", "July", "August",
             "September", "October", "November", "December")
KIND_FEEDBACK = {"ride": "ride", "row": "row", "endurance": "endurance", "strength": "strength",
                 "synced": "imported"}
_PROIBIDO = re.compile(r'[\\/:*?"<>|#^\[\]\x00-\x1f]')


class VaultError(Exception):
    pass


# =========================================================================== ajudas


def vault_dir(db) -> Path | None:
    """A pasta do cofre das definições, se existir (vazia = exportação desligada)."""
    raw = str(options.get(db, "vault_dir") or "").strip()
    if not raw:
        return None
    p = Path(os.path.expandvars(raw)).expanduser()
    return p if p.is_dir() else None


def _safe_name(s: str, limit: int = 80) -> str:
    s = _PROIBIDO.sub(" ", str(s or "")).strip(" .")
    s = re.sub(r"\s+", " ", s)
    return s[:limit].rstrip(" .") or "sem nome"


def _yaml(v: Any) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return f"{v:g}" if isinstance(v, float) else str(v)
    if isinstance(v, (list, tuple)):
        return "[" + ", ".join(json.dumps(str(x), ensure_ascii=False) for x in v) + "]"
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(v)):
        return str(v)                         # as datas sem aspas: o Obsidian lê-as como datas
    return json.dumps(str(v), ensure_ascii=False)


def _frontmatter(props: dict) -> str:
    lines = ["---"]
    for k, v in props.items():
        if v is None or v == "" or v == []:
            continue
        lines.append(f"{k}: {_yaml(v)}")
    return "\n".join(lines + ["---", ""])


def _num(v: Any, nd: int = 1) -> float | int | None:
    if v is None or v == "":
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    if f != f:
        return None
    return int(round(f)) if nd == 0 else round(f, nd)


def _hm(minutes: float | None) -> str:
    if not minutes:
        return "—"
    m = int(round(minutes))
    return f"{m} min" if m < 60 else f"{m // 60} h {m % 60:02d}"


def _pace(sec: float | None, per: str = "/km") -> str:
    if not sec:
        return ""
    s = int(round(sec))
    return f"{s // 60}:{s % 60:02d} {per}"


def _dec(v: Any, nd: int = 1, unit: str = "") -> str:
    if v is None or v == "":
        return "—"
    txt = f"{float(v):.{nd}f}".replace(".", ",") if nd else f"{float(v):.0f}"
    return f"{txt} {unit}".strip()


def _month_name(d: date) -> str:
    return tr(MONTHS_PT[d.month - 1], MONTHS_EN[d.month - 1])


def _day_text(d: date) -> str:
    return tr("{d} de {m} de {y}", "{m} {d}, {y}", d=d.day, m=_month_name(d), y=d.year)


def _week_key(d: date) -> str:
    y, w, _ = d.isocalendar()
    return f"{y}-W{w:02d}"


def _sport(key: str | None) -> str:
    return tr(*SPORT_PT.get(key or "other", SPORT_PT["other"]))


def _link(rel: str, text: str | None = None) -> str:
    """Uma ligação [[…]] para uma nota do cofre (rel sem .md, relativo ao cofre)."""
    return f"[[{rel}|{text}]]" if text else f"[[{rel}]]"


def _tlink(rel: str, text: str) -> str:
    """A mesma ligação dentro de uma tabela (a «|» do texto tem de ir escapada)."""
    return f"[[{rel}\\|{text}]]"


def _rows(db: Database, sql: str, args: tuple = ()) -> list[dict]:
    try:
        return [dict(r) for r in db.conn.execute(sql, args)]
    except Exception:
        return []


def _tables(db: Database) -> set[str]:
    return {r[0] for r in db.conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}


# =========================================================================== as sessões


def sessions(db: Database) -> list[dict]:
    """Todas as sessões concluídas (de todos os desportos e as importadas), sem as do Strava e
    sem as importadas repetidas, da mais antiga para a mais recente, com os pormenores."""
    from . import powerbi, stats
    t = powerbi.sessions(db)
    rows = [dict(zip(t.columns, r)) for r in t.rows]
    own: dict = defaultdict(list)
    out = []
    for r in rows:
        kind = r["SessaoID"].split(":", 1)[0]
        if kind != "synced" and r["Data"]:
            own[(r["Data"], r["Desporto"])].append((r["Duracao_min"] or 0) * 60)
    have = _tables(db)
    extra = _raw_extra(db, have)
    for r in rows:
        kind, sid = r["SessaoID"].split(":", 1)
        if not r["Data"] or not r["Inicio"]:
            continue
        x = extra.get(r["SessaoID"], {})
        if kind == "synced":
            if (x.get("source") or "").lower() == "strava" or (r["Fonte"] or "").lower() == "strava":
                continue
            secs = (r["Duracao_min"] or 0) * 60
            if any(stats.same_activity(secs, s) for s in own.get((r["Data"], r["Desporto"]), [])):
                continue
        r.update(kind=kind, sid=sid, **x)
        out.append(r)
    _attach(db, out, have)
    return out


def _raw_extra(db: Database, have: set[str]) -> dict:
    """O que o modelo do Power BI não traz: o .fit, as zonas de FC, as calorias, os textos."""
    out: dict = {}
    spec = (("rides", "ride", "fit_path", None, "notes"), ("row_sessions", "row", "fit_path", "kcal", None),
            ("endurance_sessions", "endurance", "fit_path", None, None),
            ("strength_sessions", "strength", "fit_path", None, None))
    for table, kind, fit_col, kcal_col, notes_col in spec:
        if table not in have:
            continue
        cols = {c[1] for c in db.conn.execute(f"PRAGMA table_info({table})")}
        sel = ["id", fit_col if fit_col in cols else "NULL AS fit_path",
               "hr_zone_s" if "hr_zone_s" in cols else "NULL AS hr_zone_s",
               (kcal_col + " AS kcal") if kcal_col and kcal_col in cols else "NULL AS kcal",
               (notes_col + " AS notes") if notes_col and notes_col in cols else "NULL AS notes"]
        for r in _rows(db, f"SELECT {', '.join(sel)} FROM {table} WHERE status='completed'"):
            out[f"{kind}:{r['id']}"] = {"fit": r.get(fit_col) or r.get("fit_path"),
                                        "zones": _zones(r.get("hr_zone_s")),
                                        "kcal": r.get("kcal"), "notes": r.get("notes") or ""}
    if "synced_activities" in have:
        for r in _rows(db, "SELECT * FROM synced_activities"):
            fit = r.get("fit_file") or ""
            out[f"synced:{r['id']}"] = {
                "fit": "" if fit.startswith("!") else fit, "zones": _zones(r.get("hr_zone_s")),
                "kcal": r.get("calories"), "source": r.get("source") or "",
                "notes": "\n\n".join(x for x in (r.get("description"), r.get("athlete_comments"))
                                     if x)}
    return out


def _zones(raw: Any) -> list[float]:
    try:
        v = json.loads(raw) if isinstance(raw, str) else raw
    except (TypeError, ValueError):
        return []
    if isinstance(v, dict):
        v = [v[k] for k in sorted(v, key=lambda k: str(k))]
    if not isinstance(v, list):
        return []
    try:
        return [float(x or 0) for x in v]
    except (TypeError, ValueError):
        return []


def _attach(db: Database, ss: list[dict], have: set[str]) -> None:
    """As voltas, o feedback e as séries do ginásio de cada sessão."""
    from . import powerbi
    laps: dict = defaultdict(list)
    for r in powerbi.laps(db).rows:
        laps[r[0]].append(r)
    fb: dict = {}
    if "session_feedback" in have:
        for r in _rows(db, "SELECT * FROM session_feedback"):
            fb[(r["kind"], str(r["session_id"]))] = r
    sets: dict = defaultdict(list)
    if "strength_sets" in have and "exercises" in have:
        cols = {c[1] for c in db.conn.execute("PRAGMA table_info(strength_sets)")}
        opt = ", ".join(f"s.{c}" if c in cols else f"NULL AS {c}"
                        for c in ("item_idx", "rpe", "logged_reps", "logged_load_kg"))
        for r in _rows(db, f"SELECT s.session_id, s.set_no, s.reps, s.load_kg, s.exercise_id, {opt},"
                           " e.name FROM strength_sets s JOIN exercises e ON e.id = s.exercise_id"
                           " ORDER BY s.session_id, s.item_idx, s.set_no, s.id"):
            r["item_idx"] = r["item_idx"] or 0
            sets[str(r["session_id"])].append(r)
    for s in ss:
        s["laps"] = laps.get(s["SessaoID"], [])
        s["feedback"] = fb.get((KIND_FEEDBACK.get(s["kind"], s["kind"]), s["sid"]))
        s["sets"] = sets.get(s["sid"], []) if s["kind"] == "strength" else []


def _base_name(s: dict) -> str:
    return f"{s['Data'].isoformat()} {s['Inicio']:%H%M} {_safe_name(_sport(s['Desporto']))}"


def _assign_paths(ss: list[dict]) -> None:
    """Nomes estáveis: o dia, a hora e o desporto (duas no mesmo minuto: «(2)», pelo id)."""
    seen: dict = defaultdict(list)
    for s in ss:
        seen[_base_name(s)].append(s)
    for base, group in seen.items():
        group.sort(key=lambda s: s["SessaoID"])
        for i, s in enumerate(group):
            name = base if i == 0 else f"{base} ({i + 1})"
            s["base"] = name
            s["rel"] = f"{PASTA}/Sessões/{s['Data'].year}/{name}"
            s["fit_rel"] = f"{PASTA}/Anexos/fit/{s['Data'].year}/{name}.fit"


def _fit_source(s: dict, data_dir: Path) -> Path | None:
    raw = s.get("fit")
    if not raw:
        return None
    p = Path(str(raw)).expanduser()
    if not p.is_absolute():
        p = data_dir / p
    return p if p.is_file() else None


# =========================================================================== as notas


def session_note(s: dict, with_fit: bool) -> str:
    fb = s.get("feedback") or {}
    d, sport = s["Data"], s["Desporto"]
    tags = [t.strip() for t in (s.get("Etiquetas") or "").split(",") if t.strip()]
    pace_per = "/100 m" if sport == "swimming" else ("/500 m" if sport == "rowing" else "/km")
    pace_s = s.get("Ritmo_medio_s")
    if sport == "swimming" and pace_s and s.get("Distancia_km"):
        pace_s = pace_s / 10 if pace_s > 300 else pace_s       # gravado por km → por 100 m
    props = {
        "tipo": "perennia", "perennia_tipo": "sessao", "perennia_id": s["SessaoID"],
        "data": d.isoformat(), "hora": f"{s['Inicio']:%H:%M}", "modalidade": _sport(sport).lower(),
        "desporto": sport, "nome": s.get("Nome") or "", "fonte": s.get("Fonte") or "Perennia",
        "duracao_min": _num(s.get("Duracao_min")), "tempo_total_min": _num(s.get("Tempo_total_min")),
        "distancia_km": _num(s.get("Distancia_km"), 2) or None, "subida_m": _num(s.get("Subida_m"), 0),
        "carga": _num(s.get("Carga")), "if": _num(s.get("IF"), 2), "fc_media": _num(s.get("FC_media"), 0),
        "fc_max": _num(s.get("FC_max"), 0), "potencia_media": _num(s.get("Potencia_media_W"), 0),
        "potencia_norm": _num(s.get("Potencia_norm_W"), 0), "potencia_max": _num(s.get("Potencia_max_W"), 0),
        "cadencia_media": _num(s.get("Cadencia_media"), 0), "ritmo_medio_s": _num(pace_s, 0),
        "ritmo_medio": _pace(pace_s, pace_per) or None, "calorias": _num(s.get("kcal"), 0),
        "series": s.get("Series"), "repeticoes": s.get("Repeticoes"),
        "volume_kg": _num(s.get("Volume_kg"), 0), "rpe_medio": _num(s.get("RPE_medio")),
        "rpe": fb.get("rpe"), "dor": fb.get("pain"), "sensacao": fb.get("feel"),
        "objetivo_cumprido": fb.get("goal_met"), "etiquetas": tags,
        "semana": _week_key(d), "mes": f"{d:%Y-%m}",
        "fit": s["fit_rel"] if with_fit and s.get("fit_copied") else None,
    }
    title = f"{_sport(sport)} · {_day_text(d)}, {s['Inicio']:%H:%M}"
    head = [f"# {title}", ""]
    bits = [f"**{s['Nome']}**" if s.get("Nome") else "", _hm(s.get("Duracao_min"))]
    if s.get("Distancia_km"):
        bits.append(_dec(s["Distancia_km"], 2, "km"))
    if s.get("Carga"):
        bits.append(tr("carga {c}", "load {c}", c=_dec(s["Carga"], 0)))
    bits += [_link(f"{PASTA}/Semanas/{_week_key(d)}", tr("semana {w}", "week {w}", w=d.isocalendar()[1])),
             _link(f"{PASTA}/Meses/{d:%Y-%m}", f"{_month_name(d)} {d.year}")]
    head.append(" · ".join(b for b in bits if b))
    body = ["", "## " + tr("Resumo", "Summary"), "", "| | |", "|---|---|"]
    kind_txt = {"route": tr("com rota", "with a route"), "free": tr("livre", "free"),
                "workout": tr("com treino", "with a workout"), "erg": "ERG"}.get(str(s.get("Tipo") or ""), "")
    if not kind_txt and s.get("Tipo") and s["kind"] in ("strength", "synced"):
        kind_txt = str(s["Tipo"])
    rows = [(tr("Desporto", "Sport"), _sport(sport) + (f" ({kind_txt})" if kind_txt else "")),
            (tr("Fonte", "Source"), s.get("Fonte") or "Perennia"),
            (tr("Duração", "Duration"), _hm(s.get("Duracao_min")) + (
                tr(" (total {t})", " (total {t})", t=_hm(s.get("Tempo_total_min")))
                if s.get("Tempo_total_min") and abs((s["Tempo_total_min"] or 0) - (s["Duracao_min"] or 0)) >= 1
                else "")),
            (tr("Distância", "Distance"), _dec(s.get("Distancia_km"), 2, "km") if s.get("Distancia_km") else ""),
            (tr("Subida", "Ascent"), _dec(s.get("Subida_m"), 0, "m") if s.get("Subida_m") else ""),
            (tr("Ritmo médio", "Average pace"), _pace(pace_s, pace_per)),
            (tr("Potência média / normalizada / máxima", "Average / normalised / max power"),
             " / ".join(_dec(s.get(k), 0, "W") for k in ("Potencia_media_W", "Potencia_norm_W", "Potencia_max_W"))
             if s.get("Potencia_media_W") else ""),
            (tr("FC média / máxima", "Average / max HR"),
             f"{_dec(s.get('FC_media'), 0)} / {_dec(s.get('FC_max'), 0)} bpm" if s.get("FC_media") else ""),
            (tr("Cadência média", "Average cadence"), _dec(s.get("Cadencia_media"), 0) if s.get("Cadencia_media") else ""),
            (tr("Carga (TSS) · IF", "Load (TSS) · IF"),
             _dec(s.get("Carga"), 0) + (f" · {_dec(s.get('IF'), 2)}" if s.get("IF") else "") if s.get("Carga") else ""),
            (tr("Calorias", "Calories"), _dec(s.get("kcal"), 0, "kcal") if s.get("kcal") else ""),
            (tr("Séries · repetições · volume", "Sets · reps · volume"),
             f"{s['Series']} · {s.get('Repeticoes') or 0} · {_dec(s.get('Volume_kg'), 0, 'kg')}" if s.get("Series") else ""),
            (tr("RPE médio das séries", "Average set RPE"), _dec(s.get("RPE_medio")) if s.get("RPE_medio") else ""),
            (tr("Etiquetas", "Tags"), ", ".join(tags))]
    body += [f"| {k} | {v} |" for k, v in rows if v and v != "—"]
    zones = s.get("zones") or []
    total = sum(zones)
    if total > 0:
        body += ["", "## " + tr("Zonas de FC", "HR zones"), "",
                 tr("| Zona | Tempo | % |", "| Zone | Time | % |"), "|---|---|---|"]
        for i, z in enumerate(zones, 1):
            body.append(f"| Z{i} | {_hm(z / 60) if z >= 60 else f'{int(z)} s'} | {round(100 * z / total)} % |")
    if s.get("laps"):
        body += ["", "## " + tr("Voltas", "Laps"), "",
                 tr("| # | Duração | Distância | Potência | FC média | FC máx | Motivo |",
                    "| # | Duration | Distance | Power | Avg HR | Max HR | Trigger |"),
                 "|---|---|---|---|---|---|---|"]
        for lap in s["laps"][:200]:
            _sid, no, _t0, dur, dist, pw, hr, mhr, _cad, trig = lap
            dur_txt = f"{int(dur) // 60}:{int(dur) % 60:02d}" if dur else "—"
            body.append(f"| {no} | {dur_txt} | {_dec(dist, 0, 'm') if dist else '—'} | "
                        f"{_dec(pw, 0, 'W') if pw else '—'} | {_dec(hr, 0) if hr else '—'} | "
                        f"{mhr or '—'} | {trig or ''} |")
    if s.get("sets"):
        body += ["", "## " + tr("Exercícios", "Exercises")]
        by_ex: dict = {}
        for st in s["sets"]:
            by_ex.setdefault((st["item_idx"], st["name"]), []).append(st)
        for (_i, name), sts in by_ex.items():
            body += ["", "### " + _link(f"{PASTA}/Exercícios/{_safe_name(name)}", name), "",
                     tr("| Série | Reps | Carga | RPE |", "| Set | Reps | Load | RPE |"), "|---|---|---|---|"]
            for st in sts:
                reps = st["logged_reps"] if st["logged_reps"] is not None else st["reps"]
                load = st["logged_load_kg"] if st["logged_load_kg"] is not None else st["load_kg"]
                body.append(f"| {st['set_no']} | {reps} | {_dec(load, 1, 'kg') if load else '—'} | "
                            f"{_dec(st['rpe']) if st['rpe'] else '—'} |")
    if fb:
        from . import feedback as fbm
        lines = []
        if fb.get("rpe") is not None:
            lines.append(f"- RPE: {fb['rpe']}/10")
        if fb.get("feel"):
            lines.append(tr("- Sensação: {f}", "- Feeling: {f}", f=fbm.feel_name(fb["feel"])))
        if fb.get("pain") is not None:
            lines.append(tr("- Dores: {p}/10", "- Pain: {p}/10", p=fb["pain"]))
        if fb.get("goal_met"):
            lines.append(tr("- Objetivo cumprido: {g}", "- Goal met: {g}", g=fbm.goal_met_name(fb["goal_met"])))
        if lines or fb.get("comment"):
            body += ["", "## " + tr("O teu feedback", "Your feedback"), ""] + lines
            if fb.get("comment"):
                body += ["", "> " + str(fb["comment"]).replace("\n", "\n> ")]
        analysis = {}
        try:
            analysis = json.loads(fb.get("analysis") or "{}") or {}
        except (TypeError, ValueError):
            pass
        if fb.get("verdict") or analysis.get("sections"):
            body += ["", "## " + tr("Análise do Treinador", "Coach analysis"), ""]
            if fb.get("verdict"):
                body.append(f"**{fb['verdict']}**")
            for sec in analysis.get("sections") or []:
                if isinstance(sec, (list, tuple)) and len(sec) >= 2:
                    body += ["", f"- **{sec[0]}:** {sec[1]}"]
                elif isinstance(sec, dict) and sec.get("title"):
                    body += ["", f"- **{sec['title']}:** {sec.get('text', '')}"]
    if s.get("notes"):
        body += ["", "## " + tr("Notas", "Notes"), "", str(s["notes"]).strip()]
    if with_fit and s.get("fit_copied"):
        body += ["", "## " + tr("Ficheiro original", "Original file"), "",
                 f"[[{s['fit_rel']}|{s['base']}.fit]]"]
    body += ["", "> [!note] " + tr("Nota gerada pela Perennia: é reescrita a cada exportação. As tuas "
                                    "notas sobre este treino vão noutra nota (ligada com [[{n}]]).",
                                    "Note generated by Perennia: it is rewritten on every export. Your "
                                    "own notes about this session go in another note (linked with [[{n}]]).",
                                    n=s["base"])]
    return _frontmatter(props) + "\n".join(head + body) + "\n"


def _totals(ss: list[dict]) -> dict:
    by: dict = defaultdict(lambda: {"n": 0, "min": 0.0, "km": 0.0, "load": 0.0})
    for s in ss:
        t = by[s["Desporto"]]
        t["n"] += 1
        t["min"] += s.get("Duracao_min") or 0
        t["km"] += s.get("Distancia_km") or 0
        t["load"] += s.get("Carga") or 0
    return by


def _totals_table(by: dict, prev: dict | None = None) -> list[str]:
    out = [tr("| Desporto | Sessões | Tempo | Distância | Carga |",
              "| Sport | Sessions | Time | Distance | Load |"), "|---|---|---|---|---|"]
    allt = {"n": 0, "min": 0.0, "km": 0.0, "load": 0.0}
    for sport in sorted(by, key=lambda k: -by[k]["min"]):
        t = by[sport]
        for k in allt:
            allt[k] += t[k]
        out.append(f"| {_sport(sport)} | {t['n']} | {_hm(t['min'])} | "
                   f"{_dec(t['km'], 1, 'km') if t['km'] else '—'} | {_dec(t['load'], 0) if t['load'] else '—'} |")
    out.append(f"| **Total** | **{allt['n']}** | **{_hm(allt['min'])}** | "
               f"**{_dec(allt['km'], 1, 'km') if allt['km'] else '—'}** | **{_dec(allt['load'], 0)}** |")
    if prev:
        p = {"n": sum(t["n"] for t in prev.values()), "min": sum(t["min"] for t in prev.values()),
             "load": sum(t["load"] for t in prev.values())}

        def delta(a, b, fmt):
            if not b:
                return "—"
            return ("+" if a >= b else "−") + fmt(abs(a - b))
        out += ["", tr("Em relação ao período anterior: {n} sessões · {t} · carga {c}.",
                       "Compared with the previous period: {n} sessions · {t} · load {c}.",
                       n=delta(allt["n"], p["n"], str), t=delta(allt["min"], p["min"], _hm),
                       c=delta(allt["load"], p["load"], lambda v: _dec(v, 0)))]
    return out


def _period_props(kind: str, key: str, d0: date, d1: date, ss: list[dict]) -> dict:
    by = _totals(ss)
    props = {"tipo": "perennia", "perennia_tipo": kind, "perennia_id": f"{kind}:{key}", kind: key,
             "inicio": d0.isoformat(), "fim": d1.isoformat(), "sessoes": len(ss),
             "horas": round(sum(t["min"] for t in by.values()) / 60, 1),
             "distancia_km": round(sum(t["km"] for t in by.values()), 1),
             "carga": round(sum(t["load"] for t in by.values()))}
    for sport, t in by.items():
        props[f"{sport}_sessoes"] = t["n"]
        props[f"{sport}_horas"] = round(t["min"] / 60, 1)
        if t["km"]:
            props[f"{sport}_km"] = round(t["km"], 1)
    return props


def _session_lines(ss: list[dict]) -> list[str]:
    out = []
    for s in ss:
        bits = [_hm(s.get("Duracao_min"))]
        if s.get("Distancia_km"):
            bits.append(_dec(s["Distancia_km"], 2, "km"))
        if s.get("Carga"):
            bits.append(tr("carga {c}", "load {c}", c=_dec(s["Carga"], 0)))
        label = f"{s['Data']:%d/%m} {s['Inicio']:%H:%M} · {_sport(s['Desporto'])}"
        out.append(f"- {_link(s['rel'], label)}" + (f" — {s['Nome']}" if s.get("Nome") else "")
                   + " · " + " · ".join(bits))
    return out


def week_note(key: str, d0: date, ss: list[dict], prev: list[dict]) -> str:
    d1 = d0 + timedelta(days=6)
    props = _period_props("semana", key, d0, d1, ss)
    y, w, _ = d0.isocalendar()
    head = [f"# {tr('Semana {w} de {y}', 'Week {w} of {y}', w=w, y=y)}", "",
            f"{d0:%d/%m} – {d1:%d/%m/%Y} · "
            + _link(f"{PASTA}/Meses/{d0:%Y-%m}", f"{_month_name(d0)} {d0.year}")
            + (" · " + _link(f"{PASTA}/Meses/{d1:%Y-%m}", f"{_month_name(d1)} {d1.year}") if d1.month != d0.month else ""),
            "", "## " + tr("Totais", "Totals"), ""]
    body = _totals_table(_totals(ss), _totals(prev)) + ["", "## " + tr("Sessões", "Sessions"), ""]
    body += _session_lines(ss) or [tr("Sem sessões.", "No sessions.")]
    return _frontmatter(props) + "\n".join(head + body) + "\n"


def month_note(key: str, d0: date, ss: list[dict], prev: list[dict], health_link: bool) -> str:
    nxt = (d0.replace(day=28) + timedelta(days=4)).replace(day=1)
    d1 = nxt - timedelta(days=1)
    props = _period_props("mes", key, d0, d1, ss)
    head = [f"# {_month_name(d0).capitalize()} {d0.year}", "", "## " + tr("Totais", "Totals"), ""]
    body = _totals_table(_totals(ss), _totals(prev))
    weeks: dict = defaultdict(list)
    for s in ss:
        weeks[_week_key(s["Data"])].append(s)
    if weeks:
        body += ["", "## " + tr("Por semana", "By week"), "",
                 tr("| Semana | Sessões | Tempo | Distância | Carga |", "| Week | Sessions | Time | Distance | Load |"),
                 "|---|---|---|---|---|"]
        for wk in sorted(weeks):
            t = weeks[wk]
            body.append(f"| {_tlink(f'{PASTA}/Semanas/{wk}', wk)} | {len(t)} | "
                        f"{_hm(sum(s.get('Duracao_min') or 0 for s in t))} | "
                        f"{_dec(sum(s.get('Distancia_km') or 0 for s in t), 1, 'km')} | "
                        f"{_dec(sum(s.get('Carga') or 0 for s in t), 0)} |")
    if health_link:
        body += ["", tr("Saúde do mês: {l}", "Health this month: {l}", l=_link(f"{PASTA}/Saúde/{key}"))]
    body += ["", "## " + tr("Sessões", "Sessions"), ""] + (_session_lines(ss) or [tr("Sem sessões.", "No sessions.")])
    return _frontmatter(props) + "\n".join(head + body) + "\n"


def _best_set(sts: list[dict]) -> tuple[float, int]:
    best = (0.0, 0)
    for st in sts:
        reps = st["logged_reps"] if st["logged_reps"] is not None else st["reps"]
        load = st["logged_load_kg"] if st["logged_load_kg"] is not None else st["load_kg"]
        best = max(best, (float(load or 0), int(reps or 0)))
    return best


def exercise_notes(db: Database, ss: list[dict]) -> dict[str, str]:
    """{nome do ficheiro: nota} de cada exercício que aparece nas sessões exportadas."""
    used: dict = defaultdict(list)            # exercise_id → [(sessão, séries)]
    for s in ss:
        per: dict = defaultdict(list)
        for st in s.get("sets") or []:
            per[st["exercise_id"]].append(st)
        for ex_id, sts in per.items():
            used[ex_id].append((s, sts))
    if not used:
        return {}
    info = {r["id"]: r for r in _rows(db, "SELECT e.*, g.name_pt AS sub_pt, g.name_en AS sub_en FROM exercises e"
                                          " LEFT JOIN muscle_subgroups g ON g.id = e.subgroup_id")}
    if not info:
        info = {r["id"]: r for r in _rows(db, "SELECT * FROM exercises")}
    out = {}
    for ex_id, uses in used.items():
        e = info.get(ex_id) or {"name": f"#{ex_id}"}
        name = e["name"]
        uses.sort(key=lambda u: u[0]["Inicio"])
        props = {"tipo": "perennia", "perennia_tipo": "exercicio", "perennia_id": f"exercicio:{ex_id}",
                 "exercicio": name, "categoria": e.get("category"),
                 "grupo_muscular": tr(e.get("sub_pt") or "", e.get("sub_en") or "") or None,
                 "sessoes": len(uses), "primeira": uses[0][0]["Data"].isoformat(),
                 "ultima": uses[-1][0]["Data"].isoformat(),
                 "carga_max_kg": max(_best_set(sts)[0] for _s, sts in uses) or None}
        body = [f"# {name}", ""]
        meta = [x for x in (e.get("category"), tr(e.get("sub_pt") or "", e.get("sub_en") or "")) if x]
        if meta:
            body.append(" · ".join(meta))
        if e.get("description"):
            body += ["", str(e["description"]).strip()]
        if e.get("notes"):
            body += ["", "> " + str(e["notes"]).strip().replace("\n", "\n> ")]
        months: dict = {}
        for s, sts in uses:
            k = f"{s['Data']:%Y-%m}"
            months[k] = max(months.get(k, (0.0, 0)), _best_set(sts))
        body += ["", "## " + tr("Evolução (melhor série por mês)", "Progress (best set per month)"), "",
                 tr("| Mês | Carga | Reps |", "| Month | Load | Reps |"), "|---|---|---|"]
        body += [f"| {_tlink(f'{PASTA}/Meses/{k}', k)} | {_dec(v[0], 1, 'kg') if v[0] else '—'} | {v[1]} |"
                 for k, v in sorted(months.items())]
        body += ["", "## " + tr("Sessões", "Sessions"), ""]
        for s, sts in uses[::-1][:200]:
            load, reps = _best_set(sts)
            body.append(f"- {_link(s['rel'], s['Data'].isoformat())}: "
                        + tr("{n} séries, melhor {r} × {l}", "{n} sets, best {r} × {l}", n=len(sts), r=reps,
                             l=_dec(load, 1, "kg") if load else tr("peso do corpo", "bodyweight")))
        out[_safe_name(name)] = _frontmatter(props) + "\n".join(body) + "\n"
    return out


def records_note(ss: list[dict]) -> str:
    rows: list[tuple[str, str, str, dict]] = []

    def best(sport: str, label: str, key, fmt, pick=max, ok=lambda s: True):
        cand = [s for s in ss if s["Desporto"] == sport and key(s) and ok(s)]
        if cand:
            s = pick(cand, key=key)
            rows.append((sport, label, fmt(key(s)), s))
    for sport in sorted({s["Desporto"] for s in ss}):
        best(sport, tr("Mais longa (tempo)", "Longest (time)"), lambda s: s.get("Duracao_min"), _hm)
        if sport not in ("gym",):
            best(sport, tr("Mais longa (distância)", "Longest (distance)"), lambda s: s.get("Distancia_km"),
                 lambda v: _dec(v, 2, "km"))
        best(sport, tr("Maior carga", "Highest load"), lambda s: s.get("Carga"), lambda v: _dec(v, 0))
        if sport in ("cycling", "rowing"):
            best(sport, tr("Potência média (≥ 20 min)", "Average power (≥ 20 min)"),
                 lambda s: s.get("Potencia_media_W"), lambda v: _dec(v, 0, "W"),
                 ok=lambda s: (s.get("Duracao_min") or 0) >= 20)
        if sport in ("running", "swimming", "rowing"):
            min_km = {"running": 3.0, "swimming": 0.4, "rowing": 2.0}[sport]
            per = {"running": "/km", "swimming": "/100 m", "rowing": "/500 m"}[sport]
            best(sport, tr("Ritmo médio mais rápido (≥ {d} km)", "Fastest average pace (≥ {d} km)",
                           d=_dec(min_km, 1)), lambda s: s.get("Ritmo_medio_s"),
                 lambda v: _pace(v, per), pick=min, ok=lambda s: (s.get("Distancia_km") or 0) >= min_km)
        if sport == "gym":
            best(sport, tr("Maior volume", "Highest volume"), lambda s: s.get("Volume_kg"),
                 lambda v: _dec(v, 0, "kg"))
    body = ["# " + tr("Recordes", "Records"), "",
            tr("| Desporto | Marca | Valor | Sessão |", "| Sport | Record | Value | Session |"), "|---|---|---|---|"]
    body += [f"| {_sport(sp)} | {lab} | {val} | {_tlink(s['rel'], s['Data'].isoformat())} |"
             for sp, lab, val, s in rows]
    ex_best: dict = {}
    for s in ss:
        for st in s.get("sets") or []:
            load, reps = _best_set([st])
            cur = ex_best.get(st["name"])
            if cur is None or (load, reps) > cur[0]:
                ex_best[st["name"]] = ((load, reps), s)
    if ex_best:
        body += ["", "## " + tr("Exercícios (melhor série)", "Exercises (best set)"), "",
                 tr("| Exercício | Carga | Reps | Sessão |", "| Exercise | Load | Reps | Session |"), "|---|---|---|---|"]
        for name in sorted(ex_best, key=str.lower):
            (load, reps), s = ex_best[name]
            body.append(f"| {_tlink(f'{PASTA}/Exercícios/{_safe_name(name)}', name)} | "
                        f"{_dec(load, 1, 'kg') if load else '—'} | {reps} | {_tlink(s['rel'], s['Data'].isoformat())} |")
    props = {"tipo": "perennia", "perennia_tipo": "recordes", "perennia_id": "recordes"}
    return _frontmatter(props) + "\n".join(body) + "\n"


def health_notes(db: Database, months: set[str] | None, supplements: bool) -> dict[str, str]:
    """{AAAA-MM: nota} do diário de saúde (métricas do dia, tensão arterial, medições)."""
    from . import health
    have = _tables(db)
    try:
        mets = {m["id"]: m for m in health.metrics(db, include_inactive=True)}
    except Exception:
        mets = {}

    def is_supp(m: dict) -> bool:
        return "supplement" in (m.get("key") or "") or "suplement" in (m.get("key") or "")
    days: dict = defaultdict(lambda: {"vals": [], "bp": [], "body": [], "note": ""})
    if "daily_values" in have:
        for r in _rows(db, "SELECT * FROM daily_values ORDER BY day"):
            m = mets.get(r["metric_id"])
            if not m or (not supplements and is_supp(m)):
                continue
            val = r["num"] if r["txt"] is None else r["txt"]
            if val is None or val == "":
                continue
            days[r["day"]]["vals"].append((m, val, r.get("notes")))
    if "bp_readings" in have:
        for r in _rows(db, "SELECT * FROM bp_readings ORDER BY day, at"):
            days[r["day"]]["bp"].append(r)
    if "body_sessions" in have:
        for r in _rows(db, "SELECT * FROM body_sessions ORDER BY day, at"):
            days[r["day"]]["body"].append(r)
    if "day_notes" in have:
        for r in _rows(db, "SELECT * FROM day_notes"):
            if r.get("text"):
                days[r["day"]]["note"] = r["text"]
    by_month: dict = defaultdict(list)
    for d in sorted(days):
        if len(d) >= 7 and (months is None or d[:7] in months):
            by_month[d[:7]].append(d)
    out = {}
    for mk, ds in by_month.items():
        d0 = date.fromisoformat(mk + "-01")
        props = {"tipo": "perennia", "perennia_tipo": "saude", "perennia_id": f"saude:{mk}", "mes": mk,
                 "dias_com_registo": len(ds)}
        weights = [b["weight_kg"] for d in ds for b in days[d]["body"] if b.get("weight_kg")]
        if weights:
            props["peso_medio_kg"] = round(sum(weights) / len(weights), 1)
        body = [f"# {tr('Saúde', 'Health')} · {_month_name(d0)} {d0.year}", "",
                _link(f"{PASTA}/Meses/{mk}", tr("Treino do mês", "Training this month"))]
        for d in ds:
            x = days[d]
            body += ["", f"## {_day_text(date.fromisoformat(d))}"]
            groups: dict = defaultdict(list)
            for m, val, notes in x["vals"]:
                try:
                    txt = health.fmt(m, val)
                except Exception:
                    txt = str(val)
                groups[m.get("grp") or "other"].append(f"{m['name']}: {txt}" + (f" ({notes})" if notes else ""))
            for g, items in groups.items():
                gname = tr(*health.GROUP_NAMES.get(g, ("Outras", "Other")))
                body.append(f"- **{gname}:** " + " · ".join(items))
            for b in x["bp"]:
                body.append(tr("- **Tensão arterial**{p}: {s}/{d} mmHg, pulso {pu}",
                               "- **Blood pressure**{p}: {s}/{d} mmHg, pulse {pu}",
                               p=f" ({b['period']})" if b.get("period") else "", s=_dec(b["sys"], 0),
                               d=_dec(b["dia"], 0), pu=_dec(b.get("pulse"), 0)))
            for b in x["body"]:
                if b.get("weight_kg"):
                    body.append(tr("- **Peso:** {w}", "- **Weight:** {w}", w=_dec(b["weight_kg"], 1, "kg")))
            if x["note"]:
                body.append("- **" + tr("Nota do dia", "Day note") + ":** " + str(x["note"]).strip().replace("\n", " "))
        out[mk] = _frontmatter(props) + "\n".join(body) + "\n"
    return out


def lab_notes(db: Database) -> dict[str, str]:
    from . import health
    out = {}
    for rep in _rows(db, "SELECT * FROM lab_reports ORDER BY done_on"):
        res = _rows(db, "SELECT * FROM lab_results WHERE report_id = ? ORDER BY sort, id", (rep["id"],))
        name = _safe_name(f"{rep['done_on']} {rep.get('lab') or ''}".strip())
        props = {"tipo": "perennia", "perennia_tipo": "analises", "perennia_id": f"analises:{rep['id']}",
                 "data": rep["done_on"], "laboratorio": rep.get("lab") or None, "resultados": len(res)}
        body = [f"# {tr('Análises', 'Lab tests')} · {rep['done_on']}" + (f" · {rep['lab']}" if rep.get("lab") else ""),
                "", tr("| Marcador | Valor | Unidade | Referência | |", "| Marker | Value | Unit | Reference | |"),
                "|---|---|---|---|---|"]
        for r in res:
            val = r.get("value_text") or (_dec(r["value"], 2).rstrip("0").rstrip(",") if r.get("value") is not None else "—")
            ref = f"{_dec(r['ref_low'], 2) if r.get('ref_low') is not None else ''}–" \
                  f"{_dec(r['ref_high'], 2) if r.get('ref_high') is not None else ''}"
            try:
                flag = health.flag(r)
            except Exception:
                flag = ""
            body.append(f"| {r['marker']} | {val} | {r.get('unit') or ''} | {ref if ref != '–' else ''} | {flag} |")
        for k, label in (("notes", tr("Notas", "Notes")), ("doctor_feedback", tr("Comentário do médico", "Doctor's comment"))):
            if rep.get(k):
                body += ["", f"**{label}:** {str(rep[k]).strip()}"]
        out[name] = _frontmatter(props) + "\n".join(body) + "\n"
    return out


def readme_note(ss: list[dict], with_health: bool) -> str:
    months = sorted({f"{s['Data']:%Y-%m}" for s in ss}, reverse=True)[:12]
    body = [
        "# Perennia", "",
        tr("Esta pasta é escrita pela Perennia (a app de treino). As notas são geradas e reescritas a "
           "cada exportação: escreve as tuas notas noutras pastas e liga-as com [[…]].",
           "This folder is written by Perennia (the training app). The notes are generated and "
           "rewritten on every export: write your own notes in other folders and link them with [[…]]."),
        "", "## " + tr("Últimos meses", "Recent months"), ""]
    body += [f"- {_link(f'{PASTA}/Meses/{m}', m)}" for m in months] or [tr("Ainda sem sessões.", "No sessions yet.")]
    body += ["", "- " + _link(f"{PASTA}/Recordes", tr("Recordes", "Records")), "",
             "## " + tr("Pastas", "Folders"), "",
             tr("- `Sessões/AAAA/` — uma nota por sessão (o dia, a hora e o desporto no nome).",
                "- `Sessões/YYYY/` — one note per session (day, time and sport in the name)."),
             tr("- `Semanas/` e `Meses/` — os totais por desporto, a comparação com o período anterior e as sessões.",
                "- `Semanas/` and `Meses/` — totals by sport, the comparison with the previous period and the sessions."),
             tr("- `Exercícios/` — cada exercício do ginásio que fizeste: a evolução e as sessões.",
                "- `Exercícios/` — each gym exercise you did: progress and sessions."),
             tr("- `Anexos/fit/AAAA/` — o .fit original de cada sessão (para o Obsidian mostrar estes ficheiros, liga "
                "«Detetar todas as extensões de ficheiro» em Definições → Ficheiros e ligações).",
                "- `Anexos/fit/YYYY/` — each session's original .fit (to see these files in Obsidian, turn on "
                "«Detect all file extensions» in Settings → Files and links).")]
    if with_health:
        body.append(tr("- `Saúde/` — o diário de saúde por mês (e as análises, se as exportares).",
                       "- `Saúde/` — the health log by month (and lab tests, if you export them)."))
    body += ["", "## " + tr("Propriedades das sessões", "Session properties"), "",
             tr("| Propriedade | O que é | Unidade |", "| Property | Meaning | Unit |"), "|---|---|---|"]
    for k, pt, en, u in (
            ("perennia_id", "a chave da sessão na Perennia (tipo:id)", "the session key in Perennia (kind:id)", ""),
            ("data, hora", "quando começou (hora local)", "when it started (local time)", ""),
            ("modalidade, desporto", "o desporto (em português e a chave)", "the sport (name and key)", ""),
            ("fonte", "Perennia, ou de onde foi importada (Garmin, TrainingPeaks…)", "Perennia, or where it was imported from", ""),
            ("duracao_min, tempo_total_min", "tempo em movimento, tempo total", "moving time, total time", "min"),
            ("distancia_km, subida_m", "distância, subida acumulada", "distance, total ascent", "km, m"),
            ("carga, if", "carga na escala TSS, intensidade (IF)", "load on the TSS scale, intensity (IF)", ""),
            ("fc_media, fc_max", "frequência cardíaca", "heart rate", "bpm"),
            ("potencia_media, potencia_norm, potencia_max", "potência média, normalizada, máxima", "average, normalised, max power", "W"),
            ("cadencia_media", "cadência (ciclismo: rpm; remo: voltas por minuto)", "cadence (cycling: rpm; rowing: strokes per minute)", ""),
            ("ritmo_medio_s, ritmo_medio", "ritmo médio (corrida /km, natação /100 m, remo /500 m)", "average pace (run /km, swim /100 m, row /500 m)", "s"),
            ("calorias", "energia gasta", "energy", "kcal"),
            ("series, repeticoes, volume_kg, rpe_medio", "ginásio: séries, repetições, volume, RPE médio", "gym: sets, reps, volume, average RPE", "kg"),
            ("rpe, dor, sensacao, objetivo_cumprido", "o teu feedback: RPE 1–10, dores 0–10, sensação 1–5, objetivo yes/partial/no", "your feedback: RPE 1–10, pain 0–10, feeling 1–5, goal yes/partial/no", ""),
            ("semana, mes", "a semana ISO (AAAA-Www) e o mês (AAAA-MM)", "ISO week and month", ""),
            ("fit", "o caminho do .fit no cofre", "the path of the .fit in the vault", "")):
        body.append(f"| `{k}` | {tr(pt, en)} | {u} |")
    body += ["", tr("As semanas e os meses têm `sessoes`, `horas`, `distancia_km`, `carga` e os mesmos totais por "
                    "desporto (`cycling_horas`, `running_km`…). Dá para fazer tabelas no Obsidian (Bases) com estas "
                    "propriedades.",
                    "Weeks and months have `sessoes`, `horas`, `distancia_km`, `carga` and the same totals by sport "
                    "(`cycling_horas`, `running_km`…). You can build tables in Obsidian (Bases) with these properties."),
             "", tr("Nada que venha do Strava é exportado (o acordo da API do Strava não deixa usar os dados dele com IA).",
                    "Nothing from Strava is exported (the Strava API agreement forbids using its data with AI).")]
    props = {"tipo": "perennia", "perennia_tipo": "leia-me", "perennia_id": "leia-me"}
    return _frontmatter(props) + "\n".join(body) + "\n"


# =========================================================================== escrever


class _Writer:
    def __init__(self, root: Path, manifest: dict):
        self.root = root.resolve()
        self.old = dict(manifest.get("files", {}))
        self.files: dict[str, str] = dict(self.old)
        self.written = self.same = self.fits = 0
        self.produced: set[str] = set()

    def _target(self, rel: str) -> Path:
        p = (self.root / rel).resolve()
        base = (self.root / PASTA).resolve()
        if p != base and base not in p.parents:
            raise VaultError(f"fora da pasta {PASTA}: {rel}")
        return p

    def note(self, rel: str, text: str) -> None:
        rel = rel + ".md"
        self.produced.add(rel)
        p = self._target(rel)
        data = text.encode("utf-8")
        h = hashlib.sha1(data).hexdigest()[:16]
        if p.exists() and p.read_bytes() == data:
            self.same += 1
            self.files[rel] = h
            return
        _atomic(p, data)
        self.files[rel] = h
        self.written += 1

    def fit(self, rel: str, src: Path) -> bool:
        self.produced.add(rel)
        p = self._target(rel)
        try:
            size = src.stat().st_size
        except OSError:
            return False
        if p.exists() and p.stat().st_size == size:
            self.files[rel] = f"size:{size}"
            return True
        p.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=p.parent, prefix=".perennia-", suffix=".tmp")
        os.close(fd)
        try:
            shutil.copyfile(src, tmp)
            os.replace(tmp, p)
        finally:
            if os.path.exists(tmp):
                os.unlink(tmp)
        self.files[rel] = f"size:{size}"
        self.fits += 1
        return True

    def cleanup(self) -> int:
        """Tira o que a exportação escreveu antes e já não existe, se ninguém lhe mexeu."""
        removed = 0
        for rel, h in list(self.old.items()):
            if rel in self.produced:
                continue
            p = self._target(rel)
            self.files.pop(rel, None)
            if not p.exists():
                continue
            if h.startswith("size:"):
                same = p.stat().st_size == int(h[5:])
            else:
                same = hashlib.sha1(p.read_bytes()).hexdigest()[:16] == h
            if same:
                p.unlink()
                removed += 1
        return removed


def _atomic(p: Path, data: bytes) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=p.parent, prefix=".perennia-", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        os.replace(tmp, p)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def export(db: Database, *, full: bool = True, today: date | None = None,
           data_dir: Path | str | None = None, root: Path | None = None) -> dict:
    """Exporta para `<cofre>/Perennia/`. `full=False`: só o período recente (depois de uma
    atividade). Devolve um resumo: {pasta, escritas, iguais, fit, apagadas, sessoes}."""
    root = root or vault_dir(db)
    if root is None:
        raise VaultError(tr("Escolhe a pasta do cofre em Definições → Avançado → Cofre do Obsidian "
                            "(a pasta tem de existir).",
                            "Choose the vault folder in Settings → Advanced → Obsidian vault (the "
                            "folder must exist)."))
    data_dir = Path(data_dir) if data_dir else db.path.parent
    today = today or date.today()
    since = None if full else today - timedelta(days=RECENT_DAYS)
    with_fit = bool(options.get(db, "vault_fit"))
    with_health = bool(options.get(db, "vault_health"))
    with_supp = bool(options.get(db, "vault_supplements"))
    with_labs = bool(options.get(db, "vault_labs"))
    manifest = db.get(MANIFEST_KEY, {}) or {}
    if manifest.get("root") != str(root.resolve()):
        manifest = {}                         # outro cofre: não se apaga nada do anterior
    w = _Writer(root, manifest)
    ss = sessions(db)
    _assign_paths(ss)
    recent = [s for s in ss if since is None or s["Data"] >= since]
    for s in recent:
        src = _fit_source(s, data_dir) if with_fit else None
        s["fit_copied"] = bool(src) and w.fit(s["fit_rel"], src)
    for s in ss:                              # as antigas também levam a ligação ao .fit
        if "fit_copied" not in s:
            s["fit_copied"] = with_fit and s["fit_rel"] in w.files
    for s in recent:
        w.note(s["rel"], session_note(s, with_fit))
    weeks: dict = defaultdict(list)
    months: dict = defaultdict(list)
    for s in ss:
        weeks[_week_key(s["Data"])].append(s)
        months[f"{s['Data']:%Y-%m}"].append(s)
    for key, items in weeks.items():
        d0 = items[0]["Data"] - timedelta(days=items[0]["Data"].weekday())
        if since is not None and d0 + timedelta(days=6) < since:
            continue
        prev = weeks.get(_week_key(d0 - timedelta(days=7)), [])
        w.note(f"{PASTA}/Semanas/{key}", week_note(key, d0, items, prev))
    health_months = set()
    if with_health:
        hm = None if since is None else {f"{since:%Y-%m}", f"{today:%Y-%m}"}
        for mk, text in health_notes(db, hm, with_supp).items():
            w.note(f"{PASTA}/Saúde/{mk}", text)
            health_months.add(mk)
        health_months |= {r.rsplit("/", 1)[-1][:-3] for r in w.files if r.startswith(f"{PASTA}/Saúde/")
                          and r.count("/") == 2}
        if with_labs:
            for name, text in lab_notes(db).items():
                w.note(f"{PASTA}/Saúde/Análises/{name}", text)
    for key, items in months.items():
        d0 = date.fromisoformat(key + "-01")
        if since is not None and (d0.replace(day=28) + timedelta(days=4)).replace(day=1) <= since:
            continue
        prev_key = f"{(d0 - timedelta(days=1)):%Y-%m}"
        w.note(f"{PASTA}/Meses/{key}", month_note(key, d0, items, months.get(prev_key, []),
                                                  key in health_months))
    for name, text in exercise_notes(db, ss).items():
        w.note(f"{PASTA}/Exercícios/{name}", text)
    w.note(f"{PASTA}/Recordes", records_note(ss))
    w.note(f"{PASTA}/Leia-me", readme_note(ss, with_health))
    removed = w.cleanup() if full else 0
    db.set(MANIFEST_KEY, {"root": str(root.resolve()), "files": w.files})
    res = {"pasta": str(root / PASTA), "escritas": w.written, "iguais": w.same, "fit": w.fits,
           "apagadas": removed, "sessoes": len(ss if full else recent), "completa": full,
           "quando": now_iso()}
    db.set(LAST_KEY, res)
    return res


def after_activity(db) -> dict | None:
    """Depois de uma atividade: exporta o período recente, se estiver ligado. Nunca falha."""
    try:
        if not options.get(db, "vault_auto") or vault_dir(db) is None:
            return None
        return export(db, full=False)
    except Exception as e:                      # a exportação nunca impede gravar uma sessão
        try:
            db.set(LAST_KEY, {"erro": str(e)[:300], "quando": now_iso()})
        except Exception:
            pass
        return None


def summary_text(res: dict) -> str:
    return tr("{e} notas escritas, {i} iguais, {f} .fit copiados, {a} apagadas · {p}",
              "{e} notes written, {i} unchanged, {f} .fit copied, {a} removed · {p}",
              e=res["escritas"], i=res["iguais"], f=res["fit"], a=res["apagadas"], p=res["pasta"])


def cli_export(db: Database, data_dir: Path) -> int:
    try:
        res = export(db, full=True, data_dir=data_dir)
    except VaultError as e:
        print(f"Erro: {e}")
        return 2
    print(summary_text(res))
    return 0


def _is_date(v: Any) -> bool:            # (para os testes)
    return isinstance(v, (date, datetime))
