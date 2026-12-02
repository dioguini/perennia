"""Duplicar um treino da Lista de treinos (ronda 41), de qualquer desporto.

A cópia fica na lista com o nome «<nome> (cópia)» e leva tudo o que o treino tem: os passos ou
blocos, a definição (ERG/manual…), o objetivo e as notas do treinador, o tipo de treino e as
tags. As sessões feitas com o original continuam ligadas ao original.

As chaves são as da lista (`(tipo, id)`, ver `perennia.ui.app.DELETE_KINDS`):
`workout` (ciclismo), `row_workout`, `endurance_workout` (corrida e natação), `gym_workout`
e `lap_plan` (Conditioning).
"""
from __future__ import annotations

from .i18n import tr

# as tabelas «à volta» de um treino, com a coluna workout_id: copiam-se linha a linha
EXTRA_TABLES = ("workout_tags", "workout_types", "workout_goals", "workout_meta")
NAME_TABLES = {"workout": "workouts", "row_workout": "row_workouts",
               "endurance_workout": "endurance_workouts", "gym_workout": "strength_workouts",
               "lap_plan": "lap_plans"}


def copy_name(name: str) -> str:
    return tr("{n} (cópia)", "{n} (copy)", n=(name or "").strip() or tr("Treino", "Workout"))


def _name(db, kind: str, wid: str) -> str:
    r = db.conn.execute(f"SELECT name FROM {NAME_TABLES[kind]} WHERE id = ?", (wid,)).fetchone()
    return r["name"] if r is not None else ""


def _copy_rows(db, src: str, dst: str) -> None:
    """O objetivo, as notas, as tags, o tipo e a definição do treino, para a cópia."""
    have = {r[0] for r in db.conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    for table in EXTRA_TABLES:
        if table not in have:
            continue
        cols = [r["name"] for r in db.conn.execute(f"PRAGMA table_info({table})")]
        if "workout_id" not in cols:
            continue
        sel = ", ".join("?" if c == "workout_id" else c for c in cols)
        db.conn.execute(f"INSERT OR REPLACE INTO {table} ({', '.join(cols)})"
                        f" SELECT {sel} FROM {table} WHERE workout_id = ?", (dst, str(src)))
    db.conn.commit()


def duplicate(db, kind: str, wid: str) -> str | None:
    """Duplica o treino; devolve o id da cópia (None se o original já não existe)."""
    from . import session_workouts as sw
    if kind not in NAME_TABLES:
        return None
    name = _name(db, kind, wid)
    new: str | None = None
    if kind == "workout":
        new = sw.copy_workout(db, "cycling", wid, sw.ACTIVE)
    elif kind == "row_workout":
        new = sw.copy_workout(db, "rowing", wid, sw.ACTIVE)
    elif kind == "endurance_workout":
        r = db.conn.execute("SELECT sport FROM endurance_workouts WHERE id = ?",
                            (wid,)).fetchone()
        if r is None:
            return None
        new = sw.copy_workout(db, r["sport"] or "running", wid, sw.ACTIVE)
    elif kind == "gym_workout":
        from . import strength as st
        from . import strength_builder as sb
        w = st.workout(db, wid)
        if w is None:
            return None
        struct = sb.load(db, wid)
        try:
            new = sb.save(db, None, copy_name(name), struct, w.get("modality") or "strength")
        except ValueError:                  # sem exercícios: copia o treino vazio à mesma
            from . import gym
            new = gym.save_plan(db, None, copy_name(name), w.get("description"), [],
                                w.get("modality") or "strength")
    elif kind == "lap_plan":
        from . import laps_session as ls
        p = ls.plan(db, wid)
        if p is None:
            return None
        new = ls.save_plan(db, None, copy_name(name), p.get("mode") or "conditioning",
                           p["items"])
    if new is None:
        return None
    new = str(new)
    _copy_rows(db, wid, new)
    db.conn.execute(f"UPDATE {NAME_TABLES[kind]} SET name = ? WHERE id = ?",
                    (copy_name(name), new))
    db.conn.commit()
    return new
