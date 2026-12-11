"""As séries do dia (ronda 48): o que o GarminDB guarda com hora, para o gráfico do dia.

- **sono** — as fases (`sleep.db` → `sleep_events`: profundo, leve, REM, acordado), cada uma com a
  hora a que começa e quanto dura;
- **stress** — o stress de 0 a 100, a cada poucos minutos (`garmin.db` → `stress`; os valores
  negativos, «sem dados» ou «em atividade», ficam de fora);
- **FC** — a frequência cardíaca ao longo do dia (`garmin_monitoring.db` → `monitoring_hr`);
- **HRV** — a HRV durante a noite (`hrv.db` → `hrv_value`).

A Body Battery **não** tem série: o GarminDB só guarda a máxima, a mínima e a carregada de cada
dia (já na Saúde). Tudo fica na tabela `intraday`, uma linha por (série, hora); importar outra vez
atualiza em vez de duplicar. Guardam-se só os últimos `garmin_intraday_days` dias (0 = todos).
"""
from __future__ import annotations

import re
import sqlite3
from datetime import date, datetime, timedelta
from pathlib import Path

from .db import Database

SLEEP, STRESS, HR, HRV = "sleep", "stress", "hr", "hrv"
KINDS = (SLEEP, STRESS, HR, HRV)
# as fases do sono, de cima (acordado) para baixo (profundo), como no Garmin Connect
STAGES = ("awake", "rem", "light", "deep")
# os dados do GarminDB que trazem cada série
STAT_OF = {SLEEP: "sleep", STRESS: "monitoring", HR: "monitoring", HRV: "hrv"}
# (série, base, tabela, coluna da hora, coluna do valor)
SOURCES = ((SLEEP, "sleep.db", "sleep_events", "timestamp", "event"),
           (STRESS, "garmin.db", "stress", "timestamp", "stress"),
           (HR, "garmin_monitoring.db", "monitoring_hr", "timestamp", "heart_rate"),
           (HRV, "hrv.db", "hrv_value", "timestamp", "hrv_value"))
# (ronda 50) onde mais procurar cada série: o GarminDB 3 guardava o sono, o stress e a HRV na
# `garmin.db`; o 4 separa-os. Lê-se a primeira base que tenha a tabela com as colunas.
FILES = {SLEEP: ("sleep.db", "garmin.db"), STRESS: ("garmin.db", "garmin_monitoring.db"),
         HR: ("garmin_monitoring.db", "garmin.db"), HRV: ("hrv.db", "garmin.db")}
LOG_KEY = "intraday_import_log"



def ensure(db: Database) -> None:
    if getattr(db, "_intraday_ok", None) is db.conn:
        return
    db.conn.executescript("""
        CREATE TABLE IF NOT EXISTS intraday (
            kind TEXT NOT NULL,
            ts TEXT NOT NULL,
            value REAL,
            stage TEXT,
            dur_s REAL,
            source TEXT NOT NULL DEFAULT 'garmin',
            PRIMARY KEY (kind, ts)
        );
        CREATE INDEX IF NOT EXISTS ix_intraday_ts ON intraday(ts);
    """)
    db.conn.commit()
    try:
        db._intraday_ok = db.conn
    except AttributeError:
        pass


def _ts(raw) -> str | None:
    """«2026-11-20 23:31:00.000000» (ou com T) → «2026-11-20 23:31:00»."""
    text = str(raw or "").replace("T", " ")[:19]
    try:
        datetime.strptime(text, "%Y-%m-%d %H:%M:%S")
    except ValueError:
        try:
            datetime.strptime(text[:16], "%Y-%m-%d %H:%M")
            text = text[:16] + ":00"
        except ValueError:
            return None
    return text


def _seconds(raw) -> float | None:
    """A duração do GarminDB («01:23:00.000000») em segundos."""
    m = re.match(r"(\d+):(\d+):(\d+(?:\.\d+)?)", str(raw or ""))
    if not m:
        return None
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))


def stage_of(raw) -> str | None:
    """O nome da fase no GarminDB («deep_sleep», «SleepActivityLevel.rem_sleep», «awake»…) →
    deep / light / rem / awake (outra coisa fica de fora)."""
    text = str(raw or "").lower().rsplit(".", 1)[-1]
    for st in STAGES:
        if text.startswith(st):
            return st
    return None


def cutoff(db: Database) -> str | None:
    """O dia mais antigo que se guarda (opção `garmin_intraday_days`; 0 = sem limite)."""
    from . import options
    days = int(options.get(db, "garmin_intraday_days"))
    return (date.today() - timedelta(days=days)).isoformat() if days > 0 else None


def _open_source(folder: Path, kind: str, table: str, tcol: str, vcol: str):
    """(ligação, base, colunas) da primeira base com a tabela e as colunas, ou (None, motivo,
    set())."""
    tried = []
    for fname in FILES.get(kind, ()):
        path = folder / fname
        if not path.exists():
            tried.append(f"{fname}: não existe")
            continue
        try:
            src = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
            cols = {r[1] for r in src.execute(f"PRAGMA table_info({table})")}
        except sqlite3.Error as e:
            tried.append(f"{fname}: {e}")
            continue
        if tcol in cols and vcol in cols:
            return src, fname, cols
        src.close()
        tried.append(f"{fname}: sem a tabela {table}" if not cols else
                     f"{fname}: {table} sem as colunas {tcol}/{vcol}")
    return None, "; ".join(tried) or "sem bases", set()


def import_garmindb(db: Database, folder: str | Path, since: str | None = None,
                    until: str | None = None, stats: list | tuple | None = None) -> dict:
    """Lê as séries do GarminDB (as dos `stats` escolhidos) para a tabela `intraday`.
    Devolve {série: quantas linhas}. Uma base ou tabela que não exista fica de fora.
    (Ronda 50) Fica um registo do que se fez (`LOG_KEY`): que base se leu, quantas linhas,
    quantas ficaram, as horas da primeira e da última — e porquê, quando nada entrou."""
    from datetime import datetime as _dt
    ensure(db)
    folder = Path(folder)
    low = cutoff(db)
    if low and (since is None or since < low):
        since = low
    out: dict[str, int] = {}
    log: dict = {"at": _dt.now().isoformat(timespec="seconds"), "folder": str(folder),
                 "since": since, "until": until, "stats": list(stats) if stats else None,
                 "kinds": {}}
    for kind, _fname, table, tcol, vcol in SOURCES:
        entry: dict = {"stat": STAT_OF[kind], "table": table}
        log["kinds"][kind] = entry
        if stats is not None and STAT_OF[kind] not in stats:
            entry["why"] = f"«{STAT_OF[kind]}» não estava escolhido na sincronização"
            continue
        src, fname, cols = _open_source(folder, kind, table, tcol, vcol)
        if src is None:
            entry["why"] = fname
            continue
        entry["file"] = fname
        read = 0
        rows = []
        try:
            extra = ", duration" if kind == SLEEP and "duration" in cols else ""
            sql = f"SELECT {tcol}, {vcol}{extra} FROM {table}"
            where, args = [], []
            if since:
                where.append(f"{tcol} >= ?")
                args.append(since)
            if until:
                where.append(f"substr({tcol}, 1, 10) <= ?")
                args.append(until)
            if where:
                sql += " WHERE " + " AND ".join(where)
            for r in src.execute(sql, args):
                read += 1
                ts = _ts(r[0])
                if ts is None:
                    continue
                if kind == SLEEP:
                    st = stage_of(r[1])
                    dur = _seconds(r[2]) if extra else None
                    if st is None or not dur:
                        continue
                    rows.append((kind, ts, None, st, dur))
                else:
                    try:
                        v = float(r[1])
                    except (TypeError, ValueError):
                        continue
                    if v < 0 or (kind != STRESS and v == 0):
                        continue           # stress < 0: sem dados ou em atividade
                    rows.append((kind, ts, v, None, None))
        except sqlite3.Error as e:
            entry["why"] = f"{fname}: {e}"
            continue
        finally:
            src.close()
        db.conn.executemany(
            "INSERT INTO intraday(kind, ts, value, stage, dur_s, source) VALUES (?,?,?,?,?,"
            "'garmin') ON CONFLICT(kind, ts) DO UPDATE SET value=excluded.value,"
            " stage=excluded.stage, dur_s=excluded.dur_s, source=excluded.source", rows)
        out[kind] = len(rows)
        entry.update(read=read, kept=len(rows))
        if rows:
            entry.update(first=min(r[1] for r in rows), last=max(r[1] for r in rows))
        elif not read:
            entry["why"] = (f"{fname}: a tabela {table} não tem linhas"
                            + (f" desde {since}" if since else ""))
        else:
            entry["why"] = f"{fname}: {read} linhas lidas, nenhuma válida (sem hora ou valor)"
    if low:
        db.conn.execute("DELETE FROM intraday WHERE ts < ?", (low,))
    db.conn.commit()
    try:
        db.set(LOG_KEY, log)
    except Exception:
        pass
    return out


def diagnose(db: Database, day: date, folder: str | Path | None = None) -> list[dict]:
    """(Ronda 50) Porque é que o gráfico do dia está (ou não) vazio: por série, o que está na
    Perennia para esta janela e no total, o que a última importação fez e o que há nas bases
    do GarminDB. [{"kind", "ok", "lines": [texto…]}] + uma entrada «geral» no início."""
    ensure(db)
    start, end = window(db, day)
    log = {}
    try:
        log = db.get(LOG_KEY, None) or {}
    except Exception:
        pass
    if folder is None:
        try:
            from . import garmin_sync as gs
            folder = gs.db_dir(db)
        except Exception:
            folder = None
    general = [f"janela do gráfico: {_fmt(start)} → {_fmt(end)}",
               f"pasta das bases do GarminDB: {folder or '—'}",
               ("última importação das séries: " + str(log.get("at")) if log.get("at") else
                "importação das séries: ainda não houve (sincroniza o GarminDB com "
                "«monitoring», «sleep» e «hrv»)")]
    from . import options
    if not options.get(db, "garmin_intraday"):
        general.append("opção garmin_intraday: desligada — as séries não se importam "
                       "(Definições → Avançado)")
    low = cutoff(db)
    if low:
        general.append(f"dias guardados: desde {low} (opção garmin_intraday_days)")
        if day.isoformat() < low:
            general.append("este dia: é mais antigo — as séries dele já não se guardam")
    out = [{"kind": "general", "ok": bool(log.get("at")), "lines": general}]
    names = {SLEEP: "Sono (fases)", STRESS: "Stress", HR: "FC", HRV: "HRV"}
    for kind, _f, table, tcol, vcol in SOURCES:
        lines = []
        n_win = db.conn.execute(
            "SELECT COUNT(*) FROM intraday WHERE kind = ? AND ts >= ? AND ts < ?",
            (kind, _fmt(start - timedelta(hours=12) if kind == SLEEP else start),
             _fmt(end))).fetchone()[0]
        tot = db.conn.execute("SELECT COUNT(*), MIN(ts), MAX(ts) FROM intraday WHERE kind = ?",
                              (kind,)).fetchone()
        lines.append(f"na Perennia: {n_win} pontos nesta janela · {tot[0]} no total"
                     + (f" ({tot[1][:10]} → {tot[2][:10]})" if tot[0] else ""))
        e = (log.get("kinds") or {}).get(kind) or {}
        if e:
            if e.get("file"):
                lines.append(f"última importação: {e['file']} → {e.get('read', 0)} lidas, "
                             f"{e.get('kept', 0)} guardadas"
                             + (f" ({str(e['first'])[:10]} → {str(e['last'])[:10]})"
                                if e.get("first") else ""))
            if e.get("why"):
                lines.append("motivo: " + str(e["why"]))
        if folder is not None:
            src, fname, _cols = _open_source(Path(folder), kind, table, tcol, vcol)
            if src is None:
                lines.append("no GarminDB: " + fname)
            else:
                try:
                    n, a, b = src.execute(f"SELECT COUNT(*), MIN({tcol}), MAX({tcol}) "
                                          f"FROM {table}").fetchone()
                    lines.append(f"no GarminDB ({fname}): {n} linhas"
                                 + (f" ({str(a)[:10]} → {str(b)[:10]})" if n else ""))
                except sqlite3.Error as err:
                    lines.append(f"no GarminDB ({fname}): {err}")
                finally:
                    src.close()
        out.append({"kind": kind, "name": names[kind], "ok": n_win > 0, "lines": lines})
    return out


def diagnose_text(db: Database, day: date, folder: str | Path | None = None) -> str:
    """O relatório do diagnóstico em texto (para guardar num ficheiro)."""
    parts = [f"Perennia · diagnóstico do gráfico do dia {day.isoformat()}", ""]
    for d in diagnose(db, day, folder):
        parts.append(("[ok] " if d["ok"] else "[--] ") + d.get("name", "Geral"))
        parts += ["    " + x for x in d["lines"]]
        parts.append("")
    return "\n".join(parts)


def window(db: Database, day: date) -> tuple[datetime, datetime]:
    """A janela do gráfico do dia (24 h). Começa à hora `day_chart_start_h`: até às 11 h, no
    próprio dia (00 h = o dia de calendário); das 12 h em diante, na véspera — 18 h mostra das
    18 h da véspera às 18 h do dia, com a noite inteira."""
    from . import options
    h = int(options.get(db, "day_chart_start_h"))
    start = datetime(day.year, day.month, day.day, h)
    if h >= 12:
        start -= timedelta(days=1)
    return start, start + timedelta(hours=24)


def _fmt(d: datetime) -> str:
    return d.strftime("%Y-%m-%d %H:%M:%S")


def day_data(db: Database, day: date) -> dict:
    """O que o gráfico do dia desenha, em minutos desde o início da janela (0 a 1440):
    `sleep` [(início, fim, fase)], `stress`/`hr`/`hrv` [(minuto, valor)], e `start`."""
    ensure(db)
    start, end = window(db, day)
    span = (end - start).total_seconds() / 60.0
    data: dict = {"start": start, "end": end, SLEEP: [], STRESS: [], HR: [], HRV: []}

    def minute(ts: str) -> float:
        return (datetime.strptime(ts, "%Y-%m-%d %H:%M:%S") - start).total_seconds() / 60.0

    # as fases que começaram antes da janela mas ainda lá chegam (uma fase dura poucas horas)
    for r in db.conn.execute(
            "SELECT ts, stage, dur_s FROM intraday WHERE kind = ? AND ts >= ? AND ts < ? "
            "ORDER BY ts", (SLEEP, _fmt(start - timedelta(hours=12)), _fmt(end))):
        a = minute(r["ts"])
        b = a + float(r["dur_s"] or 0) / 60.0
        if b <= 0 or a >= span:
            continue
        data[SLEEP].append((max(0.0, a), min(span, b), r["stage"]))
    for kind in (STRESS, HR, HRV):
        data[kind] = [(minute(r["ts"]), float(r["value"])) for r in db.conn.execute(
            "SELECT ts, value FROM intraday WHERE kind = ? AND ts >= ? AND ts < ? ORDER BY ts",
            (kind, _fmt(start), _fmt(end)))]
    return data


def buckets(points: list, n: int, span: float = 1440.0) -> list:
    """A média de cada uma das `n` fatias da janela (None onde não há pontos)."""
    if n <= 0:
        return []
    sums = [0.0] * n
    counts = [0] * n
    for m, v in points:
        k = int(m * n / span)
        if 0 <= k < n:
            sums[k] += v
            counts[k] += 1
    return [sums[k] / counts[k] if counts[k] else None for k in range(n)]


def sleep_totals(segments: list) -> dict[str, float]:
    """Minutos em cada fase (o que está dentro da janela)."""
    out = {st: 0.0 for st in STAGES}
    for a, b, st in segments:
        if st in out:
            out[st] += max(0.0, b - a)
    return out


def has_any(db: Database) -> bool:
    ensure(db)
    return db.conn.execute("SELECT 1 FROM intraday LIMIT 1").fetchone() is not None
