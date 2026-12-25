"""(ronda 61) O tradutor de treinos de resistência: texto corrido ou por pontos → os blocos
do construtor (ciclismo, corrida, remo e natação).

Percebe, por exemplo:

* durações e distâncias — «10 min», «1:30», «45''», «1h30», «400 m», «1,5 km», «5k»;
* repetições — «5x4 min», «4 x 2000 m», «8x30/30», «1 min forte x 5», «5 vezes 3 min»,
  «3 séries de 5x1 min» e grupos «3x (5 min Z4 / 2 min Z1)»;
* recuperações — «rec 3 min», «com 2 min de recuperação», «/ 90''», «r 60 s», «200 m trote»,
  e as pausas entre séries — «5 min entre séries»;
* alvos — «105 % FTP», «90-95 %», «250 W», «Z2», «Z3-Z4», «4:00/km», «1:45/100 m»,
  «2:00/500 m», «12 km/h», «150 bpm», «FC 140-150», «80 % FC», «RPE 7», e palavras como
  «fácil», «sweet spot», «limiar», «VO2», «sprint», «livre», «ritmo de 10k»;
* rampas — «de 50 % a 75 %», «50→75 %», «rampa 10 min 55-75 %» (no aquecimento e no
  retorno à calma, um intervalo já é uma rampa);
* cadência («90 rpm»), voga («24 spm», «r20»), resistência do remo, velocidade e
  inclinação da passadeira («12 km/h, 2 % inclinação»);
* na natação, a saída («10x100 m @ 1:45», «saída a cada 2:00») vira a recuperação certa;
* cabeçalhos — «Aquecimento:», «Principal:», «Retorno à calma:», «3 séries:» (as linhas
  seguintes repetem-se), «Repetir 2x», «Dia 1 / Dia 2» (treinos à parte), «Objetivo: …».

Tudo local e determinista (sem IA). A intensidade fica na escala única dos blocos — % do
limiar (a FTP, o ritmo de limiar, a CSS) — e os watts, os ritmos, a FC e o RPE convertem-se
pelos limiares do atleta (`intensity.Context`). Nada se grava até `save`.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from . import intensity as it
from .blocks import Block
from .i18n import tr
from .workout_translator import (DUR, RX_BULLET, RX_CONNECT, RX_DAY, RX_INFO, _prep, _Scan,
                                 dur_s, fold)

SPORTS = ("cycling", "running", "rowing", "swimming")
MAX_REPEAT = 99                   # «150x» não é um treino: fica por perceber
MAX_DEPTH = 3                     # grupos dentro de grupos (3x (5x (…)))
MAX_TIME_S = 24 * 3600
MAX_DIST_M = {"cycling": 1_000_000, "running": 300_000, "rowing": 100_000, "swimming": 20_000}
NAME_LIMIT = 80
DESC_LIMIT = 1500
# as zonas (% do limiar): o início, o fim e o ponto do meio (o mesmo da paleta do construtor)
ZONES = {1: (40, 55, 50), 2: (56, 75, 68), 3: (76, 90, 83), 4: (91, 105, 98),
         5: (106, 120, 112), 6: (121, 150, 130), 7: (151, 200, 160)}
UNIT_M = {"running": 1000.0, "swimming": 100.0, "rowing": 500.0}
EXTRA_KEYS = ("tol", "speed_kmh", "incline_pct", "rate")      # o que o construtor guarda à parte


# ====================================================================== opções


@dataclass
class Cfg:
    warmup_pct: float = 60.0       # aquecimento sem alvo
    cooldown_pct: float = 55.0     # retorno à calma sem alvo
    rest_pct: float = 50.0         # recuperação sem alvo
    work_pct: float = 75.0         # trabalho sem alvo
    zone_point: str = "mid"        # «Z3» → low · mid · high
    range_pick: str = "mid"        # «90-95 %» (sem ser rampa) → low · mid · high
    warm_ramp: bool = True         # no aquecimento/retorno, um intervalo é uma rampa
    last_rest: bool = False        # a recuperação também depois da última repetição
    guess_sport: bool = True       # o desporto pelo texto («FTP», «/km», «/100 m», «spm»)
    max_blocks: int = 300          # blocos depois de desdobrar as repetições
    words: str = ""                # «fartlek=85; progressivo=60-90; passeio=livre»
    split_days: bool = True        # «Dia 1», «Treino A»… = treinos à parte
    unknown_to_desc: bool = True   # as linhas por perceber vão para a descrição
    max_chars: int = 8000


def cfg_from(db) -> Cfg:
    from . import options as op
    g = (lambda k: op.get(db, k))
    return Cfg(warmup_pct=g("translator_end_warmup_pct"),
               cooldown_pct=g("translator_end_cooldown_pct"),
               rest_pct=g("translator_end_rest_pct"), work_pct=g("translator_end_work_pct"),
               zone_point=g("translator_end_zone_point"), range_pick=g("translator_end_range"),
               warm_ramp=g("translator_end_warm_ramp"), last_rest=g("translator_end_last_rest"),
               guess_sport=g("translator_end_guess_sport"),
               max_blocks=g("translator_end_max_blocks"), words=g("translator_end_words"),
               split_days=g("translator_split_days"),
               unknown_to_desc=g("translator_unknown_to_notes"),
               max_chars=g("translator_max_chars"))


# ===================================================================== modelo


@dataclass
class Step:
    kind: str = "active"            # warmup | active | rest | cooldown
    dur_type: str = "time"          # time (s) | distance (m)
    dur: float = 0.0
    lo: float | None = None         # % do limiar; None = livre
    hi: float | None = None         # o fim de uma rampa
    cue: str = ""
    extra: dict = field(default_factory=dict)
    target: str = ""                # power · pace · hr · rpe · zone · word · free · "" (omissão)
    said: str = ""                  # o texto de onde veio
    line: int = 0
    sendoff: float | None = None    # natação: a saída (s), que dá a recuperação

    @property
    def ramp(self) -> bool:
        return self.lo is not None and self.hi is not None and abs(self.hi - self.lo) > 0.5

    def pct(self) -> float | None:
        if self.lo is None:
            return None
        return (self.lo + (self.hi if self.hi is not None else self.lo)) / 2


@dataclass
class Repeat:
    n: int
    items: list                     # Step | Repeat
    rest: Step | None = None        # entre as repetições
    line: int = 0
    said: str = ""


@dataclass
class EWorkout:
    name: str = ""
    items: list = field(default_factory=list)
    desc: list[str] = field(default_factory=list)
    line: int = 0


@dataclass
class Result:
    sport: str
    workouts: list[EWorkout] = field(default_factory=list)
    unknown: list[tuple[int, str, str]] = field(default_factory=list)   # (linha, texto, porquê)
    notes: list[tuple[int, str]] = field(default_factory=list)          # avisos
    truncated: bool = False         # o texto era comprido demais
    too_many: bool = False          # passou do máximo de blocos
    guessed: str | None = None      # o desporto que o texto parece ser

    def n_blocks(self, cfg: Cfg | None = None) -> int:
        return sum(len(to_blocks(w, cfg)) for w in self.workouts)


# =================================================================== expressões

N = r"\d+(?:[.,]\d+)?"
PT = r"\d{1,2}\s*:\s*\d{2}(?:[.,]\d)?|\d{1,2}\s*'\s*\d{2}\s*(?:''|\")?"
_TGT = (r"ftp|cp|limiar|threshold|lthr|fc\s*max\w*|fcmax\w*|hr\s*max|hrmax|fmax|fc|hr|css|"
        r"pace|ritmo")
_SEP = r"(?:-|–|->|→|>|a|ate|to|para)"

RX_PACE = re.compile(rf"(?<![\d:])({PT})(?:\s*(?:-|–|a|to)\s*({PT}))?\s*(?:min\s*)?"
                     r"(?:/|por|per)\s*(km|k|mi|milha|100\s*m|100|500\s*m|500)(?![a-z0-9])")
RX_PACE_BARE = re.compile(rf"(?:ritmo|pace|@|(?<![a-z])a)\s*(?:de\s+)?({PT})"
                          rf"(?:\s*(?:-|–|a|to)\s*({PT}))?(?!\s*(?:/|por|min|h\b|\d))")
RX_SENDOFF = re.compile(rf"(?:saidas?|partidas?|sai|a\s+cada|cada|every|on|@|intervalo\s+de)"
                        rf"\s*(?:a\s+cada\s+|de\s+|a\s+)?({PT}|{DUR})")
RX_SPEED = re.compile(rf"(?<![\d.,])({N})(?:\s*(?:-|a)\s*({N}))?\s*km\s*/?\s*h(?![a-z])")
RX_INCLINE = re.compile(rf"(?:inclinacao|inclinado|incline|declive|subida)\s*(?:de\s+|a\s+)?"
                        rf"({N})\s*%|({N})\s*%\s*(?:de\s+)?(?:inclinacao|incline|declive)")
RX_RAMP_FROM = re.compile(rf"(?:de|from)\s+({N})\s*%?\s*(?:a|ate|para|to)\s+({N})\s*%"
                          rf"(?:\s*(?:(?:de|da|do|of)\s+)?({_TGT})\b)?")
RX_PCT_RANGE = re.compile(rf"(?<![\d.,:])(?:({N})\s*(?:->|→|>|-|–)\s*({N})\s*%|({N})\s*%\s*{_SEP}\s*({N})"
                          rf"\s*%?)(?:\s*(?:(?:de|da|do|of)\s+)?({_TGT})\b)?")
RX_PCT = re.compile(rf"(?<![\d.,:])({N})\s*%(?:\s*(?:(?:de|da|do|of)\s+)?({_TGT})\b)?")
RX_WATTS = re.compile(r"(?<![\d.,])(\d{2,4})(?:\s*w?\s*(?:-|–|a|to|->|→)\s*(\d{2,4}))?"
                      r"\s*(?:w|watts?)(?![a-z])")
RX_ZONE = re.compile(r"(?<![a-z0-9])(?:zona\s*|zone\s*|z\s?)([1-7])(?:\s*(?:-|a|/|to|->|→)\s*"
                     r"(?:zona\s*|zone\s*|z\s?)?([1-7]))?(?![0-9])")
RX_HR = re.compile(r"(?:(?:fc|hr|pulso)\s*(?:de\s+|a\s+|:\s*)?)?(?<![\d.,])(\d{2,3})"
                   r"(?:\s*(?:-|a|to)\s*(\d{2,3}))?\s*(?:bpm|ppm|bat\w*(?:\s*por\s*minuto)?)"
                   r"(?![a-z])|(?:fc|hr|pulso)\s*(?:de\s+|a\s+|:\s*)?(\d{2,3})"
                   r"(?:\s*(?:-|a|to)\s*(\d{2,3}))?(?!\s*%|\d)")
RX_RPE = re.compile(r"(?:rpe|esforco|effort|pse)\s*(?:de\s+)?[:=]?\s*(\d{1,2}(?:[.,]5)?)"
                    r"(?:\s*(?:-|a|to)\s*(\d{1,2}(?:[.,]5)?))?(?:\s*/\s*10)?")
RX_CAD = re.compile(r"(?<![\d.,])(\d{2,3})(?:\s*(?:-|a|to)\s*(\d{2,3}))?\s*rpm(?![a-z])|"
                    r"(?:cadencia|cadence)\s*(?:de\s+)?(\d{2,3})(?:\s*(?:-|a|to)\s*(\d{2,3}))?")
RX_SPM = re.compile(r"(?<![\d.,])(\d{2})(?:\s*(?:-|a|to)\s*(\d{2}))?\s*(?:spm|s/m|vpm|remadas)"
                    r"(?![a-z])|(?:voga|rate)\s*(?:de\s+)?(\d{2})(?:\s*-\s*(\d{2}))?|"
                    r"(?<![a-z])r\s*([1-4]\d)(?![\d:'\"]|\s*(?:s\b|seg|min|'|\"))")
RX_RES = re.compile(r"(?:resistencia|resist|damper|nivel|level|lvl)\s*(?:de\s+)?(\d{1,2})(?!\d)")
RX_HMS = re.compile(r"(?<![\d.,])(\d{1,2})\s*h\s*(\d{1,2})\s*(?:min|m|')?(?![a-z0-9])")
RX_DUR = re.compile("(" + DUR + ")")
_DIST_CORE = rf"({N})\s*(km|k|metros|meters|mts|mt|m|mi|milhas?|miles?)(?![a-z0-9/])"
_DIST = r"(?<![\d.,/:])" + _DIST_CORE
RX_DIST = re.compile(_DIST)
RX_BARE_M = re.compile(r"(?<![\d.,:/@])(\d{2,5})(?![\d:.,'\"]|\s*(?:%|w\b|watts?|bpm|ppm|rpm|"
                       r"spm|s\b|seg|min|h\b|x\b|vezes))")
RX_IN_TIME = re.compile(r"(?:\bem|\bin|<|sub|abaixo\s+de)\s*(" + DUR + ")")

_WARM = r"aquecimento|aquecer|aquece|warm[\s-]?up|wu|ativacao|activacao|activation"
_COOL = (r"retorno\s+a\s+calma|volta\s+a\s+calma|arrefecimento|arrefecer|desaquecimento|"
         r"cool[\s-]?down|cd")
RX_WARM_W = re.compile(rf"(?<![a-z])(?:{_WARM})(?![a-z])")
RX_COOL_W = re.compile(rf"(?<![a-z])(?:{_COOL})(?![a-z])")
RX_REST_W = re.compile(r"(?<![a-z])(?:rec|recs|recup\w*|descans\w*|rest|recovery|pausa|repouso|"
                       r"off|parad[oa]|r(?=\s*[:=]?\s*\d+\s*(?:s(?![a-z])|seg|min|'|\"|:\d)))"
                       r"(?![a-z])")
RX_REST_PRE = re.compile(rf"((?<![a-z])(?:com|with|e|and)\s+|[,+]\s*)?(?:{DUR}|"
                         rf"{_DIST})\s*(?:de\s+|of\s+)?$")
RX_BETWEEN = re.compile(r"(?:(?:de\s+)?(?:rec\w*|descanso|pausa)\s+)?(?:entre\s+(?:as\s+|os\s+)?"
                        r"(?:series|sets|blocos|grupos|voltas|rondas|rounds)|between\s+(?:sets|"
                        r"blocks|rounds))")
RX_BETWEEN_REPS = re.compile(r"entre\s+(?:as\s+|os\s+)?(?:repeticoes|reps|tiros|intervalos|"
                             r"esforcos)|between\s+(?:reps|intervals|efforts)")
RX_RAMP_W = re.compile(r"(?<![a-z])(?:rampa|ramp|progressiv\w*|crescente|a\s+subir|build"
                       r"(?:ing)?|aumentar)(?![a-z])")
RX_REP_HEAD = re.compile(r"^\s*(\d{1,6})\s*(?:x(?![a-z])|vezes\s+(?:de\s+)?|repeticoes\s+de\s+|"
                         r"reps\s+(?:de\s+|of\s+)|series\s+(?:de\s+)?|sets\s+of\s+|"
                         r"voltas\s+(?:de\s+)?|rondas\s+(?:de\s+)?|rounds\s+of\s+|tiros\s+de\s+)"
                         r"\s*")
RX_REP_MID = re.compile(r"(?<![\d.,:/a-z])(\d{1,3})\s*x\s*(?=[\d(])")
RX_REP_TAIL = re.compile(r"(?<=[\s)'\"0-9%])x\s*(\d{1,6})(?![\d:.,'\"/])"
                         r"(?!\s*(?:min|seg|s\b|m\b|km|k\b|'|\"|\d))|"
                         r"(?<![\d.,])(\d{1,6})\s*(?:vezes|times)(?![a-z])")
RX_ONOFF = re.compile(r"(?<![\d:.,/])(\d{1,3})\s*(s|seg|''|\"|'|min)?\s*/\s*(\d{1,3})\s*"
                      r"(s|seg|''|\"|'|min)?(?![\d:]|\s*(?:km|k\b|m\b|mi\b))")
RX_SPLIT = re.compile(r"(?<!\d),|,(?!\d)|;|\s+\+\s+|\s+/\s+(?!(?:km|k|mi|100|500)\b)|"
                      r"\s+\|\s+|\s+(?:e|and)\s+(?=\d)")
RX_SEC_WARM = re.compile(rf"^(?:{_WARM})(?![a-z])\s*[:\-–]?\s*")
RX_SEC_COOL = re.compile(rf"^(?:{_COOL})(?![a-z])\s*[:\-–]?\s*")
RX_SEC_MAIN = re.compile(r"^(?:parte\s+principal|bloco\s+principal|serie\s+principal|principal|"
                         r"main\s+set|main|corpo\s+do\s+treino|nucleo|trabalho)(?![a-z])"
                         r"\s*[:\-–]?\s*")
RX_GROUP_HEAD = re.compile(r"^(?:repetir\s+|repete\s+|repeat\s+)?(\d{1,2})\s*(?:x|vezes|times|"
                           r"series|sets|rondas|voltas|rounds|blocos)\s*(?:de|of|o\s+seguinte)?"
                           r"\s*:?\s*$")
RX_REPEAT_TAIL = re.compile(r"^(?:repetir|repete|repeat|fazer|faz)\s+(?:(?:o\s+|os\s+|the\s+)?"
                            r"(?:bloco|blocos|tudo|isto|anterior|acima|set|block|all)\s+)?"
                            r"(\d{1,2})\s*(?:x|vezes|times)(?![a-z])")

# palavras de intensidade (% do limiar; None = livre/sprint). A ordem conta: o que é mais
# específico vem primeiro («muito forte» antes de «forte»).
WORDS: tuple[tuple[str, float | None], ...] = (
    (r"muito\s+(?:facil|leve|suave)|regenerativ\w*|recuperacao\s+ativa|active\s+recovery|"
     r"trote|jog(?:ging)?|soltar|solto", 50),
    (r"sweet\s*spot|sweetspot", 90),
    (r"ritmo\s+(?:de\s+)?maratona|marathon\s+pace|ritmo\s+de\s+42\s*k", 90),
    (r"ritmo\s+de\s+meia(?:\s+maratona)?|half\s+marathon\s+pace|ritmo\s+de\s+21\s*k", 97),
    (r"ritmo\s+de\s+10\s*km?|10\s*k\s+pace", 102),
    (r"ritmo\s+de\s+5\s*km?|5\s*k\s+pace", 106),
    (r"ritmo\s+de\s+(?:3\s*km?|1\s*500|milha|mile)|(?:3\s*k|mile)\s+pace", 112),
    (r"muito\s+forte|very\s+hard|anaerobi\w*", 130),
    (r"limiar|threshold|(?<![a-z])(?:ftp|css|lt)(?![a-z])", 100),
    (r"vo2\s*max|vo2|(?<![a-z])(?:pma|map)(?![a-z])|forte|hard|duro|intens[oa]|rapid[oa]|"
     r"fast", 112),
    (r"(?<!de\s)(?<![a-z])tempo(?![a-z])(?!\s*(?::|=|de\b|total|livre))|moderad\w*|steady|"
     r"(?<![a-z])medi[oa](?![a-z])", 83),
    (r"facil|easy|suave|leve|conversacional|endurance|aerobi\w*|confortavel|"
     r"(?<![a-z])base(?![a-z])", 68),
    (r"sprints?|a\s+fundo|all[\s-]?out|maxim[oa]|(?<![a-z])max(?![a-z])|(?<![a-z])tudo(?![a-z])",
     None),
    (r"free\s*ride|freeride|livre|a\s+vontade|sem\s+alvo", None),
)
_WORDS_RX = tuple((re.compile(p), v) for p, v in WORDS)
_FREE_RX = _WORDS_RX[-1][0]                 # «livre» (na natação, «livre» é o estilo)
SPRINT_RX = re.compile(r"sprints?|a\s+fundo|all[\s-]?out|maxim[oa]|(?<![a-z])max(?![a-z])|"
                       r"(?<![a-z])tudo(?![a-z])")

_EDGE = {"de", "do", "da", "dos", "das", "com", "em", "no", "na", "e", "a", "o", "os", "as",
         "ao", "mais", "then", "of", "with", "and", "the", "x", "depois", "seguido", "por",
         "para", "cada", "each", "at", "on", "for", "per", "@", "+", "-", "/", "|", "ate",
         "entre", "between", "um", "uma", "uns", "umas", "min", "s", "seg", "m", "km",
         "ritmo", "pace", "fc", "hr", "zona", "zone", "alvo", "target", "total", "faz",
         "fazer", "fazes", "in", "to"}


def clean_cue(s: str) -> str:
    s = re.sub(r"[()\[\]]", " ", s or "")
    s = re.sub(r"[\s,;:·|]+", " ", s).strip(" -–—.:;,·/*+@=|")
    words = s.split()
    while words and fold(words[0]).strip(".:,;/") in _EDGE:
        words.pop(0)
    while words and fold(words[-1]).strip(".:,;/") in _EDGE:
        words.pop()
    s = " ".join(words).strip(" -–—.:;,·/*+@=|")
    if not re.search(r"[^\W\d_]{2,}", s):
        return ""
    return (s[:1].upper() + s[1:])[:120]


def user_words(text: str) -> list[tuple[re.Pattern, float | None, float | None]]:
    """«fartlek=85; progressivo=60-90; passeio=livre» → [(regex, lo, hi)]."""
    out = []
    for part in re.split(r"[;\n]", text or ""):
        if "=" not in part:
            continue
        k, v = (x.strip() for x in part.split("=", 1))
        k = fold(k)
        if len(k) < 2:
            continue
        v = fold(v)
        m = re.fullmatch(rf"({N})\s*%?(?:\s*(?:-|a|->|→)\s*({N})\s*%?)?", v)
        if m:
            lo = _f(m.group(1))
            hi = _f(m.group(2)) if m.group(2) else None
        elif v in ("livre", "free", "sprint", "max", "maximo"):
            lo = hi = None
        else:
            continue
        rx = re.compile(r"(?<![a-z])" + re.escape(k).replace(r"\ ", r"\s+") + r"(?![a-z])")
        out.append((rx, lo, hi))
    return out


def _f(s: str) -> float:
    return float(s.replace(",", "."))


def pace_s(text: str) -> float | None:
    """«4:00» → 240; «4'05''» → 245; «1:45.5» → 105.5."""
    m = re.match(r"\s*(\d{1,2})\s*[:']\s*(\d{2})(?:[.,](\d))?", text or "")
    if not m:
        return None
    return int(m.group(1)) * 60 + int(m.group(2)) + (int(m.group(3)) / 10 if m.group(3) else 0)


def _unit_m(u: str) -> float:
    u = re.sub(r"\s+", "", u)
    if u in ("km", "k"):
        return 1000.0
    if u in ("mi", "milha"):
        return 1609.344
    return float(u.rstrip("m"))


def guess_sport(text: str) -> str | None:
    """O desporto que o texto parece ser (ou None): pelas unidades e pelas palavras."""
    low = fold(text or "")
    score = {s: 0 for s in SPORTS}
    for sport, rx, w in (
            ("cycling", r"\bftp\b|\d\s*w\b|watts?|\brpm\b|bicicleta|bike|ciclismo|rolo|zwift|"
                        r"pedal\w*|sweet\s*spot", 2),
            ("running", r"/\s*km\b|min/km|\bcorr\w*|\brun\b|running|trote|passadeira|"
                        r"maratona|\b(?:5|10|21)\s*k\b|ritmo\s+de\s+\d+\s*k", 2),
            ("swimming", r"/\s*100\s*m?\b|\bcrawl\b|\bcostas\b|\bbrucos\b|mariposa|piscina|"
                         r"nata\w*|\bnadar\b|pull\s*buoy|prancha|\bcss\b|\bswim", 3),
            ("rowing", r"/\s*500\s*m?\b|\bspm\b|\bvoga\b|\bremo\b|\bremar\b|\brow\w*|damper|"
                       r"concept\s*2|\berg\b", 3)):
        score[sport] += w * len(re.findall(rx, low))
    best = max(score, key=lambda s: score[s])
    return best if score[best] >= 2 else None


# ================================================================== o leitor


_NO_CUT = re.compile(r"(?:\bem|\bin|\ba|\bat|@|\bde|\bsub|<|/|\bcada|\bevery|\bon|\bate|"
                     r"\bpor|\bper|\bx|\bvezes|\bfor|\bdurante|\bcom|\bwith|\bmais|\be|\band|-|"
                     r"\(|\bou|\bor)\s*$")


def _second_piece(low: str) -> int:
    """Onde começa um 2.º pedaço sem separador («5 min Z2 2 min Z3»); 0 se não há.

    Só corta se entre as duas durações houver alguma coisa (um alvo, uma palavra) e o que vem
    antes da 2.ª não a ligar à 1.ª («400 m em 1:30», «1 min 30 s», «10 min a 4:00/km»)."""
    busy = [(m.start(), m.end()) for rx in (RX_PACE, RX_PACE_BARE, RX_SENDOFF, RX_SPEED,
                                             RX_IN_TIME, RX_HMS) for m in rx.finditer(low)]
    hits = sorted([(m.start(), m.end()) for m in RX_DUR.finditer(low)] +
                  [(m.start(), m.end()) for m in RX_DIST.finditer(low)])
    hits = [h for h in hits if not any(a <= h[0] < b for a, b in busy)]
    if len(hits) < 2:
        return 0
    end = hits[0][1]
    for a, _b in hits[1:]:
        if a < end:
            continue
        between = low[end:a]
        if re.search(r"[a-z0-9%]", between) and not _NO_CUT.search(between.rstrip()):
            return a
        return 0
    return 0


class _Parser:
    def __init__(self, sport: str, ctx: it.Context, cfg: Cfg, max_hr: int | None):
        self.sport = sport
        self.ctx = ctx
        self.cfg = cfg
        self.max_hr = max_hr or (int(round((ctx.lthr or 165) / 0.9)))
        self.words = user_words(cfg.words)
        self.res = Result(sport)
        self.w = EWorkout()
        self.res.workouts.append(self.w)
        self.hint: str | None = None          # o cabeçalho de secção em vigor
        self.group: dict | None = None        # «3 séries:» à espera das linhas seguintes
        self.mark = 0                         # onde começa a secção (para «Repetir 2x»)
        self.why: list[str] = []
        self.partial: list[tuple[str, str]] = []

    # ------------------------------------------------------------- linhas

    def target(self) -> list:
        return self.group["items"] if self.group is not None else self.w.items

    def close_group(self, rest: Step | None = None) -> None:
        g = self.group
        if g is None:
            return
        self.group = None
        if g["items"]:
            rep = self._repeat(g["n"], g["items"], g["line"], g["said"])
            if rest is not None:
                rep.rest = rest
            self.w.items.append(rep)
        elif rest is not None:
            self.w.items.append(rest)

    def new_workout(self, name: str, ln: int) -> None:
        self.close_group()
        if self.w.items or self.w.desc:
            self.w = EWorkout()
            self.res.workouts.append(self.w)
        self.w.name = name[:NAME_LIMIT]
        self.w.line = ln
        self.hint = None
        self.mark = 0

    def line(self, ln: int, raw: str) -> None:
        text = _prep(raw).strip()
        if not text:
            self.close_group()
            return
        m = RX_BULLET.match(text)
        bullet = bool(m and m.end() < len(text))
        if bullet:
            text = text[m.end():].strip()
        low = fold(text)
        if self.group is not None and self.group["items"] and \
                self.group.get("bullet") is not None and self.group["bullet"] != bullet:
            self.close_group()
        m = RX_DAY.match(low)
        if m:
            rest = text[m.end():].strip(" :-–—·")
            body = rest if rest and (RX_DUR.search(fold(rest)) or RX_DIST.search(fold(rest))) \
                else ""
            if self.cfg.split_days:
                self.new_workout((text[:m.end()] if body else text).strip(" :-–—·"), ln)
            else:
                self.close_group()
                self.w.desc.append(text[:m.end()] if body else text)
            if not body:
                return
            text, low = body, fold(body)
        if RX_INFO.match(low):
            self.w.desc.append(text)
            return
        m = RX_REPEAT_TAIL.match(low)
        if m and ":" not in low and self.w.items[self.mark:] and \
                not RX_DUR.search(low[m.end():]) and not RX_DIST.search(low[m.end():]):
            self.close_group()
            n = int(m.group(1))
            items = self.w.items[self.mark:]
            if 1 <= n <= MAX_REPEAT:
                del self.w.items[self.mark:]
                self.w.items.append(self._repeat(n, items, ln, text))
                self.mark = len(self.w.items)
            else:
                self._unknown(ln, text, tr("repetições demais ({n})", "too many repeats ({n})",
                                           n=n))
            return
        m = RX_GROUP_HEAD.match(low)
        if m:
            self.close_group()
            n = int(m.group(1))
            if 1 <= n <= MAX_REPEAT:
                self.group = {"n": n, "items": [], "line": ln, "said": text, "bullet": None}
                return
        m = RX_REPEAT_TAIL.match(low)
        if m and not RX_DUR.search(low[m.end():]) and not RX_DIST.search(low[m.end():]):
            self.close_group()
            n = int(m.group(1))
            items = self.w.items[self.mark:]
            if items and 1 <= n <= MAX_REPEAT:
                del self.w.items[self.mark:]
                self.w.items.append(self._repeat(n, items, ln, text))
                self.mark = len(self.w.items)
            else:
                self._unknown(ln, text, tr("não há nada antes para repetir",
                                           "there is nothing before it to repeat"))
            return
        hint = None
        for kind, rx in (("warmup", RX_SEC_WARM), ("cooldown", RX_SEC_COOL),
                         ("active", RX_SEC_MAIN)):
            m = rx.match(low)
            if m:
                hint = kind
                break
        if hint is not None:
            body = text[m.end():].strip()
            self.close_group()
            self.mark = len(self.w.items)
            if not body:
                self.hint = None if hint == "active" else hint
                return
            self.hint = None
            self._content(ln, body, hint, None)
            if hint == "active":
                self.mark = len(self.w.items)
            return
        if self.group is not None and self.group.get("bullet") is None:
            self.group["bullet"] = bullet
        self._content(ln, text, self.hint, low)

    def _content(self, ln: int, text: str, hint: str | None, low: str | None) -> None:
        low = low if low is not None else fold(text)
        if self.group is not None and RX_BETWEEN.search(low):
            st = self._between(text, ln)
            if st is not None:
                self.close_group(st)
                return
        self.why = []
        self.partial = []
        try:
            items = self._inner(text, ln, 0, hint)
        except RecursionError:                   # um texto patológico: a linha fica de fora
            self.partial = []
            self.why = [tr("grupos dentro de grupos demais", "too many nested groups")]
            items = []
        if not items:
            if not RX_DUR.search(low) and not RX_DIST.search(low) and not self.w.items and \
                    not self.w.name and self.group is None:
                self.w.name = clean_cue(text)[:NAME_LIMIT] or text[:NAME_LIMIT]
                self.w.line = ln
                return
            self._unknown(ln, text, self.why[0] if self.why else
                          tr("sem duração nem distância", "no duration or distance"))
            return
        self._put(items, self.target())
        for p, why in self.partial:
            self._unknown(ln, p, why)

    def _unknown(self, ln: int, text: str, why: str) -> None:
        self.res.unknown.append((ln, text[:200], why))
        if self.cfg.unknown_to_desc:
            self.w.desc.append(text[:200])

    def _put(self, items: list, into: list, keep: bool = False) -> None:
        """Junta os itens; uma recuperação solta («rec 3 min») e «entre séries» agarram-se à
        repetição de antes. Com `keep`, o que não tem onde se agarrar fica marcado (o nível
        de cima, ou a linha de antes, ainda o pode agarrar)."""
        for x in items:
            if isinstance(x, tuple):
                what, st = x
                last = into[-1] if into else None
                if what == "between":
                    rep = self._last_repeat(into)
                    if rep is not None and rep.rest is None:
                        rep.rest = st
                        continue
                elif isinstance(last, Repeat) and last.rest is None:
                    last.rest = st
                    continue
                if not keep and st.kind == "rest" and (st.dur >= 600 if st.dur_type == "time"
                                                       else st.dur >= 2000):
                    st.kind = "active"          # «45 min recuperação ativa»: é o treino
                into.append(x if keep else st)
            else:
                into.append(x)

    @staticmethod
    def _last_repeat(into: list) -> Repeat | None:
        for x in reversed(into):
            if isinstance(x, Repeat):
                return x
            if isinstance(x, Step) and x.kind != "rest":
                return None
        return None

    # ---------------------------------------------------------- pedaços

    def _split(self, text: str) -> list[tuple[str, str]]:
        """Partir pelos separadores do nível de cima (fora de parênteses): «,», «;», « + »,
        « / », « e 5 min», «depois», «seguido de»… → [(separador antes, pedaço)]; o
        separador é «/» para « / » e «|» (o par trabalho / recuperação) e «,» nos outros."""
        low = fold(text)
        depth, top = 0, []
        for c in low:
            top.append(depth == 0)
            depth = depth + 1 if c == "(" else max(0, depth - 1) if c == ")" else depth
        found = []
        for rx in (RX_SPLIT, RX_CONNECT):
            found += [(m.start(), m.end()) for m in rx.finditer(low)
                      if m.end() > m.start() and top[m.start()]]
        found.sort()
        cuts: list[tuple[int, int]] = []
        for a, b in found:                       # sem sobreposições (linear: ver a ronda 61)
            if not cuts or a >= cuts[-1][1]:
                cuts.append((a, b))
        out, last, sep = [], 0, ","
        for a, b in cuts:
            out.append((sep, text[last:a]))
            sep = "/" if low[a:b].strip() in ("/", "|") else ","
            last = b
        out.append((sep, text[last:]))
        return [(sp, p.strip()) for sp, p in out if p and p.strip(" ,;+/|")]

    def _inner(self, text: str, ln: int, depth: int, hint: str | None) -> list:
        out: list = []
        for sep, p in self._split(text):
            n_why = len(self.why)
            got = self._segment(p, ln, depth, hint)
            if not got:
                # «…, 95 rpm» · «…, a 105 %»: um pedaço sem duração muda o que vem antes
                if out and self._modify(out[-1], p, ln, hint):
                    del self.why[n_why:]
                    continue
                self.partial.append((p, self.why[n_why] if len(self.why) > n_why else
                                     tr("sem duração nem distância",
                                        "no duration or distance")))
                continue
            # «2x10 min sweet spot / 5 min»: depois de « / », o pedaço é a recuperação
            if sep == "/" and len(got) == 1 and isinstance(got[0], Step) and out:
                prev = out[-1]
                if isinstance(prev, Repeat) and prev.rest is None:
                    prev.rest = self._as_rest(got[0])
                    continue
                if depth > 0 and isinstance(prev, Step) and prev.kind != "rest" and \
                        (got[0].target == "" or self._lighter(prev, got[0])):
                    got = [("rest", self._as_rest(got[0]))]
            # «5x 1 min forte, 1 min leve»: o pedaço fácil a seguir a uma repetição é a
            # recuperação dela (se for mais leve e não muito mais comprido)
            if len(got) == 1 and isinstance(got[0], Step) and out and \
                    isinstance(out[-1], Repeat) and out[-1].rest is None and \
                    self._easier(out[-1], got[0]):
                got[0].kind = "rest"
                out[-1].rest = got[0]
                continue
            self._put(got, out, keep=True)
        return out

    def _as_rest(self, st: Step) -> Step:
        if st.kind in ("active", "warmup", "cooldown"):
            st.kind = "rest"
        if st.target == "":
            st.lo, st.hi = self.cfg.rest_pct, None
        return st

    @staticmethod
    def _lighter(a: Step, b: Step) -> bool:
        return a.lo is not None and b.lo is not None and b.pct() + 15 <= a.pct()

    def _modify(self, prev, text: str, ln: int, hint: str | None) -> bool:
        """Um pedaço sem duração («95 rpm», «a 105 %», «24 spm») aplica-se ao trabalho de
        antes (a todos os passos de uma repetição)."""
        n_notes = len(self.res.notes)
        tmp = self._step(text, ln, hint, forced=("time", 1.0))
        del self.res.notes[n_notes:]
        if tmp is None or not (tmp.extra or tmp.target):
            return False
        work = [prev] if isinstance(prev, Step) else \
            [x for x in steps_of(prev.items) if x.kind != "rest"]
        if not work:
            return False
        for st in work:
            st.extra.update({k: v for k, v in tmp.extra.items() if k != "tol" or tmp.target})
            if tmp.target and st.target in ("", "word"):
                st.lo, st.hi, st.target = tmp.lo, tmp.hi, tmp.target
            if tmp.cue and tmp.cue not in st.cue:
                st.cue = (st.cue + " · " if st.cue else "") + tmp.cue
        return True

    def _easier(self, rep: Repeat, st: Step) -> bool:
        if len(rep.items) != 1 or not isinstance(rep.items[0], Step) or st.lo is None:
            return False
        on = rep.items[0]
        if on.lo is None or st.target == "":
            return False
        if st.pct() + 15 > on.pct():
            return False
        if st.dur_type == on.dur_type:
            return st.dur <= 2 * on.dur
        return True

    def _segment(self, text: str, ln: int, depth: int, hint: str | None) -> list:
        s = text.strip()
        low = fold(s)
        if depth > MAX_DEPTH:
            self.why.append(tr("grupos dentro de grupos demais", "too many nested groups"))
            return []
        mb = RX_BETWEEN.search(low)
        if mb:
            k = mb.start()
            pre = RX_REST_PRE.search(low[:k])
            if pre is not None:
                k = pre.start()
            st = self._between(s[k:], ln)
            out = self._segment(s[:k], ln, depth, hint) if s[:k].strip(" ,+") else []
            return out + ([("between", st)] if st is not None else [])
        m = RX_REP_HEAD.match(low)
        if m and m.end() < len(low):
            n = int(m.group(1))
            body = s[m.end():]
            if not 1 <= n <= MAX_REPEAT:
                self.why.append(tr("repetições demais ({n})", "too many repeats ({n})", n=n))
                return []
            inner = self._inner(self._unwrap(body), ln, depth + 1, hint)
            if not inner:
                return []
            return [self._repeat(n, inner, ln, s)]
        m = RX_REP_MID.search(low)
        if m and m.start() > 0 and (RX_DUR.search(low[:m.start()]) or
                                    RX_DIST.search(low[:m.start()])):
            # «aquecimento 10 min 3x1 min rápido»: dois pedaços sem separador
            first = self._segment(s[:m.start()], ln, depth + 1, hint)
            if first:
                return first + self._segment(s[m.start():], ln, depth + 1, hint)
        if m and m.start() > 0 and re.search(r"[a-z]{2}", low[:m.start()]) and \
                not RX_DUR.search(low[:m.start()]) and not RX_DIST.search(low[:m.start()]):
            # «Tabata 8x20/10 a 150 %»: o que vem antes é o nome do bloco
            n = int(m.group(1))
            if 1 <= n <= MAX_REPEAT:
                inner = self._inner(self._unwrap(s[m.end():]), ln, depth + 1, hint)
                if inner:
                    label = clean_cue(s[:m.start()])
                    for st in steps_of([x for x in inner if not isinstance(x, tuple)]):
                        if label and st.kind != "rest" and label not in st.cue:
                            st.cue = (label + " · " + st.cue) if st.cue else label
                    return [self._repeat(n, inner, ln, s)]
        m = RX_REP_TAIL.search(low)
        if m:
            n = int(m.group(1) or m.group(2))
            before, after = s[:m.start()], s[m.end():]
            if before.strip() and not 1 <= n <= MAX_REPEAT:
                self.why.append(tr("repetições demais ({n})", "too many repeats ({n})", n=n))
                return []
            if before.strip():
                inner = self._inner(self._unwrap(before), ln, depth + 1, hint)
                if inner:
                    rep = self._repeat(n, inner, ln, s)
                    out: list = [rep]
                    if after.strip():
                        for x in self._segment(after, ln, depth + 1, hint):
                            if isinstance(x, tuple) and rep.rest is None:
                                rep.rest = x[1]
                            elif isinstance(x, Step) and x.kind == "rest" and rep.rest is None:
                                rep.rest = x
                            else:
                                out.append(x)
                    return out
        if s.startswith("(") and s.endswith(")") and s.count("(") == 1:
            return self._inner(s[1:-1], ln, depth + 1, hint)
        m = RX_ONOFF.search(low)
        if m and not RX_PACE.search(low) and not RX_RPE.search(low):
            got = self._onoff(s, m, ln, hint)
            if got:
                return got
        k = self._rest_at(low)
        if k == 0:
            st = self._step(s, ln, "rest", rest=True)
            return [("rest", st)] if st is not None else []
        if k > 0:
            work = self._step(s[:k], ln, hint)
            rest = self._step(s[k:], ln, "rest", rest=True)
            if work is None:
                return []
            return [work, ("rest", rest)] if rest is not None else [work]
        cut = _second_piece(low)
        if cut:                                  # «5 min Z2 2 min Z3»: dois pedaços sem vírgula
            first = self._segment(s[:cut], ln, depth + 1, hint)
            if first:
                return first + self._segment(s[cut:], ln, depth + 1, hint)
        st = self._step(s, ln, hint)
        return [st] if st is not None else []

    @staticmethod
    def _unwrap(s: str) -> str:
        s = s.strip()
        if s.startswith("(") and ")" in s:
            depth = 0
            for i, c in enumerate(s):
                depth += c == "("
                depth -= c == ")"
                if depth == 0:
                    if not s[i + 1:].strip():
                        return s[1:i]
                    return s[1:i] + ", " + s[i + 1:]
        return s

    def _rest_at(self, low: str) -> int:
        """Onde começa a recuperação dentro do pedaço (-1: não tem)."""
        depth = 0
        for m in RX_REST_W.finditer(low):
            depth = low[:m.start()].count("(") - low[:m.start()].count(")")
            if depth > 0:
                continue
            k = m.start()
            pre = RX_REST_PRE.search(low[:k])
            if pre is not None and not re.search(r"(?:(?<![a-z])(?:ritmo|pace|de|em|in|sub|a|at)|"
                                                 r"[<@])\s*$", low[:pre.start()]) \
                    and (pre.group(1) or not low[:pre.start()].strip(" ,+(/") or
                         RX_DUR.search(low[:pre.start()]) or RX_DIST.search(low[:pre.start()])):
                k = pre.start()
            return k if low[:k].strip(" ,+(/") else 0
        return -1

    def _between(self, text: str, ln: int) -> Step | None:
        low = fold(text)
        m = RX_BETWEEN.search(low)
        body = (text[:m.start()] + " " + text[m.end():]) if m else text
        return self._step(body, ln, "rest", rest=True)

    def _onoff(self, s: str, m, ln: int, hint: str | None) -> list:
        a, ua, b, ub = int(m.group(1)), m.group(2), int(m.group(3)), m.group(4)
        unit = ua or ub
        if unit:
            mul_a = 60 if (ua or unit) in ("'", "min") else 1
            mul_b = 60 if (ub or unit) in ("'", "min") else 1
        else:
            mul_a = mul_b = 60 if a <= 5 and b <= 5 else 1
        on_s, off_s = a * mul_a, b * mul_b
        if not (1 <= on_s <= MAX_TIME_S and 1 <= off_s <= MAX_TIME_S):
            return []
        rest_txt = s[:m.start()] + " " + s[m.end():]
        on = self._step(rest_txt, ln, hint, forced=("time", float(on_s)))
        if on is None:
            return []
        off = Step("rest", "time", float(off_s), self.cfg.rest_pct, said=s, line=ln)
        return [on, off]

    def _repeat(self, n: int, items: list, ln: int, said: str) -> Repeat:
        items = list(items)
        rest = None
        flat = [x for x in items if not isinstance(x, tuple)]
        for x in items:
            if isinstance(x, tuple):
                rest = rest or x[1]
        items = flat
        if rest is None and len(items) >= 2 and isinstance(items[-1], Step) and \
                (items[-1].kind == "rest" or isinstance(items[-2], Step) and
                 items[-2].kind != "rest" and items[-1].lo is not None and
                 items[-1].lo <= self.cfg.rest_pct + 10 and self._lighter(items[-2], items[-1])):
            rest = self._as_rest(items.pop())
        rep = Repeat(n, items, rest, ln, said)
        one = items[0] if len(items) == 1 and isinstance(items[0], Step) else None
        if rep.rest is None and one is not None and one.sendoff:
            if one.target == "" and one.dur_type == "distance":
                # sem ritmo escrito, a saída diz o ritmo: nada-se ~90 % dela e descansa-se o resto
                lo = self._pace_pct(one.sendoff * 0.9 / one.dur * 100, 100.0)
                if lo is not None:
                    one.lo, one.target = lo, "pace"
            swim = self._seconds(one)
            left = one.sendoff - swim
            if left >= 1:
                rep.rest = Step("rest", "time", float(round(left)), self.cfg.rest_pct,
                                cue=tr("saída a cada {t}", "send-off every {t}",
                                       t=_clock(one.sendoff)), said=said, line=ln)
            else:
                self.res.notes.append((ln, tr(
                    "A saída ({t}) é mais curta que o tempo de nado estimado: sem descanso.",
                    "The send-off ({t}) is shorter than the estimated swim time: no rest.",
                    t=_clock(one.sendoff))))
        return rep

    def _seconds(self, st: Step) -> float:
        if st.dur_type == "time":
            return st.dur
        pct = st.pct() if st.lo is not None else self.cfg.work_pct
        return st.dur / max(0.3, self.ctx.speed_mps(pct))

    # ---------------------------------------------------------------- passo

    def _step(self, text: str, ln: int, hint: str | None, rest: bool = False,
              forced: tuple[str, float] | None = None) -> Step | None:
        sc = _Scan(text)
        low = sc.low
        sport, ctx, cfg = self.sport, self.ctx, self.cfg
        kind = None
        for k, rx in (("warmup", RX_WARM_W), ("cooldown", RX_COOL_W)):
            m = sc.first(rx)
            if m:
                kind = k
                sc.take(m)
                break
        m = sc.first(RX_REST_W)
        if m:
            rest = True
            sc.take(m)
        m = sc.first(RX_BETWEEN_REPS)
        if m:
            sc.take(m)
        extra: dict = {}
        cues: list[str] = []
        notes: list[str] = []
        # ---- o que não é intensidade (tem de sair antes dos %)
        m = sc.first(RX_INCLINE)
        if m:
            if sport == "running":
                extra["incline_pct"] = _f(m.group(1) or m.group(2))
                sc.take(m)
        m = sc.first(RX_CAD)
        if m and sport == "cycling":
            lo = int(m.group(1) or m.group(3))
            hi = int(m.group(2) or m.group(4) or lo)
            if 30 <= lo <= 150:
                extra["cadence_lo"], extra["cadence_hi"] = min(lo, hi), max(lo, hi)
                sc.take(m)
        m = sc.first(RX_SPM)
        if m and sport == "rowing":
            v = int(m.group(1) or m.group(3) or m.group(5))
            hi = int(m.group(2) or m.group(4) or v)
            if 14 <= v <= 45:
                extra["rate"] = round((v + hi) / 2)
                sc.take(m)
        m = sc.first(RX_RES)
        if m and sport == "rowing":
            extra["resistance"] = int(m.group(1))
            sc.take(m)
        # ---- alvos (todos saem do texto; fica o primeiro pela ordem de prioridade)
        found: list[tuple[int, str, float | None, float | None, bool, str]] = []

        def add(prio, ttype, lo, hi, ramp, m_):
            found.append((prio, ttype, lo, hi, ramp, sc.take(m_)))

        for m in list(sc.find(RX_RAMP_FROM)):
            kind_t = self._pct_kind(m.group(3))
            lo, hi = self._pct_conv(_f(m.group(1)), kind_t), self._pct_conv(_f(m.group(2)),
                                                                             kind_t)
            add(0, "power" if kind_t == "power" else "hr", lo, hi, True, m)
        for m in list(sc.find(RX_PACE)):
            u = _unit_m(m.group(3))
            p1, p2 = pace_s(m.group(1)), pace_s(m.group(2)) if m.group(2) else None
            got = self._pace_pct(p1, u), (self._pace_pct(p2, u) if p2 else None)
            if got[0] is not None:
                add(2, "pace", got[0], got[1], False, m)
            else:
                cues.append(sc.take(m))
        for m in list(sc.find(RX_SPEED)):
            v1 = _f(m.group(1))
            v2 = _f(m.group(2)) if m.group(2) else None
            if sport == "running" and 1 <= v1 <= 40:
                extra["speed_kmh"] = v1 if v2 is None else (v1 + v2) / 2
                add(3, "pace", self._pace_pct(3600 / v1, 1000.0),
                    self._pace_pct(3600 / v2, 1000.0) if v2 else None, False, m)
            else:
                cues.append(sc.take(m))
        for m in list(sc.find(RX_PCT_RANGE)):
            a, b = m.group(1) or m.group(3), m.group(2) or m.group(4)
            sep = fold(sc.text[m.start():m.end()])
            ramp = bool(re.search(r"->|→|>", sep))
            kind_t = self._pct_kind(m.group(5))
            add(1 if kind_t == "power" else 5, kind_t, self._pct_conv(_f(a), kind_t),
                self._pct_conv(_f(b), kind_t), ramp, m)
        for m in list(sc.find(RX_PCT)):
            kind_t = self._pct_kind(m.group(2))
            add(1 if kind_t == "power" else 5, kind_t, self._pct_conv(_f(m.group(1)), kind_t),
                None, False, m)
        for m in list(sc.find(RX_WATTS)):
            ftp = max(1, ctx.row_ftp_w if sport == "rowing" else ctx.ftp_w)
            if sport in ("cycling", "rowing"):
                w1 = int(m.group(1))
                w2 = int(m.group(2)) if m.group(2) else None
                add(1, "power", w1 / ftp * 100, (w2 / ftp * 100) if w2 else None, False, m)
            else:
                cues.append(sc.take(m))
        if sport == "swimming":
            for m in list(sc.find(RX_SENDOFF)):
                v = pace_s(m.group(1)) or dur_s(m.group(1))
                if v and 5 <= v <= 3600:
                    sc.take(m)
                    sendoff = float(v)
                    break
            else:
                sendoff = None
        else:
            sendoff = None
        if sport in ("running", "rowing", "swimming"):
            for m in list(sc.find(RX_PACE_BARE)):
                if sport == "swimming" and fold(m.group(0)).lstrip().startswith("@"):
                    continue
                unit = UNIT_M[sport]
                p1, p2 = pace_s(m.group(1)), pace_s(m.group(2)) if m.group(2) else None
                lo = self._pace_pct(p1, unit)
                if lo is not None:
                    add(2, "pace", lo, self._pace_pct(p2, unit) if p2 else None, False, m)
        for m in list(sc.find(RX_ZONE)):
            z1 = int(m.group(1))
            z2 = int(m.group(2)) if m.group(2) else None
            if z2 is None:
                lo = ZONES[z1][{"low": 0, "high": 1}.get(cfg.zone_point, 2)]
                add(4, "zone", float(lo), None, False, m)
            else:
                a, b = sorted((z1, z2))
                add(4, "zone", float(ZONES[a][0]), float(ZONES[b][1]), False, m)
        for m in list(sc.find(RX_HR)):
            b1 = int(m.group(1) or m.group(3))
            b2 = m.group(2) or m.group(4)
            if 60 <= b1 <= 230:
                add(5, "hr", ctx.pct_from("hr", b1),
                    ctx.pct_from("hr", int(b2)) if b2 else None, False, m)
        for m in list(sc.find(RX_RPE)):
            r1 = _f(m.group(1))
            r2 = _f(m.group(2)) if m.group(2) else None
            if 1 <= r1 <= 10:
                add(6, "rpe", ctx.pct_from("rpe", r1),
                    ctx.pct_from("rpe", r2) if r2 else None, False, m)
        # ---- duração ou distância
        dur_type, dur = (forced if forced else (None, None))
        in_time = None
        if dur is None:
            cands = []
            for m in _masked(sc, RX_HMS):
                cands.append((m.start(), "time", int(m.group(1)) * 3600 + int(m.group(2)) * 60,
                              m))
                break
            for m in _masked(sc, RX_DUR):
                pre = low[max(0, m.start() - 6):m.start()]
                if re.search(r"(?:\bem|\bin|<|sub)\s*$", pre):
                    continue
                v = dur_s(m.group(1))
                if v:
                    cands.append((m.start(), "time", v, m))
                    break
            for m in _masked(sc, RX_DIST):
                v = _f(m.group(1))
                u = m.group(2)
                v *= 1000 if u in ("km", "k") else 1609.344 if u.startswith("mi") else 1
                cands.append((m.start(), "distance", v, m))
                break
            if cands:
                cands.sort(key=lambda c: c[0])
                _, dur_type, dur, m = cands[0]
                sc.take(m)
                dur = float(dur)
                if dur_type == "distance":
                    mt = sc.first(RX_IN_TIME)
                    if mt:
                        secs = dur_s(mt.group(1))
                        if secs and sport in UNIT_M:
                            in_time = (secs, mt)
        if dur is None and sport in UNIT_M:
            m = sc.first(RX_BARE_M)
            if m and m.start() == len(low) - len(low.lstrip()):
                v = int(m.group(1))
                if (25 if sport == "swimming" else 100) <= v <= MAX_DIST_M[sport]:
                    sc.take(m)
                    dur_type, dur = "distance", float(v)
        if dur is None:
            self.why.append(tr("sem duração nem distância", "no duration or distance"))
            return None
        if in_time is not None:
            secs, mt = in_time
            lo = self._pace_pct(secs / dur * UNIT_M[sport], UNIT_M[sport])
            if lo is not None:
                add(2, "pace", lo, None, False, mt)
        # ---- a intensidade escolhida
        ttype, lo, hi, ramp = "", None, None, False
        if found:
            found.sort(key=lambda f: f[0])
            _, ttype, lo, hi, ramp, _said = found[0]
            cues += [f[5] for f in found[1:]]
        if not found:
            got = self._word(low)
            if got is not None:
                ttype, lo, hi = got
        left = sc.left()
        if RX_RAMP_W.search(low):
            ramp = True
        if kind is None:
            kind = "rest" if rest else (hint or "active")
        elif rest and kind == "active":
            kind = "rest"
        if lo is not None and hi is not None and abs(hi - lo) > 0.5:
            if not ramp and kind in ("warmup", "cooldown") and cfg.warm_ramp:
                ramp = True
            if ramp:
                if kind == "cooldown" and hi > lo:
                    lo, hi = hi, lo
            else:
                a, b = sorted((lo, hi))
                lo = {"low": a, "high": b}.get(cfg.range_pick, (a + b) / 2)
                if cfg.range_pick == "mid":
                    extra["tol"] = round((b - a) / 2, 1)
                hi = None
        else:
            hi = None
        if ttype == "" and lo is None:
            lo = {"warmup": cfg.warmup_pct, "cooldown": cfg.cooldown_pct,
                  "rest": cfg.rest_pct}.get(kind, cfg.work_pct)
        if ttype == "free":
            lo = hi = None
        if lo is not None:
            lo = max(1.0, min(400.0, float(lo)))
        if hi is not None:
            hi = max(1.0, min(400.0, float(hi)))
        # ---- limites
        if dur_type == "time" and not 1 <= dur <= MAX_TIME_S:
            self.why.append(tr("duração fora dos limites", "duration out of range"))
            return None
        if dur_type == "distance" and not 1 <= dur <= MAX_DIST_M[sport]:
            self.why.append(tr("distância fora dos limites", "distance out of range"))
            return None
        if dur_type == "distance" and sport == "cycling":
            km = dur / 1000
            dur_type = "time"
            dur = float(round(dur / max(0.5, ctx.speed_mps(lo if lo is not None else
                                                           cfg.work_pct))))
            notes.append(tr("≈ {k} km (no ciclismo os blocos são por tempo)",
                            "≈ {k} km (cycling blocks are by time)", k=f"{km:g}"))
        cue = clean_cue(" ".join([left] + cues))
        if lo is None and ttype == "word" and SPRINT_RX.search(low) and "sprint" not in \
                fold(cue):
            cue = (cue + " · " if cue else "") + "Sprint"
        st = Step(kind, dur_type, dur, lo, hi, cue, extra, ttype, text.strip(), ln, sendoff)
        for n in notes:
            self.res.notes.append((ln, n))
        return st

    def _word(self, low: str) -> tuple[str, float | None, float | None] | None:
        for rx, lo, hi in self.words:
            if rx.search(low):
                return ("free" if lo is None else "word"), lo, hi
        for rx, v in _WORDS_RX:
            if rx is _FREE_RX and self.sport == "swimming":
                m = rx.search(low)
                if m is None or fold(m.group()).strip() == "livre":
                    continue
            if rx.search(low):
                if v is None:
                    return ("word" if SPRINT_RX.search(low) else "free"), None, None
                return "word", float(v), None
        return None

    def _pct_kind(self, tgt: str | None) -> str:
        t = re.sub(r"\s+", "", fold(tgt or ""))
        if t.startswith(("fcmax", "hrmax", "fmax")):
            return "hrmax"
        if t in ("fc", "hr", "lthr"):
            return "hr"
        return "power"

    def _pct_conv(self, v: float, kind_t: str) -> float:
        if kind_t == "hr":
            return self.ctx.pct_from("hr", (self.ctx.lthr or 165) * v / 100)
        if kind_t == "hrmax":
            return self.ctx.pct_from("hr", self.max_hr * v / 100)
        return v

    def _pace_pct(self, secs: float | None, unit_m: float) -> float | None:
        """Um ritmo (s por `unit_m` metros) → % do limiar do desporto."""
        if not secs or self.sport not in UNIT_M or secs <= 0:
            return None
        s_sport = secs * UNIT_M[self.sport] / unit_m
        try:
            v = self.ctx.pct_from("pace", s_sport)
        except Exception:                        # noqa: BLE001 — um ritmo absurdo
            return None
        return float(v) if v and v > 0 else None

    # ------------------------------------------------------------ fim

    def result(self) -> Result:
        self.close_group()
        for w in self.res.workouts:
            w.items = [x[1] if isinstance(x, tuple) else x for x in w.items]
        self.res.workouts = [w for w in self.res.workouts if w.items]
        return self.res


def _masked(sc: _Scan, rx: re.Pattern):
    """Como `sc.find`, mas no texto sem o que já se tirou («10' 55->75 %» → «10'»)."""
    masked = "".join(" " if u else c for c, u in zip(sc.low, sc.used))
    for m in rx.finditer(masked):
        # o que já se tirou são espaços aqui: só conta o que a expressão leu de verdade
        if m.end() > m.start() and not any(sc.used[i] for i in range(m.start(), m.end())
                                           if masked[i] != " "):
            yield m


def _clock(sec: float) -> str:
    sec = int(round(sec))
    return f"{sec // 60}:{sec % 60:02d}"


# =================================================================== API


def translate(text: str, sport: str = "cycling", ctx: it.Context | None = None,
              cfg: Cfg | None = None, max_hr: int | None = None) -> Result:
    """O texto → a estrutura (sem gravar nada)."""
    cfg = cfg or Cfg()
    sport = sport if sport in SPORTS else "cycling"
    ctx = ctx or it.Context(sport)
    text = text or ""
    p = _Parser(sport, ctx, cfg, max_hr)
    p.res.truncated = len(text) > cfg.max_chars
    text = text[:cfg.max_chars]
    p.res.guessed = guess_sport(text)
    for ln, raw in enumerate(text.split("\n"), 1):
        p.line(ln, raw)
    res = p.result()
    res.too_many = any(_count(w.items, cfg) > cfg.max_blocks for w in res.workouts)
    return res


def preview(db, text: str, sport: str, cfg: Cfg | None = None) -> Result:
    """Como `translate`, com os limiares do atleta da base."""
    cfg = cfg or cfg_from(db)
    ctx = it.Context.from_db(db, sport)
    try:
        max_hr = db.athlete().max_hr
    except Exception:                            # noqa: BLE001
        max_hr = None
    return translate(text, sport, ctx, cfg, max_hr)


def _count(items: list, cfg: Cfg) -> int:
    n = 0
    for x in items:
        if isinstance(x, Step):
            n += 1
        else:
            inner = _count(x.items, cfg)
            rests = (x.n if cfg.last_rest else x.n - 1) if x.rest is not None else 0
            n += x.n * inner + rests
        if n > 10 * cfg.max_blocks + 10_000:
            return n
    return n


def _block(st: Step) -> Block:
    extra = {k: v for k, v in st.extra.items() if v is not None}
    return Block(st.kind, st.dur_type, float(st.dur), st.lo, st.hi if st.ramp else None,
                 st.cue, extra)


def to_blocks(w: EWorkout, cfg: Cfg | None = None) -> list[Block]:
    """Desdobra as repetições → os blocos do construtor (no máximo `cfg.max_blocks`)."""
    cfg = cfg or Cfg()
    out: list[Block] = []

    def walk(items: list) -> bool:
        for x in items:
            if len(out) >= cfg.max_blocks:
                return False
            if isinstance(x, Step):
                out.append(_block(x))
                continue
            for k in range(x.n):
                if not walk(x.items):
                    return False
                if x.rest is not None and (k < x.n - 1 or cfg.last_rest):
                    if len(out) >= cfg.max_blocks:
                        return False
                    out.append(_block(x.rest))
        return True

    walk(w.items)
    return out


def steps_of(items: list):
    for x in items:
        if isinstance(x, Step):
            yield x
        else:
            yield from steps_of(x.items)
            if x.rest is not None:
                yield x.rest


def guess_mode(w: EWorkout, sport: str) -> str:
    """A vista do treino pelos alvos que o texto usou (a mais usada no trabalho)."""
    count: dict[str, int] = {}
    pace_sport = sport in ("running", "swimming")
    for st in steps_of(w.items):
        if st.kind == "rest" or not st.target:
            continue
        t = {"power": "pace" if pace_sport else "power", "zone": "pace" if pace_sport else
             "power", "word": "pace" if pace_sport else "power", "free": ""}.get(st.target,
                                                                                st.target)
        if t:
            count[t] = count.get(t, 0) + 1
    default = "pace" if pace_sport else "power"
    if not count:
        return default
    best = max(count.values())
    tops = [k for k, v in count.items() if v == best]
    return default if default in tops else tops[0]


def guess_control(sport: str, mode: str) -> str:
    from . import workout_meta as wm
    if sport == "swimming":
        return "manual"
    if sport == "cycling":
        return "erg" if mode == "power" else "manual"
    if sport == "rowing":
        return "erg" if mode in ("power", "pace") else "manual"
    return wm.default_control(sport)


def fit_mode(sport: str, control: str, mode: str) -> str:
    from . import workout_meta as wm
    modes = wm.modes(sport, control)
    return mode if mode in modes else modes[0]


def default_name(res: Result, i: int = 0) -> str:
    w = res.workouts[i] if i < len(res.workouts) else None
    if w and w.name:
        return w.name
    return tr("Treino traduzido", "Translated workout") + (f" {i + 1}"
                                                           if len(res.workouts) > 1 else "")


def description(w: EWorkout) -> str:
    return " · ".join(d.strip() for d in w.desc if d.strip())[:DESC_LIMIT]


def save(db, res: Result, names: list[str] | None = None, controls: list[str] | None = None,
         modes: list[str] | None = None, cfg: Cfg | None = None) -> list[str]:
    """Grava os treinos traduzidos na lista do desporto e devolve os ids."""
    from . import workout_meta as wm
    from .blocks import save_blocks
    cfg = cfg or cfg_from(db)
    sport = res.sport
    ids: list[str] = []
    for i, w in enumerate(res.workouts):
        blocks = to_blocks(w, cfg)
        if not blocks:
            continue
        mode = (modes[i] if modes and i < len(modes) else None) or guess_mode(w, sport)
        control = (controls[i] if controls and i < len(controls) else None) or \
            guess_control(sport, mode)
        mode = fit_mode(sport, control, mode)
        name = ((names[i] if names and i < len(names) else "") or default_name(res, i)).strip()
        wid = save_blocks(db, sport, None, name[:NAME_LIMIT], description(w), mode, blocks)
        wm.save(db, sport, wid, control, mode,
                [{k: b.extra.get(k) for k in EXTRA_KEYS} for b in blocks])
        ids.append(wid)
    if not ids:
        raise ValueError(tr("Não há blocos para guardar.", "There are no blocks to save."))
    return ids


# ================================================================ a lista


def kind_name(kind: str) -> str:
    return {"warmup": tr("Aquecimento", "Warm-up"), "active": tr("Trabalho", "Work"),
            "rest": tr("Recuperação", "Recovery"),
            "cooldown": tr("Retorno à calma", "Cool-down")}.get(kind, kind)


def dur_text(st: Step) -> str:
    from .units import hms
    if st.dur_type == "time":
        return hms(st.dur)
    return f"{st.dur / 1000:g} km" if st.dur >= 1000 else f"{st.dur:.0f} m"


def target_text(st: Step, ctx: it.Context, mode: str) -> str:
    if st.lo is None:
        return tr("livre", "free")
    if st.ramp:
        return f"{ctx.text(mode, st.lo)} → {ctx.text(mode, st.hi)}"
    out = ctx.text(mode, st.lo)
    if st.extra.get("tol"):
        out += f" (± {st.extra['tol']:g} %)"
    return out


def extras_text(st: Step) -> str:
    e = st.extra
    bits = []
    if e.get("cadence_lo"):
        c1, c2 = e["cadence_lo"], e.get("cadence_hi") or e["cadence_lo"]
        bits.append(f"{c1} rpm" if c1 == c2 else f"{c1}-{c2} rpm")
    if e.get("rate"):
        bits.append(f"{e['rate']} spm")
    if e.get("resistance"):
        bits.append(tr("resistência {r}", "resistance {r}", r=e["resistance"]))
    if e.get("speed_kmh"):
        bits.append(f"{e['speed_kmh']:g} km/h")
    if e.get("incline_pct"):
        bits.append(tr("inclinação {i} %", "incline {i} %", i=f"{e['incline_pct']:g}"))
    return " · ".join(bits)


def rows(items: list, depth: int = 0) -> list[tuple[int, object]]:
    """[(profundidade, Step | Repeat | ("rest", Step))] para mostrar a estrutura."""
    out: list[tuple[int, object]] = []
    for x in items:
        if isinstance(x, Step):
            out.append((depth, x))
        else:
            out.append((depth, x))
            out += rows(x.items, depth + 1)
            if x.rest is not None:
                out.append((depth + 1, ("rest", x.rest)))
    return out


def repeat_text(rep: Repeat) -> str:
    inner = []
    for x in rep.items:
        if isinstance(x, Step):
            inner.append(dur_text(x))
        else:
            inner.append(f"{x.n} × (…)")
    out = f"{rep.n} × " + (" + ".join(inner) if len(inner) <= 3 else
                           tr("{n} blocos", "{n} blocks", n=len(inner)))
    if rep.rest is not None:
        out += " · " + tr("rec {d}", "rec {d}", d=dur_text(rep.rest))
    return out


EXAMPLES = {
    "cycling": """VO2 e sweet spot
Aquecimento 10 min 50-75 %
3x1 min a 110 % rec 1 min
5x4 min a 105 % FTP, rec 3 min, 95 rpm
2x10 min sweet spot / 5 min
8x30/30 a 130 %
Retorno à calma 10 min
Objetivo: aguentar os 4 minutos sem baixar a cadência""",
    "running": """Séries de 400
Aquecimento 15 min fácil
4x100 m ritmo de 5k rec 100 m trote
6x400 m a 4:00/km rec 90 s
2x (3x1 km a 4:20/km rec 2 min), 5 min entre séries
20 min Z2
Retorno à calma 10 min
Objetivo: manter o ritmo das séries certinho""",
    "swimming": """Técnica e CSS
Aquecimento 400 m livre
8x50 m pernas rec 20 s
10x100 m @ 1:50
4x200 m a 1:45/100 m rec 30 s
200 m solto
Objetivo: saídas certas""",
    "rowing": """Remo de limiar
Aquecimento 10 min 18 spm
4x2000 m a 2:00/500 m rec 5 min, 24 spm
3x10 min Z3 r20 / 3 min
Retorno à calma 5 min
Objetivo: voga estável""",
}


def example(sport: str) -> str:
    return EXAMPLES.get(sport, EXAMPLES["cycling"])
