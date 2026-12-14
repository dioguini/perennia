"""Saúde → Pirâmide alimentar (ronda 54): o que comes, contado pelas vezes do diário, ao lado
da pirâmide invertida de 2026 (ver `perennia.core.food_pyramid`).

* o separador: o período (lista pendente), cada camada da pirâmide com as tuas vezes por dia e
  a referência, de onde vem a proteína (carne vermelha, branca, peixe, ovos…) e o que é a
  limitar (doces, ultraprocessados, álcool); Enter numa linha escolhe **o que conta** (as
  métricas do diário daquele grupo) ou cria uma pergunta nova («Laticínios: vezes»);
* **Ver a pirâmide**: o desenho — a pirâmide de 2026 em contorno e a tua por cima;
* **Como se conta**: a explicação e a fonte.
"""
from __future__ import annotations

import pyglet
import pyglet.shapes

from perennia.core import food_pyramid as fp
from perennia.core import options
from perennia.core.i18n import tr
from perennia.gfx import theme as _theme
from perennia.gfx.compat import label as make_label
from perennia.ui.app import Screen
from perennia.ui.sport_screens import EditScreen
from perennia.ui.widgets import Dropdown, Item, fit_text, text_px, wrap_lines

# as cores das fontes de proteína (no desenho e na legenda)
PART_COLORS = {"red_meat": (192, 57, 43), "processed_meat": (142, 68, 173),
               "white_meat": (230, 162, 60), "fish": (41, 128, 185), "eggs": (241, 196, 15),
               "legumes": (39, 174, 96), "nuts": (141, 110, 99)}


def _window_name(n: int) -> str:
    return tr("1 ano", "1 year") if n == 365 else tr("{n} dias", "{n} days", n=n)


def default_days(db) -> int:
    try:
        n = int(options.get(db, "food_window_days"))
    except (TypeError, ValueError):
        n = 30
    return n if n in fp.WINDOWS else 30


def _per(r: dict, week: bool) -> str:
    v = r["per_week"] if week else r["per_day"]
    unit = tr("/semana", "/week") if week else tr("/dia", "/day")
    return "—" if v is None else f"{fp.fmt(v)}{unit}"


def _group_row(a, db, t: dict, g: fp.Group, on_change, week: bool = False) -> Item:
    r = t["groups"][g.key]
    st = fp.status_text(r["status"], g)
    by_key = None
    if r["entries"]:
        from perennia.core import health
        by_key = {m["key"]: m for m in health.metrics(db, include_inactive=True)}
        counts = ", ".join(fp.entry_label(db, e, by_key) for e in r["entries"][:4])
        if len(r["entries"]) > 4:
            counts += tr(" e mais {n}", " and {n} more", n=len(r["entries"]) - 4)
        detail = (st + " · " if st else "") + tr("conta: {c}", "counts: {c}", c=counts)
    else:
        detail = tr("nada conta ainda · Enter escolhe ou cria a pergunta",
                    "nothing counts yet · Enter picks or creates the question")
    short = fp.target_short(db, g)
    if g.kind == "aim" and short:
        short = tr("ref. {t}", "ref. {t}", t=short)
    value = _per(r, week) + (f" · {short}" if short else "")
    return Item(g.name(), value=value, detail=detail, tip=g.how(),
                action=lambda: open_counts(a, g, on_change), data=("group", g.key))


def food_tab(menu) -> None:
    from perennia.ui.health_extra_screens import new_tab_button, open_component
    a = menu.app
    db = a.db
    days = getattr(menu, "food_days", None) or default_days(db)
    menu.food_days = days
    t = fp.tally(db, days)

    def pick(i: int) -> None:
        menu.food_days = fp.WINDOWS[i]
        menu.enter()

    rows: list[Item] = [Item(
        tr("Período", "Period"), value=tr("últimos {p} · {n} dias com registo",
                                          "last {p} · {n} logged days", p=_window_name(days),
                                          n=t["logged"]),
        dropdown=Dropdown([_window_name(n) for n in fp.WINDOWS], fp.WINDOWS.index(days), pick,
                          title=tr("Período", "Period")), data="period")]
    if not t["enough"]:
        rows.append(Item(tr("Poucos dias com registo", "Few logged days"),
                         detail=tr("com menos de {n} dias não digo abaixo/dentro/acima "
                                   "(opção «Pirâmide: dias com registo»)",
                                   "with fewer than {n} days I don't say below/within/above "
                                   "(option “Pyramid: logged days”)",
                                   n=int(options.get(db, "food_min_days"))), enabled=False))
    rows.append(Item(tr("Pirâmide de 2026 · por dia", "2026 pyramid · per day"), header=True))
    rows += [_group_row(a, db, t, g, menu.enter) for g in fp.PYRAMID]
    rows.append(Item(tr("De onde vem a proteína · por semana", "Where the protein comes from · "
                        "per week"), header=True))
    rows += [_group_row(a, db, t, g, menu.enter, week=True) for g in fp.PROTEIN_PARTS]
    rows.append(Item(tr("A limitar · por semana", "To limit · per week"), header=True))
    rows += [_group_row(a, db, t, g, menu.enter, week=True) for g in fp.LIMITS]
    rows += [new_tab_button(menu),
             Item(tr("Como se conta", "How it counts"), button=True,
                  action=lambda: a.push(FoodGuideScreen(a))),
             Item(tr("Assistente de saúde", "Health assistant"), button=True,
                  action=lambda: open_component(a, "habits")),
             Item(tr("Ver a pirâmide", "See the pyramid"), button=True, primary=True,
                  action=lambda: a.push(FoodPyramidScreen(a, menu.food_days)))]
    menu.chrome.set(menu.TITLE(),
                    tr("O que comes (as vezes do diário) ao lado da pirâmide de 2026 · Enter "
                       "escolhe o que conta", "What you eat (times from the log) next to the "
                       "2026 pyramid · Enter picks what counts"), menu.footer())
    menu.list.set_items(rows, keep_index=True)


# ====================================================================== o que conta


def open_counts(app, g: fp.Group, on_change=None) -> None:
    """As métricas do diário que contam para o grupo (várias), com «+ Nova pergunta»."""
    from perennia.ui.pickers import MultiChoicePopup
    db = app.db
    chosen = fp.entries(db, g)
    opts = _ordered(db, chosen)

    def done(sel: list[str]) -> None:
        fp.set_entries(db, g.key, sel)
        if on_change:
            on_change()

    def add(name: str):
        chosen.append(fp.new_count_metric(db, name))
        return _ordered(db, chosen)

    class CountsPopup(MultiChoicePopup):
        W = 860                      # a paginação e os 3 botões cabem sem cortar

    app.push(CountsPopup(
        app, tr("O que conta: {g}", "What counts: {g}", g=g.name()), opts, chosen, done,
        on_add=add, add_label=tr("+ Nova", "+ New")))


def _ordered(db, chosen: list[str]) -> list[tuple[str, str]]:
    """As escolhidas primeiro; depois as de Alimentação; depois as outras."""
    opts = fp.choices_for(db)
    known = {k for k, _l in opts}
    opts += [(e, e) for e in chosen if e not in known]
    first = {e: i for i, e in enumerate(chosen)}
    return sorted(opts, key=lambda o: (o[0] not in first, first.get(o[0], 0)))


# ====================================================================== o desenho


class FoodPyramidScreen(EditScreen):
    """A pirâmide invertida de 2026 em contorno (a referência) e a tua por cima: cada camada
    tem a largura da referência; a tua cresce do centro conforme as vezes (verde dentro,
    laranja abaixo, azul acima). Na proteína, as cores dizem de onde vem."""

    SEARCH = False
    LAYER_MIN = 30

    def __init__(self, app, days: int | None = None):
        super().__init__(app)
        self.days = days if days in fp.WINDOWS else default_days(app.db)
        self.batch = pyglet.graphics.Batch()
        self._keep: list = []
        self.t: dict = {}

    def on_resize(self, w: int, h: int) -> None:
        super().on_resize(w, h)
        self.enter()

    def enter(self) -> None:
        db = self.app.db
        self.t = fp.tally(db, self.days)
        rows = [Item(tr("Período", "Period"), value=_window_name(self.days), data="cyc:range",
                     detail=tr("{n} dias com registo", "{n} logged days", n=self.t["logged"]))]
        self.chrome.set(tr("Pirâmide alimentar 2026 · a tua", "2026 food pyramid · yours"),
                        tr("Contorno: a referência · cheio: as tuas vezes por dia",
                           "Outline: the reference · filled: your times a day"), self.footer())
        self.list.set_items(rows, keep_index=True)
        self.list.set_visible_rows(1)
        self._build()

    def choice_options(self, field: str):
        if field == "range":
            return [_window_name(n) for n in fp.WINDOWS], fp.WINDOWS.index(self.days)
        return None

    def choice_pick(self, field: str, idx: int) -> None:
        if field == "range":
            self.days = fp.WINDOWS[idx]

    def cycle(self, field: str, step: int) -> None:
        names, cur = self.choice_options(field)
        self.choice_pick(field, (cur + step) % len(names))

    def agent_data(self) -> dict:
        return fp.summary(self.app.db, self.days)

    # ---------------------------------------------------------------- geometria

    def _rect(self, x, y, w, h, color, alpha=255):
        r = pyglet.shapes.Rectangle(x, y, max(0.0, w), max(0.0, h), color=color[:3],
                                    batch=self.batch)
        r.opacity = alpha
        self._keep.append(r)
        return r

    def _label(self, text, x, y, size=11, bold=False, color=None, anchor_x="left",
               max_px=None):
        if max_px is not None:
            text = fit_text(text, max_px, size, bold)
        lb = make_label(text, font_size=size, bold=bold,
                        color=color or _theme.rgba(_theme.P.text), anchor_x=anchor_x,
                        anchor_y="center", x=x, y=y, batch=self.batch)
        self._keep.append(lb)
        return lb

    def _build(self) -> None:
        P = _theme.P
        self.batch = pyglet.graphics.Batch()
        self._keep = []
        w, h = self.app.window.width, self.app.window.height
        top = self.content_top(h) - 38 - 26
        bottom = 84
        left, right = 48, w - 48
        side_w = max(240, min(360, int((right - left) * 0.28)))
        label_w = max(200, min(300, int((right - left) * 0.24)))
        pyr_l, pyr_r = left + label_w + 12, right - side_w - 24
        pw = max(160, pyr_r - pyr_l)
        cx = pyr_l + pw / 2
        n = len(fp.PYRAMID)
        gap = 6
        lh = max(self.LAYER_MIN, (top - bottom - gap * (n - 1)) / n)
        groups = self.t["groups"]
        for i, g in enumerate(fp.PYRAMID):
            r = groups[g.key]
            y = top - (i + 1) * lh - i * gap
            frac = 1.0 - 0.62 * i / max(1, n - 1)        # invertida: larga em cima
            ref_w = pw * frac / 1.18                      # há espaço para passar da referência
            # a referência (contorno)
            self._rect(cx - ref_w / 2 - 2, y - 2, ref_w + 4, lh + 4, P.border)
            self._rect(cx - ref_w / 2, y, ref_w, lh, P.panel2)
            sh = fp.share(r)
            st = r["status"]
            if sh is not None and st not in ("none", "empty"):
                mine = ref_w * min(sh, 1.18)
                col = {"in": P.good, "below": P.warn, "above": P.accent}.get(st, P.dim)
                if g.key == "protein" and r["total"] > 0:
                    self._protein_bar(cx - mine / 2, y + 4, mine, lh - 8, groups, r["total"])
                else:
                    self._rect(cx - mine / 2, y + 4, mine, lh - 8, col, 220)
            # o nome e os números, à esquerda
            self._label(g.name(), left, y + lh * 0.68, size=12, bold=True, max_px=label_w)
            st_txt = fp.status_text(st, g)
            short = fp.target_short(self.app.db, g)
            self._label(_per(r, False) + (" · " + tr("ref. {t}", "ref. {t}", t=short)
                                          if short else "")
                        + (f" · {st_txt}" if st_txt else ""), left, y + lh * 0.28, size=10,
                        color=_theme.rgba(P.dim), max_px=label_w)
        self._side(right - side_w, top, side_w, bottom)

    def _protein_bar(self, x, y, width, height, groups, total) -> None:
        for p in fp.PROTEIN_PARTS:
            v = groups[p.key]["total"]
            if v <= 0:
                continue
            seg = width * v / total
            self._rect(x, y, seg, height, PART_COLORS[p.key], 230)
            x += seg

    def _side(self, x, top, width, bottom) -> None:
        P = _theme.P
        groups = self.t["groups"]
        y = top - 10
        dim = _theme.rgba(P.dim)
        self._label(tr("Proteína: de onde vem (por semana)", "Protein: where from (per week)"),
                    x, y, size=11, bold=True, max_px=width)
        y -= 24
        for p in fp.PROTEIN_PARTS:
            r = groups[p.key]
            if not r["entries"]:
                continue
            self._rect(x, y - 6, 12, 12, PART_COLORS[p.key])
            val = _per(r, True)
            t_ = r["target"]
            if t_:
                val += " · " + tr("máx. {m}", "max {m}", m=fp.fmt(t_[1]))
            self._pair(p.name(), val, x, y, width,
                       _theme.rgba(P.bad) if r["status"] == "above" else None)
            y -= 20
        y -= 12
        self._label(tr("A limitar (por semana)", "To limit (per week)"), x, y, size=11,
                    bold=True, max_px=width)
        y -= 24
        for g in fp.LIMITS:
            r = groups[g.key]
            if not r["entries"]:
                continue
            col = {"above": P.bad, "limit": P.warn, "in": P.good}.get(r["status"], P.dim)
            self._rect(x, y - 6, 12, 12, col)
            self._pair(g.name(), _per(r, True), x, y, width)
            y -= 20
        y -= 12
        lx = x
        for col, txt in ((P.good, tr("dentro", "within")), (P.warn, tr("abaixo", "below")),
                         (P.accent, tr("acima", "above"))):
            self._rect(lx, y - 6, 12, 12, col)
            self._label(txt, lx + 18, y, size=10)
            lx += 18 + text_px(txt, 10) + 16
        y -= 26
        note = tr("1 vez ≈ 1 porção. Média por dia com registo de alimentação. Referência: "
                  "Dietary Guidelines for Americans 2025–2030 (jan. 2026).",
                  "1 time ≈ 1 serving. Average per food-logged day. Reference: Dietary "
                  "Guidelines for Americans 2025–2030 (Jan 2026).")
        for line in wrap_lines(note, width, 9, max_lines=5):
            if y < bottom:
                break
            self._label(line, x, y, size=9, color=dim)
            y -= 15

    def _pair(self, name: str, value: str, x, y, width, color=None) -> None:
        """O nome à esquerda (cortado se não couber) e o número à direita (nunca cortado)."""
        vw = text_px(value, 10)
        self._label(value, x + width, y, size=10, anchor_x="right", color=color)
        self._label(name, x + 20, y, size=10, max_px=max(40.0, width - 20 - vw - 10),
                    color=color)

    def draw(self) -> None:
        super().draw()
        self.batch.draw()


# ====================================================================== como se conta


GUIDE = (
    (("A referência", "The reference"),
     ("A pirâmide invertida das Dietary Guidelines for Americans 2025–2030, publicadas a 7 de "
      "janeiro de 2026: em cima (a parte larga) proteína, laticínios, legumes, fruta e "
      "gorduras saudáveis; em baixo (a ponta) os cereais integrais.",
      "The inverted pyramid of the Dietary Guidelines for Americans 2025–2030, published on "
      "7 January 2026: on top (the wide part) protein, dairy, vegetables, fruit and healthy "
      "fats; at the bottom (the tip) whole grains."),
     ("Por dia, para um adulto (~2000 kcal): proteína 3–4 porções (1,2–1,6 g por kg), "
      "laticínios 3, legumes 3, fruta 2, cereais integrais 2–4. Mudam-se nas opções "
      "(Definições → Avançado → Alimentação e pirâmide alimentar).",
      "Per day, for an adult (~2000 kcal): protein 3–4 servings (1.2–1.6 g per kg), dairy 3, "
      "vegetables 3, fruit 2, whole grains 2–4. They change in the options (Settings → "
      "Advanced → Food and food pyramid)."),
     ("A limitar: açúcar adicionado (nenhuma quantidade recomendada), ultraprocessados, "
      "cereais refinados e álcool («menos é melhor»). A pirâmide não dá um máximo para a carne "
      "vermelha: podes pôr o teu.",
      "To limit: added sugar (no amount recommended), ultra-processed food, refined grains and "
      "alcohol (“less is better”). The pyramid sets no maximum for red meat: you can set yours.")),
    (("Como se conta", "How it counts"),
     ("O diário não guarda gramas, guarda as vezes: um «sim» numa pergunta sim/não conta 1, "
      "um número conta o número, uma escolha conta 1 quando a resposta é a indicada "
      "(«Tipo de refeição = fast food»).",
      "The log keeps no grams, it keeps times: a “yes” on a yes/no question counts 1, a number "
      "counts the number, a choice counts 1 when the answer is the one picked (“Meal type = "
      "fast food”)."),
     ("1 vez ≈ 1 porção. É uma aproximação: um prato grande de massa é uma vez, como um "
      "pequeno.", "1 time ≈ 1 serving. It is an approximation: a big plate of pasta is one "
      "time, as is a small one."),
     ("A média é por dia com registo de alimentação: os dias em que não abriste o diário não "
      "contam como «não comi».", "The average is per food-logged day: days you didn't open "
      "the log don't count as “didn't eat”."),
     ("Quando duas perguntas dizem o mesmo no mesmo dia («Bebi álcool ao almoço? sim» e "
      "«Bebidas alcoólicas: 2»), conta a maior, não a soma.",
      "When two questions say the same thing on the same day (“Alcohol at lunch? yes” and "
      "“Alcoholic drinks: 2”), the larger counts, not the sum.")),
    (("O que conta em cada grupo", "What counts in each group"),
     ("Por omissão, as perguntas do diário que já existem (carne vermelha, carne branca, "
      "peixe, legumes, doces, sobremesa, álcool, fast food) e as tuas cujo nome diz o grupo "
      "(«Laticínios», «Fruta», «Ovos», «Leguminosas», «Integrais»…).",
      "By default, the log questions that already exist (red meat, white meat, fish, "
      "vegetables, sweets, dessert, alcohol, fast food) and yours whose name says the group "
      "(“Dairy”, “Fruit”, “Eggs”, “Beans”, “Whole grain”…)."),
     ("Enter numa linha do separador escolhe o que conta; «+ Nova» cria uma pergunta no "
      "diário (Alimentação, um número: as vezes do dia) e já a marca.",
      "Enter on a tab row picks what counts; “+ New” creates a log question (Food, a number: "
      "the day's times) and ticks it.")),
)


class FoodGuideScreen(Screen):
    SEARCH = False
    AGENT = False

    def __init__(self, app):
        super().__init__(app)
        self.list.max_columns = 1

    def enter(self) -> None:
        w = max(240.0, float(self.app.window.width - 96) - 36)
        rows: list[Item] = []
        for head, *lines in GUIDE:
            rows.append(Item(tr(*head), header=True))
            for pt, en in lines:
                rows += [Item(line, enabled=False)
                         for line in wrap_lines("• " + tr(pt, en), w, 14, max_lines=8)]
        self.chrome.set(tr("Pirâmide alimentar · como se conta", "Food pyramid · how it counts"),
                        tr("A referência de 2026 e as tuas vezes do diário",
                           "The 2026 reference and your times from the log"),
                        tr("↑↓ percorrer · Esc voltar", "↑↓ scroll · Esc back"))
        self.list.set_items(rows, keep_index=True)
