"""Calendário mensal (estilo intervals.icu) e o dia aberto.

Teclado: ←/→ dia · ↑/↓ semana · PgUp/PgDn (ou [ / ]) mês · T hoje ·
Enter abre o dia. Rato: um clique escolhe o dia, outro abre-o; ‹ Hoje › em cima.
"""
from __future__ import annotations

from datetime import date, timedelta

import pyglet
import pyglet.shapes
from pyglet.window import key

from perennia.core import calendar_view as cv
from perennia.core import sports as sp
from perennia.core.i18n import tr
from perennia.core.units import hms
from perennia.gfx import theme as _theme
from perennia.gfx.compat import label as make_label
from perennia.ui.app import Screen
from perennia.ui.widgets import Item, fit_text

MAX_WEEKS = 6
MAX_CARDS = 4


def _short_time(s: float) -> str:
    s = int(s or 0)
    h, m = divmod(s // 60, 60)
    return f"{h}:{m:02d}" if h else f"{m} min"


def plan_event(app, day: date) -> None:
    """«Planear um evento» neste dia: o Treinador faz as perguntas (a rota, a velocidade, a
    disponibilidade…) e, ao guardar, abre logo o plano que propõe."""
    from perennia.ui.coach_screens import EventEditor, event_screen
    from perennia.ui.pickers import ChoicePopup
    kinds = ["endurance", "strength"]

    def pick(k: int) -> None:
        ed = EventEditor(app, None, kinds[k])
        ed.v["day"] = day.isoformat()
        ed.on_saved = lambda eid: app.push(event_screen(app, eid))
        app.push(ed)
    app.push(ChoicePopup(app, tr("Planear um evento", "Plan an event"),
                         [tr("Resistência: uma volta, uma prova (com rota .gpx)",
                             "Endurance: a ride, a race (with a .gpx route)"),
                          tr("Força: flexões, elevações, peso morto…",
                             "Strength: push-ups, pull-ups, deadlift…")], 0, pick))


def event_item(app, day: date, button: bool = False) -> Item:
    return Item(tr("+ Planear evento", "+ Plan an event") if button else
                tr("+ Planear um evento neste dia", "+ Plan an event on this day"),
                detail=tr("o Treinador faz as perguntas e monta o plano até à data",
                          "the coach asks the questions and builds the plan up to the date"),
                action=lambda: plan_event(app, day), button=button, data="plan_event")


def sport_label(sport: str) -> str:
    if sport == "gym":
        return tr("Ginásio", "Gym")
    if sport == "conditioning":
        return "Conditioning"
    name = sp.name(sport)
    return tr("Outro", "Other") if name == sport and sport in ("other", "", None) else name


class CalendarScreen(Screen):
    KEY_SCOPE = "calendar"
    AGENT = True

    WEEK_LINES = 9          # as linhas da coluna «Semana» (as que couberem)
    WEEK_LINE_H = 13

    @staticmethod
    def fit_week_lines(lines: list, rows: int) -> list:
        """Se não cabem todas, os desportos que sobram juntam-se na última linha que cabe
        («+2: Natação 1:10 · Remo 50 min»), em vez de desaparecerem."""
        if len(lines) <= rows:
            return lines
        keep = lines[:max(1, rows - 1)]
        rest = [x for x in lines[len(keep):] if x[2]]
        if rest:
            keep.append(("+{n}: ".format(n=len(rest)) + " · ".join(t for t, _c, _s in rest),
                         None, None))
        else:
            keep = lines[:rows]
        return keep

    def __init__(self, app, when: date | None = None, sport: str | None = None,
                 fixed_sport: bool = False):
        super().__init__(app)
        today = date.today()
        # ronda 39: o filtro por desporto (None = todos). No Histórico de um desporto vem
        # fixo (`fixed_sport`): o calendário só mostra os treinos desse desporto.
        self.sport = sport
        self.fixed_sport = fixed_sport
        self.sel = when or today
        self.year, self.month = self.sel.year, self.sel.month
        self.data: dict = {}
        self.list.y = -2000
        self._build()
        self._load()

    # ------------------------------------------------------------ construção

    def _build(self) -> None:
        P = _theme.P
        b = self.batch = pyglet.graphics.Batch()
        dim, txt = _theme.rgba(P.dim), _theme.rgba(P.text)
        self.month_l = make_label("", font_size=18, bold=True, color=txt, anchor_y="center",
                                  batch=b)
        self.nav = []
        for _ in range(4):           # ‹ mês · Hoje · mês › · Desporto ▾
            self.nav.append((pyglet.shapes.Rectangle(0, 0, 1, 1, color=P.border, batch=b),
                             pyglet.shapes.Rectangle(0, 0, 1, 1, color=P.panel, batch=b),
                             make_label("", font_size=10, bold=True, color=txt,
                                        anchor_x="center", anchor_y="center", batch=b)))
        self.heads = [make_label("", font_size=9, bold=True, color=dim, anchor_y="center",
                                 batch=b) for _ in range(8)]
        self.grid_bg = pyglet.shapes.Rectangle(0, 0, 1, 1, color=P.border, batch=b)
        self.cells = []
        for _ in range(MAX_WEEKS * 7):
            bg = pyglet.shapes.Rectangle(0, 0, 1, 1, color=P.panel, batch=b)  # por baixo
            cards = []
            for _ in range(MAX_CARDS):
                cards.append((pyglet.shapes.Rectangle(0, 0, 0, 0, color=P.panel2, batch=b),
                              pyglet.shapes.Rectangle(0, 0, 0, 0, color=P.accent, batch=b),
                              make_label("", font_size=8, color=txt, anchor_y="center",
                                         batch=b),
                              pyglet.shapes.Rectangle(0, 0, 0, 0, color=P.good, batch=b)))
            self.cells.append({
                "bg": bg,
                "today": pyglet.shapes.Rectangle(0, 0, 0, 0, color=P.accent, batch=b),
                "num": make_label("", font_size=9, bold=True, color=txt, anchor_y="top",
                                  batch=b),
                "load": make_label("", font_size=8, color=dim, anchor_x="right",
                                   anchor_y="top", batch=b),
                "more": make_label("", font_size=8, color=dim, anchor_y="bottom", batch=b),
                "cards": cards})
        self.sel_out = [pyglet.shapes.Rectangle(0, 0, 0, 0, color=P.accent, batch=b)
                        for _ in range(4)]
        self.weeks = []
        for _ in range(MAX_WEEKS):
            self.weeks.append({
                "bg": pyglet.shapes.Rectangle(0, 0, 1, 1, color=P.panel2, batch=b),
                "dots": [pyglet.shapes.Rectangle(0, 0, 0, 0, color=P.dim, batch=b)
                         for _ in range(self.WEEK_LINES)],
                "lines": [make_label("", font_size=8 if k else 10, bold=(k == 0),
                                     color=txt if k == 0 else dim, anchor_y="top", batch=b)
                          for k in range(self.WEEK_LINES)]})
        # a legenda das cores (ronda 39): ■ Ciclismo ■ Corrida … ao lado do mês
        self.legend = [(pyglet.shapes.Rectangle(0, 0, 0, 0, color=P.dim, batch=b),
                        make_label("", font_size=9, color=dim, anchor_y="center", batch=b))
                       for _ in cv.COLOR_SPORTS]

    # --------------------------------------------------------------- dados

    def _load(self) -> None:
        self.data = cv.month_data(self.app.db, self.year, self.month, self.sport)
        self._layout()

    def sport_text(self) -> str:
        return (tr("Desporto: {s}", "Sport: {s}", s=sport_label(self.sport)) if self.sport
                else tr("Desporto: todos", "Sport: all"))

    def filter_sports(self) -> list[str | None]:
        return [None, *cv.COLOR_SPORTS]

    def pick_sport(self) -> None:
        """O filtro por desporto: uma lista pendente (não se anda às setas)."""
        if self.fixed_sport:
            return
        from perennia.ui.pickers import ChoicePopup
        opts = self.filter_sports()
        labels = [tr("Todos os desportos", "All sports") if s is None else sport_label(s)
                  for s in opts]

        def pick(k: int) -> None:
            self.sport = opts[k]
            self._load()
            self.enter()
        cur = opts.index(self.sport) if self.sport in opts else 0
        self.app.push(ChoicePopup(self.app, tr("Mostrar no calendário", "Show in the calendar"),
                                  labels, cur, pick))

    def go_month(self, step: int) -> None:
        self.year, self.month = cv.shift_month(self.year, self.month, step)
        try:
            self.sel = self.sel.replace(year=self.year, month=self.month)
        except ValueError:
            self.sel = date(self.year, self.month, 28)
        self._load()
        self.enter()

    def go_day(self, d: date) -> None:
        self.sel = d
        if (d.year, d.month) != (self.year, self.month):
            self.year, self.month = d.year, d.month
            self._load()
        else:
            self._layout()
        self.enter()

    # -------------------------------------------------------------- medidas

    def _layout(self) -> None:
        P = _theme.P
        w, h = self.app.window.width, self.app.window.height
        x0, x1 = 48, w - 48
        top = h - 112
        # cabeçalho: mês e navegação
        self.month_l.text = f"{cv.month_name(self.month).capitalize()} {self.year}"
        self.month_l.x, self.month_l.y = x0, top
        prev_y, prev_m = cv.shift_month(self.year, self.month, -1)
        next_y, next_m = cv.shift_month(self.year, self.month, 1)
        texts = [f"‹ {cv.month_name(prev_m)}", tr("Hoje", "Today"), f"{cv.month_name(next_m)} ›",
                 "" if self.fixed_sport else self.sport_text() + " ▾"]
        bx = x1
        self.nav_geo = []
        for (o, r, lab), text in reversed(list(zip(self.nav, texts))):
            if not text:                          # o filtro fixo (Histórico de um desporto)
                o.width = r.width = 0
                o.opacity = r.opacity = 0
                lab.text = ""
                self.nav_geo.insert(0, (0, 0, 0, 0))
                continue
            o.opacity = r.opacity = 255
            bw = len(text) * 7 + 24
            bx -= bw
            o.x, o.y, o.width, o.height = bx - 1, top - 14, bw + 2, 30
            r.x, r.y, r.width, r.height = bx, top - 13, bw, 28
            lab.text = text
            lab.x, lab.y = bx + bw / 2, top + 1
            self.nav_geo.insert(0, (bx, top - 13, bw, 28))
            bx -= 8
        self._place_legend(x0 + self.month_w() + 24, bx, top)
        # grelha
        weeks = self.data.get("weeks", [])
        n = len(weeks)
        sum_w = max(170, int((x1 - x0) * 0.17))
        day_w = (x1 - x0 - sum_w) / 7
        head_y = top - 34
        for i, lab in enumerate(self.heads):
            lab.text = cv.weekday_name(i) if i < 7 else tr("Semana", "Week")
            lab.x = x0 + i * day_w + 6
            lab.y = head_y
        grid_top = head_y - 12
        bottom = 60
        cell_h = (grid_top - bottom) / max(1, n)
        self.grid_bg.x, self.grid_bg.y = x0 - 1, grid_top - n * cell_h - 1
        self.grid_bg.width, self.grid_bg.height = x1 - x0 + 2, n * cell_h + 2
        today = date.today()
        by_day = self.data.get("by_day", {})
        self.cell_geo = []
        per_card = 18
        max_cards = max(1, min(MAX_CARDS, int((cell_h - 24) // per_card)))
        for wi in range(MAX_WEEKS):
            wk = weeks[wi] if wi < n else None
            for di in range(7):
                c = self.cells[wi * 7 + di]
                if wk is None:
                    self._hide_cell(c)
                    continue
                d = wk[di]
                cx, cy = x0 + di * day_w, grid_top - (wi + 1) * cell_h
                bg = c["bg"]
                bg.x, bg.y, bg.width, bg.height = cx + 1, cy + 1, day_w - 1, cell_h - 1
                inside = d.month == self.month
                bg.color = P.panel if inside else _theme.mix(P.panel2, P.panel, 0.4)
                bg.opacity = 255
                c["num"].text = str(d.day) if d.day != 1 else f"1 {cv.month_name(d.month)[:3]}"
                c["num"].color = _theme.rgba(P.header_text if d == today else
                                             (P.text if inside else P.faint))
                c["num"].x, c["num"].y = cx + 7, cy + cell_h - 5
                tr_ = c["today"]
                if d == today:
                    tw = len(c["num"].text) * 7 + 10
                    tr_.x, tr_.y, tr_.width, tr_.height = cx + 3, cy + cell_h - 20, tw, 17
                    tr_.opacity = 255
                else:
                    tr_.width = tr_.height = 0
                    tr_.opacity = 0
                entries = by_day.get(d, [])
                load = sum((e.load or 0) for e in entries if not e.planned)
                c["load"].text = f"{load:.0f}" if load else ""
                c["load"].x, c["load"].y = cx + day_w - 6, cy + cell_h - 6
                for k, (card, strip, lab, dot) in enumerate(c["cards"]):
                    if k < len(entries) and k < max_cards:
                        e = entries[k]
                        ky = cy + cell_h - 24 - (k + 1) * per_card + 2
                        card.x, card.y, card.width, card.height = cx + 4, ky, day_w - 9, per_card - 3
                        strip.x, strip.y, strip.width, strip.height = cx + 4, ky, 3, per_card - 3
                        strip.color = e.color
                        if e.planned:
                            card.color = P.panel
                            card.opacity = 255
                            mark = "◷ "
                            lab.color = _theme.rgba(P.dim)
                        else:
                            card.color = _theme.mix(e.color, P.panel, 0.86)
                            card.opacity = 255
                            mark = "✓ " if e.done else ""
                            lab.color = _theme.rgba(P.text)
                        strip.opacity = 255
                        room = int((day_w - 30) / 5.4)
                        dur = _short_time(e.seconds) + " " if e.seconds else ""
                        text = f"{mark}{dur}{e.title or sport_label(e.sport)}"
                        lab.text = text if len(text) <= room else text[:max(4, room - 1)] + "…"
                        lab.x, lab.y = cx + 11, ky + (per_card - 3) / 2
                        if e.tone:
                            dot.color = {"good": P.good, "warn": P.warn, "bad": P.bad}.get(
                                e.tone, P.dim)
                            dot.x, dot.y, dot.width, dot.height = cx + day_w - 12, ky + 5, 5, 5
                            dot.opacity = 255
                        else:
                            dot.width = dot.height = 0
                            dot.opacity = 0
                    else:
                        for o in (card, strip, dot):
                            o.width = o.height = 0
                            o.opacity = 0
                        lab.text = ""
                hidden = len(entries) - max_cards
                c["more"].text = f"+{hidden}" if hidden > 0 else ""
                c["more"].x, c["more"].y = cx + 8, cy + 3
                self.cell_geo.append((d, cx, cy, day_w, cell_h))
            # resumo da semana
            ws = self.weeks[wi]
            if wk is None:
                ws["bg"].opacity = 0
                for lab in ws["lines"]:
                    lab.text = ""
                for dot in ws["dots"]:
                    dot.width = dot.height = 0
                    dot.opacity = 0
                continue
            s = self.data["summaries"][wi]
            sx, sy = x0 + 7 * day_w, grid_top - (wi + 1) * cell_h
            ws["bg"].x, ws["bg"].y = sx + 1, sy + 1
            ws["bg"].width, ws["bg"].height = sum_w - 1, cell_h - 1
            ws["bg"].opacity = 255
            rows_fit = max(1, int((cell_h - 8) // self.WEEK_LINE_H))
            lines = self.fit_week_lines(self.week_lines(s), rows_fit)
            for k, (lab, dot) in enumerate(zip(ws["lines"], ws["dots"])):
                text, color, sport = lines[k] if k < len(lines) and k < rows_fit else ("", None, None)
                lab.text = text
                lab.color = _theme.rgba(color) if color is not None else \
                    _theme.rgba(P.text if k == 0 else P.dim)
                indent = 12 if sport else 0
                lab.x, lab.y = sx + 9 + indent, sy + cell_h - 6 - k * self.WEEK_LINE_H
                lab.text = fit_text(lab.text, sum_w - 20 - indent, lab.font_size,
                                    bold=(k == 0))
                if sport and lab.text:
                    dot.color = cv.sport_color(sport)
                    dot.x, dot.y, dot.width, dot.height = sx + 9, lab.y - 10, 8, 8
                    dot.opacity = 255
                else:
                    dot.width = dot.height = 0
                    dot.opacity = 0
        self._place_selection()

    def month_w(self) -> float:
        """A largura do «Novembro 2026» (a legenda começa a seguir, sem o tapar)."""
        from perennia.ui.widgets import text_px
        return text_px(self.month_l.text, 18, bold=True)

    def week_lines(self, s) -> list[tuple[str, object, str | None]]:
        """A coluna da semana (ronda 39): duração total, forma (TSB), CTL e ATL, a divisão do
        tempo por desporto e, se couber, distância, sessões, carga e o planeado."""
        P = _theme.P
        out: list[tuple[str, object, str | None]] = [
            (hms(s.seconds) if s.seconds else "—", None, None)]
        if s.ctl is not None and (s.ctl >= 0.5 or s.atl >= 0.5):
            out.append((tr("Forma {f} · CTL {c} · ATL {a}", "Form {f} · CTL {c} · ATL {a}",
                           f=f"{s.tsb:+.0f}", c=f"{s.ctl:.0f}", a=f"{s.atl:.0f}"),
                        P.good if s.tsb > -10 else (P.warn if s.tsb > -30 else P.bad), None))
        for sport, secs in s.split():
            out.append((f"{sport_label(sport)} {_short_time(secs)}", None, sport))
        extra = " · ".join(x for x in (
            f"{s.distance_m / 1000:.0f} km" if s.distance_m >= 1000 else "",
            (tr("{n} sessões", "{n} sessions", n=s.sessions) if s.sessions != 1
             else tr("1 sessão", "1 session")) if s.sessions else "") if x)
        if extra:
            out.append((extra, None, None))
        load = " · ".join(x for x in (
            tr("Carga {l}", "Load {l}", l=f"{s.load:.0f}") if s.load else "",
            tr("plano {p}", "plan {p}", p=_short_time(s.planned_s)) if s.planned_s else "")
            if x)
        if load:
            out.append((load, None, None))
        return out[:self.WEEK_LINES]

    def _place_legend(self, x: float, right: float, y: float) -> None:
        """■ Ciclismo ■ Corrida…: as cores das opções. Só as que cabem entre o mês e os
        botões (com um filtro, só a do desporto escolhido)."""
        items = [(sp_, col) for sp_, col, _n in cv.legend()
                 if not self.sport or sp_ == self.sport or
                 (self.sport not in cv.COLOR_SPORTS and sp_ == "other")]
        for k, (rect, lab) in enumerate(self.legend):
            if k < len(items):
                sp_, col = items[k]
                text = sport_label(sp_) if sp_ != "other" else tr("Outros", "Other")
                w = 14 + len(text) * 6.2 + 14
                if x + w > right - 8:
                    items = items[:k]
                else:
                    rect.color = col
                    rect.x, rect.y, rect.width, rect.height = x, y - 5, 10, 10
                    rect.opacity = 255
                    lab.text = text
                    lab.x, lab.y = x + 14, y
                    x += w
                    continue
            rect.width = rect.height = 0
            rect.opacity = 0
            lab.text = ""

    @staticmethod
    def _hide_cell(c: dict) -> None:
        c["bg"].opacity = 0
        c["today"].opacity = 0
        c["num"].text = c["load"].text = c["more"].text = ""
        for card, strip, lab, dot in c["cards"]:
            for o in (card, strip, dot):
                o.width = o.height = 0
                o.opacity = 0
            lab.text = ""

    def _place_selection(self) -> None:
        for d, cx, cy, cw, ch in self.cell_geo:
            if d == self.sel:
                t_, b_, l_, r_ = self.sel_out
                for rect, (x, y, w, h) in zip((t_, b_, l_, r_), (
                        (cx, cy + ch - 2, cw + 1, 2), (cx, cy, cw + 1, 2),
                        (cx, cy, 2, ch), (cx + cw - 1, cy, 2, ch))):
                    rect.x, rect.y, rect.width, rect.height = x, y, w, h
                    rect.opacity = 255
                return
        for rect in self.sel_out:
            rect.opacity = 0

    def on_resize(self, w: int, h: int) -> None:
        super().on_resize(w, h)
        self.list.y = -2000
        self._layout()

    # --------------------------------------------------------------- ecrã

    def enter(self) -> None:
        self._load()
        entries = self.data.get("by_day", {}).get(self.sel, [])
        done = [e for e in entries if not e.planned]
        plan = [e for e in entries if e.planned]
        bits = [self.sel.strftime("%d/%m/%Y")]
        if done:
            bits.append(tr("{n} feita", "{n} done", n=1) if len(done) == 1 else
                        tr("{n} feitas", "{n} done", n=len(done)))
        if plan:
            bits.append(tr("{n} planeada", "{n} planned", n=1) if len(plan) == 1 else
                        tr("{n} planeadas", "{n} planned", n=len(plan)))
        title = tr("Calendário", "Calendar")
        if self.sport:
            title += " · " + sport_label(self.sport)
        self.chrome.set(title, " · ".join(bits),
                        tr("←/→ dia · ↑↓ semana · PgUp/PgDn mês · T hoje · Enter abrir"
                           " · D desporto",
                           "←/→ day · ↑↓ week · PgUp/PgDn month · T today · Enter open"
                           " · D sport") if not self.fixed_sport else
                        tr("←/→ dia · ↑↓ semana · PgUp/PgDn mês · T hoje · Enter abrir",
                           "←/→ day · ↑↓ week · PgUp/PgDn month · T today · Enter open"))
        self.list.set_items([Item(tr("Abrir o dia", "Open the day"), action=self.open_day)])

    def open_day(self) -> None:
        self.app.push(DayScreen(self.app, self.sel, self.sport))

    def on_key(self, symbol: int, modifiers: int) -> bool:
        moves = {key.LEFT: -1, key.RIGHT: 1, key.UP: -7, key.DOWN: 7}
        if symbol in moves:
            self.go_day(self.sel + timedelta(days=moves[symbol]))
            return True
        if symbol in (key.PAGEUP, key.BRACKETLEFT):
            self.go_month(-1)
            return True
        if symbol in (key.PAGEDOWN, key.BRACKETRIGHT):
            self.go_month(1)
            return True
        if symbol == key.T:
            self.go_day(date.today())
            return True
        if symbol == key.D and not self.fixed_sport:
            self.pick_sport()
            return True
        if symbol in (key.ENTER, key.RETURN, key.SPACE):
            self.open_day()
            return True
        return super().on_key(symbol, modifiers)

    def on_mouse(self, x: int, y: int) -> bool:
        if self.back_button is not None and self.back_button.hit(x, y):
            self.app.pop()
            return True
        for i, (bx, by, bw, bh) in enumerate(getattr(self, "nav_geo", [])):
            if bw and bx <= x <= bx + bw and by <= y <= by + bh:
                if i == 1:
                    self.go_day(date.today())
                elif i == 3:
                    self.pick_sport()
                else:
                    self.go_month(-1 if i == 0 else 1)
                return True
        for d, cx, cy, cw, ch in self.cell_geo:
            if cx <= x <= cx + cw and cy <= y <= cy + ch:
                if d == self.sel:
                    self.open_day()
                else:
                    self.go_day(d)
                return True
        return False

    def agent_data(self) -> dict:
        by_day = self.data.get("by_day", {})
        return {"mes": f"{self.year}-{self.month:02d}", "dias": {
            d.isoformat(): [{"desporto": e.sport, "treino": e.title, "planeado": e.planned,
                             "duracao_s": round(e.seconds), "carga": e.load,
                             "feedback": e.verdict} for e in es]
            for d, es in by_day.items()}}

    def draw(self) -> None:
        self.chrome.draw()
        self.batch.draw()
        if self.back_button is not None:
            self.back_button.draw()


# ======================================================================= dia


class DayScreen(Screen):
    """Um dia: o que foi feito (com o feedback) e o que está planeado."""

    def __init__(self, app, day: date, sport: str | None = None):
        super().__init__(app)
        self.day = day
        self.sport = sport                    # o filtro do calendário de onde se veio

    def enter(self) -> None:
        a = self.app
        done = [e for e in cv.sessions_between(a.db, self.day, self.day)
                if cv.matches(e, self.sport)]
        plan = [e for e in cv.planned_between(a.db, self.day, self.day, done)
                if cv.matches(e, self.sport)]
        items: list[Item] = []
        for e in done:
            bits = [x for x in (f"{e.distance_m / 1000:.1f} km" if e.distance_m else "",
                                tr("carga {l}", "load {l}", l=f"{e.load:.0f}") if e.load else "",
                                e.verdict) if x]
            if e.kind == "imported":            # de onde veio (Garmin, TrainingPeaks…)
                r = a.db.conn.execute("SELECT source FROM synced_activities WHERE id = ?",
                                      (e.id,)).fetchone()
                bits.append(tr("importada de {s}", "imported from {s}",
                               s=cv.imported_source(dict(r) if r else {})))
            items.append(Item(f"✓ {sport_label(e.sport)} · {e.title}", value=hms(e.seconds),
                              detail=" · ".join(bits) or tr("sem feedback", "no feedback"),
                              action=lambda ee=e: self._open_session(ee), data=("done", e)))
        for e in plan:
            from perennia.core import objectives as ob
            b = ob.workout_brief(a.db, e.sport, e.workout_id)
            items.append(Item(("✓ " if e.done else "◷ ") + tr("Planeado", "Planned")
                              + f" · {sport_label(e.sport)} · {e.title}",
                              value=hms(e.seconds) if e.seconds else "",
                              detail=(b.goal if b else "") + ("  ·  " + tr(
                                  "Del tira do plano", "Del removes it") if not e.done else ""),
                              action=lambda ee=e: self._open_plan(ee), data=("plan", e)))
        # o que se pode acrescentar a um dia: um treino planeado, uma nota, o diário
        from perennia.core import health
        note = health.day_note(a.db, self.day)
        done_h, total_h = health.completeness(a.db, self.day)
        items += [Item(tr("+ Planear um treino neste dia", "+ Plan a workout on this day"),
                       detail=tr("escolhe o desporto e o treino da lista",
                                 "pick the sport and the workout from the list"),
                       action=lambda: a.push(PlanSportPicker(a, self.day))),
                  Item(tr("Nota do dia", "Day note"), value="" if note else tr("escrever", "write"),
                       detail=(note[:90] + ("…" if len(note) > 90 else "")) if note else
                       tr("viagem, doença, como te sentiste…", "travel, illness, how you felt…"),
                       action=self._edit_note),
                  ]
        if self.day <= date.today():              # um dia futuro não tem diário de saúde
            items.append(Item(tr("Diário de saúde deste dia", "Health log for this day"),
                              value=f"{done_h}/{total_h}",
                              detail=tr("sono, peso, energia… (o mesmo da Saúde)",
                                        "sleep, weight, energy… (the same as Health)"),
                              action=self._open_log))
        if self.day >= date.today():              # hoje e depois: um evento, com o Treinador
            items.append(event_item(a, self.day))
        wd = cv.weekday_name(self.day.weekday())
        self.chrome.set(f"{wd}, {self.day.day} {cv.month_name(self.day.month)} {self.day.year}",
                        tr("Feitas: {a} · planeadas: {b}", "Done: {a} · planned: {b}",
                           a=len(done), b=len(plan)),
                        tr("Enter abrir · Del tirar do plano · Esc voltar",
                           "Enter open · Del remove from plan · Esc back"))
        self.list.set_items(items, keep_index=True)

    def _edit_note(self) -> None:
        from perennia.core import health
        from perennia.ui.health_screens import TextEditScreen
        self.app.push(TextEditScreen(
            self.app, tr("Nota do dia", "Day note"), self.day.strftime("%d/%m/%Y"),
            health.day_note(self.app.db, self.day),
            lambda text: health.set_day_note(self.app.db, self.day, text)))

    def _open_log(self) -> None:
        if self.day > date.today():
            self.app.message(tr("O diário de saúde só se preenche até hoje.",
                                "The health log can only be filled in up to today."))
            return
        from perennia.ui.health_screens import DailyLogScreen
        self.app.push(DailyLogScreen(self.app, self.day))

    def _open_session(self, e: cv.Entry) -> None:
        a = self.app
        if e.kind == "ride":
            from perennia.ui.app import RideDetailScreen
            a.push(RideDetailScreen(a, e.id))
        elif e.kind == "row":
            from perennia.ui.rowing_screens import RowSessionDetail
            a.push(RowSessionDetail(a, e.id))
        elif e.kind == "endurance":
            from perennia.ui.endurance_screens import EnduranceDetail
            a.push(EnduranceDetail(a, e.id))
        elif e.kind == "imported":
            from perennia.ui.session_analysis import SessionAnalysis
            a.push(SessionAnalysis(a, "imported", e.id))      # a mesma vista (ronda 39)
        else:
            from perennia.ui.session_analysis import SessionAnalysis
            a.push(SessionAnalysis(a, "strength", e.id))

    def _open_plan(self, e: cv.Entry) -> None:
        """A ficha do treino planeado. Num dia futuro vê-se o treino, mas o botão de configurar a
        sessão não aparece: não se começa hoje o que está agendado para depois."""
        a = self.app
        if not e.workout_id:
            return
        if e.sport == "cycling":
            from perennia.ui.brief import CyclingBrief
            scr = CyclingBrief(a, e.workout_id)
        elif e.sport == "rowing":
            from perennia.ui.rowing_screens import RowWorkoutPreview
            scr = RowWorkoutPreview(a, e.workout_id)
        elif e.sport in ("running", "swimming"):
            from perennia.ui.endurance_screens import EndurancePreview
            scr = EndurancePreview(a, e.sport, e.workout_id)
        elif e.sport == "conditioning":                 # ronda 41: a ficha da Conditioning
            from perennia.ui.brief import ConditioningBrief
            scr = ConditioningBrief(a, e.workout_id)
        else:
            from perennia.ui.sport_screens import StrengthPreview
            scr = StrengthPreview(a, e.workout_id)
        scr.planned_day = e.day
        a.push(scr)

    def on_key(self, symbol: int, modifiers: int) -> bool:
        item = self.list.selected
        if symbol in (key.DELETE, key.BACKSPACE) and item is not None and \
                isinstance(item.data, tuple) and item.data[0] == "plan":
            pid = item.data[1].id

            def gone() -> None:
                cv.plan_remove(self.app.db, pid)
                self.app.message(tr("Tirado do plano", "Removed from the plan"))
                self.enter()
            self.app.confirm(tr("Tirar «{n}» do plano?", "Remove «{n}» from the plan?",
                                n=item.label),
                             tr("O treino continua na lista; só sai deste dia.",
                                "The workout stays in the list; it only leaves this day."),
                             gone, yes=tr("Tirar do plano", "Remove"))
            return True
        return super().on_key(symbol, modifiers)


class PlanSportPicker(Screen):
    def __init__(self, app, day: date):
        super().__init__(app)
        self.day = day

    def enter(self) -> None:
        a = self.app
        items = [Item(sport_label(s), action=lambda k=s: a.replace(PlanWorkoutPicker(
            a, self.day, k))) for s in ("cycling", "rowing", "running", "swimming", "gym")]
        self.chrome.set(tr("Planear um treino", "Plan a workout"),
                        self.day.strftime("%d/%m/%Y"), self.footer())
        self.list.set_items(items, keep_index=True)


def workouts_for(db, sport: str) -> list[tuple[str, str, str]]:
    """[(id, nome, nota)] dos treinos guardados de um desporto."""
    if sport == "cycling":
        return [(w["id"], w["name"], w["description"] or "") for w in db.workouts()]
    if sport == "rowing":
        from perennia.core import rowing as rw
        return [(w["id"], w["name"], w["description"] or "") for w in rw.workouts(db)]
    if sport in ("running", "swimming"):
        from perennia.core import endurance as en
        return [(w["id"], w["name"], w["description"] or "") for w in en.workouts(db, sport)]
    from perennia.core import gym
    out = []
    for m in gym.modalities():
        if m.laps:
            continue
        for w in gym.workouts(db, m.key):
            out.append((w["id"], w["name"], m.name))
    return out


class PlanWorkoutPicker(Screen):
    def __init__(self, app, day: date, sport: str):
        super().__init__(app)
        self.day, self.sport = day, sport

    def enter(self) -> None:
        a = self.app
        items = [Item(name, detail=note, action=lambda w=wid, n=name: self._pick(w, n))
                 for wid, name, note in workouts_for(a.db, self.sport)]
        if not items:
            items = [Item(tr("Ainda não há treinos guardados neste desporto",
                             "No saved workouts in this sport yet"), enabled=False)]
        self.chrome.set(tr("Planear · {s}", "Plan · {s}", s=sport_label(self.sport)),
                        self.day.strftime("%d/%m/%Y"), self.footer())
        self.list.set_items(items, keep_index=True)

    def _pick(self, wid: str, name: str) -> None:
        cv.plan_add(self.app.db, self.day, self.sport, wid, name)
        self.app.message(tr("«{n}» planeado para {d}", "«{n}» planned for {d}", n=name,
                            d=self.day.strftime("%d/%m")))
        self.app.pop()


# ============================================================ no ecrã inicial


class MiniCalendar:
    """O calendário do ecrã inicial (o menu Calendário acabou): o mês em grelha,
    com uma barra de cor por treino feito (cheia) ou planeado (só o contorno).
    Setas mudam o dia, PgUp/PgDn o mês, T hoje, Enter (ou um clique) abre o
    dia — onde se acrescenta um treino planeado ou uma nota."""

    DOTS = 4
    EVENT_RGB = (236, 170, 40)          # (ronda 50) o destaque dos dias com evento

    def __init__(self, batch, sport: str | None = None):
        P = _theme.P
        self.sport = sport                 # None: todos (ecrã inicial); senão, só esse desporto
        txt, dim = _theme.rgba(P.text), _theme.rgba(P.dim)
        self.batch = batch
        today = date.today()
        self.sel = today
        self.year, self.month = today.year, today.month
        self.focused = False
        self.data: dict = {"weeks": [], "by_day": {}}
        self.title = make_label("", font_size=15, bold=True, color=_theme.rgba(P.accent),
                                anchor_y="top", batch=batch)
        self.hint = make_label("", font_size=9, color=dim, anchor_x="right", anchor_y="top",
                               batch=batch)
        # a navegação por datas: ‹ mês anterior · mês seguinte › · Hoje · Escolher data
        from perennia.gfx import icons as _icons
        self.nav = []
        for kind in ("prev", "next", "today", "pick"):
            r = pyglet.shapes.Rectangle(0, 0, 10, 10, color=P.panel2, batch=batch)
            lab = make_label("", font_size=11, bold=True, color=txt, anchor_x="center",
                             anchor_y="center", batch=batch)
            ic = _icons.sprite("calendar", 0, 0, 16, batch=batch, opacity=235) \
                if kind == "pick" else None
            self.nav.append((kind, r, lab, ic))
        self.heads = [make_label("", font_size=9, bold=True, color=dim, anchor_x="center",
                                 anchor_y="center", batch=batch) for _ in range(7)]
        self.cells = []
        for _ in range(MAX_WEEKS * 7):
            bg = pyglet.shapes.Rectangle(0, 0, 1, 1, color=P.panel, batch=batch)
            num = make_label("", font_size=9, bold=True, color=txt, anchor_x="left",
                             anchor_y="top", batch=batch)
            dots = [pyglet.shapes.Rectangle(0, 0, 0, 0, color=P.accent, batch=batch)
                    for _ in range(self.DOTS)]
            self.cells.append((bg, num, dots))
        # (ronda 50) os eventos: uma moldura dourada no dia e o nome (se couber)
        self.evt_marks = [[pyglet.shapes.Rectangle(0, 0, 0, 0, color=self.EVENT_RGB,
                                                   batch=batch) for _ in range(4)]
                          for _ in range(MAX_WEEKS * 7)]
        self.evt_names = [make_label("", font_size=8, bold=True,
                                     color=self.EVENT_RGB + (255,), anchor_x="left",
                                     anchor_y="top", batch=batch)
                          for _ in range(MAX_WEEKS * 7)]
        self.sel_box = [pyglet.shapes.Rectangle(0, 0, 0, 0, color=P.accent, batch=batch)
                        for _ in range(4)]
        # (ronda 41) a legenda das cores por desporto, por baixo da grelha
        self.legend = [(pyglet.shapes.Rectangle(0, 0, 0, 0, color=P.dim, batch=batch),
                        make_label("", font_size=8, color=dim, anchor_y="center", batch=batch))
                       for _ in range(len(cv.COLOR_SPORTS) + 1)]     # + «Evento»
        self.geo = (0.0, 0.0, 10.0, 10.0)
        self._rects: list[tuple[float, float, float, float, date]] = []

    def load(self, db) -> None:
        self.db = db
        try:
            self.data = cv.month_data(db, self.year, self.month, self.sport)
        except Exception:
            self.data = {"weeks": cv.weeks_of(self.year, self.month), "by_day": {}}
        self.place()

    def layout(self, x: float, top: float, w: float, h: float) -> None:
        self.geo = (x, top, w, h)
        self.place()

    def place(self) -> None:
        P = _theme.P
        x, top, w, h = self.geo
        self.title.text = f"{cv.month_name(self.month).capitalize()} {self.year}"
        self.title.x, self.title.y = x, top
        self.hint.text = ""
        self._place_nav(x, top, w)
        weeks = self.data.get("weeks") or cv.weeks_of(self.year, self.month)
        cw = w / 7
        gy = top - 26
        leg_rows = self._legend_rows(w)
        ch = max(16.0, min(104.0, (h - 46 - 14 * leg_rows) / max(1, len(weeks))))
        days = tr("S T Q Q S S D", "M T W T F S S").split()
        for i, lab in enumerate(self.heads):
            lab.text = days[i]
            lab.x, lab.y = x + cw * i + cw / 2, gy - 6
        by_day = self.data.get("by_day") or {}
        today = date.today()
        self._rects = []
        k = 0
        for wk in weeks:
            for d in wk:
                if k >= len(self.cells):
                    break
                bg, num, dots = self.cells[k]
                r, c = divmod(k, 7)
                cx, cy = x + c * cw, gy - 14 - (r + 1) * ch
                bg.x, bg.y, bg.width, bg.height = cx + 1, cy + 1, cw - 2, ch - 2
                bg.color = P.panel2 if d.month != self.month else P.panel
                bg.opacity = 255
                num.text = str(d.day)
                num.x, num.y = cx + 4, cy + ch - 3
                num.color = _theme.rgba(P.accent) if d == today else (
                    _theme.rgba(P.text) if d.month == self.month else _theme.rgba(P.dim))
                entries = by_day.get(d, [])
                dw = max(4.0, (cw - 10) / self.DOTS - 2)
                for j, dot in enumerate(dots):
                    if j < len(entries):
                        e = entries[j]
                        dot.x, dot.y = cx + 4 + j * (dw + 2), cy + 4
                        dot.width, dot.height = dw, max(3.0, min(6.0, ch * 0.18))
                        dot.color = e.color
                        dot.opacity = 110 if e.planned and not e.done else 255
                    else:
                        dot.width = dot.height = 0
                self._place_event(k, d, cx, cy, cw, ch)
                self._rects.append((cx, cy, cw, ch, d))
                k += 1
        for i, (bg, num, dots) in enumerate(self.cells[k:], start=k):
            bg.opacity = 0
            num.text = ""
            for dot in dots:
                dot.width = dot.height = 0
            for m in self.evt_marks[i]:
                m.width = m.height = 0
            self.evt_names[i].text = ""
        rows = (k + 6) // 7
        self._place_legend(x, gy - 14 - rows * ch - 10, w)
        self._place_sel()

    def _place_event(self, k: int, d: date, cx: float, cy: float, cw: float, ch: float) -> None:
        """A moldura dourada e o nome do evento do dia (com «+N» se houver mais)."""
        evs = (self.data.get("events") or {}).get(d, [])
        marks, name = self.evt_marks[k], self.evt_names[k]
        if not evs:
            for m in marks:
                m.width = m.height = 0
            name.text = ""
            return
        t_ = 3
        for m, (bx, by, bw, bh) in zip(marks, ((cx + 1, cy + 1, cw - 2, t_),
                                               (cx + 1, cy + ch - 1 - t_, cw - 2, t_),
                                               (cx + 1, cy + 1, t_, ch - 2),
                                               (cx + cw - 1 - t_, cy + 1, t_, ch - 2))):
            m.x, m.y, m.width, m.height = bx, by, bw, bh
            m.color = self.EVENT_RGB
        if ch >= 34:
            from perennia.ui.widgets import fit_text
            text = "★ " + evs[0]["name"] + (f" +{len(evs) - 1}" if len(evs) > 1 else "")
            name.text = fit_text(text, cw - 10, 8, bold=True)
            name.x, name.y = cx + 5, cy + ch - 16
        else:
            name.text = ""

    def events_on(self, d: date) -> list[dict]:
        return (self.data.get("events") or {}).get(d, [])

    def _legend_items(self) -> list[tuple[tuple, str, float]]:
        from perennia.ui.widgets import text_px
        out = []
        for sp_, col, _n in cv.legend():
            if self.sport and sp_ != cv.sport_key(self.sport):
                continue                  # o calendário de um desporto: só a cor dele
            text = sport_label(sp_) if sp_ != "other" else tr("Outros", "Other")
            out.append((col, text, 12 + text_px(text, 8) + 10))
        text = tr("Evento", "Event")
        out.append((self.EVENT_RGB, text, 12 + text_px(text, 8) + 10))
        return out

    def _legend_rows(self, w: float) -> int:
        rows, x = 1, 0.0
        for _c, _t, iw in self._legend_items():
            if x and x + iw > w:
                rows, x = rows + 1, 0.0
            x += iw
        return rows

    def _place_legend(self, x0: float, y: float, w: float) -> None:
        """■ Ciclismo ■ Corrida …: as cores das opções (Definições → Avançado → Aspeto); se
        não couberem numa linha, passam à seguinte."""
        x = x0
        items = self._legend_items()
        for rect, lab in self.legend[len(items):]:
            rect.opacity = 0
            lab.text = ""
        for (rect, lab), (col, text, iw) in zip(self.legend, items):
            if x > x0 and x + iw > x0 + w:
                x, y = x0, y - 14
            rect.color = col
            rect.x, rect.y, rect.width, rect.height = x, y - 4, 8, 8
            rect.opacity = 255
            lab.text = text
            lab.x, lab.y = x + 12, y
            x += iw

    def _place_nav(self, x: float, top: float, w: float) -> None:
        """Os botões de data, alinhados à direita, na linha do mês."""
        labels = {"prev": "‹", "next": "›", "today": tr("Hoje", "Today"),
                  "pick": tr("Escolher data", "Pick date")}
        from perennia.ui.widgets import text_px
        widths = {"prev": 30.0, "next": 30.0,
                  "today": max(58.0, text_px(labels["today"], 11, True) + 20),
                  "pick": text_px(labels["pick"], 11, True) + 46}   # ícone + texto, sem tocar
        right = x + w
        self._nav_rects = []
        for kind, r, lab, ic in reversed(self.nav):
            bw = widths[kind]
            r.x, r.y, r.width, r.height = right - bw, top - 24, bw, 24
            r.opacity = 255
            lab.text = labels[kind]
            cx = right - bw / 2
            lab.x, lab.y = cx + (12 if ic is not None else 0), top - 12
            if ic is not None:
                ic.x, ic.y = right - bw + 10, top - 20
            self._nav_rects.append((right - bw, top - 24, bw, 24, kind))
            right -= bw + 6

    def hit_nav(self, mx: float, my: float) -> str | None:
        """Qual dos botões de data (ou o título do mês) foi tocado."""
        for x, y, w, h, kind in getattr(self, "_nav_rects", []):
            if x <= mx <= x + w and y <= my <= y + h:
                return kind
        tx, ty = self.title.x, self.title.y
        if tx <= mx <= tx + 220 and ty - 22 <= my <= ty + 4:
            return "pick"
        return None

    def _place_sel(self) -> None:
        rect = next((r for r in self._rects if r[4] == self.sel), None)
        for b in self.sel_box:
            b.opacity = 0
        if rect is None or not self.focused:
            return
        x, y, w, h, _d = rect
        t_ = 2
        for b, (bx, by, bw, bh) in zip(self.sel_box, ((x, y, w, t_), (x, y + h - t_, w, t_),
                                                     (x, y, t_, h), (x + w - t_, y, t_, h))):
            b.x, b.y, b.width, b.height = bx, by, bw, bh
            b.opacity = 255

    def go(self, d: date) -> None:
        self.sel = d
        if (d.year, d.month) != (self.year, self.month):
            self.year, self.month = d.year, d.month
            self.load(self.db)
        else:
            self._place_sel()

    def first_week(self) -> bool:
        weeks = self.data.get("weeks") or []
        return bool(weeks) and self.sel in weeks[0]

    def hit(self, mx: float, my: float) -> date | None:
        for x, y, w, h, d in self._rects:
            if x <= mx <= x + w and y <= my <= y + h:
                return d
        return None


# ================================================================ histórico


class HistoryScreen(Screen):
    """O Histórico de um desporto. Duas vistas:

    * **Calendário** (por omissão) — (ronda 50) o **mesmo calendário do ecrã inicial**
      (`MiniCalendar`), só com este desporto: as mesmas teclas (setas, PgUp/PgDn, T hoje,
      D escolher data, Enter abre), os mesmos botões de data e o dia abre na mesma **janela**
      (`DayPopup`, por cima, não num ecrã novo). Os blocos de Conditioning deste desporto
      entram juntos por sessão; os eventos do desporto ficam destacados (moldura dourada).
    * **Lista** — com a mudança de página sempre no mesmo sítio.

    A vista por omissão é uma opção (`history_default_view`). L ou C trocam de vista."""

    def __init__(self, app, sport: str, items_fn, view: str | None = None):
        self.items_fn = items_fn
        from perennia.core import options as opt_mod
        self.view = view or opt_mod.get(app.db, "history_default_view")
        self.sport = cv.sport_key(sport)
        super().__init__(app)
        self.sport_name = sport_label(sport)
        self.batch = pyglet.graphics.Batch()
        self.cal = MiniCalendar(self.batch, sport=self.sport)
        self.cal.focused = True
        self.list_y = self.content_top(app.window.height)
        self._layout_cal()
        self.cal.load(app.db)

    @property
    def data(self) -> dict:
        return self.cal.data

    @property
    def sel(self) -> date:
        return self.cal.sel

    def _layout_cal(self) -> None:
        w, h = self.app.window.width, self.app.window.height
        top = self.content_top(h) - 8
        self.cal.layout(48, top, w - 96, top - 70)

    def on_resize(self, w: int, h: int) -> None:
        super().on_resize(w, h)
        self.list_y = self.content_top(h)
        self._layout_cal()
        self.enter()

    def set_view(self, view: str) -> None:
        self.view = view
        self.list.index = 0
        self.list.scroll = 0
        self.enter()

    def enter(self) -> None:
        title = tr("Histórico · {s}", "History · {s}", s=self.sport_name)
        self.list.y = self.list_y
        if self.view == "list":
            items = list(self.items_fn() or [])
            if not items:
                items = [Item(tr("Ainda não há treinos deste desporto.",
                                 "No workouts of this sport yet."), enabled=False)]
            items.append(Item(tr("Calendário", "Calendar"), top=True,
                              action=lambda: self.set_view("calendar"), data="view"))
            self.chrome.set(title, tr("Vista em lista · {n} treinos", "List view · {n} workouts",
                                      n=sum(1 for i in items if i.enabled and not i.button)),
                            tr("↑↓ mover · Ctrl+↓/↑ página · Enter abrir · C calendário · "
                               "Esc voltar", "↑↓ move · Ctrl+↓/↑ page · Enter open · "
                               "C calendar · Esc back"))
            self.list.set_items(items, keep_index=True)
            return
        self.cal.load(self.app.db)              # o que mudou (um treino planeado, um evento)
        self.list.set_items([Item("☰ " + tr("Lista", "List"), top=True,
                                  action=lambda: self.set_view("list"), data="view")],
                            keep_index=True)
        self.chrome.set(title, tr("Só {s} · os blocos de Conditioning entram juntos · ★ eventos",
                                  "{s} only · Conditioning blocks are added up · ★ events",
                                  s=self.sport_name),
                        tr("←/→ dia · ↑↓ semana · PgUp/PgDn mês · T hoje · D escolher data · "
                           "Enter abrir · L lista", "←/→ day · ↑↓ week · PgUp/PgDn month · "
                           "T today · D pick date · Enter open · L list"))

    # ------------------------------------------------------------ calendário

    def open_day(self, d: date) -> None:
        from perennia.ui.day_popups import DayPopup
        self.app.push(DayPopup(self.app, d, sport=self.sport))

    def pick_date(self) -> None:
        from perennia.ui.pickers import pick_date
        pick_date(self.app, tr("Ir para a data", "Go to date"), self.cal.sel,
                  lambda iso: self.cal.go(date.fromisoformat(iso)))

    def _nav(self, kind: str) -> None:
        if kind == "pick":
            self.pick_date()
        elif kind == "today":
            self.cal.go(date.today())
        else:
            y, m = cv.shift_month(self.cal.year, self.cal.month, 1 if kind == "next" else -1)
            self.cal.go(date(y, m, 1))

    def on_key(self, symbol: int, modifiers: int) -> bool:
        if self.view == "list":
            if symbol == key.C:
                self.set_view("calendar")
                return True
            return super().on_key(symbol, modifiers)
        moves = {key.LEFT: -1, key.RIGHT: 1, key.UP: -7, key.DOWN: 7}
        if symbol == key.L:
            self.set_view("list")
        elif symbol in moves:
            self.cal.go(self.cal.sel + timedelta(days=moves[symbol]))
        elif symbol in (key.PAGEUP, key.PAGEDOWN):
            self._nav("next" if symbol == key.PAGEDOWN else "prev")
        elif symbol == key.T:
            self.cal.go(date.today())
        elif symbol in (key.D, key.G):
            self.pick_date()
        elif symbol in (key.ENTER, key.RETURN, key.SPACE):
            self.open_day(self.cal.sel)
        else:
            return super().on_key(symbol, modifiers)
        return True

    def on_mouse(self, x: int, y: int) -> bool:
        if self.view == "list":
            return super().on_mouse(x, y)
        kind = self.cal.hit_nav(x, y)
        if kind is not None:
            self._nav(kind)
            return True
        d = self.cal.hit(x, y)
        if d is not None:                        # um clique abre o dia (como no ecrã inicial)
            self.cal.go(d)
            self.open_day(d)
            return True
        return super().on_mouse(x, y)

    def draw(self) -> None:
        super().draw()
        if self.view != "list":
            self.batch.draw()
