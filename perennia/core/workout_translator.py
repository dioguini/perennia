"""(ronda 59) Tradutor de treinos: texto (corrido ou por pontos) → treino da Perennia.

Escreve-se (ou cola-se) o treino como vier de um treinador, de uma revista ou de uma
mensagem, e o tradutor devolve a estrutura do construtor por blocos do ginásio
(`strength_builder`): blocos (exercício único, superset, circuito, aquecimento, retorno
à calma), exercícios e uma linha por série, com repetições, tempo, distância, carga,
% da 1RM, RPE, RIR e descanso.

O que percebe (em português e em inglês, com ou sem acentos):

* **por pontos** — «- Supino com barra 4x8 60 kg», «1. Agachamento 5×5 @ 100», «A1) …»;
* **texto corrido** — «Faz 3 séries de 10 repetições de agachamento com 60 kg, descanso
  2 min. Depois prancha 3 x 45 s»;
* séries × repetições (`4x8`, `4 × 8-10`, `3x12/10/8`, «3 séries de 10»), por tempo
  (`3x30 s`, «1 minuto de prancha»), por distância (`4x20 m`), até à falha (`3xmax`,
  «até à falha», AMRAP);
* carga (`60 kg`, `40/45/50 kg`, `@ 100`, `2x16 kg`, lb → kg), `% 1RM`, RPE, RIR, cadência;
* descanso (`descanso 90 s`, `rest 1:30`, «2' entre séries», «15 s entre exercícios»);
* supersets («Superset: supino 3x10 + remada 3x10», A1/A2, «bi-série»), circuitos
  («Circuito 4 voltas:», «3 rounds de:», AMRAP, EMOM), aquecimento e retorno à calma;
* vários treinos num texto («Dia 1», «Treino A», «Day 2») e um título na 1.ª linha.

É local e determinístico (sem IA, nada sai do computador). As linhas que não percebe não
se perdem: vêm numa lista à parte e, se a opção estiver ligada, ficam nas instruções do
treino. Os exercícios procuram-se pelo nome (sem acentos nem maiúsculas, com sinónimos em
inglês e do Brasil e os da opção `translator_aliases`); os que não existem criam-se na
modalidade (se a opção `translator_create_missing` estiver ligada).
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

from .i18n import tr

# ===================================================================== opções


@dataclass
class Cfg:
    sets: int = 3                  # séries quando o texto não diz
    reps: int = 10                 # repetições quando o texto não diz
    rest_s: int = 90               # descanso entre séries
    group_rest_s: int = 90         # descanso no fim de cada volta de um superset
    round_rest_s: int = 90         # descanso no fim de cada volta de um circuito
    range_pick: str = "low"        # «8-10»: low · high · mid
    create_missing: bool = True    # criar os exercícios que não existem
    unknown_to_notes: bool = True  # as linhas por perceber vão para as instruções
    split_days: bool = True        # «Dia 1», «Treino A»… = treinos à parte
    max_chars: int = 8000
    aliases: str = ""              # «nome=exercício; nome=exercício»


def cfg_from(db) -> Cfg:
    from . import options as op
    g = (lambda k: op.get(db, k))
    return Cfg(sets=g("translator_sets"), reps=g("translator_reps"),
               rest_s=g("translator_rest_s"), group_rest_s=g("translator_superset_rest_s"),
               round_rest_s=g("translator_round_rest_s"), range_pick=g("translator_range"),
               create_missing=g("translator_create_missing"),
               unknown_to_notes=g("translator_unknown_to_notes"),
               split_days=g("translator_split_days"), max_chars=g("translator_max_chars"),
               aliases=g("translator_aliases"))


# ===================================================================== modelo


@dataclass
class TEx:
    """Um exercício lido do texto."""
    name: str
    line: int = 0
    sets: int | None = None            # séries ditas no texto
    reps: list | None = None           # por série (ou uma para todas)
    rng: tuple | None = None           # «8-10»
    amrap: bool = False
    time: list | None = None           # s, por série
    dist: list | None = None           # m, por série
    load: list | None = None           # kg, por série
    pct: list | None = None            # % 1RM, por série
    rpe: float | None = None
    rir: int | None = None
    rest: int | None = None            # entre séries
    rest_ex: int | None = None         # entre exercícios (superset / circuito)
    rest_round: int | None = None      # no fim da volta
    notes: list = field(default_factory=list)
    bare: bool = False                 # só um nome, sem nada prescrito
    sets_hint: int | None = None       # (num circuito) «4x10» = 4 voltas de 10
    # depois de procurar na base
    exercise_id: int | None = None
    match: str = ""                    # o nome do exercício encontrado (ou o novo)
    new: bool = False

    def has_target(self) -> bool:
        return bool(self.sets or self.reps or self.time or self.dist or self.amrap
                    or self.load or self.pct or self.rng)


@dataclass
class TBlock:
    kind: str = "single"               # single · superset · circuit · warmup · cooldown
    rounds: int | None = None
    rest_s: int | None = None
    sets: int | None = None            # «Superset 3x10»: o que os exercícios herdam
    reps: list | None = None
    time: list | None = None
    notes: list = field(default_factory=list)
    exs: list = field(default_factory=list)
    line: int = 0
    label: str = ""                    # «A» (A1/A2…)
    rest_ex: int | None = None         # descanso entre exercícios (vale para todos)


@dataclass
class TWorkout:
    name: str = ""
    blocks: list = field(default_factory=list)
    notes: list = field(default_factory=list)     # instruções (objetivo, notas…)


@dataclass
class Result:
    workouts: list = field(default_factory=list)
    unknown: list = field(default_factory=list)   # [(n.º da linha, texto, motivo)]
    truncated: bool = False
    title: str = ""
    title_ex: TEx | None = None        # a 1.ª linha só com um nome (título ou exercício?)

    def n_exercises(self) -> int:
        return sum(len(b.exs) for w in self.workouts for b in w.blocks)

    def new_exercises(self) -> list[str]:
        return list(dict.fromkeys(e.match for w in self.workouts for b in w.blocks
                                  for e in b.exs if e.new))


# ================================================================ texto base


def _fold_char(c: str) -> str:
    s = unicodedata.normalize("NFKD", c)
    s = "".join(x for x in s if not unicodedata.combining(x)).casefold()
    return s if len(s) == 1 else c.lower()[:1] or " "


def fold(text: str) -> str:
    """Sem acentos e em minúsculas, **com o mesmo comprimento** (para cortar o original)."""
    return "".join(_fold_char(c) for c in text)


_SPACES = str.maketrans({"\u00a0": " ", "\u2009": " ", "\u202f": " ", "\t": " ",
                         "\u2019": "'", "\u2018": "'", "\u2032": "'", "\u00b4": "'",
                         "\u201d": '"', "\u201c": '"', "\u2033": '"', "\u00d7": "x",
                         "\u2013": "-", "\u2014": "-", "\u2012": "-", "\u2212": "-",
                         "\u2022": "-", "\u25cf": "-", "\u25aa": "-", "\u2023": "-"})

_NUMWORDS = {"um": 1, "uma": 1, "dois": 2, "duas": 2, "tres": 3, "quatro": 4, "cinco": 5,
             "seis": 6, "sete": 7, "oito": 8, "nove": 9, "dez": 10, "onze": 11, "doze": 12,
             "treze": 13, "catorze": 14, "quatorze": 14, "quinze": 15, "vinte": 20,
             "trinta": 30, "quarenta": 40, "cinquenta": 50, "sessenta": 60, "noventa": 90,
             "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
             "eight": 8, "nine": 9, "ten": 10, "twelve": 12, "fifteen": 15, "twenty": 20,
             "thirty": 30, "forty": 40, "sixty": 60}
_UNIT_WORDS = (r"series|serie|sets?|reps?|repeticoes|repeticao|repetitions|voltas?|rondas?|"
               r"rounds?|minutos?|mins?|minutes?|segundos?|seconds?|seg|vezes|times|x|kg|"
               r"quilos|metros|meters")
_NW = "|".join(sorted(_NUMWORDS, key=len, reverse=True))
_NUMWORD_RX = re.compile(r"\b(" + _NW + r")\b(?=\s+(?:de\s+)?(?:" + _UNIT_WORDS + r")\b)|"
                         r"(?:series|sets|voltas|rondas|rounds)\s+(?:de|of)\s+(" + _NW + r")\b")


def _prep(text: str) -> str:
    text = unicodedata.normalize("NFC", text or "").translate(_SPACES).replace("\r", "")
    # ninguém escreve números de 7 algarismos num treino: cortá-los deixa as expressões
    # regulares lineares (um «1111…» de 40 000 algarismos levava minutos)
    text = re.sub(r"\d{7,}", lambda m: m.group()[:6], text)
    # «três séries» → «3 séries» (só antes de uma unidade: «a uma perna» fica)
    low = fold(text)
    out, last = [], 0
    for m in _NUMWORD_RX.finditer(low):
        g = 1 if m.group(1) else 2
        out.append(text[last:m.start(g)])
        out.append(str(_NUMWORDS[m.group(g)]))
        last = m.end(g)
    out.append(text[last:])
    return "".join(out)


def _f(s: str) -> float:
    return float(s.replace(",", "."))


def _nums(s: str) -> list[float]:
    return [_f(x) for x in re.findall(r"\d+(?:[.,]\d+)?", s)]


# =============================================================== durações

_DUR_UNIT = (r"(?:segundos?|segs?|secs?|seconds?|s|''|\"|minutos?|mins?|minutes?|'|"
             r"horas?|hours?|h)")
# «1:30», «1'30''», «2 min 30 s», «45 s», «2'», «90''»
DUR = (r"(?:\d+\s*:\s*\d{2}(?!\d)|\d+\s*'\s*\d{1,2}\s*(?:''|\")?|"
       r"\d+(?:[.,]\d+)?\s*" + _DUR_UNIT + r"(?:\s*\d+\s*(?:segundos?|segs?|s|''|\"))?)"
       r"(?![a-z0-9])")


def dur_s(text: str) -> int | None:
    """«1:30» → 90; «2 min 30 s» → 150; «45''» → 45; «2'» → 120; «1,5 min» → 90."""
    t = fold(text).strip()
    m = re.fullmatch(r"(\d+)\s*:\s*(\d{2})", t)
    if m:
        return int(m.group(1)) * 60 + int(m.group(2))
    m = re.fullmatch(r"(\d+)\s*'\s*(\d{1,2})\s*(?:''|\")?", t)
    if m:
        return int(m.group(1)) * 60 + int(m.group(2))
    m = re.fullmatch(r"(\d+(?:[.,]\d+)?)\s*(" + _DUR_UNIT[3:-1] + r")"
                     r"(?:\s*(\d+)\s*(?:segundos?|segs?|s|''|\"))?", t)
    if not m:
        return None
    v, u = _f(m.group(1)), m.group(2)
    if u.startswith(("min", "'")) and u != "''":
        v *= 60
    elif u.startswith("h"):
        v *= 3600
    extra = int(m.group(3)) if m.group(3) else 0
    return int(round(v)) + extra


# ================================================================== leitor


class _Scan:
    """O texto de um exercício: as regras vão tirando o que percebem; o que sobra é o nome."""

    def __init__(self, text: str):
        self.text = text
        self.low = fold(text)
        self.used = [False] * len(text)

    def find(self, rx: re.Pattern):
        for m in rx.finditer(self.low):
            if m.end() > m.start() and not any(self.used[m.start():m.end()]):
                yield m

    def first(self, rx: re.Pattern):
        return next(self.find(rx), None)

    def take(self, m, g: int = 0) -> str:
        a, b = m.span(g)
        for i in range(a, b):
            self.used[i] = True
        return self.text[a:b]

    def first_masked(self, rx: re.Pattern):
        """Como `first`, mas no texto sem o que já se tirou («3 séries de 20 X» → «de 20 X»)."""
        masked = "".join(" " if u else c for c, u in zip(self.low, self.used))
        for m in rx.finditer(masked):
            if not any(self.used[i] for i in range(*m.span(1))):
                return m
        return None

    def left(self) -> str:
        return "".join(" " if u else c for c, u in zip(self.text, self.used))


_SCOPE = (r"(?:\s*(?:de\s+)?(entre\s+(?:as\s+|os\s+)?(?:series|sets|voltas|rondas|rounds|"
          r"exercicios|exercises|blocos)|between\s+(?:sets|rounds|exercises)|"
          r"(?:no\s+)?fim\s+(?:de\s+)?(?:cada\s+)?(?:volta|ronda|round)|"
          r"(?:after|at\s+the\s+end\s+of)\s+(?:each\s+)?round|por\s+(?:volta|ronda)))?")
_REST_WORD = (r"(?:descanso|descansos|descansar|descansa|rest|recuperacao|recuperar|recupera|"
              r"intervalo|pausa|recovery|repouso)")
RX_REST1 = re.compile(_REST_WORD + r"\s*(?:de|of|:|=|-)?\s*(?:(" + DUR + r")|(\d+)(?![\d.,]))"
                      + _SCOPE)
RX_REST2 = re.compile(r"(" + DUR + r")\s*(?:de\s+)?" + _REST_WORD + _SCOPE)
RX_REST3 = re.compile(r"(" + DUR + r")\s*(entre\s+(?:as\s+|os\s+)?(?:series|sets|voltas|rondas|"
                      r"rounds|exercicios|exercises)|between\s+(?:sets|rounds|exercises))")
RX_RPE = re.compile(r"@?\s*rpe\s*[:=]?\s*(\d+(?:[.,]\d)?)(?:\s*(?:-|a|/|to)\s*(\d+(?:[.,]\d)?))?")
RX_RIR = re.compile(r"rir\s*[:=]?\s*(\d+)(?:\s*-\s*\d+)?|(?<![x\d])(\d+)\s*rir\b")
RX_TEMPO = re.compile(r"(?:tempo|cadencia|cadence)\s*[:=]?\s*(\d(?:\s*[-.]?\s*[\dx]){2,3})")
RX_PCT = re.compile(r"(\d+(?:[.,]\d+)?(?:\s*/\s*\d+(?:[.,]\d+)?){0,30})\s*%\s*(?:(?:de|da|do|of)"
                    r"\s+(?:a\s+|o\s+)?)?(?:1\s*rm|rm)?")
RX_LOAD_N = re.compile(r"(\d)\s*x\s*(\d+(?:[.,]\d+)?)\s*(kgs?|quilos?|kilos?|lbs?|libras?)"
                       r"(?![a-z])")
RX_LOAD = re.compile(r"(?:\+\s*)?(\d+(?:[.,]\d+)?(?:\s*/\s*\d+(?:[.,]\d+)?){0,30})\s*"
                     r"(kgs?|quilos?|kilos?|lbs?|libras?)(?![a-z])")
RX_AT = re.compile(r"@\s*(\d+(?:[.,]\d+)?)(?!\s*(?:%|kg|rpe|\d))")
RX_SXR = re.compile(
    r"(?<![\d.,])(\d{1,2})\s*(?:x|\*)\s*(?:"
    r"(max(?:imo)?|amrap|falha|failure|ate\s+(?:a\s+)?falha(?:r)?|to\s+failure)|"
    r"(\d+\s*:\s*\d{2}|\d+\s*'\s*\d{1,2}\s*(?:''|\")?)|"
    r"(\d+(?:\s*/\s*\d+){1,30})|"
    r"(\d+(?:[.,]\d+)?)(?:\s*(?:-|a|to)\s*(\d+))?)"
    r"(?:\s*(" + _DUR_UNIT[3:-1] + r"|m|metros|meters|km)(?![a-z0-9]))?"
    r"(?:\s*(?:reps?|repeticoes|repetitions|rep)\b)?")
RX_SETS = re.compile(r"(?<![\d.,])(\d{1,2})\s*(?:series|serie|sets?|vezes|times)\b")
RX_REPS = re.compile(r"(?<![\d.,])(\d+)(?:\s*(?:-|a|to)\s*(\d+))?\s*(?:repeticoes|repeticao|"
                     r"reps?|repetitions)\b")
RX_PYR = re.compile(r"(?<![\d.,])(\d+(?:\s*[-/]\s*\d+){2,30})(?!\s*(?:%|kg|lb))"
                    r"(?:\s*(?:reps?|repeticoes)\b)?")
RX_AMRAP = re.compile(r"ate\s+(?:a\s+|à\s+)?falha(?:r)?|ate\s+falhar|ao\s+maximo|"
                      r"max(?:imo)?\s+(?:de\s+)?reps|amrap|to\s+failure|as\s+many\s+as\s+possible")
RX_TIME = re.compile(r"(" + DUR + r")")
RX_DIST = re.compile(r"(?<![\d.,])(\d+(?:[.,]\d+)?)\s*(m|metros|meters|km)(?![a-z0-9])")
RX_LEAD = re.compile(r"^\s*(?:(?:de|of)\s+)?(\d{1,3})\s*(?:x\s+)?(?=[^\W\d_])")
RX_TAIL = re.compile(r"(?<=[^\W\d_])[\s,:]+(\d{1,3})\s*$")
RX_SIDE = re.compile(r"(?:por|cada|de\s+cada)\s+(?:perna|lado|braco|mao)|"
                     r"(?:each|per)\s+(?:side|leg|arm)|/\s*lado")
RX_BW = re.compile(r"peso\s+(?:do\s+)?corp(?:o|oral)|com\s+o\s+peso\s+do\s+corpo|bodyweight|"
                   r"\bbw\b|sem\s+peso|sem\s+carga")
RX_PAREN = re.compile(r"\(([^()]*)\)")

_EDGE = {"de", "do", "da", "dos", "das", "com", "em", "no", "na", "e", "a", "o", "os", "as",
         "faz", "fazer", "faca", "fazes", "fazem", "mais", "then", "of", "with", "and", "the",
         "x", "depois", "seguido", "por", "para", "cada", "each", "set", "sets", "series",
         "serie", "reps", "rep", "repeticoes", "repeticao", "vezes", "total",
         "@", "+", "-", "at", "on", "for", "per", "entre", "between", "ate", "agora",
         "ainda", "tambem", "also", "uns", "umas", "um", "uma", "exercicio", "exercicios",
         "exercise", "seguir", "voltas", "volta", "rondas", "ronda", "rounds", "round",
         "descanso", "rest", "seg", "segundos", "minutos", "min", "s"}


def _scope(text: str | None) -> str:
    t = fold(text or "")
    if not t:
        return "set"
    if "exerc" in t:
        return "ex"
    if any(w in t for w in ("volta", "ronda", "round", "fim", "bloco")):
        return "round"
    return "set"


def _rest_value(m, dur_g: int, num_g: int | None) -> int | None:
    if m.group(dur_g):
        return dur_s(m.group(dur_g))
    if num_g and m.group(num_g):
        v = int(m.group(num_g))
        return v * 60 if v <= 5 else v          # «descanso 2» = 2 min; «descanso 90» = 90 s
    return None


def _lb(v: float, unit: str) -> float:
    return round(v * 0.45359237 / 0.5) * 0.5 if unit.startswith(("lb", "libra")) else v


def _set_rest(ex: TEx, v: int | None, scope: str) -> None:
    if v is None:
        return
    v = max(0, min(3600, v))
    if scope == "ex":
        ex.rest_ex = v
    elif scope == "round":
        ex.rest_round = v
    else:
        ex.rest = v


def parse_item(text: str, line: int = 0) -> TEx:
    """Um exercício: «Supino com barra 4x8-10 @ 60 kg RPE 8, descanso 2 min» → TEx. O nome é
    o que sobra (vazio se a linha só tiver prescrição: «descanso 2 min»)."""
    sc = _Scan(text.translate(_SPACES))
    ex = TEx(name="", line=line)
    # descanso
    for m in sc.find(RX_REST1):
        _set_rest(ex, _rest_value(m, 1, 2), _scope(m.group(3)))
        sc.take(m)
    for m in sc.find(RX_REST2):
        _set_rest(ex, _rest_value(m, 1, None), _scope(m.group(2)))
        sc.take(m)
    for m in sc.find(RX_REST3):
        _set_rest(ex, _rest_value(m, 1, None), _scope(m.group(2)))
        sc.take(m)
    m = sc.first(RX_TEMPO)
    if m:
        ex.notes.append(tr("cadência {t}", "tempo {t}", t=re.sub(r"\s+", "", m.group(1))))
        sc.take(m)
    # carga
    m = sc.first(RX_PCT)
    if m:
        ex.pct = [max(1.0, min(120.0, v)) for v in _nums(m.group(1))]
        sc.take(m)
    m = sc.first(RX_LOAD_N)
    if m:
        w = _lb(_f(m.group(2)), m.group(3))
        ex.load = [w]
        ex.notes.append(f"{m.group(1)} × {w:g} kg")
        sc.take(m)
    m = sc.first(RX_LOAD)
    if m and ex.load is None:
        ex.load = [max(0.0, min(1000.0, _lb(v, m.group(2)))) for v in _nums(m.group(1))]
        sc.take(m)
    m = sc.first(RX_BW)
    if m:
        sc.take(m)
    # séries × repetições
    m = sc.first(RX_SXR)
    if m:
        ex.sets = max(1, min(50, int(m.group(1))))
        unit = (m.group(7) or "").strip()
        if m.group(2):
            ex.amrap = True
        elif m.group(3):
            ex.time = [dur_s(m.group(3)) or 0]
        elif m.group(4):
            vals = [int(v) for v in _nums(m.group(4))]
            if len(vals) == 2 and vals[0] == vals[1]:
                ex.reps = [vals[0]]                   # «3x10/10»: 10 de cada lado
                ex.notes.append(tr("por lado", "per side"))
            else:
                ex.reps = vals
        else:
            lo = _f(m.group(5))
            hi = int(m.group(6)) if m.group(6) else None
            if unit and unit in ("m", "metros", "meters", "km"):
                ex.dist = [int(round(lo * (1000 if unit == "km" else 1)))]
            elif unit:
                ex.time = [dur_s(f"{m.group(5)} {unit}") or int(lo)]
            elif hi is not None and hi > lo:
                ex.rng = (int(lo), hi)
            else:
                ex.reps = [int(lo)]
        sc.take(m)
    # esforço (depois das séries: «3x10 RIR 2» não é «10 RIR»)
    m = sc.first(RX_RPE)
    if m:
        ex.rpe = max(1.0, min(10.0, _f(m.group(2) or m.group(1))))
        sc.take(m)
    m = sc.first(RX_RIR)
    if m:
        ex.rir = max(0, min(10, int(m.group(1) or m.group(2))))
        sc.take(m)
    m = sc.first(RX_AT)
    if m:
        v = _f(m.group(1))
        if v <= 10 and ex.rpe is None:
            ex.rpe = v
        elif ex.load is None and v > 10:
            ex.load = [min(1000.0, v)]
        sc.take(m)
    if ex.sets is None:
        m = sc.first(RX_SETS)
        if m:
            ex.sets = max(1, min(50, int(m.group(1))))
            sc.take(m)
    if not (ex.reps or ex.rng or ex.amrap or ex.time or ex.dist):
        m = sc.first(RX_PYR)
        if m:
            ex.reps = [int(v) for v in _nums(m.group(1))]
            sc.take(m)
    if not (ex.reps or ex.rng or ex.amrap or ex.time or ex.dist):
        m = sc.first(RX_REPS)
        if m:
            lo, hi = int(m.group(1)), (int(m.group(2)) if m.group(2) else None)
            if hi is not None and hi > lo:
                ex.rng = (lo, hi)
            else:
                ex.reps = [lo]
            sc.take(m)
    m = sc.first(RX_AMRAP)
    if m:
        ex.amrap = True
        ex.reps = None
        sc.take(m)
    if not (ex.reps or ex.rng or ex.amrap or ex.time or ex.dist):
        m = sc.first(RX_TIME)
        if m:
            ex.time = [dur_s(m.group(1)) or 0]
            sc.take(m)
    if not (ex.reps or ex.rng or ex.amrap or ex.time or ex.dist):
        m = sc.first(RX_DIST)
        if m:
            v = _f(m.group(1))
            ex.dist = [int(round(v * (1000 if m.group(2) == "km" else 1)))]
            sc.take(m)
    if not (ex.reps or ex.rng or ex.amrap or ex.time or ex.dist):
        m = sc.first_masked(RX_LEAD) or sc.first_masked(RX_TAIL)
        if m:
            ex.reps = [max(1, int(m.group(1)))]
            sc.take(m, 1)
    for m in list(sc.find(RX_SIDE)):
        ex.notes.append(sc.take(m).strip().lower())
    # o que sobra: o nome (e as notas entre parênteses)
    left = sc.left()
    for m in RX_PAREN.finditer(left):
        inner = m.group(1).strip(" ,;:-")
        if re.search(r"[^\W\d_]{2}", inner):
            ex.notes.append(inner)
    ex.name = clean_name(RX_PAREN.sub(" ", left))
    if ex.time:
        ex.time = [max(1, min(7200, t)) for t in ex.time]
    ex.bare = bool(ex.name) and not ex.has_target()
    return ex


def clean_name(s: str) -> str:
    s = re.sub(r"[\s,;:·|]+", " ", s).strip(" -–—.:;,·/*+@=|")
    words = s.split()
    while words and fold(words[0]).strip(".:,;") in _EDGE:
        words.pop(0)
    while words and fold(words[-1]).strip(".:,;") in _EDGE:
        words.pop()
    s = " ".join(words).strip(" -–—.:;,·/*+@=|")
    if not re.search(r"[^\W\d_].*[^\W\d_]", s):
        return ""
    return s[:1].upper() + s[1:]


# ============================================================== cabeçalhos

RX_BULLET = re.compile(r"^\s*(?:[-*>+]+|\d{1,2}\s*[.)](?!\d)|\[[ xX]?\])\s*")
RX_LABEL = re.compile(r"^\s*([a-z])\s*(\d{1,2})\s*[.):\-]?\s+")       # A1) · B2.
RX_LETTER = re.compile(r"^\s*([a-z])\s*[.)]\s+")                       # A) · B.
RX_WARM = re.compile(r"^(?:aquecimento|ativacao|activacao|warm[\s-]?up|mobilidade\s+inicial)\b")
RX_COOL = re.compile(r"^(?:retorno\s+a\s+calma|volta\s+a\s+calma|arrefecimento|"
                     r"alongamentos?(?:\s+finais)?|cool[\s-]?down|stretching)\b")
RX_SUPER = re.compile(r"^(?:super[\s-]?set|super[\s-]?serie|bi[\s-]?set|bi[\s-]?serie|"
                      r"tri[\s-]?set|tri[\s-]?serie|giant[\s-]?set|serie\s+gigante|"
                      r"em\s+alternancia|alternad[oa]s?|combinad[oa]s?)\b")
RX_CIRC = re.compile(r"^(?:circuito|circuit|amrap|emom|for\s+time|metcon|wod)\b")
RX_ROUNDS = re.compile(r"(?<![\d.,])(\d{1,2})\s*(?:x\s*)?(?:voltas?|rondas?|rounds?)\b|"
                       r"\bx\s*(\d{1,2})\b(?!\s*(?:kg|%|s\b|min|reps))")
RX_ROUNDS_HEAD = re.compile(r"^(\d{1,2})\s*(?:x\s*)?(?:voltas?|rondas?|rounds?)\b")
RX_SETS_HEAD = re.compile(r"^(\d{1,2})\s*(?:series|sets)\s*(?:de|of)?\s*:")
RX_DAY = re.compile(r"^(?:dia|day|treino|workout|sessao|session|semana\s+\d+\s*[-·,]?\s*dia)"
                    r"\s+(\d{1,2}|[a-z]|i{1,3}|iv|v|vi{1,3})\b")
RX_SECTION = re.compile(r"^(?:bloco|parte|block|part|seccao|secao)\s+(\d{1,2}|[a-z])\b")
RX_INFO = re.compile(r"^(?:objetivo|objectivo|goal|notas?|notes?|observacoes|obs|foco|focus|"
                     r"duracao|duration|nota)\s*[:\-]")
RX_EMOM = re.compile(r"^emom\b")
RX_AMRAP_HEAD = re.compile(r"^(?:amrap|for\s+time)\b")
RX_CONNECT = re.compile(r"(?:^|\s|,)(?:e\s+)?(?:depois(?:\s+disso)?|a\s+seguir|seguid[oa]s?\s+de|"
                        r"por\s+fim|finalmente|para\s+terminar|para\s+acabar|no\s+fim|"
                        r"and\s+then|then|followed\s+by|after\s+that|finally)\b[:,]?\s*")


def _strip_bullet(s: str) -> tuple[str, bool]:
    m = RX_BULLET.match(s)
    if m and m.end() < len(s):
        return s[m.end():], True
    return s, False


def _header(text: str):
    """O que um cabeçalho abre: («warmup» | «cooldown» | «superset» | «circuit» | «sets» |
    «day» | «section» | «info», resto do texto depois do cabeçalho) — ou None."""
    low = fold(text).strip()
    for kind, rx in (("warmup", RX_WARM), ("cooldown", RX_COOL), ("superset", RX_SUPER),
                     ("circuit", RX_CIRC)):
        m = rx.match(low)
        if m:
            return kind, m.end()
    m = RX_ROUNDS_HEAD.match(low)
    if m and (":" in low or re.match(r"^\d{1,2}\s*(?:x\s*)?(?:voltas?|rondas?|rounds?)\s*"
                                     r"(?:de|of)?\s*$", low) or len(low) < 40
              and not re.search(r"[^\W\d_]{4,}", low[m.end():].replace("descanso", "")
                                .replace("entre", "").replace("voltas", "")
                                .replace("rest", ""))):
        return "circuit", 0
    m = RX_SETS_HEAD.match(low)
    if m:
        return "sets", 0
    m = RX_DAY.match(low)
    if m and not RX_SXR.search(low):
        return "day", 0
    m = RX_SECTION.match(low)
    if m:
        return "section", 0
    if RX_INFO.match(low):
        return "info", 0
    return None


# ================================================================== frases


def _split_sentences(line: str) -> list[tuple[str, bool]]:
    """Uma linha em frases: [(texto, depois de um conector «depois», «a seguir»…)]."""
    out: list[tuple[str, bool]] = []
    parts = re.split(r"(?<=[.!?;])\s+(?=\S)|;\s*", line)
    for p in parts:
        p = p.strip().rstrip(".!?")
        if not p:
            continue
        low = fold(p)
        last, after = 0, False
        for m in RX_CONNECT.finditer(low):
            chunk = p[last:m.start()].strip(" ,")
            if chunk:
                out.append((chunk, after))
            last, after = m.end(), True
        chunk = p[last:].strip(" ,")
        if chunk:
            out.append((chunk, after))
    return out


PLUS = r"(?<=\S)\s+\+\s+(?!\d+(?:[.,]\d+)?\s*(?:kg|lb|%))"


def _split_items(text: str) -> list[str]:
    """«10 burpees, 15 agachamentos e 20 abdominais» → 3 pedaços; «2,5 kg» fica junto."""
    s = re.sub(r"(?<=\d),(?=\d)", "\x00", text)                # vírgula decimal
    pieces = re.split(r",|\s+(?:e|and|&)\s+(?=\d)|" + PLUS, s)
    return [p.replace("\x00", ",").strip() for p in pieces if p and p.strip()]


def _merge(into: TEx, mod: TEx) -> None:
    """Um pedaço sem nome («descanso 2 min», «60 kg») completa o exercício anterior."""
    for k in ("sets", "reps", "rng", "time", "dist", "load", "pct", "rpe", "rir", "rest",
              "rest_ex", "rest_round"):
        v = getattr(mod, k)
        if v is not None and getattr(into, k) is None:
            setattr(into, k, v)
    if mod.amrap:
        into.amrap = True
    into.notes += [n for n in mod.notes if n not in into.notes]
    into.bare = bool(into.name) and not into.has_target()


# ================================================================== tradução


def _head_info(block: TBlock, text: str) -> None:
    """Voltas, séries, repetições e descanso escritos no cabeçalho de um bloco."""
    low = fold(text)
    m = RX_ROUNDS.search(low)
    if m:
        block.rounds = max(1, min(50, int(m.group(1) or m.group(2))))
    probe = parse_item(text)
    if block.kind == "circuit":
        if RX_EMOM.match(low):
            mins = re.search(r"(\d+)\s*(?:min|minutos|minutes|')", low)
            if mins and not block.rounds:
                block.rounds = max(1, min(60, int(mins.group(1))))
            block.notes.append(tr("EMOM: cada volta começa ao minuto",
                                  "EMOM: each round starts on the minute"))
            block.rest_s = block.rest_s if block.rest_s is not None else 0
        elif RX_AMRAP_HEAD.match(low):
            mins = re.search(r"(\d+)\s*(?:min|minutos|minutes|')", low)
            block.notes.append(tr("AMRAP {m} min: voltas seguidas até acabar o tempo",
                                  "AMRAP {m} min: rounds back to back until time is up",
                                  m=mins.group(1)) if mins else "AMRAP")
            block.rounds = block.rounds or 1
        elif probe.sets and not block.rounds:
            block.rounds = probe.sets
    else:
        m2 = RX_SETS_HEAD.match(low)
        if m2:
            block.sets = int(m2.group(1))
        if probe.sets:
            block.sets = probe.sets
        if probe.reps:
            block.reps = probe.reps
        if probe.time:
            block.time = probe.time
        if block.sets is None and block.rounds:
            block.sets = block.rounds
            block.rounds = None
    rest = probe.rest_round if probe.rest_round is not None else probe.rest
    if rest is not None:
        block.rest_s = rest
    if probe.rest_ex is not None:
        block.rest_ex = probe.rest_ex


def translate(text: str, cfg: Cfg | None = None) -> Result:
    """Lê o texto e devolve os treinos (sem tocar na base: os exercícios procuram-se depois,
    em `resolve`)."""
    cfg = cfg or Cfg()
    res = Result()
    text = text or ""
    if len(text) > cfg.max_chars:
        text, res.truncated = text[:cfg.max_chars], True
    text = _prep(text)
    st = _State(res, cfg)
    for ln, raw in enumerate(text.split("\n"), 1):
        st.line(ln, raw)
    res.workouts = [w for w in res.workouts if w.blocks or w.notes or w.name]
    if not res.workouts:
        res.workouts = [TWorkout()]
    return res


class _State:
    """O que está aberto enquanto se lê o texto, linha a linha."""

    def __init__(self, res: Result, cfg: Cfg):
        self.res, self.cfg = res, cfg
        self.wk = TWorkout()
        res.workouts.append(self.wk)
        self.group: TBlock | None = None     # o superset / circuito / aquecimento aberto
        self.group_line = -1                 # a linha do cabeçalho do grupo
        self.group_bullets = False           # os exercícios do grupo vieram por pontos
        self.label: TBlock | None = None     # o bloco A1/A2…
        self.last: TEx | None = None
        self.pending: list[str] = []         # o nome de uma secção («Força:») para o bloco
        self.seen = False                    # já houve um exercício (ou cabeçalho)

    # ----------------------------------------------------------------- blocos

    def close(self) -> None:
        self.group, self.label = None, None

    def _block(self, kind: str, ln: int, **kw) -> TBlock:
        b = TBlock(kind=kind, line=ln, notes=list(self.pending), **kw)
        self.pending.clear()
        self.wk.blocks.append(b)
        return b

    def new_workout(self, name: str) -> None:
        if self.wk.blocks or self.wk.notes or self.wk.name:
            self.wk = TWorkout()
            self.res.workouts.append(self.wk)
        self.wk.name = name
        self.close()
        self.last = None

    def add(self, ex: TEx, ln: int, label: str | None = None, bullet: bool = False) -> None:
        self.seen = True
        if label:
            if self.label is None or self.label.label != label:
                self.close()
                self.label = self._block("superset", ln, label=label)
            self.label.exs.append(ex)
            self.last = ex
            return
        if self.group is not None and self.group_bullets and not bullet \
                and self.group.line != ln:
            self.close()                    # a lista por pontos do grupo acabou
        g = self.group
        if g is not None and g.kind == "circuit" and ex.sets and ex.sets > 1 and g.rounds \
                and ex.sets != g.rounds and g.line != ln and not bullet:
            self.close()                    # «Supino 4x8» depois de um circuito: à parte
            g = None
        if g is not None:
            if g.kind == "circuit" and ex.sets:
                if not g.rounds:
                    g.rounds = ex.sets
                ex.sets_hint, ex.sets = ex.sets, None
            g.exs.append(ex)
            if bullet:
                self.group_bullets = True
        else:
            self.label = None
            self._block("single", ln).exs.append(ex)
        self.last = ex

    def modifier(self, ex: TEx) -> bool:
        """Um pedaço sem nome: completa o exercício anterior (ou o cabeçalho do grupo)."""
        if not (ex.has_target() or ex.rest is not None or ex.rest_ex is not None
                or ex.rest_round is not None or ex.rpe is not None or ex.rir is not None):
            return False
        if self.last is None:
            if self.group is not None and not self.group.exs:
                _merge_head(self.group, ex)
                return True
            return False
        _merge(self.last, ex)
        if self.group is not None and self.last in self.group.exs \
                and ex.rest_round is not None:
            self.group.rest_s = ex.rest_round
        return True

    # ------------------------------------------------------------------ linhas

    def line(self, ln: int, raw: str) -> None:
        line = raw.strip()
        if not line:                          # a linha vazia fecha o que está aberto
            self.close()
            self.last = None
            return
        body, bullet = _strip_bullet(line)
        low = fold(body)
        label = None
        lab = RX_LABEL.match(low)
        if lab:
            label = lab.group(1).upper()
            body, bullet = body[lab.end():], True
        elif RX_LETTER.match(low) and not RX_SXR.match(low):
            body = body[RX_LETTER.match(low).end():]
            self.close()
        for sent, after in _split_sentences(body):
            if after:                         # «depois», «a seguir»…: o grupo acabou
                self.close()
            self.sentence(ln, sent, label, bullet)

    def sentence(self, ln: int, sent: str, label: str | None, bullet: bool) -> None:
        hd = None if label else _header(sent)
        if hd:
            self.header(ln, sent, *hd)
            return
        pieces = _split_items(sent)
        plus = len(pieces) > 1 and bool(re.search(PLUS, fold(sent)))
        opened = False
        if plus and self.group is None and not label:
            self.group = self._block("superset", ln)        # «supino 3x10 + remada 3x10»
            self.group_line, self.group_bullets, opened = ln, False, True
        title_try = not self.seen and not self.wk.blocks and len(pieces) == 1 \
            and not self.res.title_ex and len(self.res.workouts) == 1 and not label
        for piece in pieces:
            ex = parse_item(piece, ln)
            if ex.name:
                if title_try and ex.bare:     # a 1.ª linha só com um nome: talvez o título
                    self.res.title_ex = ex
                    return
                self.add(ex, ln, label, bullet)
            else:
                self.modifier(ex)
        if opened:
            self.close()

    def header(self, ln: int, sent: str, kind: str, at: int) -> None:
        self.seen = True
        if kind == "day":
            if self.cfg.split_days:
                self.new_workout(clean_title(sent))
            else:
                self.close()
                self.pending.append(clean_title(sent))
            return
        if kind == "info":
            self.wk.notes.append(sent.strip())
            return
        if kind == "section":
            self.close()
            head, _sep, inline = sent.partition(":")
            self.pending.append(clean_title(head))
            for piece in _split_items(inline):
                ex = parse_item(piece, ln)
                if ex.name:
                    self.add(ex, ln)
                else:
                    self.modifier(ex)
            return
        self.close()
        g = self.group = self._block("superset" if kind == "sets" else kind, ln)
        self.group_line, self.group_bullets = ln, False
        self.last = None
        head, sep, inline = sent.partition(":")
        if not sep and (kind in ("warmup", "cooldown") or re.search(PLUS, fold(sent))):
            head, inline = sent[:at], sent[at:]    # «Aquecimento 5 min de bicicleta»
        _head_info(g, head)
        for piece in _split_items(inline):
            ex = parse_item(piece, ln)
            if ex.name:
                self.add(ex, ln)
            else:
                self.modifier(ex)
        if g.exs:
            self.close()        # «Aquecimento: 5 min de bicicleta»: a linha seguinte é outra


def _merge_head(block: TBlock, ex: TEx) -> None:
    """«Superset:» e na frase seguinte «3x12, descanso 60 s»: vale para o bloco."""
    if block.kind == "circuit":
        if ex.sets and not block.rounds:
            block.rounds = ex.sets
    else:
        block.sets = block.sets or ex.sets
        block.reps = block.reps or ex.reps
        block.time = block.time or ex.time
    rest = ex.rest_round if ex.rest_round is not None else ex.rest
    if rest is not None:
        block.rest_s = rest
    if ex.rest_ex is not None:
        block.rest_ex = ex.rest_ex


def clean_title(s: str) -> str:
    s = re.sub(r"^\s*(?:nome|name|titulo|título|title)\s*:\s*", "", s.strip(), flags=re.IGNORECASE)
    s = re.sub(r"\s+", " ", s).strip(" :-–—·#*")
    return s[:80]


# ============================================================= exercícios

# sinónimos: (nome dobrado) → nome do exercício da Perennia (se existir na base)
ALIASES = {
    # inglês
    "squat": "Agachamento com barra", "squats": "Agachamento com barra",
    "back squat": "Agachamento com barra", "front squat": "Agachamento frontal",
    "goblet squat": "Agachamento goblet", "bench": "Supino com barra",
    "bench press": "Supino com barra", "incline bench press": "Supino inclinado com barra",
    "incline bench": "Supino inclinado com barra",
    "dumbbell bench press": "Supino com halteres", "db bench press": "Supino com halteres",
    "deadlift": "Peso morto", "deadlifts": "Peso morto", "rdl": "Peso morto romeno",
    "romanian deadlift": "Peso morto romeno", "sumo deadlift": "Peso morto sumo",
    "ohp": "Press militar", "overhead press": "Press militar", "military press": "Press militar",
    "shoulder press": "Press de ombros com halteres", "pull up": "Elevações (pull-ups)",
    "pull ups": "Elevações (pull-ups)", "pull-up": "Elevações (pull-ups)",
    "pull-ups": "Elevações (pull-ups)", "pullups": "Elevações (pull-ups)",
    "chin up": "Elevações supinadas (chin-ups)", "chin ups": "Elevações supinadas (chin-ups)",
    "chin-ups": "Elevações supinadas (chin-ups)", "push up": "Flexões",
    "push ups": "Flexões", "push-ups": "Flexões", "pushups": "Flexões", "push-up": "Flexões",
    "dips": "Fundos (dips)", "dip": "Fundos (dips)", "plank": "Prancha",
    "side plank": "Prancha lateral", "lunges": "Afundos", "lunge": "Afundos",
    "walking lunges": "Afundos caminhando", "bulgarian split squat": "Agachamento búlgaro",
    "split squat": "Agachamento búlgaro", "leg press": "Prensa de pernas",
    "lat pulldown": "Puxada ao peito", "pulldown": "Puxada ao peito",
    "barbell row": "Remada com barra", "bent over row": "Remada com barra",
    "dumbbell row": "Remada com halter", "db row": "Remada com halter",
    "seated row": "Remada sentada (cabo)", "cable row": "Remada sentada (cabo)",
    "bicep curl": "Curl de bíceps", "biceps curl": "Curl de bíceps", "curl": "Curl de bíceps",
    "curls": "Curl de bíceps", "hammer curl": "Curl martelo",
    "tricep pushdown": "Tríceps no cabo (pushdown)",
    "triceps pushdown": "Tríceps no cabo (pushdown)",
    "skull crusher": "Tríceps testa (skull crusher)",
    "skull crushers": "Tríceps testa (skull crusher)",
    "lateral raise": "Elevações laterais", "lateral raises": "Elevações laterais",
    "calf raise": "Elevação de gémeos", "calf raises": "Elevação de gémeos",
    "glute bridge": "Ponte de glúteos", "glute bridges": "Ponte de glúteos",
    "leg extension": "Extensão de pernas", "leg extensions": "Extensão de pernas",
    "leg curl": "Curl femoral", "leg curls": "Curl femoral", "crunch": "Abdominais (crunch)",
    "crunches": "Abdominais (crunch)", "sit ups": "Abdominais (crunch)",
    "sit-ups": "Abdominais (crunch)", "box jump": "Saltos para caixa",
    "box jumps": "Saltos para caixa", "jump rope": "Saltos à corda",
    "wall sit": "Agachamento na parede (wall sit)", "farmer walk": "Farmer's carry",
    "farmers walk": "Farmer's carry", "farmer's walk": "Farmer's carry",
    "farmer carry": "Farmer's carry", "kb swing": "Kettlebell swing",
    "kb swings": "Kettlebell swing", "kettlebell swings": "Kettlebell swing",
    "swing": "Kettlebell swing", "swings": "Kettlebell swing", "burpee": "Burpees",
    "jumping jack": "Jumping jacks", "mountain climber": "Mountain climbers",
    "hanging leg raise": "Elevação de pernas suspenso",
    "hanging leg raises": "Elevação de pernas suspenso", "face pulls": "Face pull",
    "good mornings": "Good morning", "step ups": "Step-up", "step-ups": "Step-up",
    "hip thrusts": "Hip thrust", "weighted pull ups": "Elevações (pull-ups)",
    "weighted pull-ups": "Elevações (pull-ups)", "weighted dips": "Fundos (dips)",
    "elevacoes com peso": "Elevações (pull-ups)", "elevacoes lastradas": "Elevações (pull-ups)", "rowing": "Remo (máquina)", "row erg": "Remo (máquina)",
    # português (e do Brasil)
    "agachamento": "Agachamento com barra", "agachamentos": "Agachamento com barra",
    "supino": "Supino com barra", "supino reto": "Supino com barra",
    "supino inclinado": "Supino inclinado com barra", "remada": "Remada com barra",
    "remada curvada": "Remada com barra", "desenvolvimento": "Press de ombros com halteres",
    "desenvolvimento militar": "Press militar", "puxada": "Puxada ao peito",
    "puxada frontal": "Puxada ao peito", "puxada alta": "Puxada ao peito",
    "elevacoes": "Elevações (pull-ups)", "elevacao": "Elevações (pull-ups)",
    "barra fixa": "Elevações (pull-ups)", "flexao": "Flexões",
    "flexoes de bracos": "Flexões", "flexao de bracos": "Flexões", "fundos": "Fundos (dips)",
    "paralelas": "Fundos nas paralelas", "afundo": "Afundos", "passadas": "Afundos",
    "passada": "Afundos", "prancha frontal": "Prancha", "abdominais": "Abdominais (crunch)",
    "abdominal": "Abdominais (crunch)", "gemeos": "Elevação de gémeos",
    "panturrilha": "Elevação de gémeos", "panturrilhas": "Elevação de gémeos",
    "cadeira extensora": "Extensão de pernas", "extensora": "Extensão de pernas",
    "mesa flexora": "Curl femoral deitado", "cadeira flexora": "Curl femoral sentado",
    "flexora": "Curl femoral", "rosca direta": "Curl com barra", "rosca": "Curl de bíceps",
    "rosca martelo": "Curl martelo", "triceps corda": "Tríceps no cabo (pushdown)",
    "triceps pulley": "Tríceps no cabo (pushdown)", "triceps testa": "Tríceps testa (skull crusher)",
    "elevacao lateral": "Elevações laterais", "elevacoes laterais": "Elevações laterais",
    "ponte": "Ponte de glúteos", "ponte de gluteo": "Ponte de glúteos", "stiff": "Peso morto romeno",
    "saltar a corda": "Saltos à corda", "corda": "Saltos à corda", "salto a corda": "Saltos à corda",
    "polichinelos": "Jumping jacks", "polichinelo": "Jumping jacks",
    "escaladores": "Mountain climbers", "escalador": "Mountain climbers",
    "leg press 45": "Prensa de pernas 45º", "remo": "Remo (máquina)",
    "bicicleta": "Bicicleta (rolo)", "passadeira": "Passadeira", "esteira": "Passadeira",
}


def _key(name: str) -> str:
    s = fold(name)
    s = re.sub(r"[^\w\s'()-]", " ", s)
    return re.sub(r"\s+", " ", s).strip(" -")


def _pad(key: str) -> str:
    """« supino com barra »: para procurar palavras inteiras sem expressões regulares."""
    return " " + re.sub(r"[\W_]+", " ", key).strip() + " "


def user_aliases(text: str) -> dict[str, str]:
    """«bulgaro=Agachamento búlgaro; db press=Supino com halteres» → {chave: nome}."""
    out: dict[str, str] = {}
    for part in re.split(r"[;\n]", text or ""):
        if "=" in part:
            a, b = part.split("=", 1)
            if _key(a) and b.strip():
                out[_key(a)] = b.strip()
    return out


class Matcher:
    """Procura os exercícios pelo nome, só a ler (para a pré-visualização ser rápida)."""

    def __init__(self, exercises: list[dict], aliases: str = ""):
        self.exs = exercises
        self.by_key: dict[str, dict] = {}
        for e in exercises:
            self.by_key.setdefault(_key(e["name"]), e)
        self.aliases = {**{_key(k): v for k, v in ALIASES.items()}, **user_aliases(aliases)}
        self._kit: dict[int, set] = {}
        self._pads: dict[str, str] = {}
        self.overrides: dict[str, dict] = {}       # as trocas feitas no ecrã (mandam)

    def _kit_of(self, e: dict) -> set:
        from .strength_import import kit_in_name
        k = self._kit.get(e["id"])
        if k is None:
            k = self._kit[e["id"]] = set(e.get("equipment") or ()) | set(kit_in_name(e["name"]))
        return k

    def find(self, name: str, notes: list | None = None) -> dict | None:
        from .strength_import import kit_in_name
        k = _key(name)
        if not k:
            return None
        if k in self.overrides:
            return self.overrides[k]
        for cand in ([f"{k} ({_key(n)})" for n in notes or []] + [k]):
            if cand in self.by_key:
                return self.by_key[cand]
        tgt = self.aliases.get(k)
        if tgt and _key(tgt) in self.by_key:
            return self.by_key[_key(tgt)]
        sing = " ".join(w[:-1] if len(w) > 4 and w.endswith("s") and not w.endswith("ss")
                        else w for w in k.split())
        if sing in self.by_key:
            return self.by_key[sing]
        if self.aliases.get(sing) and _key(self.aliases[sing]) in self.by_key:
            return self.by_key[_key(self.aliases[sing])]
        kit = None
        best, rank = None, None
        pk = _pad(k)
        for ek, e in self.by_key.items():
            pe = self._pads.get(ek)
            if pe is None:
                pe = self._pads[ek] = _pad(ek)
            inside = pe in pk                 # «supino com barra pesado» ⊃ «supino com barra»
            holds = pk in pe                  # «supino» ⊂ «supino com barra»
            if not (inside or holds) or pe == "  ":
                continue
            if kit is None:
                kit = set(kit_in_name(name))
            if not kit <= self._kit_of(e):
                continue
            # 1.º o nome da base que está dentro do texto (o mais comprido); depois o que
            # começa pelo texto (o mais curto)
            r = (0, -len(ek)) if inside else (1, 0 if ek.startswith(k) else 1, len(ek))
            if rank is None or r < rank:
                best, rank = e, r
        return best


def resolve(db, res: Result, modality: str = "strength", cfg: Cfg | None = None,
            matcher: Matcher | None = None) -> Result:
    """Procura cada exercício na base (sem gravar nada) e marca os novos. Um nome solto, sem
    nada prescrito, que não é um exercício conhecido passa às linhas por perceber (a 1.ª linha
    passa a título)."""
    from . import gym
    cfg = cfg or Cfg()
    if matcher is None:
        gym.ensure(db)
        matcher = Matcher(gym.exercises(db, include_archived=True), cfg.aliases)
    if res.title_ex is not None:
        t = res.title_ex
        if matcher.find(t.name, t.notes) is None:
            res.title = clean_title(t.name)
        else:                                 # era um exercício: o 1.º bloco do 1.º treino
            res.workouts[0].blocks.insert(0, TBlock(kind="single", line=t.line, exs=[t]))
        res.title_ex = None
    for w in res.workouts:
        for b in w.blocks:
            keep = []
            group_target = b.kind != "single" and bool(b.sets or b.reps or b.time or b.rounds)
            for e in b.exs:
                hit = matcher.find(e.name, e.notes)
                if hit is None and e.bare and not group_target:
                    res.unknown.append((e.line, e.name, tr("sem séries nem repetições",
                                                           "no sets or reps")))
                    continue
                if hit is not None:
                    e.exercise_id, e.match, e.new = hit["id"], hit["name"], False
                    if e.notes:                # «Elevações (pull-ups)»: a nota era o nome
                        hk = _key(hit["name"])
                        e.notes = [n for n in e.notes if _key(n) not in hk]
                    if hit.get("measure") == "time" and e.bare and not b.reps:
                        e.time = e.time or b.time
                elif cfg.create_missing:
                    e.exercise_id, e.match, e.new = None, e.name[:80], True
                else:
                    res.unknown.append((e.line, e.name, tr("exercício desconhecido",
                                                           "unknown exercise")))
                    continue
                keep.append(e)
            b.exs = keep
        w.blocks = [b for b in w.blocks if b.exs]
    if res.title:
        for w in res.workouts:
            w.name = f"{res.title} · {w.name}" if w.name and len(res.workouts) > 1 else (
                w.name or res.title)
    res.unknown.sort(key=lambda u: u[0])
    return res


# ============================================================== estrutura


def _pick(rng: tuple, how: str) -> int:
    lo, hi = rng
    return hi if how == "high" else (int(round((lo + hi) / 2)) if how == "mid" else lo)


def _per_set(vals: list | None, n: int):
    if not vals:
        return [None] * n
    if len(vals) >= n:
        return list(vals[:n])
    return list(vals) + [vals[-1]] * (n - len(vals))


def _exercise(e: TEx, b: TBlock, cfg: Cfg, eid: int) -> dict:
    circuit = b.kind == "circuit"
    grouped = b.kind in ("superset", "warmup", "cooldown")
    lists = [x for x in (e.reps, e.time, e.dist, e.load, e.pct) if x and len(x) > 1]
    if circuit:
        n = 1
    else:                          # aquecimento e retorno à calma: 1 série se o texto não diz
        n = e.sets or (max(len(x) for x in lists) if lists else None) or b.sets or (
            1 if b.kind in ("warmup", "cooldown") else cfg.sets)
    n = max(1, min(50, n))
    reps = e.reps or (b.reps if not (e.time or e.dist or e.amrap or e.rng) else None)
    time_ = e.time or (b.time if not (reps or e.dist or e.amrap or e.rng) else None)
    notes = list(e.notes)
    if e.rng:
        reps = [_pick(e.rng, cfg.range_pick)]
        notes.append(tr("{a}–{b} reps", "{a}–{b} reps", a=e.rng[0], b=e.rng[1]))
    if e.amrap:
        notes.append(tr("até à falha (AMRAP)", "to failure (AMRAP)"))
    measure = "time" if time_ else ("distance" if e.dist else "reps")
    if measure == "reps" and not reps and not e.amrap:
        reps = [cfg.reps]
    params = [measure if measure != "distance" else "distance"]
    if e.load or measure == "reps":
        params.append("load")
    if e.pct:
        params.append("pct1rm")
    if e.rpe is not None:
        params.append("rpe")
    if e.rir is not None:
        params.append("rir")
    params.append("rest")
    if circuit:
        rest = e.rest_ex if e.rest_ex is not None else 0
    elif grouped:
        rest = e.rest_ex if e.rest_ex is not None else (e.rest if e.rest is not None else 0)
    else:
        rest = e.rest if e.rest is not None else cfg.rest_s
    sets = []
    for r, t, d, ld, pc in zip(_per_set(reps, n), _per_set(time_, n), _per_set(e.dist, n),
                               _per_set(e.load, n), _per_set(e.pct, n)):
        s = {p: None for p in params}
        if measure == "reps":
            s["reps"] = r
        elif measure == "time":
            s["time"] = t
        else:
            s["distance"] = d
        if "load" in params:
            s["load"] = ld
        if "pct1rm" in params:
            s["pct1rm"] = pc
        if "rpe" in params:
            s["rpe"] = e.rpe
        if "rir" in params:
            s["rir"] = e.rir
        s["rest"] = rest
        sets.append(s)
    return {"exercise_id": eid, "name": e.match or e.name,
            "notes": "; ".join(dict.fromkeys(n for n in notes if n)), "params": params,
            "sets": sets}


def block_struct(b: TBlock, cfg: Cfg, ids: list[int]) -> dict:
    kind = b.kind
    if kind == "superset" and len(b.exs) == 1:
        kind = "single"
    if b.rest_ex is not None:
        for e in b.exs:
            if e.rest_ex is None:
                e.rest_ex = b.rest_ex
    exs = [_exercise(e, b, cfg, eid) for e, eid in zip(b.exs, ids)]
    if kind == "circuit":
        rounds = b.rounds or max([e.sets_hint or 0 for e in b.exs] + [0]) or cfg.sets
        own = next((e.rest_round for e in reversed(b.exs) if e.rest_round is not None), None)
        rest = b.rest_s if b.rest_s is not None else (own if own is not None
                                                      else cfg.round_rest_s)
    elif kind in ("superset", "warmup", "cooldown"):
        rounds = 1
        own = next((e.rest_round if e.rest_round is not None else e.rest
                    for e in reversed(b.exs) if (e.rest_round if e.rest_round is not None
                                                 else e.rest) is not None), None)
        rest = b.rest_s if b.rest_s is not None else (
            own if own is not None else (cfg.group_rest_s if kind == "superset" else 0))
        if exs and len(exs) > 1:                 # o descanso do bloco fica no último
            for s in exs[-1]["sets"]:
                s["rest"] = rest
    else:
        rounds, rest = 1, 0
    return {"kind": kind, "rounds": max(1, min(50, int(rounds))),
            "rest_s": max(0, min(3600, int(rest))),
            "notes": "; ".join(dict.fromkeys(n for n in b.notes if n)), "exercises": exs}


def workout_struct(w: TWorkout, cfg: Cfg, ids: dict | None = None,
                   unknown: list | None = None) -> dict:
    """A estrutura do construtor (`strength_builder`). `ids`: {id(TEx): exercise_id} para os
    novos (na pré-visualização ficam com ids negativos)."""
    from . import strength_builder as sb
    struct = sb.empty()
    k = 0
    for b in w.blocks:
        bid = []
        for e in b.exs:
            k += 1
            eid = e.exercise_id if e.exercise_id is not None else (ids or {}).get(id(e), -k)
            bid.append(eid)
        struct["blocks"].append(block_struct(b, cfg, bid))
    notes = list(w.notes)
    if unknown and cfg.unknown_to_notes:
        notes += [t for _ln, t, _why in unknown]
    struct["instructions"] = "\n".join(notes)[:4000]
    return struct


def preview(db, text: str, modality: str = "strength", cfg: Cfg | None = None,
            matcher: Matcher | None = None) -> tuple[Result, list[dict]]:
    """Tradução + procura dos exercícios + estruturas (com ids negativos nos novos). Não
    grava nada."""
    cfg = cfg or (cfg_from(db) if db is not None else Cfg())
    res = resolve(db, translate(text, cfg), modality, cfg, matcher)
    one = len(res.workouts) == 1
    return res, [workout_struct(w, cfg, unknown=res.unknown if one or i == 0 else None)
                 for i, w in enumerate(res.workouts)]


def default_name(res: Result, i: int = 0) -> str:
    w = res.workouts[i] if i < len(res.workouts) else None
    if w and w.name:
        return w.name
    return tr("Treino traduzido", "Translated workout") + (f" {i + 1}"
                                                           if len(res.workouts) > 1 else "")


def build(db, res: Result, modality: str = "strength", cfg: Cfg | None = None) -> list[dict]:
    """Cria os exercícios novos e devolve as estruturas finais, prontas a gravar."""
    from . import gym
    from .strength_import import _closest, _fold, kit_in_name
    cfg = cfg or cfg_from(db)
    ids: dict = {}
    made: dict[str, int] = {}
    exs = None
    for w in res.workouts:
        for b in w.blocks:
            for e in b.exs:
                if e.exercise_id is not None:
                    continue
                key = _key(e.match or e.name)
                if key not in made:
                    if exs is None:
                        exs = gym.exercises(db, include_archived=True)
                    like = _closest(exs, _fold(e.name))
                    measure = "time" if e.time and not e.reps else "reps"
                    made[key] = gym.save_exercise(
                        db, None, name=(e.match or e.name)[:80], mods=[modality],
                        group=(like or {}).get("category") or "full", measure=measure,
                        equipment=sorted(kit_in_name(e.name)))
                ids[id(e)] = made[key]
    one = len(res.workouts) == 1
    return [workout_struct(w, cfg, ids, res.unknown if one or i == 0 else None)
            for i, w in enumerate(res.workouts)]


def save(db, res: Result, modality: str = "strength", names: list[str] | None = None,
         keep: bool = True, cfg: Cfg | None = None) -> list[str]:
    """Grava os treinos (cria os exercícios novos) e devolve os ids."""
    from . import strength_builder as sb
    structs = build(db, res, modality, cfg)
    out = []
    for i, struct in enumerate(structs):
        if not struct["blocks"]:
            continue
        nm = (names[i] if names and i < len(names) and names[i] else default_name(res, i))
        out.append(sb.save(db, None, nm[:80], struct, modality, hidden=not keep))
    return out


EXAMPLE_PT = """Treino de pernas e costas
Aquecimento: 5 min de bicicleta, 10 agachamentos sem peso
A. Agachamento com barra 5x5 @ 100 kg, descanso 3 min
B1. Peso morto romeno 3x8-10 60 kg RPE 8
B2. Elevações 3 x até à falha
Superset: supino com halteres 3x12 + remada com halter 3x12, descanso 90 s
Circuito 3 voltas (descanso 2 min entre voltas):
- 10 burpees
- 15 kettlebell swings 16 kg
- Prancha 45 s
Depois faz 3 séries de 1 minuto de prancha lateral por lado."""
