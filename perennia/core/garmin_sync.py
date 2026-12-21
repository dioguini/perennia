"""Sincronização para a base da Perennia a partir de uma fonte. Por agora a
fonte é o GarminDB (https://github.com/tcgoetz/GarminDB), que descarrega os
dados do Garmin Connect para bases SQLite locais.

O que o GarminDB permite, e as opções que aqui se montam:

* **Que dados** (`garmindb_cli.py`): `--all` (-A) ou cada um — `--activities`
  (-a), `--monitoring` (-m), `--rhr` (-r), `--hrv`, `--sleep` (-s),
  `--weight` (-w).
* **Que passos**: `--download` (-d, do Garmin Connect), `--copy` (-c, de um
  relógio ligado por USB), `--import` (-i, para as bases do GarminDB),
  `--analyze` (resumos), e o modificador `--overwrite` (-o).
* **Que período**:
    - só o mais recente: `--latest` (-l) — desde o último dia que já está
      na base do GarminDB (nas atividades, as últimas
      `download_latest_activities`);
    - todo o histórico: sem `--latest`, desde as datas de início da
      configuração (`data.<dado>_start_date`; nas atividades, as últimas
      `download_all_activities`);
    - um intervalo: as datas de início e de fim (`data.<dado>_start_date` e
      `data.<dado>_end_date`, no formato MM/DD/AAAA) escrevem-se na
      configuração do GarminDB — com uma cópia `.bak` antes — e corre-se sem
      `--latest`. A Perennia importa só esse intervalo.
* **Manutenção**: `--backup` (-b) e `--rebuild_db`.
* `-f DIR`: a pasta da configuração — a Perennia usa sempre `data/garmin/config`; o que o
  GarminDB descarrega fica em `data/garmin/bases` (`DBs/garmin.db`, …).

**A palavra-passe do Garmin é pedida a cada sincronização e não fica guardada em lado
nenhum** (nem na base de dados, nem na configuração do GarminDB, nem nas cópias `.bak`, nem
na linha de comandos, nem numa variável de ambiente, nem na memória depois de a sincronização
acabar). Enquanto o GarminDB corre, a Perennia põe-na num ficheiro temporário privado (só o
teu utilizador lê) dentro de `data/garmin/config`, aponta a opção `credentials.password_file`
da configuração para ele e, logo que o GarminDB acaba (mesmo que falhe), escreve-o por cima e
apaga-o. Se a configuração tinha uma palavra-passe em claro (escrita à mão, ou de versões
anteriores), ela é retirada do ficheiro e das cópias `.bak` antes de correr. O GarminDB guarda,
ele próprio, o **token** da sessão (`garmin_tokens.json`, não a palavra-passe) na pasta da
configuração, para não ter de pedir o código MFA de cada vez.

Depois de o GarminDB correr, a Perennia lê:
* `garmin.db` → métricas diárias da Saúde (passos, FC em repouso, sono,
  HRV, stress, Body Battery, SpO2, peso…), via `importers.import_garmindb`;
* `garmin_activities.db` → as atividades, para `synced_activities` (aparecem
  no histórico de cada desporto, marcadas «Garmin»).
"""
from __future__ import annotations

import contextlib
import json
import os
import re
import shutil
import sqlite3
import subprocess
import tempfile
import threading
from collections import deque
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Callable

from . import importers
from . import index_hooks
from .db import Database, now_iso
from .i18n import tr

SOURCES = ("garmindb",)

# (chave, opção curta, opção longa)
STATS = (("activities", "-a", "--activities"), ("monitoring", "-m", "--monitoring"),
         ("rhr", "-r", "--rhr"), ("hrv", "--hrv", "--hrv"), ("sleep", "-s", "--sleep"),
         ("weight", "-w", "--weight"))
STAT_KEYS = tuple(k for k, _s, _l in STATS)
# os dados com datas de início e de fim na configuração do GarminDB
DATED = ("weight", "sleep", "rhr", "hrv", "monitoring")
# de que tabela da garmin.db vem cada dado (para a Saúde)
HEALTH_TABLES = {"monitoring": "daily_summary", "sleep": "sleep", "rhr": "resting_hr",
                 "hrv": "hrv", "weight": "weight"}
PERIODS = ("latest", "all", "range")

SYNC_TIMEOUT_S = 0.0          # a opção «garmin_sync_timeout_s» (0 = sem limite; ver options.py)
CONFIG_NAME = "GarminConnectConfig.json"


@dataclass
class Options:
    source: str = "garmindb"
    period: str = "latest"              # latest | all | range
    start: str | None = None            # AAAA-MM-DD (intervalo)
    end: str | None = None
    stats: list = field(default_factory=lambda: list(STAT_KEYS))
    download: bool = True
    copy: bool = False
    import_: bool = True
    analyze: bool = True
    overwrite: bool = False
    write_config: bool = True           # intervalo: escrever as datas na configuração

    def clean(self) -> "Options":
        if self.period not in PERIODS:
            self.period = "latest"
        self.stats = [k for k in STAT_KEYS if k in (self.stats or [])]
        today = date.today()
        if self.period == "range":
            if not self.start:
                self.start = (today - timedelta(days=90)).isoformat()
            if not self.end:
                self.end = today.isoformat()
            if self.end < self.start:
                self.start, self.end = self.end, self.start
        return self


def load_options(db: Database) -> Options:
    return options_from(db.get("sync_garmindb", {}) or {})


def save_options(db: Database, opts: Options) -> None:
    db.set("sync_garmindb", asdict(opts.clean()))


# --------------------------------------------------------------- pastas


def db_dir(db: Database | None = None) -> Path:
    """Onde estão as bases que o GarminDB cria: `data/garmin/bases/DBs`."""
    return importers.garmindb_dir(db)


def config_dir(db: Database | None = None) -> Path:
    """A pasta da configuração do GarminDB: `data/garmin/config` (vai como `-f`)."""
    from . import folders
    return folders.garmin_config_dir()


def config_path(db: Database | None = None) -> Path:
    return config_dir(db) / CONFIG_NAME


def save_config(path: Path, cfg: dict, bases: Path | None = None) -> None:
    """Grava a configuração do GarminDB a apontar para `data/garmin/bases` e **sem
    palavra-passe** (nem em claro, nem num ficheiro, nem no cofre)."""
    from . import folders
    bases = Path(bases) if bases is not None else folders.garmin_bases_dir()
    d = cfg.setdefault("directories", {})
    d["relative_to_home"] = False
    d["base_dir"] = str(Path(bases).resolve())
    cred = cfg.setdefault("credentials", {})
    cred["password"] = ""
    cred["secure_password"] = False
    if not _is_run_file(str(cred.get("password_file") or "")):
        cred["password_file"] = None
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    _private_write(Path(path), json.dumps(cfg, indent=4, ensure_ascii=False))


def read_config(path: Path) -> dict | None:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def garmin_date(iso: str) -> str:
    """AAAA-MM-DD → MM/DD/AAAA (como no exemplo da configuração do GarminDB)."""
    d = date.fromisoformat(iso)
    return f"{d.month:02d}/{d.day:02d}/{d.year}"


def iso_from_garmin(text: str | None) -> str | None:
    m = re.match(r"\s*(\d{1,2})/(\d{1,2})/(\d{4})\s*$", str(text or ""))
    if not m:
        return None
    try:
        return date(int(m.group(3)), int(m.group(1)), int(m.group(2))).isoformat()
    except ValueError:
        return None


def config_dates(cfg: dict | None) -> dict[str, tuple[str | None, str | None]]:
    """{dado: (início, fim)} da configuração, em AAAA-MM-DD."""
    data = (cfg or {}).get("data", {}) or {}
    return {k: (iso_from_garmin(data.get(f"{k}_start_date")),
                iso_from_garmin(data.get(f"{k}_end_date"))) for k in DATED}


def write_range(path: Path, start: str, end: str | None, stats: list[str]) -> Path:
    """Escreve as datas do intervalo na configuração do GarminDB (só as dos
    dados escolhidos), depois de guardar uma cópia em `.bak`. Devolve a cópia."""
    path = Path(path)
    cfg = read_config(path)
    if cfg is None:
        raise FileNotFoundError(f"não encontrei a configuração do GarminDB em {path}")
    backup = _write_backup_copy(path)
    data = cfg.setdefault("data", {})
    for k in DATED:
        if k not in stats:
            continue
        data[f"{k}_start_date"] = garmin_date(start)
        if end:
            data[f"{k}_end_date"] = garmin_date(end)
        else:
            data.pop(f"{k}_end_date", None)
    _private_write(path, json.dumps(cfg, indent=4, ensure_ascii=False))
    return backup


def credentials(path: Path) -> tuple[str, bool]:
    """(utilizador, há configuração?). A palavra-passe nunca está em lado nenhum: é pedida a
    cada sincronização que descarrega do Garmin Connect."""
    cfg = read_config(path)
    cred = (cfg or {}).get("credentials", {}) or {}
    return str(cred.get("user") or ""), cfg is not None


_RUN_PREFIX = "perennia-garmin-"


def _is_run_file(p: str) -> bool:
    return _RUN_PREFIX in p


def _private_write(path: Path, text: str) -> None:
    """Escreve um ficheiro que só o dono lê (0600; no Windows vale a pasta do utilizador)."""
    tmp = path.with_name(path.name + ".tmp")
    fd = os.open(str(tmp), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(text)
    try:
        os.chmod(tmp, 0o600)
    except OSError:
        pass
    os.replace(tmp, path)


def _blank_password(text: str) -> str:
    """Esvazia «password» num texto JSON, mesmo que o ficheiro esteja estragado."""
    return re.sub(r'("password"\s*:\s*)"(?:[^"\\]|\\.)*"', r'\1""', text)


def _write_backup_copy(path: Path) -> Path:
    """A cópia `.bak` da configuração — sempre sem a palavra-passe."""
    backup = path.with_name(path.name + ".bak")
    text = path.read_text(encoding="utf-8")
    _private_write(backup, _blank_password(text))
    return backup


def scrub_config(path: Path) -> str | None:
    """Retira da configuração do GarminDB (e do `.bak`) uma palavra-passe em claro e uma
    referência esquecida a um ficheiro temporário de uma execução que não acabou. Devolve a
    palavra-passe que lá estava, para ser usada nesta sessão."""
    path = Path(path)
    cfg = read_config(path)
    if cfg is None:
        return None
    cred = cfg.get("credentials")
    if not isinstance(cred, dict):
        return None
    found = str(cred.get("password") or "") or None
    changed = False
    if found:
        cred["password"] = ""
        changed = True
    pf = cred.get("password_file")
    if pf and _is_run_file(str(pf)):
        with contextlib.suppress(OSError):
            shutil.rmtree(Path(str(pf)).parent, ignore_errors=True)
        cred["password_file"] = None
        changed = True
    if changed:
        _private_write(path, json.dumps(cfg, indent=4, ensure_ascii=False))
    bak = path.with_name(path.name + ".bak")
    if bak.exists():
        try:
            text = bak.read_text(encoding="utf-8")
            blank = _blank_password(text)
            if blank != text:
                if found is None:
                    m = re.search(r'"password"\s*:\s*"((?:[^"\\]|\\.)+)"', text)
                    if m:
                        with contextlib.suppress(ValueError):
                            found = json.loads('"' + m.group(1) + '"')
                _private_write(bak, blank)
        except OSError:
            pass
    return found


class PasswordMissing(RuntimeError):
    pass


def cleanup_leftovers(db: Database | None = None) -> int:
    """Apaga o que uma sincronização interrompida pode ter deixado (a aplicação fechada, ou
    a ir abaixo, a meio do GarminDB): as pastas temporárias `perennia-garmin-*` com a
    palavra-passe e a referência a elas na configuração. Corre ao abrir a Perennia.
    Devolve quantas pastas apagou."""
    try:
        path = config_path(db)
        scrub_config(path)
        folder = config_dir(db)
    except Exception:
        return 0
    n = 0
    if folder.is_dir():
        for d in folder.iterdir():
            if d.is_dir() and d.name.startswith(_RUN_PREFIX):
                for f in d.iterdir():
                    with contextlib.suppress(OSError):
                        f.write_bytes(b"\0" * max(1, f.stat().st_size))
                shutil.rmtree(d, ignore_errors=True)
                n += 1
    return n


def needs_password(opts: "Options") -> bool:
    """Só descarregar do Garmin Connect precisa da palavra-passe."""
    return bool(opts.download) and importers.garmindb_cli() is not None


@contextlib.contextmanager
def password_for_run(db: Database | None, password: str | None):
    """Durante um `with`, o GarminDB consegue autenticar-se com a palavra-passe que acabaste
    de escrever, sem que ela fique guardada: o GarminDB só a lê de um ficheiro, por isso ela vai
    para um ficheiro temporário privado (só o teu utilizador o lê) dentro de
    `data/garmin/config`, referido por `password_file`, e tudo é apagado no fim — também se o
    GarminDB falhar. A palavra-passe nunca fica na base de dados, na configuração, nas cópias
    `.bak`, na linha de comandos nem na memória da aplicação depois da sincronização."""
    path = config_path(db)
    cfg = read_config(path)
    if cfg is None:
        yield                                  # sem configuração: o GarminDB explica o que falta
        return
    scrub_config(path)                         # uma palavra-passe antiga em claro: fora
    cfg = read_config(path) or cfg
    if not password:
        raise PasswordMissing(tr("Falta a palavra-passe do Garmin Connect (é pedida a cada "
                                 "sincronização e não fica guardada).",
                                 "The Garmin Connect password is missing (it is asked at each "
                                 "sync and never kept)."))
    tmpdir = Path(tempfile.mkdtemp(prefix=_RUN_PREFIX, dir=str(config_dir(db))))
    pwfile = tmpdir / "gp"
    try:
        fd = os.open(str(pwfile), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(password)
        cred = cfg.setdefault("credentials", {})
        cred["password_file"] = str(pwfile)
        save_config(path, cfg)
        yield
    finally:
        with contextlib.suppress(OSError):
            pwfile.write_bytes(b"\0" * len(password.encode("utf-8")))
        shutil.rmtree(tmpdir, ignore_errors=True)
        cfg2 = read_config(path)
        if cfg2 is not None:
            c2 = cfg2.setdefault("credentials", {})
            c2["password_file"] = None
            with contextlib.suppress(OSError):
                save_config(path, cfg2)


def new_config(start: str | None = None) -> dict:
    """Uma configuração do GarminDB nova, como a do exemplo do projeto."""
    start = start or garmin_date((date.today() - timedelta(days=365 * 5)).isoformat())
    return {
        "db": {"type": "sqlite"},
        "garmin": {"domain": "garmin.com"},
        "credentials": {"user": "", "secure_password": False, "password": "",
                        "password_file": None},
        "data": {"weight_start_date": start, "sleep_start_date": start,
                 "rhr_start_date": start, "hrv_start_date": start,
                 "monitoring_start_date": start, "download_latest_activities": 25,
                 "download_all_activities": 1000},
        "directories": {"relative_to_home": False, "base_dir": "",
                        "mount_dir": "/Volumes/GARMIN"},
        "enabled_stats": {k: True for k in ("monitoring", "steps", "itime", "sleep", "rhr",
                                            "hrv", "weight", "activities")},
        "settings": {"metric": True, "default_display_activities": ["walking", "running",
                                                                    "cycling"]},
        "checkup": {"look_back_days": 90},
    }


def write_credentials(path: Path, user: str | None) -> Path | None:
    """Grava só o **utilizador** do Garmin Connect na configuração do GarminDB (cria-a se não
    existir, já a apontar para `data/garmin/bases`; se existir, guarda antes uma cópia `.bak`).
    A palavra-passe nunca se grava: é pedida a cada sincronização."""
    path = Path(path)
    cfg = read_config(path)
    backup = None
    if cfg is None:
        cfg = new_config()
    else:
        backup = _write_backup_copy(path)
    cred = cfg.setdefault("credentials", {})
    if user is not None:
        cred["user"] = user
    save_config(path, cfg)
    return backup


def options_from(raw: dict | None) -> Options:
    raw = raw or {}
    known = {k: v for k, v in raw.items() if k in Options.__dataclass_fields__}
    return Options(**known).clean()


def metric_units(cfg: dict | None) -> bool:
    """O GarminDB guarda distâncias em km e m só com settings.metric = true."""
    return bool(((cfg or {}).get("settings", {}) or {}).get("metric", False))


# ------------------------------------------------------------- o comando


def build_command(cli: str, opts: Options, cfg_dir: Path | None = None) -> list[str]:
    opts.clean()
    cmd = [cli]
    if cfg_dir is not None:                      # sempre data/garmin/config
        cmd += ["-f", str(cfg_dir)]
    if set(opts.stats) == set(STAT_KEYS):
        cmd.append("--all")
    else:
        cmd += [long for k, _short, long in STATS if k in opts.stats]
    if opts.copy:
        cmd.append("--copy")
    if opts.download:
        cmd.append("--download")
    if opts.import_:
        cmd.append("--import")
    if opts.analyze:
        cmd.append("--analyze")
    if opts.period == "latest":
        cmd.append("--latest")
    if opts.overwrite:
        cmd.append("--overwrite")
    return cmd


def command_text(db: Database, opts: Options, cfg_dir: Path | None = None) -> str:
    cmd = build_command(importers.garmindb_cli() or "garmindb_cli.py", opts,
                        cfg_dir if cfg_dir is not None else config_dir(db))
    cmd[0] = Path(cmd[0]).name
    return " ".join(cmd)


# ------------------------------------------------- o relato (passos e linhas)


def stopped() -> str:
    """O que se diz quando paras a sincronização a meio."""
    return tr("parada por ti (o que já foi descarregado fica; a próxima sincronização "
              "continua daí)", "stopped by you (what was already downloaded stays; the next "
              "sync carries on from there)")


def _stamp() -> str:
    return datetime.now().strftime("%H:%M:%S")


def save_report(log: "SyncLog", ok: bool, message: str, report: dict | None = None,
                title: str = "GarminDB", data_dir=None) -> Path | None:
    """Grava o relatório de uma sincronização em `data/out/sincronizacoes/` (um .txt por
    corrida): o resultado, os passos e tudo o que o GarminDB escreveu. Assim, uma
    sincronização que falha ao fim de uma hora deixa explicado o que aconteceu. Nunca leva a
    palavra-passe (o GarminDB não a escreve; e retira-se qualquer «password»)."""
    from . import folders
    try:
        out = folders.out_dir("sync", data_dir)
    except Exception:
        return None
    end = datetime.now()
    name = f"{re.sub(r'[^A-Za-z0-9]+', '-', title).strip('-').lower() or 'sync'}_" \
           f"{log.started:%Y-%m-%d_%H%M%S}.txt"
    lines = [f"Perennia — {title}",
             f"Início: {log.started:%Y-%m-%d %H:%M:%S}",
             f"Fim:    {end:%Y-%m-%d %H:%M:%S} ({int((end - log.started).total_seconds())} s)",
             f"Resultado: {'OK' if ok else 'FALHOU'}" + (f" — {message}" if message else "")]
    if report:
        lines.append("Relatório: " + ", ".join(f"{k}={v}" for k, v in report.items()
                                              if not str(k).startswith("_")))
    lines += ["", "Passos:"]
    steps, _ = log.snapshot()
    icon = {"run": "▶", "ok": "✓", "fail": "✗", "skip": "–"}
    for n, st in enumerate(steps, 1):
        lines.append(f"  {icon.get(st['state'], '?')} {n}. {st['text']}"
                     + (f" — {st['detail']}" if st["detail"] else ""))
    lines += ["", "Registo completo:"]
    with log._lock:
        lines += list(log.transcript)
    text = "\n".join(lines) + "\n"
    text = re.sub(r'(?i)("?password"?\s*[:=]\s*)"?[^"\s,]+"?', r'\1"***"', text)
    path = out / name
    try:
        path.write_text(text, encoding="utf-8")
    except OSError:
        return None
    return path


def _kill(proc) -> None:
    with contextlib.suppress(Exception):
        if proc.poll() is None:
            proc.kill()


class SyncLog:
    """O que a sincronização está a fazer, para o ecrã mostrar (como o GarminDB faz na linha
    de comandos): uma lista de **passos** (a decorrer, feito, falhou) e as últimas linhas
    que o GarminDB foi escrevendo. Pode ser lido pelo ecrã enquanto outra thread escreve."""

    def __init__(self, keep: int = 14, line_chars: int = 300):
        self.line_chars = max(20, int(line_chars))       # opção «garmin_log_line_chars»
        self._lock = threading.Lock()
        self.steps: list[dict] = []
        self.lines: deque = deque(maxlen=max(1, int(keep)))
        # tudo o que aconteceu, para o relatório .txt (com um limite, por segurança)
        self.transcript: deque = deque(maxlen=50000)
        self.started = datetime.now()
        self.version = 0
        self._cancel = threading.Event()     # «Parar»: o GarminDB é interrompido
        self._proc = None                    # o processo do GarminDB que está a correr

    # ------------------------------------------------------------- parar

    def attach(self, proc) -> None:
        """O processo que está a correr agora (para o «Parar» o poder interromper)."""
        with self._lock:
            self._proc = proc
        if proc is not None and self.cancelled:
            _kill(proc)

    def cancel(self) -> None:
        """Pára: o processo do GarminDB que estiver a correr é interrompido e os passos
        seguintes já não começam."""
        self._cancel.set()
        with self._lock:
            proc = self._proc
            self.version += 1
        if proc is not None:
            _kill(proc)

    @property
    def cancelled(self) -> bool:
        return self._cancel.is_set()

    def current(self) -> str:
        """O passo em curso (ou o último), com o pormenor: «A correr o GarminDB · a
        descarregar…» — para a faixa do topo."""
        with self._lock:
            if not self.steps:
                return ""
            st = self.steps[-1]
            return st["text"] + (" · " + st["detail"] if st["detail"] else "")

    def step(self, text: str) -> None:
        """Começa um passo (o anterior, se ainda decorria, fica feito)."""
        with self._lock:
            if self.steps and self.steps[-1]["state"] == "run":
                self.steps[-1]["state"] = "ok"
            self.steps.append({"text": text, "state": "run", "detail": ""})
            self.transcript.append(f"{_stamp()} ▶ {text}")
            self.version += 1

    def detail(self, text: str) -> None:
        with self._lock:
            if self.steps:
                self.steps[-1]["detail"] = text
                self.version += 1

    def end(self, ok: bool = True, detail: str | None = None) -> None:
        """Fecha o passo atual: feito (ok) ou falhou."""
        with self._lock:
            if self.steps:
                self.steps[-1]["state"] = "ok" if ok else "fail"
                if detail is not None:
                    self.steps[-1]["detail"] = detail
                self.transcript.append(f"{_stamp()} {'✓' if ok else '✗'} "
                                       f"{self.steps[-1]['text']}"
                                       + (f" — {self.steps[-1]['detail']}"
                                          if self.steps[-1]["detail"] else ""))
                self.version += 1

    def skip(self, text: str, why: str = "") -> None:
        with self._lock:
            self.steps.append({"text": text, "state": "skip", "detail": why})
            self.version += 1

    def line(self, text: str) -> None:
        text = (text or "").strip()
        if text:
            with self._lock:
                self.lines.append(text[:self.line_chars])
                self.transcript.append("    " + text[:4000])
                self.version += 1

    def snapshot(self) -> tuple[list[dict], list[str]]:
        with self._lock:
            return [dict(s) for s in self.steps], list(self.lines)

    @property
    def failed(self) -> bool:
        return any(s["state"] == "fail" for s in self.steps)


# palavras que o GarminDB usa nas suas linhas → em que fase vai
_PHASES = (("download", re.compile(r"download|fetch|get(ting)? ", re.I),
            ("a descarregar do Garmin Connect", "downloading from Garmin Connect")),
           ("import", re.compile(r"import|process(ing)? |read(ing)? ", re.I),
            ("a importar para as bases do GarminDB", "importing into the GarminDB databases")),
           ("analyze", re.compile(r"analy[sz]|summar|calculat", re.I),
            ("a analisar e resumir", "analysing and summarising")))


def phase_of(line: str) -> str | None:
    """A fase em que o GarminDB vai, a julgar por uma linha do que escreve (ou None)."""
    for _k, pat, (pt, en) in _PHASES:
        if pat.search(line or ""):
            return tr(pt, en)
    return None


# (padrão, mensagem PT, mensagem EN): o que uma falha típica quer dizer e o que fazer
_DIAGNOSES = (
    (re.compile(r"field_enums", re.I),
     ("O GarminDB instalado (3.x) não funciona com o fitfile 2.0 (saído a 16/11/2026): é o erro "
      "«field_enums». A solução é o GarminDB 4, que precisa do Python 3.12 ou mais recente — "
      "carrega em «Atualizar o GarminDB» (ou corre o perennia_setup outra vez). Com o Python "
      "3.11, instala o Python 3.12+, apaga a pasta .venv e corre o perennia_setup.",
      "The installed GarminDB (3.x) does not work with fitfile 2.0 (released 16/11/2026): that "
      "is the «field_enums» error. The fix is GarminDB 4, which needs Python 3.12 or newer — "
      "press «Update GarminDB» (or run perennia_setup again). With Python 3.11, install Python "
      "3.12+, delete the .venv folder and run perennia_setup.")),
    (re.compile(r"No module named '?(garmindb|fitfile|garminconnect|idbutils)", re.I),
     ("O GarminDB não está instalado no Python da Perennia (o .venv). Carrega em «Atualizar o "
      "GarminDB» ou corre o perennia_setup outra vez.",
      "GarminDB is not installed in Perennia's Python (the .venv). Press «Update GarminDB» or "
      "run perennia_setup again.")),
    (re.compile(r"garth", re.I),
     ("Este GarminDB usa o «garth», que deixou de conseguir entrar no Garmin (a Garmin mudou a "
      "autenticação). Atualiza para o GarminDB 4 (Python 3.12+): «Atualizar o GarminDB».",
      "This GarminDB uses «garth», which can no longer sign in to Garmin (Garmin changed its "
      "authentication). Update to GarminDB 4 (Python 3.12+): «Update GarminDB».")),
    (re.compile(r"mfa|2fa|two.?factor|verification code|security code", re.I),
     ("A conta Garmin tem verificação em dois passos (MFA) e o GarminDB precisa do código. "
      "Numa linha de comandos, na pasta da Perennia, corre «python main.py --garmin-login» (ou "
      "o perennia_setup outra vez): escreves a palavra-passe e o código e o GarminDB guarda a "
      "sessão; depois volta a sincronizar aqui.",
      "The Garmin account has two-step verification (MFA) and GarminDB needs the code. In a "
      "command line, in the Perennia folder, run «python main.py --garmin-login» (or "
      "perennia_setup again): type the password and the code and GarminDB keeps the session; "
      "then sync here again.")),
    (re.compile(r"429|too many requests|rate.?limit", re.I),
     ("O Garmin limitou os pedidos (demasiadas tentativas). Espera uns 30 minutos e tenta "
      "outra vez.", "Garmin limited the requests (too many attempts). Wait about 30 minutes "
      "and try again.")),
    (re.compile(r"401|403|unauthori[sz]ed|invalid (user|cred|pass)|incorrect|login failed|"
                r"authentication|sign.?in", re.I),
     ("O Garmin recusou o utilizador ou a palavra-passe. Confirma o utilizador (Definições → "
      "Ligações externas) e escreve a palavra-passe outra vez ao sincronizar.",
      "Garmin rejected the user or password. Check the user (Settings → External "
      "connections) and type the password again when you sync.")),
    (re.compile(r"no such file|not found|GarminConnectConfig|config.*(missing|not)", re.I),
     ("O GarminDB não encontrou a configuração. Escreve o utilizador do Garmin em Definições "
      "→ Ligações externas (cria data/garmin/config/GarminConnectConfig.json) ou corre o "
      "perennia_setup.",
      "GarminDB did not find its configuration. Type the Garmin user in Settings → External "
      "connections (it creates data/garmin/config/GarminConnectConfig.json) or run "
      "perennia_setup.")),
    (re.compile(r"ssl|certificate|connection|timed? ?out|resolve|network|unreachable", re.I),
     ("Falhou a ligação à internet ou ao Garmin. Confirma a rede e tenta outra vez.",
      "The connection to the internet or to Garmin failed. Check the network and try "
      "again.")),
    (re.compile(r"permission denied", re.I),
     ("Sem permissão para escrever numa pasta do GarminDB. Confirma as pastas nas opções.",
      "No permission to write to a GarminDB folder. Check the folders in the options.")),
)


def diagnose(output: str) -> str | None:
    """Uma explicação em português/inglês para uma falha típica do GarminDB, ou None."""
    for pat, (pt, en) in _DIAGNOSES:
        if pat.search(output or ""):
            return tr(pt, en)
    return None


# ------------------------------------------------------ versões (ronda 32)

# O fitfile 2.0 (16/11/2026) tirou o `fitfile.field_enums` que o GarminDB 3.x usa; o GarminDB 4
# já usa o fitfile 2, mas precisa do Python 3.12+. E o GarminDB 3.x entra no Garmin pelo «garth»,
# que deixou de funcionar (a Garmin mudou a autenticação). Por isso: Python 3.12+ e GarminDB 4+.
MIN_PYTHON = (3, 12)
MIN_GARMINDB = (4, 0)
GARMINDB_SPEC = "garmindb>=4"


def _version(dist: str) -> tuple | None:
    """A versão instalada de um pacote **no Python da Perennia** (None se não estiver)."""
    import importlib.metadata as md
    try:
        text = md.version(dist)
    except Exception:
        return None
    nums = []
    for part in re.split(r"[.+-]", text):
        if not part.isdigit():
            break
        nums.append(int(part))
    return tuple(nums) or None


_VERSIONS_CACHE: dict = {}


def versions() -> dict:
    """As versões que contam: o Python da Perennia, o GarminDB e o fitfile instalados nele.
    Com uma cache de poucos segundos (ronda 37): ler os pacotes instalados é lento e o ecrã
    pede isto a cada redesenho."""
    import sys as _sys
    import time as _time
    hit = _VERSIONS_CACHE.get("v")
    if hit is not None and _time.monotonic() - hit[0] < importers.CLI_CACHE_S:
        return dict(hit[1])
    v = {"python": tuple(_sys.version_info[:3]), "garmindb": _version("garmindb"),
         "fitfile": _version("fitfile")}
    _VERSIONS_CACHE["v"] = (_time.monotonic(), v)
    return dict(v)


def clear_caches() -> None:
    """Depois de instalar ou atualizar o GarminDB: volta a procurar."""
    _VERSIONS_CACHE.clear()
    importers.clear_cli_cache()


def _vtext(v: tuple | None) -> str:
    return ".".join(str(x) for x in v) if v else "—"


def environment() -> dict:
    """Com que Python está a Perennia a correr, e se é o `.venv` do projeto (onde o
    perennia_setup instala o GarminDB). Abrir a Perennia pelo PyCharm ou com «python main.py»
    num Python do sistema faz com que ela não veja o GarminDB do `.venv`."""
    import sys as _sys
    from perennia import paths
    venv = paths.app_dir() / ".venv"
    exe = venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    has = venv.is_dir() and (exe.exists() or (venv / "pyvenv.cfg").is_file())
    try:
        using = has and Path(_sys.prefix).resolve() == venv.resolve()
    except OSError:
        using = False
    vver = ""
    cfg = venv / "pyvenv.cfg"
    if cfg.is_file():
        try:
            for line in cfg.read_text(encoding="utf-8", errors="ignore").splitlines():
                k, _, val = line.partition("=")
                if k.strip() in ("version", "version_info"):
                    vver = val.strip()
                    break
        except OSError:
            pass
    return {"executable": _sys.executable,
            "python": ".".join(str(x) for x in _sys.version_info[:3]),
            "venv": str(venv), "venv_python": str(exe), "venv_exists": has,
            "venv_version": vver, "using_venv": using}


def repair_command() -> list[str]:
    """O comando que instala (ou atualiza) o GarminDB certo no Python da Perennia."""
    import sys as _sys
    return [_sys.executable, "-m", "pip", "install", "--upgrade", GARMINDB_SPEC]


def compatibility(cli: str | None = None, v: dict | None = None) -> dict:
    """O GarminDB deste computador funciona com a Perennia? {"ok", "problems": [{"key", "text",
    "fix", "download_only"}], "can_repair"}. Só se avalia o que se consegue ver: o GarminDB
    instalado no Python da Perennia (o que corre um `garmindb_cli.py`)."""
    v = v or versions()
    cli = cli if cli is not None else importers.garmindb_cli()
    py_ok = tuple(v["python"][:2]) >= MIN_PYTHON
    cmd = " ".join(f'"{c}"' if " " in c else c for c in repair_command())
    fix_py = tr("instala o Python 3.12 ou mais recente (python.org), apaga a pasta .venv do "
                "projeto e corre o perennia_setup outra vez",
                "install Python 3.12 or newer (python.org), delete the project's .venv folder "
                "and run perennia_setup again")
    fix_up = tr("carrega em «Atualizar o GarminDB» ou corre: {c}",
                "press «Update GarminDB» or run: {c}", c=cmd)
    problems: list[dict] = []
    gdb, fit = v["garmindb"], v["fitfile"]
    py = _vtext(v["python"][:2])
    env = v.get("env") or environment()
    if env["venv_exists"] and not env["using_venv"]:
        # o GarminDB está no .venv do projeto, mas a Perennia foi aberta com outro Python
        problems.append({"key": "venv", "download_only": True,
                         "text": tr("A Perennia está a correr com outro Python ({e}, {p}), não "
                                    "com o .venv do projeto{vv}",
                                    "Perennia is running with another Python ({e}, {p}), not "
                                    "the project's .venv{vv}", e=env["executable"],
                                    p=env["python"], vv=(f" ({env['venv_version']})"
                                                         if env["venv_version"] else "")),
                         "fix": tr("fecha-a e abre-a pelo Perennia.bat ou pelo atalho; na "
                                   "linha de comandos: «{x} main.py»; no PyCharm: Settings → "
                                   "Project → Python Interpreter → {x}", "close it and open "
                                   "it with Perennia.bat or the shortcut; on the command line: "
                                   "«{x} main.py»; in PyCharm: Settings → Project → Python "
                                   "Interpreter → {x}", x=env["venv_python"])})
    if (gdb is None and not cli and not py_ok
            and not any(p["key"] == "venv" for p in problems)):
        # sem GarminDB em lado nenhum, e com um Python onde o GarminDB 4 não se instala
        problems.append({"key": "python", "download_only": True,
                         "text": tr("O GarminDB 4 precisa do Python 3.12+ (este é o {p})",
                                    "GarminDB 4 needs Python 3.12+ (this is {p})", p=py),
                         "fix": fix_py})
    if gdb is None:
        if cli and str(cli).lower().endswith(".py") and Path(cli).is_file():
            # o .py corre com o Python da Perennia: sem o pacote nele, falha logo ao arrancar
            problems.append({"key": "env", "download_only": False,
                             "text": tr("O GarminDB não está no Python da Perennia",
                                        "GarminDB is not in Perennia's Python"),
                             "fix": fix_up if py_ok else fix_py})
    else:
        if fit is not None and gdb < MIN_GARMINDB and fit >= (2,):
            problems.append({"key": "fitfile", "download_only": False,
                             "text": tr("GarminDB {g} não funciona com o fitfile {f} (erro "
                                        "«field_enums»)", "GarminDB {g} does not work with "
                                        "fitfile {f} («field_enums» error)", g=_vtext(gdb),
                                        f=_vtext(fit)),
                             "fix": fix_up if py_ok else fix_py})
        elif gdb < MIN_GARMINDB:
            problems.append({"key": "old", "download_only": True,
                             "text": tr("GarminDB {g} é antigo: já não consegue entrar no Garmin",
                                        "GarminDB {g} is old: it can no longer sign in to "
                                        "Garmin", g=_vtext(gdb)),
                             "fix": fix_up if py_ok else fix_py})
        if not py_ok:
            problems.append({"key": "python", "download_only": False,
                             "text": tr("O GarminDB 4 precisa do Python 3.12+ (este é o {p})",
                                        "GarminDB 4 needs Python 3.12+ (this is {p})", p=py),
                             "fix": fix_py})
    return {"ok": not problems, "problems": problems, "python_ok": py_ok,
            "can_repair": py_ok and bool(problems), "versions": v}


def repair(runner: Callable | None = None, timeout: float | None = None,
           log: "SyncLog | None" = None) -> tuple[bool, str]:
    """Instala ou atualiza o GarminDB no Python da Perennia (`pip install --upgrade
    "garmindb>=4"`). Com um Python antigo não tenta: diz o que fazer."""
    import sys as _sys
    if tuple(_sys.version_info[:2]) < MIN_PYTHON:
        return False, tr("O GarminDB 4 precisa do Python 3.12 ou mais recente (este é o {p}). "
                         "Instala o Python 3.12+, apaga a pasta .venv e corre o perennia_setup.",
                         "GarminDB 4 needs Python 3.12 or newer (this is {p}). Install Python "
                         "3.12+, delete the .venv folder and run perennia_setup.",
                         p=_vtext(tuple(_sys.version_info[:2])))
    timeout = SYNC_TIMEOUT_S if timeout is None else timeout
    return _run(repair_command(), runner, timeout, None, log)


def preflight(db: Database, opts: "Options") -> list[dict]:
    """Os requisitos para sincronizar, um a um: `{key, ok, text, fix, blocking}`. Serve para
    dizer ao utilizador o que falta **antes** de correr, em vez de um erro do GarminDB."""
    opts.clean()
    path = config_path(db)
    cfg = read_config(path)
    user, _has_cfg = credentials(path) if cfg is not None else ("", False)
    online = bool(opts.download)                   # só descarregar precisa de conta Garmin
    cli = importers.garmindb_cli() is not None
    out = [
        {"key": "cli", "ok": cli, "blocking": False,
         "text": tr("GarminDB instalado", "GarminDB installed"),
         "fix": tr("corre o perennia_setup ou, no .venv, «pip install \"garmindb>=4\"» "
                   "(Python 3.12+; sem ele só se importa o que já está nas bases)",
                   "run perennia_setup or, in the .venv, «pip install \"garmindb>=4\"» (Python "
                   "3.12+; without it only what is already in the databases is imported)")},
        {"key": "config", "ok": cfg is not None, "blocking": cli,
         "text": tr("Configuração do GarminDB", "GarminDB configuration"),
         "fix": tr("falta {p} · em Definições → Ligações externas → Garmin guarda o utilizador "
                   "e a Perennia cria-o", "{p} is missing · in Settings → External connections "
                   "→ Garmin save the user and Perennia creates it", p=str(path))},
        {"key": "user", "ok": bool(user), "blocking": cli and online,
         "text": tr("Utilizador do Garmin Connect", "Garmin Connect user"),
         "fix": tr("escreve o e-mail da conta em Definições → Ligações externas → Garmin",
                   "type the account e-mail in Settings → External connections → Garmin")},
        {"key": "password", "ok": True, "blocking": False,
         "text": tr("Palavra-passe: pedida ao sincronizar (nunca fica guardada)",
                    "Password: asked when syncing (never kept)") if online and cli else
         tr("Palavra-passe: não é precisa (sem descarregar)",
            "Password: not needed (no download)"),
         "fix": ""},
        *_version_checks(online),
        {"key": "stats", "ok": bool(opts.stats), "blocking": True,
         "text": tr("Pelo menos um tipo de dados", "At least one kind of data"),
         "fix": tr("liga um dos tipos em «Dados»", "turn on one of the kinds under «Data»")},
        {"key": "steps", "ok": bool(opts.download or opts.copy or opts.import_ or opts.analyze),
         "blocking": False, "text": tr("Pelo menos um passo do GarminDB", "At least one "
                                       "GarminDB step"),
         "fix": tr("sem passos só se importa para a Perennia o que já está nas bases",
                   "with no steps only what is already in the databases is imported")},
    ]
    return out


def _version_checks(online: bool) -> list[dict]:
    """Os requisitos de versão (Python, GarminDB, fitfile): um por problema, ou um «✓»."""
    cli = importers.garmindb_cli()
    comp = compatibility(cli)
    if cli is None and comp["ok"]:
        return []
    if comp["ok"]:
        v = comp["versions"]
        return [{"key": "versions", "ok": True, "blocking": False,
                 "text": tr("Versões: Python {p} · GarminDB {g} · fitfile {f}",
                            "Versions: Python {p} · GarminDB {g} · fitfile {f}",
                            p=_vtext(v["python"][:2]), g=_vtext(v["garmindb"]),
                            f=_vtext(v["fitfile"])), "fix": ""}]
    return [{"key": "versions:" + p["key"], "ok": False,
             "blocking": online or not p["download_only"],
             "text": p["text"], "fix": p["fix"]} for p in comp["problems"]]


def blocking_problems(checks: list[dict]) -> list[dict]:
    return [c for c in checks if c["blocking"] and not c["ok"]]


def _run(cmd: list[str], runner: Callable | None, timeout: float,
         cwd: Path | None, log: SyncLog | None = None) -> tuple[bool, str]:
    """Corre o comando. Com `log` (e sem um `runner` de teste), lê o que o GarminDB vai
    escrevendo, linha a linha, e passa-o ao relato."""
    if log is not None and log.cancelled:
        return False, stopped()
    if runner is None and log is not None:
        return _run_streaming(cmd, timeout, cwd, log)
    run = runner or subprocess.run
    try:
        res = run(cmd, capture_output=True, text=True,
                  timeout=timeout if timeout and timeout > 0 else None,
                  cwd=str(cwd) if cwd and cwd.is_dir() else None)
    except Exception as e:
        return False, str(e)
    out = (getattr(res, "stdout", "") or "")[-600:] + (getattr(res, "stderr", "") or "")[-600:]
    if log is not None:
        for ln in out.splitlines()[-log.lines.maxlen:]:
            log.line(ln)
    return getattr(res, "returncode", 1) == 0, out.strip()


def _run_streaming(cmd: list[str], timeout: float, cwd: Path | None,
                   log: SyncLog) -> tuple[bool, str]:
    if log.cancelled:
        return False, stopped()
    try:
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                text=True, bufsize=1, errors="replace", stdin=subprocess.DEVNULL,
                                cwd=str(cwd) if cwd and cwd.is_dir() else None)
    except OSError as e:
        return False, str(e)
    log.attach(proc)
    fired: list[bool] = []

    def _stop() -> None:
        fired.append(True)
        proc.kill()
    timer = threading.Timer(timeout, _stop) if timeout and timeout > 0 else None
    if timer is not None:
        timer.daemon = True
        timer.start()
    tail: deque = deque(maxlen=40)
    try:
        for raw in proc.stdout:                       # type: ignore[union-attr]
            for ln in re.split(r"[\r\n]+", raw):
                if ln.strip():
                    tail.append(ln.strip())
                    log.line(ln)
                    ph = phase_of(ln)
                    if ph:
                        log.detail(ph)
        code = proc.wait()
    finally:
        if timer is not None:
            timer.cancel()
        log.attach(None)
        if proc.poll() is None:
            proc.kill()
    out = "\n".join(tail)[-1200:]
    if log.cancelled:
        return False, stopped()
    if fired:                                         # o temporizador disparou: demorou demais
        return False, tr("o GarminDB demorou mais de {s} s e foi parado",
                         "GarminDB took more than {s} s and was stopped", s=int(timeout))
    return code == 0, out


def run_garmindb(db: Database, opts: Options, runner: Callable | None = None,
                 timeout: float | None = None, log: SyncLog | None = None,
                 password: str | None = None) -> tuple[bool, str]:
    """Corre o GarminDB com as opções escolhidas (no intervalo, escreve primeiro as datas na
    configuração). `password`: a que acabaste de escrever (só para descarregar)."""
    timeout = SYNC_TIMEOUT_S if timeout is None else timeout     # opção «garmin_sync_timeout_s»
    opts.clean()
    if not opts.stats:
        return False, "escolhe pelo menos um tipo de dados"
    cli = importers.garmindb_cli()
    if cli is None:
        return False, "GarminDB não encontrado (pip install \"garmindb>=4\")"
    if not (opts.download or opts.copy or opts.import_ or opts.analyze):
        return True, ""
    if read_config(config_path(db)) is not None:
        scrub_config(config_path(db))           # uma palavra-passe antiga em claro: fora
    if opts.period == "range" and opts.write_config and (opts.download or opts.import_):
        try:
            write_range(config_path(db), opts.start, opts.end, opts.stats)
        except OSError as e:
            return False, str(e)
    # o garmindb.log fica na pasta de onde se corre: a dos dados do GarminDB
    cmd = build_command(cli, opts, config_dir(db))
    cmd[:1] = importers.launcher(cli)
    if not opts.download:                       # sem descarregar: sem login
        return _run(cmd, runner, timeout, db_dir(db).parent, log)
    try:
        with password_for_run(db, password):
            return _run(cmd, runner, timeout, db_dir(db).parent, log)
    except PasswordMissing as e:
        return False, str(e)


def login_command(db: Database | None = None) -> list[str] | None:
    """O comando do primeiro login (o que pede o código MFA): descarrega só as últimas
    atividades, o suficiente para o GarminDB entrar e guardar o token da sessão."""
    cli = importers.garmindb_cli()
    if cli is None:
        return None
    return importers.launcher(cli) + ["-f", str(config_dir(db)), "--activities", "--download",
                                      "--latest"]


def interactive_login(db: Database | None, password: str,
                      call: Callable | None = None) -> int:
    """O primeiro login num terminal (o `perennia_setup` e `main.py --garmin-login`): o GarminDB
    corre ligado ao terminal, para pedir o código MFA se a conta o tiver; a palavra-passe vai
    como em qualquer sincronização (ficheiro temporário apagado no fim). Devolve o código de
    saída do GarminDB (127 se não estiver instalado)."""
    cmd = login_command(db)
    if cmd is None:
        return 127
    call = call or subprocess.call
    cwd = db_dir(db).parent
    cwd.mkdir(parents=True, exist_ok=True)
    with password_for_run(db, password):
        return int(call(cmd, cwd=str(cwd)))


def maintenance(db: Database, action: str, runner: Callable | None = None,
                timeout: float | None = None, log: SyncLog | None = None
                ) -> tuple[bool, str]:
    """`backup` (--backup) ou `rebuild` (--rebuild_db) das bases do GarminDB."""
    timeout = SYNC_TIMEOUT_S if timeout is None else timeout
    cli = importers.garmindb_cli()
    if cli is None:
        return False, "GarminDB não encontrado (pip install \"garmindb>=4\")"
    flag = {"backup": "--backup", "rebuild": "--rebuild_db"}[action]
    cmd = importers.launcher(cli) + ["-f", str(config_dir(db))]
    return _run(cmd + [flag], runner, timeout, db_dir(db).parent, log)     # sem login


# --------------------------------------------------------- estado da fonte


def status(db: Database) -> dict:
    d = db_dir(db)
    cfg = read_config(config_path(db))
    return {"dir": str(d), "config": str(config_path(db)), "config_found": cfg is not None,
            "garmin_db": (d / "garmin.db").exists(),
            "activities_db": (d / "garmin_activities.db").exists(),
            "cli": importers.garmindb_cli() is not None,
            "dates": config_dates(cfg), "metric": metric_units(cfg),
            "last_sync": db.get("garmindb_last_sync"),
            "activities": count_activities(db)}


# ------------------------------------------------------- para a Perennia


def ensure(db: Database) -> None:
    db.conn.executescript("""
    CREATE TABLE IF NOT EXISTS synced_activities (
      id TEXT PRIMARY KEY, source TEXT NOT NULL, sport TEXT NOT NULL, source_sport TEXT,
      name TEXT, started_at TEXT, elapsed_s REAL, moving_s REAL, distance_m REAL,
      ascent_m REAL, avg_hr REAL, max_hr REAL, calories REAL, training_load REAL,
      imported_at TEXT);
    CREATE INDEX IF NOT EXISTS ix_synced_sport ON synced_activities(sport, started_at);
    """)
    cols = {r["name"] for r in db.conn.execute("PRAGMA table_info(synced_activities)")}
    for c, decl in (("tss", "REAL"), ("if_value", "REAL"), ("avg_power_w", "REAL"),
                    ("np_w", "REAL"), ("fit_file", "TEXT"),
                    # ronda 37: de onde veio a TSS, as zonas (para a longevidade e a análise)
                    # e o que o TrainingPeaks traz escrito
                    ("tss_source", "TEXT"), ("hr_zone_s", "TEXT"), ("power_zone_s", "TEXT"),
                    ("description", "TEXT"), ("coach_comments", "TEXT"),
                    ("athlete_comments", "TEXT")):
        if c not in cols:                 # a TSS do TrainingPeaks (e a calculada)
            db.conn.execute(f"ALTER TABLE synced_activities ADD COLUMN {c} {decl}")
    db.conn.commit()


def count_activities(db: Database) -> int:
    try:
        return int(db.conn.execute("SELECT COUNT(*) FROM synced_activities").fetchone()[0])
    except sqlite3.Error:
        return 0


HISTORY_MAX = 200            # a opção «history_imported_max»


def activities(db: Database, sport: str | None = None, limit: int | None = None) -> list[dict]:
    ensure(db)
    sql, args = "SELECT * FROM synced_activities", []
    if sport:
        sql += " WHERE sport = ?"
        args.append(sport)
    sql += " ORDER BY started_at DESC LIMIT ?"
    from . import ai_guard                       # (ronda 60) a montar para a IA
    return [dict(r) for r in db.conn.execute(sql, args + [int(limit or HISTORY_MAX)])
            if ai_guard.keep_synced(r)]


def sport_of(sport: str | None, sub: str | None) -> str:
    s, ss = (sport or "").lower(), (sub or "").lower()
    if "row" in s or "row" in ss:
        return "rowing"
    if s.startswith("cycl") or "biking" in s or "cycling" in ss:
        return "cycling"
    if s.startswith("run") or "running" in ss or "treadmill" in ss:
        return "running"
    if s.startswith("swim") or "swim" in ss:
        return "swimming"
    if "strength" in s or "strength" in ss or s in ("training", "fitness_equipment") \
            or "cardio" in ss or "hiit" in s or "hiit" in ss:
        return "gym"
    return "other"


def _seconds(t: Any) -> float | None:
    """«01:02:03.500000» (Time do GarminDB) → segundos."""
    if t is None or t == "":
        return None
    if isinstance(t, (int, float)):
        return float(t)
    m = re.match(r"(\d+):(\d+):(\d+(?:\.\d+)?)", str(t))
    if not m:
        return None
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))


@index_hooks.once_at_end
def import_activities(db: Database, folder: str | Path | None = None,
                      since: str | None = None, until: str | None = None,
                      metric: bool | None = None) -> dict:
    """Lê `garmin_activities.db` e grava (ou atualiza) cada atividade.
    `metric`: as distâncias do GarminDB vêm em km (True) ou milhas (False)."""
    ensure(db)
    folder = Path(folder) if folder else db_dir(db)
    path = folder / "garmin_activities.db"
    if not path.exists():
        return {"activities": 0, "new": 0, "found": False}
    if metric is None:
        metric = metric_units(read_config(config_path(db)))
    km = 1.0 if metric else 1.609344                # milhas → km
    m_up = 1.0 if metric else 0.3048                # pés → m
    src = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    src.row_factory = sqlite3.Row
    try:
        cols = {r[1] for r in src.execute("PRAGMA table_info(activities)")}
    except sqlite3.Error:
        cols = set()
    if "activity_id" not in cols or "start_time" not in cols:
        src.close()
        return {"activities": 0, "new": 0, "found": True}
    want = [c for c in ("activity_id", "name", "sport", "sub_sport", "start_time",
                        "elapsed_time", "moving_time", "distance", "ascent", "avg_hr",
                        "max_hr", "calories", "training_load") if c in cols]
    sql = f"SELECT {', '.join(want)} FROM activities"
    where, args = [], []
    if since:
        where.append("start_time >= ?")
        args.append(since)
    if until:
        where.append("substr(start_time, 1, 10) <= ?")
        args.append(until)
    if where:
        sql += " WHERE " + " AND ".join(where)
    existing = {r[0] for r in db.conn.execute("SELECT id FROM synced_activities")}
    n = new = 0
    stamp = now_iso()
    for r in src.execute(sql, args):
        row = dict(r)
        aid = f"garmin:{row['activity_id']}"
        dist = row.get("distance")
        asc = row.get("ascent")
        db.conn.execute(
            "INSERT INTO synced_activities(id, source, sport, source_sport, name, started_at,"
            " elapsed_s, moving_s, distance_m, ascent_m, avg_hr, max_hr, calories,"
            " training_load, imported_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)"
            " ON CONFLICT(id) DO UPDATE SET sport=excluded.sport, name=excluded.name,"
            " started_at=excluded.started_at, elapsed_s=excluded.elapsed_s,"
            " moving_s=excluded.moving_s, distance_m=excluded.distance_m,"
            " ascent_m=excluded.ascent_m, avg_hr=excluded.avg_hr, max_hr=excluded.max_hr,"
            " calories=excluded.calories, training_load=excluded.training_load,"
            " imported_at=excluded.imported_at",
            (aid, "garmindb", sport_of(row.get("sport"), row.get("sub_sport")),
             "/".join(x for x in (row.get("sport"), row.get("sub_sport")) if x) or None,
             row.get("name"), str(row.get("start_time") or "")[:19],
             _seconds(row.get("elapsed_time")), _seconds(row.get("moving_time")),
             float(dist) * km * 1000 if dist is not None else None,
             float(asc) * m_up if asc is not None else None,
             row.get("avg_hr"), row.get("max_hr"), row.get("calories"),
             row.get("training_load"), stamp))
        n += 1
        new += aid not in existing
    db.conn.commit()
    src.close()
    details = fit_details(db, folder)
    return {"activities": n, "new": new, "found": True, "detailed": details}


def fit_index(folder: Path) -> dict[str, Path]:
    """{id da atividade: ficheiro .fit} dos .fit que o GarminDB descarregou (ficam em
    `<bases>/FitFiles/Activities`, com o nome a começar pelo id: `123456_ACTIVITY.fit`)."""
    base = Path(folder).parent                       # data/garmin/bases (as DBs estão em DBs/)
    roots = [d for d in (base / "FitFiles", base) if d.is_dir()]
    out: dict[str, Path] = {}
    if not roots:
        return out
    for p in roots[0].rglob("*.fit"):
        m = re.match(r"(\d{5,})", p.name)
        if m:
            out.setdefault(m.group(1), p)
    return out


def _fit_start(path: Path) -> datetime | None:
    """A hora de início (UTC) de um .fit: a da sessão ou a do primeiro registo."""
    from . import fit_decode
    try:
        msgs = fit_decode.decode(path)
    except Exception:
        return None
    for m in msgs["session"][:1] + msgs["record"][:1] + msgs["file_id"][:1]:
        for k in ("start_time", "timestamp", "time_created"):
            v = m.get(k)
            if isinstance(v, datetime):
                return v
    return None


def _json_starts(root: Path, ids: set[str]) -> dict[str, datetime]:
    """{id: início em UTC} pelos `activity_<id>.json` que o GarminDB guarda ao lado dos .fit
    (o campo `startTimeGMT`)."""
    from datetime import timezone
    out: dict[str, datetime] = {}
    for p in root.rglob("activity_*.json"):
        m = re.fullmatch(r"activity_(\d+)", p.stem)
        if not m or m.group(1) not in ids:
            continue
        try:
            gmt = json.loads(p.read_text(encoding="utf-8")).get("startTimeGMT")
            out[m.group(1)] = datetime.strptime(str(gmt)[:19], "%Y-%m-%d %H:%M:%S").replace(
                tzinfo=timezone.utc)
        except (OSError, ValueError, TypeError, AttributeError):
            continue
    return out


def match_by_time(db: Database, folder: Path, rows: list, index: dict[str, Path]
                  ) -> dict[str, Path]:
    """(Ronda 49) Os .fit cujo nome não começa pelo número da atividade — os dos treinos
    virtuais (Zwift, MyWhoosh, Rouvy…) que o Garmin Connect devolve com o nome do ficheiro
    original, como «2026-12-01-18-30-12.fit» — ligam-se à atividade pela hora de início
    (±`fit_match_tolerance_s`). A hora de cada ficheiro lido guarda-se, para não voltar a ler
    o .fit em cada sincronização. Devolve {id da atividade: ficheiro}."""
    from datetime import timezone
    from . import options
    base = Path(folder).parent
    root = next((d for d in (base / "FitFiles", base) if d.is_dir()), None)
    if root is None or not rows:
        return {}
    known = {str(r[0]).split(":", 1)[-1] for r in db.conn.execute(
        "SELECT id FROM synced_activities WHERE source = 'garmindb'")}
    named = {p for k, p in index.items() if k in known}
    cache: dict = db.get("garmin_fit_starts", {}) or {}
    starts: list[tuple[datetime, Path]] = []
    changed = False
    for p in root.rglob("*.fit"):
        if p in named:
            continue
        stamp = f"{p.stat().st_size}:{int(p.stat().st_mtime)}"
        hit = cache.get(str(p))
        if hit and hit.get("stamp") == stamp:
            when = datetime.fromisoformat(hit["start"]) if hit.get("start") else None
        else:
            when = _fit_start(p)
            cache[str(p)] = {"stamp": stamp, "start": when.isoformat() if when else None}
            changed = True
        if when is not None:
            starts.append((when, p))
    if changed:
        db.set("garmin_fit_starts", cache)
    if not starts:
        return {}
    ids = {str(r["id"]).split(":", 1)[-1] for r in rows}
    gmt = _json_starts(root, ids)
    tol = float(options.get(db, "fit_match_tolerance_s"))
    out: dict[str, Path] = {}
    used: set[Path] = set()
    for r in rows:
        aid = str(r["id"]).split(":", 1)[-1]
        when = gmt.get(aid)
        if when is None and r["started_at"]:
            try:                                 # a hora local do GarminDB → UTC
                when = datetime.fromisoformat(str(r["started_at"])[:19]).astimezone(
                    timezone.utc)
            except ValueError:
                when = None
        if when is None:
            continue
        best = min(((abs((s - when).total_seconds()), p) for s, p in starts if p not in used),
                   default=None, key=lambda x: x[0])
        if best is not None and best[0] <= tol:
            out[aid] = best[1]
            used.add(best[1])
    return out


def set_zones(db: Database, aid: str, hr_zone_s, power_zone_s, tss_source=None) -> None:
    """Guarda as zonas (segundos em cada uma) e de onde veio a TSS de uma atividade importada."""
    db.conn.execute("UPDATE synced_activities SET hr_zone_s = ?, power_zone_s = ?,"
                    " tss_source = COALESCE(?, tss_source) WHERE id = ?",
                    (json.dumps(hr_zone_s) if hr_zone_s else None,
                     json.dumps(power_zone_s) if power_zone_s else None, tss_source, aid))


def fit_details(db: Database, folder: str | Path | None = None) -> int:
    """Lê o .fit de cada atividade do Garmin que ainda não foi lido e guarda o que o resumo do
    GarminDB não tem, como o TrainingPeaks (ronda 37):
    - a potência média e a normalizada (NP);
    - a TSS e o IF do aparelho; sem eles, calculados pelos teus limiares (potência → TSS,
      ritmo → rTSS com a inclinação, natação → sTSS);
    - o tempo em cada zona de FC e de potência.
    Sem os dados de que a fórmula precisa, a atividade fica sem carga. Devolve quantas
    atividades ganharam pormenor."""
    from . import activity_upload as au
    folder = Path(folder) if folder else db_dir(db)
    if not db.get("garmin_fit_retry_r49"):
        # (ronda 49) os .fit marcados como estragados voltam a ser lidos uma vez: o leitor
        # passou a aceitar os ficheiros com o tamanho do cabeçalho errado ou cortados no fim
        db.conn.execute("UPDATE synced_activities SET fit_file = NULL WHERE source = 'garmindb'"
                        " AND fit_file LIKE '!%'")
        db.set("garmin_fit_retry_r49", True)
    rows = db.conn.execute("SELECT id, sport, moving_s, elapsed_s, distance_m, started_at"
                           " FROM synced_activities WHERE source = 'garmindb'"
                           " AND fit_file IS NULL").fetchall()
    if not rows:
        return 0
    index = fit_index(folder)
    missing = [r for r in rows if str(r["id"]).split(":", 1)[-1] not in index]
    if missing:
        index = {**index, **match_by_time(db, folder, missing, index)}
    if not index:
        return 0
    n = 0
    for r in rows:
        path = index.get(str(r["id"]).split(":", 1)[-1])
        if path is None:
            continue
        try:
            info = au.parse_fit(path)
        except Exception:
            # estragado ou num formato que não se lê: marca-se, para não voltar a tentar
            db.conn.execute("UPDATE synced_activities SET fit_file = ? WHERE id = ?",
                            ("!" + path.name, r["id"]))
            continue
        info["sport"] = r["sport"]                  # o desporto que o Garmin deu
        info["moving_s"] = float(r["moving_s"] or r["elapsed_s"] or info.get("moving_s") or 0)
        info["distance_m"] = r["distance_m"] or info.get("distance_m")
        m = au.metrics(db, info)
        db.conn.execute("UPDATE synced_activities SET avg_power_w = COALESCE(?, avg_power_w),"
                        " np_w = COALESCE(?, np_w), tss = COALESCE(?, tss),"
                        " if_value = COALESCE(?, if_value), fit_file = ? WHERE id = ?",
                        (info.get("avg_power_w"), info.get("np_w"), m["tss"], m["if_value"],
                         str(path), r["id"]))
        set_zones(db, r["id"], m.get("hr_zone_s"), m.get("power_zone_s"), m.get("tss_source"))
        n += 1
    db.conn.commit()
    return n


def import_range(db: Database, opts: Options) -> tuple[str | None, str | None]:
    """De que dia a que dia se importa para a Perennia."""
    opts.clean()
    if opts.period == "range":
        return opts.start, opts.end
    if opts.period == "latest":
        last = db.get("garmindb_last_sync_day")
        if last:
            try:
                return (date.fromisoformat(last) - timedelta(days=1)).isoformat(), None
            except ValueError:
                pass
    return None, None


def sync_into_perennia(db: Database, opts: Options, folder: str | Path | None = None) -> dict:
    """Importa da fonte para a base da Perennia, segundo as opções."""
    opts.clean()
    since, until = import_range(db, opts)
    report: dict = {"since": since, "until": until, "values": 0, "days": 0,
                    "activities": 0, "new_activities": 0, "tables": [], "kept": 0}
    folder = Path(folder) if folder else db_dir(db)
    if not (folder / "garmin.db").exists() and not (folder / "garmin_activities.db").exists():
        # antes dizia «0 valores, 0 atividades» como se tivesse corrido bem
        raise FileNotFoundError(tr(
            "o GarminDB ainda não criou as bases em {d} (garmin.db). Instala-o com «python -m pip "
            "install \"garmindb>=4\"» (Python 3.12+), faz «Sincronizar agora» com «descarregar» e «importar» ligados, "
            "ou muda a pasta das bases se estão noutro sítio",
            "GarminDB has not created its databases in {d} yet (garmin.db). Install it with "
            "'python -m pip install \"garmindb>=4\"' (Python 3.12+), run 'Sync now' with 'download' and 'import' on, "
            "or change the databases folder if they are elsewhere", d=folder))
    tables = tuple(HEALTH_TABLES[k] for k in opts.stats if k in HEALTH_TABLES)
    if tables:
        if (folder / "garmin.db").exists():
            rep = importers.import_garmindb(db, folder, since=since, until=until, tables=tables)
            report.update(values=rep["values"], days=rep["days"], tables=rep["tables"],
                          created=rep.get("created", []), kept=rep.get("kept", 0))
        elif "activities" not in opts.stats:
            raise FileNotFoundError(f"não encontrei {folder / 'garmin.db'}")
    from . import options
    if tables and options.get(db, "garmin_intraday"):
        # as séries do dia (ronda 48): fases do sono, stress, FC e HRV com hora
        from . import intraday
        try:
            report["intraday"] = intraday.import_garmindb(db, folder, since=since, until=until,
                                                          stats=opts.stats)
        except sqlite3.Error:
            report["intraday"] = {}
    if "activities" in opts.stats:
        rep = import_activities(db, folder, since=since, until=until)
        report.update(activities=rep["activities"], new_activities=rep["new"],
                      detailed=rep.get("detailed", 0))
        try:                       # a análise automática das novas (ronda 37)
            from . import feedback as fbm
            report["analysed"] = fbm.analyse_imported(db)
        except Exception:
            report["analysed"] = 0
    db.set("garmindb_last_sync", now_iso()[:16].replace("T", " "))
    db.set("garmindb_last_sync_day", date.today().isoformat())
    return report


@index_hooks.once_at_end
def sync(db: Database, opts: Options, runner: Callable | None = None,
         run_source: bool = True, log: SyncLog | None = None, password: str | None = None
         ) -> tuple[bool, str, dict | None]:
    """Corre a fonte (se `run_source`) e importa. (ok, mensagem, relatório). Com `log`, vai
    contando o que faz, passo a passo."""
    log = log or SyncLog()
    opts.clean()
    if run_source:
        if opts.period == "range" and opts.write_config and (opts.download or opts.import_):
            log.step(tr("A escrever o intervalo {a} → {b} na configuração do GarminDB",
                        "Writing the range {a} → {b} to the GarminDB config",
                        a=opts.start, b=opts.end))
        names = [n for n, on in ((tr("descarregar", "download"), opts.download),
                                 (tr("copiar do relógio", "copy from the watch"), opts.copy),
                                 (tr("importar", "import"), opts.import_),
                                 (tr("analisar", "analyse"), opts.analyze)) if on]
        if names:
            log.step(tr("A correr o GarminDB: {n}", "Running GarminDB: {n}",
                        n=" → ".join(names)))
        else:
            log.skip(tr("GarminDB", "GarminDB"), tr("nenhum passo ligado", "no step on"))
        ok, out = run_garmindb(db, opts, runner=runner, log=log, password=password)
        if log.cancelled:
            log.end(False, stopped())
            return False, stopped(), None
        if not ok:
            hint = diagnose(out)
            last = out.splitlines()[-1] if out else tr("falhou", "failed")
            log.end(False, hint or last)
            return False, hint or last, None
        if names:
            log.end(True)
    else:
        log.skip(tr("GarminDB", "GarminDB"),
                 tr("só se importa o que já está nas bases", "importing only what is already "
                    "in the databases"))
    if log.cancelled:
        return False, stopped(), None
    try:
        log.step(tr("A importar para a Perennia", "Importing into Perennia"))
        rep = sync_into_perennia(db, opts)
    except FileNotFoundError as e:
        log.end(False, str(e))
        return False, str(e), None
    if opts.stats and any(k in HEALTH_TABLES for k in opts.stats):
        log.detail(tr("saúde: {v} valores em {d} dias", "health: {v} values over {d} days",
                      v=rep["values"], d=rep["days"]) +
                   (" · " + tr("{k} mantidos (outra Fonte)", "{k} kept (other source)",
                               k=rep["kept"]) if rep.get("kept") else "") +
                   (" · " + tr("atividades: {n} ({k} novas)", "activities: {n} ({k} new)",
                               n=rep["activities"], k=rep["new_activities"])
                    if "activities" in opts.stats else ""))
    elif "activities" in opts.stats:
        log.detail(tr("atividades: {n} ({k} novas)", "activities: {n} ({k} new)",
                      n=rep["activities"], k=rep["new_activities"]))
    series = {k: v for k, v in (rep.get("intraday") or {}).items() if v}
    if series:
        names = {"sleep": tr("sono", "sleep"), "stress": "stress", "hr": tr("FC", "HR"),
                 "hrv": "HRV"}
        log.detail(tr("séries do dia: ", "day series: ") +
                   " · ".join(f"{names.get(k, k)} {n}" for k, n in series.items()))
    if rep.get("detailed"):
        log.step(tr("A ler os .fit das atividades (potência, TSS, IF)",
                    "Reading the activities' .fit files (power, TSS, IF)"))
        log.end(True, tr("{n} atividades com pormenor do .fit", "{n} activities detailed "
                         "from the .fit", n=rep["detailed"]))
    log.end(True)
    log.step(tr("Concluído", "Done"))
    log.end(True)
    return True, "", rep


def parse_day(text: str) -> str | None:
    try:
        return datetime.strptime(text.strip(), "%Y-%m-%d").date().isoformat()
    except ValueError:
        return None
