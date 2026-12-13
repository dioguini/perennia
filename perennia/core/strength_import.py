"""Importar um treino de força (ginásio) de um ficheiro do computador.

Para criar o treino noutro sítio — por exemplo no TrainingPeaks, que tem treinos estruturados
de força — e trazê-lo para a Perennia. Formatos:

* **.csv** — uma linha por exercício: `exercicio;series;reps;carga_kg;rpe;descanso_s;notas`
  (também `exercise`, `sets`, `load`, `rest`…; `,` ou `;`). O nome do treino é o do ficheiro.
  Um exercício por tempo põe `s` nas repetições (`40 s`).
* **.json** — o export da Perennia (`blocos[].nome` e `blocos[].alvo`: `4 × 8 · 40 kg · RPE 7 ·
  descanso 90 s`) ou uma lista `exercicios`: `[{"nome", "series", "reps", "carga_kg", "rpe",
  "descanso_s"}]` (o que o TrainingPeaks exporta em JSON, depois de mapeado).
* **.txt / .md** — uma linha por exercício: `Supino com barra 4x8 40kg rpe 7 descanso 90` (também
  o `.txt` que a Perennia exporta: `1. Nome — dur — alvo 4 × 8 · 40 kg…`). **Circuitos** (ronda
  53): uma linha `5 voltas` (ou `5 rounds`, `5 rondas`, `Circuito 5 voltas · descanso 120`) e,
  por baixo, um exercício por linha com as repetições à frente — `- 8 Bear hug squat`,
  `- 30 s Prancha`, `- 10 Hip thrust com sandbag 40 kg`. Dá-se a volta a todos, tantas vezes
  quantas as voltas, e descansa-se no fim de cada volta (opção
  `strength_import_round_rest_s`). Fica um treino do construtor por blocos.
* **.fit** — um treino do Garmin/TrainingPeaks cujos passos têm o nome do exercício (nota do
  passo) e as repetições; um passo «repetir» vira as séries.

Os exercícios que ainda não existirem criam-se na modalidade escolhida (grupo «corpo inteiro»),
com o material que o nome refere («… com sandbag» → sandbag). Um nome que refere um material não
se confunde com um exercício que não o usa («Hip thrust com sandbag» não é o «Hip thrust» com
barra).
"""
from __future__ import annotations

import csv
import io
import json
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

from .i18n import tr

EXTS = (".csv", ".json", ".txt", ".md", ".fit")


class ImportError_(ValueError):
    pass


@dataclass
class Row:
    name: str
    sets: int = 3
    reps: int = 10
    time: bool = False                 # as «reps» são segundos
    load_kg: float | None = None
    rpe: float | None = None
    rest_s: int = 90
    notes: str | None = None


@dataclass
class Loaded:
    name: str
    rows: list[Row] = field(default_factory=list)
    fmt: str = ""
    # (ronda 53) os blocos, quando o ficheiro tem circuitos: [{kind, rounds, rest_s, rows}]
    blocks: list[dict] = field(default_factory=list)

    def has_circuits(self) -> bool:
        return any(b["kind"] == "circuit" for b in self.blocks)


def _fold(text) -> str:
    s = unicodedata.normalize("NFKD", str(text or ""))
    return "".join(c for c in s if not unicodedata.combining(c)).casefold().strip()


def _num(v) -> float | None:
    try:
        return float(str(v).strip().replace(",", ".").replace("kg", "").replace("s", ""))
    except ValueError:
        return None


# ----------------------------------------------------------------- texto

_SETS_REPS = re.compile(r"(\d+)\s*[x×]\s*(\d+)\s*(s\b|seg\b)?", re.I)
_KG = re.compile(r"(\d+(?:[.,]\d+)?)\s*kg", re.I)
_RPE = re.compile(r"rpe\s*(\d+(?:[.,]\d+)?)", re.I)
_REST = re.compile(r"(?:descanso|rest)\s*(\d+)\s*s?", re.I)


def parse_target(text: str) -> dict:
    """«4 × 8 · 40 kg · RPE 7 · descanso 90 s» → séries, reps, carga, RPE, descanso."""
    out: dict = {}
    m = _SETS_REPS.search(text)
    if m:
        out["sets"], out["reps"], out["time"] = int(m.group(1)), int(m.group(2)), bool(m.group(3))
    m = _KG.search(text)
    if m:
        out["load_kg"] = _num(m.group(1))
    m = _RPE.search(text)
    if m:
        out["rpe"] = _num(m.group(1))
    m = _REST.search(text)
    if m:
        out["rest_s"] = int(m.group(1))
    return out


def _row_from_line(line: str) -> Row | None:
    line = line.strip().strip("-•*").strip()
    line = re.sub(r"^\d+[.)]\s*", "", line)               # «1. Supino…»
    if not line or line.startswith("=") or ":" in line and "—" not in line and "x" not in line:
        return None
    t = parse_target(line)
    if "sets" not in t:
        return None
    name = re.split(r"\s+[—-]\s+|\s{2,}|(?=\s\d+\s*[x×]\s*\d)", line)[0]
    name = _SETS_REPS.sub("", name).strip(" -—:·")
    if not name:
        return None
    return Row(name=name, sets=t["sets"], reps=t["reps"], time=t.get("time", False),
               load_kg=t.get("load_kg"), rpe=t.get("rpe"), rest_s=t.get("rest_s", 90))


# (ronda 53) circuitos: «5 voltas», «5 rounds», «Circuito 5 voltas · descanso 120»
_ROUNDS = re.compile(r"^(?:circuito|circuit)?\s*[:·\-]?\s*(\d+)\s*(?:x\s*)?"
                     r"(?:voltas?|rounds?|rondas?|vezes|times)\b(.*)$")
_LEAD_REPS = re.compile(r"^(\d+)\s*(s|seg|sec|\")?\s*[x×]?\s+(.+)$", re.I)
_TAIL_REPS = re.compile(r"^(.+?)\s+[x×]?\s*(\d+)\s*(s|seg|sec|\")?$", re.I)
_NOTE = re.compile(r"\(([^)]*)\)")
MAX_ROUNDS = 50


def _bare(line: str) -> str:
    line = line.strip().lstrip("-•*–—").strip()
    return re.sub(r"^\d+[.)]\s+", "", line)


def round_header(line: str) -> tuple[int, int | None] | None:
    """«5 voltas · descanso 120» → (5, 120); «3 rounds» → (3, None); outra coisa → None."""
    m = _ROUNDS.match(_fold(_bare(line)))
    if not m:
        return None
    n = int(m.group(1))
    if not 1 <= n <= MAX_ROUNDS:
        return None
    rest = _REST.search(m.group(2))
    return n, (int(rest.group(1)) if rest else None)


def circuit_row(line: str) -> Row | None:
    """Um exercício de um circuito: «- 8 Bear hug squat», «- 30 s Prancha»,
    «Hip thrust com sandbag 12», «- 10 Agachamento búlgaro (por perna) 40 kg rpe 7»."""
    text = _bare(line)
    if not text:
        return None
    notes = "; ".join(x.strip() for x in _NOTE.findall(text) if x.strip()) or None
    text = _NOTE.sub(" ", text)
    load = rpe = None
    m = _KG.search(text)
    if m:
        load, text = _num(m.group(1)), text[:m.start()] + " " + text[m.end():]
    m = _RPE.search(text)
    if m:
        rpe, text = _num(m.group(1)), text[:m.start()] + " " + text[m.end():]
    text = re.sub(r"\s+", " ", text).strip(" -—:·,")
    m = _LEAD_REPS.match(text)
    if m:
        reps, unit, name = m.group(1), m.group(2), m.group(3)
    else:
        m = _TAIL_REPS.match(text)
        if not m:
            return None
        name, reps, unit = m.group(1), m.group(2), m.group(3)
    name = name.strip(" -—:·,")
    if not name or not re.search(r"[^\W\d_]", name):
        return None
    return Row(name=name, sets=1, reps=max(1, int(reps)), time=bool(unit), load_kg=load,
               rpe=rpe, rest_s=0, notes=notes)


def _read_txt(path: Path, round_rest: int = 90) -> Loaded:
    title = path.stem
    blocks: list[dict] = []
    cur: dict | None = None                  # o circuito aberto
    seen = False
    for line in path.read_text(encoding="utf-8-sig", errors="replace").splitlines():
        if not line.strip():
            continue
        hdr = round_header(line)
        if hdr:
            cur = {"kind": "circuit", "rounds": hdr[0],
                   "rest_s": hdr[1] if hdr[1] is not None else round_rest, "rows": []}
            blocks.append(cur)
            seen = True
            continue
        r = _row_from_line(line)
        if r:                                # «Supino 4x8»: um exercício à parte
            cur = None
            blocks.append({"kind": "single", "rounds": 1, "rest_s": 0, "rows": [r]})
            seen = True
            continue
        if cur is not None:
            r = circuit_row(line)
            if r:
                cur["rows"].append(r)
                continue
        if not seen:
            title = line.strip()
        seen = True
    blocks = [b for b in blocks if b["rows"]]
    rows: list[Row] = []
    for b in blocks:
        for r in b["rows"]:
            if b["kind"] == "circuit":       # na lista simples: as voltas são as séries
                rows.append(Row(name=r.name, sets=b["rounds"], reps=r.reps, time=r.time,
                                load_kg=r.load_kg, rpe=r.rpe, rest_s=b["rest_s"],
                                notes=r.notes))
            else:
                rows.append(r)
    has_circuit = any(b["kind"] == "circuit" for b in blocks)
    return Loaded(title, rows, "txt", blocks if has_circuit else [])


# ------------------------------------------------------------------- json


def _read_json(path: Path) -> Loaded:
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except ValueError as e:
        raise ImportError_(tr(".json inválido: {e}", "invalid .json: {e}", e=e)) from e
    if isinstance(data, list):
        data = {"exercicios": data}
    title = data.get("treino") or data.get("name") or data.get("nome") or path.stem
    rows: list[Row] = []
    for x in data.get("exercicios") or data.get("exercises") or []:
        name = x.get("nome") or x.get("name") or x.get("exercicio") or x.get("exercise")
        if not name:
            continue
        reps = x.get("reps") or x.get("repeticoes") or 10
        is_time = isinstance(reps, str) and reps.strip().endswith("s")
        rows.append(Row(name=str(name), sets=int(_num(x.get("series") or x.get("sets") or 3) or 3),
                        reps=int(_num(reps) or 10), time=is_time,
                        load_kg=_num(x.get("carga_kg") or x.get("load_kg") or x.get("carga")),
                        rpe=_num(x.get("rpe")),
                        rest_s=int(_num(x.get("descanso_s") or x.get("rest_s") or 90) or 90),
                        notes=x.get("notas") or x.get("notes")))
    for b in data.get("blocos") or data.get("blocks") or []:         # o export da Perennia
        name = b.get("nome") or b.get("name")
        t = parse_target(str(b.get("alvo") or b.get("target") or ""))
        if name and "sets" in t:
            rows.append(Row(name=str(name), sets=t["sets"], reps=t["reps"],
                            time=t.get("time", False), load_kg=t.get("load_kg"),
                            rpe=t.get("rpe"), rest_s=t.get("rest_s", 90),
                            notes=b.get("objetivo") or None))
    return Loaded(str(title), rows, "json")


# -------------------------------------------------------------------- csv

_ALIASES = {"name": ("exercicio", "exercise", "nome", "name"),
            "sets": ("series", "sets", "serie"),
            "reps": ("reps", "repeticoes", "repetitions"),
            "load": ("carga_kg", "carga", "load", "load_kg", "kg", "peso"),
            "rpe": ("rpe",), "rest": ("descanso_s", "descanso", "rest", "rest_s"),
            "notes": ("notas", "notes", "nota")}


def _read_csv(path: Path) -> Loaded:
    text = path.read_text(encoding="utf-8-sig", errors="replace")
    head = text.splitlines()[0] if text.strip() else ""
    delim = max((";", ",", "\t"), key=head.count)
    rows_raw = list(csv.reader(io.StringIO(text), delimiter=delim))
    if not rows_raw:
        raise ImportError_(tr("o .csv está vazio", "the .csv is empty"))
    cols = [_fold(c).replace(" ", "_") for c in rows_raw[0]]
    idx = {k: next((cols.index(a) for a in als if a in cols), None) for k, als in _ALIASES.items()}
    if idx["name"] is None:
        raise ImportError_(tr("falta a coluna «exercicio»", "the “exercicio” column is missing"))
    rows = []
    for r in rows_raw[1:]:
        def cell(k):
            i = idx[k]
            return r[i].strip() if i is not None and i < len(r) else ""
        if not cell("name"):
            continue
        reps = cell("reps")
        rows.append(Row(name=cell("name"), sets=int(_num(cell("sets")) or 3),
                        reps=int(_num(reps) or 10), time=reps.lower().endswith("s"),
                        load_kg=_num(cell("load")), rpe=_num(cell("rpe")),
                        rest_s=int(_num(cell("rest")) or 90), notes=cell("notes") or None))
    return Loaded(path.stem, rows, "csv")


# -------------------------------------------------------------------- fit


def _read_fit(path: Path) -> Loaded:
    from . import fit
    try:
        msgs = fit.read_messages(path)
    except Exception as e:
        raise ImportError_(tr(".fit inválido: {e}", "invalid .fit: {e}", e=e)) from e
    title, steps = path.stem, []
    for num, f in msgs:
        if num == 26:
            title = f.get(8) or title
        elif num == 27:
            steps.append(f)
    if not steps:
        raise ImportError_(tr("o .fit não é um treino", "the .fit is not a workout"))
    rows: list[Row] = []
    for f in steps:
        dt = f.get(1)
        if dt == 6:                                  # «repetir desde o passo N, X vezes»
            start, times = int(f.get(2, 0)), int(f.get(4, 1))
            for r in rows[start:]:
                r.sets = max(r.sets, times)
            continue
        name = f.get(8) or ""
        if not name or f.get(7) in (1, 4):           # sem nome ou descanso: não é exercício
            if rows and f.get(7) in (1, 4) and dt == 0:
                rows[-1].rest_s = int((f.get(2) or 0) / 1000)
            continue
        if dt == 29:                                  # duração em repetições
            rows.append(Row(name=str(name), reps=int(f.get(2) or 10)))
        elif dt == 0:                                 # por tempo
            rows.append(Row(name=str(name), reps=int((f.get(2) or 40000) / 1000), time=True))
        else:
            rows.append(Row(name=str(name)))
    return Loaded(str(title), rows, "fit")


# --------------------------------------------------------------- API


def read(path, round_rest: int = 90) -> Loaded:
    """`round_rest`: o descanso no fim de cada volta de um circuito que o ficheiro não diz
    (a opção `strength_import_round_rest_s`)."""
    path = Path(path)
    ext = path.suffix.lower()
    if ext == ".csv":
        loaded = _read_csv(path)
    elif ext == ".json":
        loaded = _read_json(path)
    elif ext in (".txt", ".md"):
        loaded = _read_txt(path, round_rest)
    elif ext == ".fit":
        loaded = _read_fit(path)
    else:
        raise ImportError_(tr("formato não suportado: {e}", "unsupported format: {e}", e=ext))
    if not loaded.rows:
        raise ImportError_(tr("não encontrei exercícios neste ficheiro",
                              "I found no exercises in this file"))
    return loaded


def scan(folders: list[str] | None = None) -> list[Path]:
    """Os ficheiros de treino de força de `data/in/treinos` (ou das pastas dadas)."""
    import os
    from .workout_files import PER_FOLDER, default_folders
    if folders is None:
        folders = default_folders("workouts")
    found: list[Path] = []
    for folder in dict.fromkeys(folders):
        base = Path(os.path.expanduser(folder))
        if base.is_dir():
            # (um «*.perennia-plan.json» é um plano de X semanas, não um treino)
            found.extend(sorted(p for p in base.iterdir()
                                if p.is_file() and p.suffix.lower() in EXTS
                                and not p.name.lower().endswith((".perennia-plan.json",
                                                                 ".perennia-plan.csv"))
                                and not p.name.upper().startswith("FORMATO-DO-PLANO")
                                )[:PER_FOLDER])
    return found


def kit_in_name(name: str) -> list[str]:
    """O material que o nome do exercício refere: «Hip thrust com sandbag» → ["sandbag"]."""
    from . import inventory
    low = f" {_fold(name)} "
    out = []
    for kind, (pt, en, _g) in inventory.KINDS.items():
        words = {_fold(pt), _fold(en), kind.replace("_", " ")}
        if any(re.search(rf"(?<![\w]){re.escape(w)}s?(?![\w])", low) for w in words if w):
            out.append(kind)
    return out


def resolve_exercise(db, name: str, modality: str, measure: str) -> int:
    """O id do exercício com este nome (sem contar acentos nem maiúsculas); se não houver,
    cria-o na modalidade (com o material que o nome refere)."""
    from . import gym
    gym.ensure(db)
    low = _fold(name)
    kit = set(kit_in_name(name))
    exs = gym.exercises(db, include_archived=True)
    for e in exs:
        if _fold(e["name"]) == low:
            return e["id"]
    # «Supino» acha «Supino com barra»; mas «Hip thrust com sandbag» não é o «Hip thrust» com
    # barra: um material que o nome refere tem de estar no exercício; e os da modalidade primeiro
    near = [e for e in exs if low and (low in _fold(e["name"]) or _fold(e["name"]) in low)
            and kit <= set(e.get("equipment") or ()) | set(kit_in_name(e["name"]))]
    near.sort(key=lambda e: modality not in (e.get("modalities") or ()))
    if near:
        return near[0]["id"]
    like = _closest(exs, low)
    return gym.save_exercise(db, None, name=name.strip(), mods=[modality],
                             group=(like or {}).get("category") or "full", measure=measure,
                             equipment=sorted(kit))


def _closest(exs: list[dict], low: str) -> dict | None:
    """O exercício mais parecido, para o grupo muscular de um exercício novo: um nome dentro do
    outro, ou o que começa pelas mesmas 2 palavras ou mais («Supino inclinado com sandbag» →
    «Supino inclinado com barra», peito)."""
    for e in exs:
        f = _fold(e["name"])
        if low and (low in f or f in low):
            return e
    words = [w for w in low.split() if w not in ("com", "de", "a", "na", "no", "with")]
    best, n_best = None, 1
    for e in exs:
        ew = [w for w in _fold(e["name"]).split() if w not in ("com", "de", "a", "na", "no",
                                                               "with")]
        n = 0
        while n < min(len(words), len(ew)) and words[n] == ew[n]:
            n += 1
        if n > n_best:
            best, n_best = e, n
    return best


def to_struct(db, loaded: Loaded, modality: str) -> dict:
    """(ronda 53) Os blocos do ficheiro como uma estrutura do construtor por blocos: um
    circuito tem uma série por exercício e as voltas; o descanso fica no fim de cada volta."""
    from . import strength_builder as sb
    struct = sb.empty()
    for b in loaded.blocks:
        circuit = b["kind"] == "circuit"
        exs = []
        for r in b["rows"]:
            eid = resolve_exercise(db, r.name, modality, "time" if r.time else "reps")
            row = db.conn.execute("SELECT name FROM exercises WHERE id = ?", (eid,)).fetchone()
            params = ["time", "rest"] if r.time else ["reps", "load", "rest"]
            if r.rpe is not None:
                params.insert(-1, "rpe")
            one = {p: None for p in params}
            if r.time:
                one["time"] = r.reps
            else:
                one["reps"], one["load"] = r.reps, r.load_kg
            if r.rpe is not None:
                one["rpe"] = r.rpe
            one["rest"] = 0 if circuit else r.rest_s
            exs.append({"exercise_id": eid, "name": row["name"] if row else r.name,
                        "notes": r.notes or "", "params": params,
                        "sets": [dict(one) for _ in range(1 if circuit else max(1, r.sets))]})
        struct["blocks"].append({"kind": "circuit" if circuit else "single",
                                 "rounds": b["rounds"] if circuit else 1,
                                 "rest_s": b["rest_s"] if circuit else 0, "notes": "",
                                 "exercises": exs})
    return sb.normalize(struct)


def save(db, loaded: Loaded, modality: str = "strength", keep: bool = True) -> str:
    """Grava o treino na modalidade (visível na lista se `keep`, senão só para a sessão)."""
    from . import gym
    if loaded.has_circuits():
        from . import strength_builder as sb
        return sb.save(db, None, loaded.name, to_struct(db, loaded, modality), modality,
                       hidden=not keep)
    items = []
    for r in loaded.rows:
        eid = resolve_exercise(db, r.name, modality, "time" if r.time else "reps")
        items.append({"exercise_id": eid, "sets": r.sets, "reps": r.reps, "load_kg": r.load_kg,
                      "rpe": r.rpe, "rest_s": r.rest_s, "notes": r.notes})
    return gym.save_plan(db, None, loaded.name, None, items, modality, hidden=not keep)
