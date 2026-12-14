"""O que comes comparado com a pirâmide alimentar de 2026 (ronda 54).

A referência é a **pirâmide invertida** das *Dietary Guidelines for Americans 2025–2030*
(publicadas pelos EUA a 7 de janeiro de 2026): em cima, a parte larga, a **proteína** (carne,
peixe, ovos, leguminosas, frutos secos), os **laticínios** (gordos, sem açúcar), os **legumes**
e a **fruta**, com as **gorduras saudáveis**; em baixo, a ponta estreita, os **cereais
integrais**. Por dia, para um adulto (~2000 kcal): proteína 3–4 porções (1,2–1,6 g/kg),
laticínios 3, legumes 3, fruta 2, cereais integrais 2–4. A **limitar**: açúcar adicionado
(nenhuma quantidade recomendada), alimentos ultraprocessados, cereais refinados e álcool
(«menos é melhor»). As porções de referência são **opções** (`food_target_*`): se a tua fonte
disser outra coisa, mudas lá.

**O que se conta.** O diário não guarda gramas: guarda **as vezes** — «Carne vermelha ao
almoço? sim», «Fruta: 2». Cada grupo junta as métricas do diário que lhe pertencem
(adivinhadas pela chave e pelo nome; mudam-se em «O que conta») e conta, por dia:

* uma métrica **sim/não** conta 1 quando a resposta é sim;
* uma métrica **número** conta o número (as vezes);
* uma **escolha** conta 1 quando a resposta é a indicada («Tipo de refeição = fast food»).

Num dia com «Bebi álcool ao almoço? sim» **e** «Bebidas alcoólicas: 2», as duas dizem o mesmo:
conta o **maior** (as sim/não somadas, ou os números somados), não a soma das duas.

A média é **por dia com registo** (um dia em que respondeste a pelo menos uma destas
perguntas), para os dias em que não preencheste o diário não contarem como «não comi».
**1 vez ≈ 1 porção**: é uma aproximação honesta, não uma pesagem.
"""
from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass
from datetime import date, timedelta

from . import health, options
from .db import Database
from .i18n import tr

MAP_SETTING = "food_pyramid_map"         # {grupo: [entradas]} quando mudas «O que conta»
MAX_ENTRIES = 40


@dataclass(frozen=True)
class Group:
    key: str
    pt: str
    en: str
    kind: str                     # "aim" (a pirâmide) · "limit" (a limitar) · "part" (proteína)
    option: str | None            # a referência (opção); None = sem número
    keys: tuple[str, ...]         # métricas do diário que contam por omissão (chave ou chave=valor)
    words: tuple[str, ...]        # palavras no nome de uma métrica tua que a põem aqui
    how_pt: str = ""
    how_en: str = ""

    def name(self) -> str:
        return tr(self.pt, self.en)

    def how(self) -> str:
        return tr(self.how_pt, self.how_en)


_MEALS = ("lunch", "dinner")

# a pirâmide invertida, de cima (larga) para baixo (estreita)
PYRAMID: tuple[Group, ...] = (
    Group("protein", "Proteína", "Protein", "aim", "food_target_protein", (), (),
          "carne, peixe, ovos, leguminosas e frutos secos (as fontes estão em baixo)",
          "meat, fish, eggs, legumes and nuts (the sources are below)"),
    Group("dairy", "Laticínios", "Dairy", "aim", "food_target_dairy", (),
          ("laticin", "lacticin", "leite", "iogurte", "queijo", "kefir", "requeijao", "dairy",
           "milk", "yogurt", "yoghurt", "cheese"),
          "leite, iogurte, queijo (gordos e sem açúcar adicionado)",
          "milk, yoghurt, cheese (full-fat, no added sugar)"),
    Group("vegetables", "Legumes", "Vegetables", "aim", "food_target_vegetables",
          tuple(f"veg_{m}" for m in _MEALS),
          ("legume", "vegeta", "salada", "hortalic", "verdura", "vegetable", "salad", "greens"),
          "legumes e hortaliças, cozinhados ou crus", "vegetables, cooked or raw"),
    Group("fruit", "Fruta", "Fruit", "aim", "food_target_fruit", (),
          ("fruta", "fruit"), "peças de fruta inteira (o sumo não conta)",
          "whole fruit (juice does not count)"),
    Group("fats", "Gorduras saudáveis", "Healthy fats", "aim", None, (),
          ("azeite", "abacate", "azeitona", "gordura saudavel", "olive oil", "avocado",
           "healthy fat"),
          "azeite, abacate, azeitonas — a pirâmide não dá um número",
          "olive oil, avocado, olives — the pyramid gives no number"),
    Group("grains", "Cereais integrais", "Whole grains", "aim", "food_target_grains", (),
          ("integra", "aveia", "cereais", "cereal", "whole grain", "oat"),
          "pão, arroz e massa integrais, aveia", "wholemeal bread, brown rice and pasta, oats"),
)

# de onde vem a proteína (não têm referência própria na pirâmide)
PROTEIN_PARTS: tuple[Group, ...] = (
    Group("red_meat", "Carne vermelha", "Red meat", "part", "food_red_meat_week_max",
          tuple(f"red_meat_{m}" for m in _MEALS),
          ("carne vermelha", "vaca", "novilho", "porco", "borrego", "cabrito", "red meat",
           "beef", "pork", "lamb")),
    Group("processed_meat", "Carne processada", "Processed meat", "part", None, (),
          ("processad", "enchid", "fiambre", "presunto", "salsich", "chourico", "bacon",
           "processed meat", "sausage", "ham")),
    Group("white_meat", "Carne branca", "White meat", "part", None,
          tuple(f"white_meat_{m}" for m in _MEALS),
          ("carne branca", "frango", "peru", "white meat", "chicken", "turkey")),
    Group("fish", "Peixe e marisco", "Fish and seafood", "part", None,
          tuple(f"{k}_{m}" for k in ("white_fish", "fatty_fish") for m in _MEALS),
          ("peixe", "marisco", "atum", "salmao", "sardinha", "fish", "seafood")),
    Group("eggs", "Ovos", "Eggs", "part", None, (), ("ovo", "egg")),
    Group("legumes", "Leguminosas", "Legumes (beans)", "part", None, (),
          ("leguminos", "feijao", "grao", "lentilha", "ervilha", "tofu", "soja", "beans",
           "lentil", "chickpea")),
    Group("nuts", "Frutos secos e sementes", "Nuts and seeds", "part", None, (),
          ("frutos secos", "noz", "nozes", "amendo", "caju", "sementes", "nuts", "seeds")),
)

# a limitar (a pirâmide de 2026 não dá um máximo: «menos é melhor»)
LIMITS: tuple[Group, ...] = (
    Group("sugar", "Açúcar adicionado e doces", "Added sugar and sweets", "limit",
          "food_limit_sugar_week",
          ("sweets_lunch", "sweets_dinner", "sweets_snack", "dessert_lunch", "dessert_dinner"),
          ("doce", "sobremesa", "refrigerante", "acucar", "bolo", "chocolate", "sweet",
           "dessert", "soda", "sugar")),
    Group("ultra", "Ultraprocessados e fast food", "Ultra-processed and fast food", "limit",
          "food_limit_ultra_week", ("lunch_type=fast food", "dinner_type=fast food"),
          ("ultraprocess", "fast food", "fast-food", "ultra-processed", "ultra processed")),
    Group("refined", "Cereais refinados", "Refined grains", "limit", "food_limit_refined_week",
          (), ("refinad", "pao branco", "refined", "white bread")),
    Group("alcohol", "Álcool", "Alcohol", "limit", "food_limit_alcohol_week",
          ("alcohol", "alcohol_lunch", "alcohol_dinner"),
          ("alcool", "cerveja", "vinho", "alcohol", "beer", "wine")),
)

ALL: tuple[Group, ...] = PYRAMID + PROTEIN_PARTS + LIMITS
BY_KEY = {g.key: g for g in ALL}
COUNTABLE = ("bool", "number", "scale", "choice", "multi")
WINDOWS = (7, 14, 30, 90, 365)


def _fold(text) -> str:
    s = unicodedata.normalize("NFKD", str(text or ""))
    return "".join(c for c in s if not unicodedata.combining(c)).casefold().strip()


# ====================================================================== referências


def parse_range(text) -> tuple[float, float] | None:
    """«3-4» → (3, 4); «3» → (3, 3); «2,5–3» → (2.5, 3); vazio ou estragado → None."""
    nums = [float(x.replace(",", ".")) for x in re.findall(r"\d+(?:[.,]\d+)?", str(text or ""))]
    if not nums or len(nums) > 2:
        return None
    lo, hi = nums[0], nums[-1]
    if hi < lo:
        lo, hi = hi, lo
    return lo, hi


def target(db: Database, g: Group) -> tuple[float, float] | None:
    """A referência do grupo: (mín, máx) por dia num grupo da pirâmide; num a limitar ou na
    carne vermelha, (0, máximo por semana) — None quando não há número (0 = sem máximo)."""
    if not g.option:
        return None
    raw = options.get(db, g.option)
    if g.kind == "aim":
        got = parse_range(raw)
        if got is None:                         # o que escreveste não se lê: a de origem
            got = parse_range(options.BY_KEY[g.option].default)
        return got
    try:
        mx = float(raw)
    except (TypeError, ValueError):
        return None
    return (0.0, mx) if mx > 0 else None


def target_text(db: Database, g: Group) -> str:
    t = target(db, g)
    if g.kind == "aim":
        if t is None:
            return tr("sem número", "no number")
        lo, hi = t
        rng = _n(lo) if lo == hi else f"{_n(lo)}–{_n(hi)}"
        return tr("{r} por dia", "{r} a day", r=rng)
    if t is None:
        return tr("o menos possível", "as little as possible") if g.kind == "limit" else \
            tr("sem referência", "no reference")
    return tr("até {m} por semana", "up to {m} a week", m=_n(t[1]))


def target_short(db: Database, g: Group) -> str:
    """A referência curta, para as linhas: «3–4», «máx. 3», «o menos possível» ou «»."""
    t = target(db, g)
    if g.kind == "aim":
        if t is None:
            return ""
        lo, hi = t
        return _n(lo) if lo == hi else f"{_n(lo)}–{_n(hi)}"
    if t is None:
        return tr("o menos possível", "as little as possible") if g.kind == "limit" else ""
    return tr("máx. {m}", "max {m}", m=_n(t[1]))


def _n(v: float | None, nd: int = 1) -> str:
    if v is None:
        return "—"
    s = f"{v:.{nd}f}".rstrip("0").rstrip(".") if nd else f"{v:.0f}"
    return s.replace(".", ",") if tr("pt", "en") == "pt" else s


fmt = _n


# ====================================================================== o que conta


def _metrics(db: Database) -> list[dict]:
    health.ensure(db)
    return [m for m in health.metrics(db, include_inactive=True) if m["kind"] in COUNTABLE]


def _entry_metric(entry: str) -> tuple[str, str | None]:
    k, _, v = str(entry).partition("=")
    return k.strip(), (v.strip() or None)


def auto_entries(db: Database, g: Group, metrics: list[dict] | None = None) -> list[str]:
    """As métricas que contam para o grupo por omissão: as da lista do grupo que existem e as
    tuas cujo nome tem uma das palavras do grupo (sim/não ou número)."""
    ms = metrics if metrics is not None else _metrics(db)
    keys = {m["key"] for m in ms}
    out = [e for e in g.keys if _entry_metric(e)[0] in keys]
    taken = {_entry_metric(e)[0] for e in out}
    for m in ms:
        if m["key"] in taken or m["kind"] not in ("bool", "number"):
            continue
        if _claimed_elsewhere(m["key"], g):
            continue
        if best_group(m["name"]) == g.key:
            out.append(m["key"])
    return out


def _hits(g: Group, name: str) -> list[str]:
    low = f" {_fold(name)} "
    return [w for w in g.words if re.search(rf"(?<![a-z]){re.escape(w)}", low)]


# num empate, ganha o primeiro desta ordem: o que é a limitar, depois as fontes de proteína
_TIE_ORDER = LIMITS + PROTEIN_PARTS + PYRAMID


def best_group(name: str) -> str | None:
    """O grupo de uma métrica tua pelo nome: o que tem mais palavras, depois a mais comprida
    («Cereais refinados» é dos refinados, não dos integrais)."""
    best, score = None, (0, 0)
    for g in _TIE_ORDER:
        hits = _hits(g, name)
        sc = (len(hits), max((len(w) for w in hits), default=0))
        if sc > score:
            best, score = g.key, sc
    return best


def _claimed_elsewhere(mkey: str, g: Group) -> bool:
    """Uma métrica que está na lista fixa de outro grupo não entra por palavra neste
    («Comi legumes ao almoço?» é dos legumes, não das leguminosas)."""
    return any(o.key != g.key and any(_entry_metric(e)[0] == mkey for e in o.keys)
               for o in ALL)


def _stored_map(db: Database) -> dict:
    raw = db.get(MAP_SETTING, {}) or {}
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except ValueError:
            raw = {}
    return raw if isinstance(raw, dict) else {}


def entries(db: Database, g: Group, metrics: list[dict] | None = None) -> list[str]:
    """O que conta para o grupo: o que escolheste em «O que conta» ou, se nunca mudaste,
    o automático."""
    stored = _stored_map(db).get(g.key)
    if isinstance(stored, list):
        return [str(e) for e in stored][:MAX_ENTRIES]
    return auto_entries(db, g, metrics)


def set_entries(db: Database, group_key: str, chosen: list[str] | None) -> None:
    """Grava o que conta para o grupo (None = volta ao automático)."""
    if group_key not in BY_KEY:
        raise ValueError(group_key)
    m = _stored_map(db)
    if chosen is None:
        m.pop(group_key, None)
    else:
        valid = {x["key"] for x in _metrics(db)}
        clean = []
        for e in chosen:
            k, v = _entry_metric(e)
            if k in valid and len(str(e)) <= 120:
                clean.append(f"{k}={v}" if v else k)
        m[group_key] = list(dict.fromkeys(clean))[:MAX_ENTRIES]
    db.set(MAP_SETTING, m)


def entry_label(db: Database, entry: str, by_key: dict | None = None) -> str:
    by_key = by_key if by_key is not None else {m["key"]: m for m in _metrics(db)}
    k, v = _entry_metric(entry)
    m = by_key.get(k)
    name = m["name"] if m else k
    return f"{name} = {v}" if v else name


def choices_for(db: Database) -> list[tuple[str, str]]:
    """As entradas possíveis em «O que conta»: cada métrica sim/não, número ou escala, e cada
    resposta de uma escolha (das de Alimentação primeiro)."""
    out = []
    ms = sorted(_metrics(db), key=lambda m: (m["grp"] != "food", m.get("sort") or 0))
    for m in ms:
        if m["kind"] in ("choice", "multi"):
            opts = m.get("choices") or []
            if isinstance(opts, str):                  # (guardadas em JSON)
                try:
                    opts = json.loads(opts)
                except ValueError:
                    opts = []
            out += [(f"{m['key']}={o}", f"{m['name']} = {o}") for o in opts if str(o).strip()]
        else:
            out.append((m["key"], m["name"]))
    return out


def new_count_metric(db: Database, name: str) -> str:
    """«+ Nova métrica»: uma pergunta nova no diário, em Alimentação, que guarda as vezes
    («Laticínios: 2»). Devolve a chave."""
    name = str(name or "").strip()[:60]
    if not name:
        raise ValueError(tr("Escreve o nome.", "Type the name."))
    have = {_fold(m["name"]): m for m in health.metrics(db, include_inactive=True)}
    if _fold(name) in have:
        return have[_fold(name)]["key"]
    mid = health.save_metric(db, None, name=name, kind="number", unit=tr("vezes", "times"),
                             group="food")
    return health.metric(db, mid)["key"]


# ====================================================================== contar


def _value_count(m: dict, num, txt, want: str | None) -> float | None:
    """Quanto conta um registo: None = não respondido."""
    k = m["kind"]
    if k in ("choice", "multi"):
        if txt is None or txt == "":
            return None
        if k == "multi":
            got = {_fold(x) for x in health.multi_values(txt)}
        else:
            got = {_fold(txt)}
        return 1.0 if want and _fold(want) in got else 0.0
    if num is None:
        return None
    if k == "bool":
        return 1.0 if num >= 0.5 else 0.0
    return max(0.0, float(num))


def tally(db: Database, days: int = 30, today: date | None = None) -> dict:
    """As contas do período: por grupo, o total, a média por dia com registo e por semana, e
    a comparação com a referência."""
    today = today or date.today()
    start = today - timedelta(days=max(1, days) - 1)
    ms = _metrics(db)
    by_key = {m["key"]: m for m in ms}
    plan = {g.key: entries(db, g, ms) for g in ALL}
    needed = {_entry_metric(e)[0] for es in plan.values() for e in es}
    ids = {by_key[k]["id"]: k for k in needed if k in by_key}
    vals: dict[str, dict[str, tuple]] = {}
    if ids:
        marks = ",".join("?" * len(ids))
        for r in db.conn.execute(
                f"SELECT day, metric_id, num, txt FROM daily_values WHERE day >= ? AND day <= ?"
                f" AND metric_id IN ({marks})", (start.isoformat(), today.isoformat(), *ids)):
            vals.setdefault(r["day"], {})[ids[r["metric_id"]]] = (r["num"], r["txt"])
    logged = sorted(vals)                            # os dias com algum registo destes
    n_days = len(logged)
    per_day: dict[str, dict[str, float]] = {}
    groups: dict[str, dict] = {}
    for g in ALL:
        total = 0.0
        days_with = answered = 0
        for d in logged:
            sums = {"bool": 0.0, "num": 0.0}
            seen = False
            for e in plan[g.key]:
                k, want = _entry_metric(e)
                m = by_key.get(k)
                if m is None or k not in vals[d]:
                    continue
                c = _value_count(m, *vals[d][k], want)
                if c is None:
                    continue
                seen = True
                sums["num" if m["kind"] in ("number", "scale") else "bool"] += c
            if seen:
                answered += 1
                v = max(sums.values())                # o mesmo dito duas vezes conta uma
                total += v
                if v > 0:
                    days_with += 1
                per_day.setdefault(d, {})[g.key] = v
        avg = total / n_days if n_days else None
        groups[g.key] = {"total": total, "per_day": avg,
                         "per_week": avg * 7 if avg is not None else None,
                         "days_with": days_with, "answered": answered,
                         "entries": plan[g.key],
                         "target": target(db, g)}
        groups[g.key]["status"] = status(g, groups[g.key], n_days, db)
    prot = groups["protein"]
    if not plan["protein"]:                           # a proteína é a soma das fontes
        tot = sum(groups[p.key]["total"] for p in PROTEIN_PARTS)
        avg = tot / n_days if n_days else None
        prot.update(total=tot, per_day=avg, per_week=avg * 7 if avg is not None else None,
                    days_with=len([d for d in logged if any(
                        per_day.get(d, {}).get(p.key) for p in PROTEIN_PARTS)]),
                    answered=len([d for d in logged if any(
                        p.key in per_day.get(d, {}) for p in PROTEIN_PARTS)]),
                    entries=[e for p in PROTEIN_PARTS for e in plan[p.key]])
        prot["status"] = status(BY_KEY["protein"], prot, n_days, db)
    return {"start": start, "end": today, "days": days, "logged": n_days, "groups": groups,
            "enough": n_days >= int(options.get(db, "food_min_days"))}


def status(g: Group, r: dict, n_days: int, db: Database) -> str:
    """«none» (sem métricas) · «few» (poucos dias) · «in» · «below» · «above» · «info»."""
    if not r["entries"]:
        return "none"
    if not r.get("answered"):
        return "empty"
    if n_days < int(options.get(db, "food_min_days")) or r["per_day"] is None:
        return "few"
    t = r["target"]
    if g.kind == "aim":
        if t is None:
            return "info"
        lo, hi = t
        return "below" if r["per_day"] < lo else "above" if r["per_day"] > hi else "in"
    if t is None:
        return "info" if g.kind == "part" else ("in" if r["total"] == 0 else "limit")
    return "above" if r["per_week"] > t[1] else "in"


def status_text(st: str, g: Group) -> str:
    return {"none": tr("nada conta ainda", "nothing counts yet"),
            "empty": tr("sem registos no período", "no records in the period"),
            "few": tr("poucos dias com registo", "few logged days"),
            "in": tr("dentro", "within") if g.kind == "aim" else tr("ok", "ok"),
            "below": tr("abaixo", "below"), "above": tr("acima", "above"),
            "limit": tr("a limitar", "to limit"), "info": ""}.get(st, "")


def share(r: dict) -> float | None:
    """Quanto da referência fazes (1 = o meio da referência), para o desenho."""
    t = r.get("target")
    if not t or r.get("per_day") is None:
        return None
    mid = (t[0] + t[1]) / 2
    return r["per_day"] / mid if mid > 0 else None


# ====================================================================== texto


def summary(db: Database, days: int | None = None, today: date | None = None) -> dict:
    """Para o Assistente de saúde e o agente: o período, os dias com registo e cada grupo."""
    days = days or int(options.get(db, "food_window_days"))
    t = tally(db, days, today)
    out = {"referencia": "Dietary Guidelines for Americans 2025-2030 (pirâmide invertida, "
                         "jan. 2026)",
           "periodo_dias": days, "dias_com_registo": t["logged"], "grupos": {}}
    for g in ALL:
        r = t["groups"][g.key]
        if not r["entries"]:
            continue
        out["grupos"][g.key] = {
            "nome": g.pt, "vezes": round(r["total"], 1),
            "por_dia": round(r["per_day"], 2) if r["per_day"] is not None else None,
            "por_semana": round(r["per_week"], 1) if r["per_week"] is not None else None,
            "referencia": target_text(db, g), "estado": r["status"]}
    return out


def below_reference(t: dict) -> list[Group]:
    return [g for g in PYRAMID if t["groups"][g.key]["status"] == "below"]


def above_limit(t: dict) -> list[Group]:
    return [g for g in LIMITS + PROTEIN_PARTS if t["groups"][g.key]["status"] == "above"]
