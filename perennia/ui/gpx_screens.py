"""O separador **GPX** do ciclismo e da corrida (ronda 46): a gestão dos .gpx.

* A lista: os .gpx (também os desativados, marcados), com «+ Carregar .gpx» e «+ Segmento»
  (no .gpx escolhido) em cima, à direita.
* Ao lado, o .gpx escolhido: o perfil de altimetria, o traçado no mapa, quantas vezes foi
  completado e a última, os melhores tempos, o objetivo e os eventos onde está.
* Enter abre as ações (`GpxActions`): começar, mudar o nome, o objetivo (completar até à
  data X e/ou em X tempo), associar a um evento em configuração (Iron Challenge ou Perennia
  Games), criar um segmento, converter para um treino manual (pela inclinação máxima da
  passadeira ou pelos níveis do rolo), abrir a rota, desativar/ativar e apagar.

Um .gpx desativado não aparece para escolher (sessões, eventos, conversor); continua aqui.
As etapas dos eventos (rotas cortadas de um .gpx) não são .gpx teus: não aparecem.
"""
from __future__ import annotations

from datetime import date

import pyglet
import pyglet.shapes
from pyglet.window import key

from perennia.core import iron
from perennia.core import options as opt_mod
from perennia.core import pgames as pg
from perennia.core import route_goals as rg
from perennia.core import routes as routes_mod
from perennia.core import sports as sp
from perennia.core.i18n import tr
from perennia.core.units import hms, km
from perennia.gfx.compat import label as make_label
from perennia.ui.app import PopupMixin, Screen
from perennia.ui.route_screens import ProfileChart, delete_route, route_bands
from perennia.ui.sport_screens import EditPopup
from perennia.ui.widgets import ACCENT, DIM, PANEL, TEXT, Dropdown, Item, _line, fit_text

MAP_C = (120, 180, 240)
START_C = (88, 190, 110)
END_C = (220, 80, 70)
INFO_LINES = 6


def km_text(app, m: float) -> str:
    v, u = km(float(m or 0.0), app.units)
    return f"{v:.1f} {u}" if v else f"0 {u}"


def goal_text(g: dict | None) -> str:
    """«até 2027-03-01 · em 1:30:00» (ou «—»)."""
    if not g:
        return "—"
    bits = []
    if g.get("deadline"):
        bits.append(tr("até {d}", "by {d}", d=g["deadline"]))
    if g.get("target_s"):
        bits.append(tr("em {t}", "within {t}", t=hms(g["target_s"])))
    return " · ".join(bits) or "—"


def status_text(st: str) -> str:
    return {"done": tr("✓ cumprido", "✓ achieved"), "failed": tr("✗ falhado", "✗ missed"),
            "open": tr("em curso", "open")}.get(st, st)


def events_of(db, rid: str, sport: str) -> list[str]:
    """Os eventos (Iron Challenge, Perennia Games) que usam este .gpx."""
    out = []
    for ch in iron.challenges(db, sport):
        if ch.get("route_id") == rid:
            out.append(f"Iron · {ch['name']}")
    for ev in pg.events(db, sport):
        if any(c["kind"] == pg.ROUTE and c.get("ref_id") == rid
               for c in pg.challenges(db, ev["id"])):
            out.append(f"Perennia Games · {ev['name']}")
    return out


# ================================================================== a lista


class GpxScreen(Screen):
    """Os .gpx do desporto; ao lado, o perfil, o mapa e as contas do .gpx escolhido."""

    HUB_TAB = "gpx"
    KEY_SCOPE = "routes"

    def __init__(self, app, sport: str = "cycling"):
        self.sport = sport if sport in rg.SPORTS else "cycling"
        super().__init__(app)
        self.batch = pyglet.graphics.Batch()
        self.chart = ProfileChart(self.batch)
        self.head = make_label("", font_size=15, bold=True, color=ACCENT, anchor_y="top",
                               batch=self.batch)
        self.info = [make_label("", font_size=12, color=TEXT, anchor_y="top", batch=self.batch)
                     for _ in range(INFO_LINES)]
        self.map_bg = pyglet.shapes.Rectangle(0, 0, 1, 1, color=PANEL, batch=self.batch)
        self.map_note = make_label("", font_size=11, color=DIM, anchor_x="center",
                                   anchor_y="center", batch=self.batch)
        self.map_lines: list = []
        self._shown: object = ()
        self._last_rid: str | None = None
        self.list.detail_below = True             # nomes compridos: o detalhe por baixo

    def _list_width(self, w: int) -> int:
        pct = float(opt_mod.get(self.app.db, "gpx_list_pct")) / 100.0
        return int((w - 96) * pct)

    # ---------------------------------------------------------------- linhas

    def selected_rid(self, remembered: bool = False) -> str | None:
        """O .gpx da linha escolhida. `remembered`: num botão de cima («+ Segmento»), o último
        .gpx que esteve escolhido (o teclado passa pelos botões ao subir na lista)."""
        item = self.list.selected
        d = item.data if item is not None else None
        if isinstance(d, str) and d not in ("load", "segment"):
            self._last_rid = d
            return d
        if remembered and self._last_rid and self.app.db.route(self._last_rid) is not None:
            return self._last_rid
        return None

    def enter(self) -> None:
        a = self.app
        rows = a.db.routes(everything=True)
        items = [Item(tr("+ Carregar .gpx", "+ Load .gpx"), top=True, data="load",
                      action=self._load),
                 Item(tr("+ Segmento", "+ Segment"), top=True, data="segment",
                      action=self._segment)]
        for row in rows:
            s = rg.summary(a.db, row["id"])
            g = rg.goal(a.db, row["id"], self.sport)
            bits = [f"↑ {row['ascent_m']:.0f} m",
                    tr("completado {n}×", "completed {n}×", n=s["count"]) if s["count"]
                    else tr("nunca completado", "never completed")]
            if g:
                bits.append(tr("objetivo: {s}", "goal: {s}",
                               s=status_text(rg.status(a.db, g))))
            if not row["active"]:
                bits.insert(0, tr("desativado", "disabled"))
            items.append(Item(("★ " if row["favorite"] else "") + row["name"],
                              value=km_text(a, row["distance_m"]), detail=" · ".join(bits),
                              action=lambda r=row["id"]: a.push(GpxActions(a, self.sport, r)),
                              data=row["id"]))
        if not rows:
            items.append(Item(tr("Ainda não tens .gpx", "No .gpx yet"),
                              detail=tr("«+ Carregar .gpx» (em cima, à direita)",
                                        "«+ Load .gpx» (top right)"), enabled=False))
        n = len(rows)
        off = sum(1 for r in rows if not r["active"])
        sub = (tr("1 .gpx", "1 .gpx") if n == 1 else tr("{n} .gpx", "{n} .gpx", n=n))
        if off:
            sub += tr(" · {k} desativados", " · {k} disabled", k=off) if off > 1 else \
                tr(" · 1 desativado", " · 1 disabled")
        sub += tr(" · Enter: ações (objetivo, evento, modo manual…)",
                  " · Enter: actions (goal, event, manual mode…)")
        title = self.titles(f"GPX · {sp.name(self.sport)}", sub)[0]
        self.chrome.set(title, sub, self.footer())
        self.list.set_items(items, keep_index=True)
        self._shown = ()

    def footer(self) -> str:
        return tr("Tab separador · ↑↓ mover · Enter ações · F favorito · Del apagar · Esc voltar",
                  "Tab next tab · ↑↓ move · Enter actions · F favourite · Del delete · Esc back")

    # ---------------------------------------------------------------- ações

    def _load(self) -> None:
        from perennia.ui.session_setup import GpxPickerPopup
        self.app.push(GpxPickerPopup(self.app, self._loaded))

    def _loaded(self, rid: str | None) -> None:
        self.enter()
        if rid:
            self.list.select_data(rid)

    def _segment(self) -> None:
        rid = self.selected_rid(remembered=True)
        if rid is None:
            self.app.message(tr("Escolhe primeiro um .gpx na lista", "Pick a .gpx first"))
            return
        new_segment(self.app, rid)

    def on_key(self, symbol: int, modifiers: int) -> bool:
        rid = self.selected_rid()
        if symbol == key.F and rid:
            self.app.db.toggle_favorite(rid)
            self.enter()
            return True
        if symbol == key.DELETE and rid:
            row = self.app.db.route(rid)
            delete_route(self.app, rid, row["name"] if row else "", then=self.enter)
            return True
        return super().on_key(symbol, modifiers)

    # ---------------------------------------------------------------- o painel

    def _side(self) -> None:
        rid = self.selected_rid()
        key_ = (rid, id(self.list.items))
        if key_ == self._shown:
            return
        self._shown = key_
        a = self.app
        w, h = a.window.width, a.window.height
        x = 48 + self._list_width(w) + 30
        cw = max(120, w - 48 - x)
        top = self.content_top(h)
        row = a.db.route(rid) if rid else None
        self.head.x, self.head.y = x, top + 4
        self.head.text = fit_text(row["name"], cw, 15, bold=True) if row else ""
        # a altura que sobra (sem as linhas de baixo e os botões) divide-se: perfil e mapa
        free = max(160.0, top - 30 - INFO_LINES * 22 - 70)
        ch = max(70.0, free * 0.42)
        mh = max(80.0, free - ch - 16)
        prof = routes_mod.profile(a.db, rid) if rid else []
        self.chart.set(prof, x, top - 30 - ch, cw, ch,
                       route_bands(a.db, rid) if rid else [],
                       empty=tr("Escolhe um .gpx para ver o perfil",
                                "Pick a .gpx to see its profile"))
        my = top - 30 - ch - 16 - mh
        self._map(rid, x, my, cw, mh)
        lines = self.info_lines(row) if row is not None else []
        for k, lab in enumerate(self.info):
            lab.text = fit_text(lines[k], cw, 12) if k < len(lines) else ""
            lab.x, lab.y = x, my - 12 - k * 22

    def info_lines(self, row) -> list[str]:
        a, rid = self.app, row["id"]
        s = rg.summary(a.db, rid)
        lines = [tr("Completado {n}× · última vez {d}", "Completed {n}× · last {d}",
                    n=s["count"], d=s["last"]) if s["count"]
                 else tr("Ainda não completado", "Not completed yet")]
        if s["best"]:
            lines.append(tr("Melhor: ", "Best: ") + " · ".join(
                f"{sp.name(k)} {hms(v)}" for k, v in sorted(s["best"].items())))
        g = rg.goal(a.db, rid, self.sport)
        if g:
            lines.append(tr("Objetivo ({s}): {g} · {st}", "Goal ({s}): {g} · {st}",
                            s=sp.name(self.sport), g=goal_text(g),
                            st=status_text(rg.status(a.db, g))))
        evs = events_of(a.db, rid, self.sport)
        if evs:
            lines.append(tr("Eventos: ", "Events: ") + " · ".join(evs))
        lines.append(f"{km_text(a, row['distance_m'])} · ↑ {row['ascent_m']:.0f} m · "
                     + tr("inclinação máx. {g:.1f} %", "max grade {g:.1f} %",
                          g=row["max_grade_pct"] or 0))
        if not row["active"]:
            lines.append(tr("Desativado: não aparece para escolher (Enter → Ativar)",
                            "Disabled: not offered to pick (Enter → Enable)"))
        return lines[:INFO_LINES]

    def _map(self, rid: str | None, x: float, y: float, w: float, h: float) -> None:
        """O traçado do .gpx, à escala (o norte para cima), com o início e o fim."""
        for ln in self.map_lines:
            try:
                ln.delete()
            except Exception:
                pass
        self.map_lines = []
        self.map_bg.x, self.map_bg.y, self.map_bg.width, self.map_bg.height = x, y, w, h
        self.map_note.x, self.map_note.y = x + w / 2, y + h / 2
        pts = self.app.db.route_xy(rid, int(opt_mod.get(self.app.db, "gpx_map_points"))) \
            if rid else []
        if len(pts) < 2:
            self.map_note.text = tr("sem traçado", "no trace") if rid else ""
            return
        self.map_note.text = ""
        x0, y0 = min(p[0] for p in pts), min(p[1] for p in pts)
        dx = max(max(p[0] for p in pts) - x0, 1.0)
        dy = max(max(p[1] for p in pts) - y0, 1.0)
        pad = 10.0
        scale = min((w - 2 * pad) / dx, (h - 2 * pad) / dy)      # à escala: o norte em cima
        ox, oy = x + (w - dx * scale) / 2, y + (h - dy * scale) / 2

        def at(p):
            return ox + (p[0] - x0) * scale, oy + (p[1] - y0) * scale
        prev = at(pts[0])
        for p in pts[1:]:
            cur = at(p)
            self.map_lines.append(_line(prev[0], prev[1], cur[0], cur[1], MAP_C, self.batch))
            prev = cur
        for p, c in ((pts[0], START_C), (pts[-1], END_C)):
            cx, cy = at(p)
            self.map_lines.append(pyglet.shapes.Rectangle(cx - 4, cy - 4, 8, 8, color=c,
                                                          batch=self.batch))

    def draw(self) -> None:
        super().draw()
        self._side()
        self.batch.draw()

    def on_resize(self, w: int, h: int) -> None:
        super().on_resize(w, h)
        self._shown = ()


def new_segment(app, rid: str) -> None:
    from perennia.ui.segment_screens import SegmentEditor
    app.push(SegmentEditor(app, None, route_id=rid))


def start_free(app, sport: str, rid: str) -> None:
    from perennia.ui.session_setup import SessionSetup
    app.push(SessionSetup(app, sport, kind="free", route_id=rid))


def convert_to_manual(app, sport: str, rid: str) -> None:
    """Um treino manual feito do .gpx: o construtor (manual) com o conversor já neste .gpx —
    a inclinação da passadeira (até à máxima das Definições) ou os níveis do rolo."""
    from perennia.ui.builder_screens import BlockBuilder
    from perennia.ui.gpx_convert_screens import GpxConverter
    b = BlockBuilder(app, sport, None, control="manual")
    app.push(b)
    conv = GpxConverter(app, b)
    conv.set_route(rid)
    app.push(conv)


# ================================================================ as ações


class GpxActions(PopupMixin, Screen):
    W, H = 760, 600

    def __init__(self, app, sport: str, rid: str):
        super().__init__(app)
        self.sport = sport
        self.rid = rid
        self._init_popup()

    def enter(self) -> None:
        a = self.app
        row = a.db.route(self.rid)
        if row is None:
            a.pop()
            return
        active = bool(row["active"])
        g = rg.goal(a.db, self.rid, self.sport)
        lim = self.manual_limit()
        items = [Item(tr("▶ Começar", "▶ Start"), data="start", enabled=active,
                      detail=tr("uma sessão livre neste .gpx", "a free session on this .gpx")
                      if active else tr("ativa-o primeiro", "enable it first"),
                      action=lambda: self._go(lambda: start_free(a, self.sport, self.rid))),
                 Item(tr("Mudar o nome", "Rename"), value=row["name"], data="rename",
                      action=lambda: self._go(lambda: a.push(GpxRename(a, self.rid)))),
                 Item(tr("Objetivo", "Goal"), value=goal_text(g), data="goal",
                      detail=tr("data e/ou tempo", "date and/or time"),
                      action=lambda: self._go(lambda: a.push(GpxGoalEditor(a, self.sport,
                                                                           self.rid)))),
                 Item(tr("Associar a um evento", "Add to an event"), data="event",
                      enabled=active,
                      detail=tr("um evento em configuração", "an event being set up"),
                      action=self._event),
                 Item(tr("Criar um segmento", "Create a segment"), data="segment",
                      action=lambda: self._go(lambda: new_segment(a, self.rid))),
                 Item(tr("Converter para modo manual", "Convert to manual mode"),
                      data="convert", detail=lim,
                      action=lambda: self._go(lambda: convert_to_manual(a, self.sport,
                                                                        self.rid))),
                 Item(tr("Abrir a rota", "Open the route"), data="open",
                      detail=tr("subidas, segmentos e as sessões feitas nela",
                                "climbs, segments and the sessions done on it"),
                      action=lambda: self._go(lambda: self._open())),
                 Item(tr("Desativar", "Disable") if active else tr("Ativar", "Enable"),
                      data="toggle",
                      detail=tr("deixa de aparecer para escolher (fica aqui)",
                                "no longer offered to pick (stays here)") if active
                      else tr("volta a aparecer para escolher", "offered to pick again"),
                      action=self._toggle),
                 Item(tr("Apagar", "Delete"), button=True, danger=True, action=self._delete)]
        self.chrome.set(row["name"], f"{km_text(a, row['distance_m'])} · ↑ "
                        f"{row['ascent_m']:.0f} m · {sp.name(self.sport)}"
                        + ("" if active else " · " + tr("desativado", "disabled")), "")
        self.list.set_items(items, keep_index=True)

    def manual_limit(self) -> str:
        from perennia.core import workout_meta as wm
        lim = wm.device_limits(self.app.db)
        if self.sport == "running":
            return tr("passadeira até {g:g} % de inclinação (Definições)",
                      "treadmill up to {g:g} % incline (Settings)",
                      g=lim["treadmill_max_incline"])
        return tr("rolo com {n} níveis (Definições)", "trainer with {n} levels (Settings)",
                  n=lim["trainer_levels"])

    def _go(self, fn) -> None:
        self.app.pop()
        fn()

    def _open(self) -> None:
        from perennia.ui.route_screens import RouteOverview
        self.app.push(RouteOverview(self.app, self.rid))

    def _toggle(self) -> None:
        a = self.app
        row = a.db.route(self.rid)
        if row is None:
            return
        a.db.set_route_active(self.rid, not row["active"])
        a.message(tr("Desativado", "Disabled") if row["active"] else tr("Ativado", "Enabled"))
        self.enter()

    def _delete(self) -> None:
        a = self.app
        row = a.db.route(self.rid)
        a.pop()
        delete_route(a, self.rid, row["name"] if row else "", then=None)

    # ------------------------------------------------------------ eventos

    def event_choices(self) -> list[tuple[str, object]]:
        """(rótulo, ação) — os eventos em configuração deste desporto e «Novo Iron»."""
        a, rid, sport = self.app, self.rid, self.sport
        out: list[tuple[str, object]] = [
            (tr("Novo Iron Challenge com este .gpx", "New Iron Challenge with this .gpx"),
             lambda: self._new_iron())]
        for ch in iron.challenges(a.db, sport):
            if iron.is_ready(ch):
                continue
            label = f"Iron Challenge · {ch['name']}"
            if ch.get("route_id") == rid:
                label += tr(" (já é este)", " (already this one)")
            out.append((label, lambda c=ch: self._to_iron(c)))
        for ev in pg.events(a.db, sport):
            if pg.is_ready(ev):
                continue
            out.append((f"Perennia Games · {ev['name']}", lambda e=ev: self._to_pg(e)))
        return out

    def _event(self) -> None:
        from perennia.ui.pickers import ChoicePopup
        choices = self.event_choices()
        self.app.push(ChoicePopup(self.app, tr("Associar a um evento", "Add to an event"),
                                  [c[0] for c in choices], -1,
                                  lambda k: choices[k][1]()))

    def _new_iron(self) -> None:
        from perennia.ui.iron_screens import IronEditor
        a = self.app
        a.pop()                                   # as ações
        ed = IronEditor(a, self.sport)
        ed.route_id = self.rid
        a.push(ed)

    def _to_iron(self, ch: dict) -> None:
        a = self.app
        if ch.get("route_id") == self.rid:
            a.message(tr("O Iron Challenge já usa este .gpx", "The Iron Challenge already uses "
                         "this .gpx"))
            return

        def go() -> None:
            if iron.set_route(a.db, ch["id"], self.rid):
                a.message(tr("«{n}» passa a usar este .gpx: traça as etapas", "«{n}» now uses "
                             "this .gpx: set the stages", n=ch["name"]))
            else:
                a.message(tr("Já não dá: o evento está Pronto", "Not possible: the event is "
                             "Ready"))
            self.enter()
        if iron.stages(a.db, ch["id"]):
            a.confirm(tr("Trocar o .gpx de «{n}»?", "Change the .gpx of «{n}»?", n=ch["name"]),
                      tr("As etapas traçadas saem; voltas a traçá-las neste .gpx.",
                         "The stages you set go away; you set them again on this .gpx."),
                      go, yes=tr("Trocar", "Change"))
        else:
            go()

    def _to_pg(self, ev: dict) -> None:
        a = self.app
        row = a.db.route(self.rid)
        if row is None:
            return
        if pg.add_challenge(a.db, ev["id"], row["name"], pg.ROUTE, self.rid,
                            float(row["distance_m"])):
            a.message(tr("Juntado a «{e}» como desafio", "Added to «{e}» as a challenge",
                         e=ev["name"]))
        else:
            a.message(tr("Já não dá: o evento está Pronto", "Not possible: the event is Ready"))
        self.enter()


# ============================================================== os editores


class GpxRename(EditPopup):
    def __init__(self, app, rid: str):
        super().__init__(app)
        self.rid = rid
        row = app.db.route(rid)
        self.name_text = row["name"] if row else ""

    def state(self):
        return self.name_text

    def title(self) -> str:
        return tr("O nome do .gpx", "The .gpx name")

    def subtitle(self) -> str:
        return tr("Aparece nas listas, nas sessões e nos eventos",
                  "Shown in lists, sessions and events")

    def rows(self) -> list[Item]:
        return [Item(tr("Nome", "Name"), value=self.name_text + "▏", data="text:name",
                     detail=tr("escreve", "type"))]

    def text_input(self, field: str, text: str) -> None:
        self.name_text = (self.name_text + text)[:80]
        self.enter()

    def text_backspace(self, field: str) -> None:
        self.name_text = self.name_text[:-1]
        self.enter()

    def commit(self) -> bool:
        if not self.name_text.strip():
            self.app.message(tr("Escreve o nome", "Type the name"))
            return False
        self.app.db.rename_route(self.rid, self.name_text)
        return True


class GpxGoalEditor(EditPopup):
    """O objetivo do .gpx num desporto: completar até à data e/ou em X tempo."""

    def __init__(self, app, sport: str, rid: str):
        super().__init__(app)
        self.rid = rid
        self.sport = sport if sport in rg.SPORTS else "cycling"
        self._load()

    def _load(self) -> None:
        g = rg.goal(self.app.db, self.rid, self.sport) or {}
        self.deadline: str | None = g.get("deadline")
        self.target_s: float | None = g.get("target_s")

    def state(self):
        return (self.sport, self.deadline, self.target_s)

    def title(self) -> str:
        row = self.app.db.route(self.rid)
        return tr("Objetivo", "Goal") + (f" · {row['name']}" if row else "")

    def subtitle(self) -> str:
        return tr("Completar o .gpx até uma data, em X tempo, ou os dois",
                  "Finish the .gpx by a date, within X time, or both")

    def times(self) -> list[int]:
        db = self.app.db
        step = int(opt_mod.get(db, "gpx_goal_step_min")) * 60
        top = int(opt_mod.get(db, "gpx_goal_max_h")) * 3600
        out = list(range(step, top + 1, step))
        if self.target_s and int(self.target_s) not in out:
            out = sorted(set(out) | {int(self.target_s)})
        return [0] + out

    def rows(self) -> list[Item]:
        sports = list(rg.SPORTS)
        times = self.times()
        cur_t = int(self.target_s or 0)
        g = rg.goal(self.app.db, self.rid, self.sport)
        rows = [Item(tr("Desporto", "Sport"), value=sp.name(self.sport), data="cyc:sport",
                     detail=tr("cada desporto tem o seu objetivo", "each sport has its own goal"),
                     dropdown=Dropdown([sp.name(s) for s in sports], sports.index(self.sport),
                                       lambda k: self._sport(sports[k]))),
                Item(tr("Até à data", "By the date"),
                     value=self.deadline or tr("sem data", "no date"), data="deadline",
                     detail=tr("Enter abre o calendário · Del tira a data",
                               "Enter opens the calendar · Del clears the date"),
                     action=self._pick_date),
                Item(tr("Em quanto tempo", "Within"),
                     value=hms(cur_t) if cur_t else tr("sem tempo", "no time"),
                     data="cyc:target",
                     detail=tr("o tempo da sessão (em movimento)", "the session time (moving)"),
                     dropdown=Dropdown([hms(v) if v else tr("sem tempo", "no time")
                                        for v in times],
                                       times.index(cur_t) if cur_t in times else 0,
                                       lambda k, ts=times: self._target(ts[k])))]
        if g:
            rows.append(Item(tr("Agora", "Now"), value=status_text(rg.status(self.app.db, g)),
                             enabled=False))
        return rows

    def _sport(self, s: str) -> None:
        self.sport = s
        self._load()
        self._saved_state = self.state()

    def _target(self, v: int) -> None:
        self.target_s = float(v) if v else None

    def _pick_date(self) -> None:
        from perennia.ui.pickers import pick_date

        def chosen(d) -> None:
            self.deadline = str(d)[:10]
            self.enter()
        pick_date(self.app, tr("Completar até", "Finish by"), self.deadline or date.today(),
                  chosen, min_day=date.today())

    def cycle(self, field: str, step: int) -> None:
        if field == "sport":
            sports = list(rg.SPORTS)
            self._sport(sports[(sports.index(self.sport) + step) % len(sports)])
        elif field == "target":
            ts = self.times()
            cur = int(self.target_s or 0)
            i = ts.index(cur) if cur in ts else 0
            self._target(ts[max(0, min(len(ts) - 1, i + step))])

    def on_key(self, symbol: int, modifiers: int) -> bool:
        item = self.list.selected
        if symbol == key.DELETE and item is not None and item.data == "deadline":
            self.deadline = None
            self.enter()
            return True
        return super().on_key(symbol, modifiers)

    def commit(self) -> bool:
        rg.set_goal(self.app.db, self.rid, self.sport, self.deadline, self.target_s)
        return True
