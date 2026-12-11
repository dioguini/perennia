"""(Ronda 50) A configuração do GarminDB (`GarminConnectConfig.json`) editável na Perennia.

Cada campo tem o caminho no JSON, o tipo, os limites e uma descrição do que faz. Ficam de fora:

* a palavra-passe (`credentials.password`, `secure_password`, `password_file`) — **nunca** se
  escreve: é pedida a cada sincronização e não fica guardada em lado nenhum;
* a pasta das bases (`directories.base_dir`, `relative_to_home`) — a Perennia aponta-a sempre
  para `data/garmin/bases`.

Gravar faz antes uma cópia `.bak` e passa por `garmin_sync.save_config` (que volta a garantir
que não fica palavra-passe nenhuma no ficheiro).

**O limite das 1000 atividades.** Sem «só o mais recente», o GarminDB descarrega as últimas
`data.download_all_activities` atividades (a Perennia cria a configuração com 1000, como o
exemplo do GarminDB); com `--latest`, as últimas `data.download_latest_activities` (25). Quem
tem mais de 1000 atividades no Garmin Connect e quer o histórico todo sobe este número (por
ex. 5000) e corre uma sincronização de «todo o histórico»; depois pode voltar a 1000."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path

from .i18n import tr


@dataclass(frozen=True)
class Field:
    path: tuple[str, ...]
    kind: str                     # int | bool | date | text | choice
    pt: str
    en: str
    help_pt: str
    help_en: str
    lo: int = 0
    hi: int = 0
    step: int = 1
    choices: tuple[str, ...] = ()

    @property
    def key(self) -> str:
        return ".".join(self.path)

    def label(self) -> str:
        return tr(self.pt, self.en)

    def help(self) -> str:
        return tr(self.help_pt, self.help_en)


# (chave, nome pt, nome en, o dado em minúsculas pt, en — para as frases)
_STATS = (("monitoring", "Monitorização (passos, FC, stress ao longo do dia)",
           "Monitoring (steps, HR, stress through the day)", "a monitorização", "monitoring"),
          ("steps", "Passos", "Steps", "os passos", "steps"),
          ("itime", "Minutos de intensidade", "Intensity minutes", "os minutos de intensidade",
           "intensity minutes"),
          ("sleep", "Sono", "Sleep", "o sono", "sleep"),
          ("rhr", "FC em repouso", "Resting HR", "a FC em repouso", "resting HR"),
          ("hrv", "HRV", "HRV", "a HRV", "HRV"), ("weight", "Peso", "Weight", "o peso", "weight"),
          ("activities", "Atividades", "Activities", "as atividades", "activities"))

FIELDS: tuple[Field, ...] = (
    Field(("data", "download_all_activities"), "int",
          "Atividades em «todo o histórico»", "Activities in «whole history»",
          "Quantas atividades (as mais recentes) o GarminDB descarrega numa sincronização sem "
          "«só o mais recente». Vem com 1000: quem tem mais no Garmin Connect sobe-o (ex. 5000) "
          "para trazer o histórico todo — mais demora a primeira vez.",
          "How many activities (the most recent) GarminDB downloads in a sync without «latest "
          "only». It ships with 1000: if you have more in Garmin Connect, raise it (e.g. 5000) "
          "to get the whole history — the first run takes longer.", 1, 100000, 100),
    Field(("data", "download_latest_activities"), "int",
          "Atividades em «só o mais recente»", "Activities in «latest only»",
          "Quantas atividades (as mais recentes) o GarminDB verifica com --latest, na "
          "sincronização do dia a dia.",
          "How many of the most recent activities GarminDB checks with --latest, in the "
          "day-to-day sync.", 1, 10000, 5),
) + tuple(
    Field(("data", f"{k}_start_date"), "date",
          f"Início: {pt.split(' (')[0]}", f"Start: {en.split(' (')[0]}",
          f"O primeiro dia que o GarminDB descarrega em «todo o histórico» para {the_pt} "
          "(uma data mais antiga traz mais dias, mas demora mais).",
          f"The first day GarminDB downloads in «whole history» for {the_en} (an older date "
          "brings more days but takes longer).")
    for k, pt, en, the_pt, the_en in _STATS if k in ("monitoring", "sleep", "rhr", "hrv",
                                                      "weight")
) + tuple(
    Field(("enabled_stats", k), "bool", pt, en,
          f"Com «não», o GarminDB não descarrega nem importa {the_pt}.",
          f"With «no», GarminDB doesn't download or import {the_en}.")
    for k, pt, en, the_pt, the_en in _STATS
) + (
    Field(("settings", "metric"), "bool", "Unidades métricas", "Metric units",
          "Distâncias em km e m (a Perennia lê-as nas duas, mas métricas é o recomendado).",
          "Distances in km and m (Perennia reads both, but metric is recommended)."),
    Field(("garmin", "domain"), "choice", "Domínio do Garmin Connect", "Garmin Connect domain",
          "garmin.com para todo o mundo; garmin.cn só para contas da China.",
          "garmin.com worldwide; garmin.cn only for accounts in China.",
          choices=("garmin.com", "garmin.cn")),
    Field(("checkup", "look_back_days"), "int", "Dias da verificação", "Checkup days",
          "Quantos dias para trás o «checkup» do GarminDB analisa.",
          "How many days back the GarminDB «checkup» looks.", 7, 3650, 7),
    Field(("directories", "mount_dir"), "text", "Pasta do relógio (USB)", "Watch folder (USB)",
          "Onde o relógio aparece quando está ligado por USB (só para «copiar do relógio»).",
          "Where the watch shows up when plugged in by USB (only for «copy from watch»)."),
)

BY_KEY = {f.key: f for f in FIELDS}
# o que nunca se mostra nem se escreve daqui
HIDDEN = ("credentials", "directories.base_dir", "directories.relative_to_home")


def load(path: Path | None = None, db=None) -> tuple[dict, bool]:
    """(configuração, existe). Sem ficheiro, a configuração nova da Perennia."""
    from . import garmin_sync as gs
    path = Path(path) if path is not None else gs.config_path(db)
    cfg = gs.read_config(path)
    if cfg is None:
        return gs.new_config(), False
    return cfg, True


def get(cfg: dict, f: Field):
    cur = cfg
    for p in f.path:
        if not isinstance(cur, dict):
            return None
        cur = cur.get(p)
    if f.kind == "date":
        return gs_iso(cur)
    return cur


def gs_iso(v) -> str | None:
    from . import garmin_sync as gs
    return gs.iso_from_garmin(v) if v else None


def put(cfg: dict, f: Field, value) -> None:
    """Muda um campo (validado: números nos limites, datas no formato do GarminDB)."""
    from . import garmin_sync as gs
    if f.kind == "int":
        value = max(f.lo, min(f.hi, int(round(float(value)))))
    elif f.kind == "bool":
        value = bool(value)
    elif f.kind == "date":
        value = gs.garmin_date(date.fromisoformat(str(value)).isoformat())
    elif f.kind == "choice":
        if value not in f.choices:
            raise ValueError(f"opção desconhecida: {value}")
    else:
        value = str(value or "")[:200]
    cur = cfg
    for p in f.path[:-1]:
        nxt = cur.get(p)
        if not isinstance(nxt, dict):
            nxt = {}
            cur[p] = nxt
        cur = nxt
    cur[f.path[-1]] = value


def save(cfg: dict, path: Path | None = None, db=None) -> Path | None:
    """Grava (com cópia `.bak` antes, se já existia). Devolve a cópia, ou None."""
    from . import garmin_sync as gs
    path = Path(path) if path is not None else gs.config_path(db)
    backup = gs._write_backup_copy(path) if path.exists() else None
    gs.save_config(path, cfg)
    return backup


def value_text(cfg: dict, f: Field) -> str:
    v = get(cfg, f)
    if v is None or v == "":
        return "—"
    if f.kind == "bool":
        return tr("sim", "yes") if v else tr("não", "no")
    if f.kind == "date":
        d = date.fromisoformat(v)
        return f"{d.day:02d}/{d.month:02d}/{d.year}"
    return str(v)
