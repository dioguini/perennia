"""O menu **Rotas** do ecrã inicial (ronda 46): os .gpx e os segmentos, num só sítio.

Separadores: **Rotas (.gpx)** · **Segmentos** (todos) · **Perennia** · **Strava** ·
**Biblioteca** (do Strava). Os quatro dos segmentos são os do antigo menu Segmentos
(`segment_screens.SegmentsScreen`, de que este ecrã é filho).

No separador **Rotas (.gpx)**:

* A lista: os .gpx (também os desativados, marcados), com «+ Carregar .gpx» e «+ Segmento»
  (no .gpx escolhido) em cima, à direita.
* Ao lado, o .gpx escolhido: o perfil de altimetria, o traçado no mapa, quantas vezes foi
  completado e a última, os melhores tempos (ciclismo e corrida), os objetivos e os eventos
  onde está.
* Enter abre as ações (`GpxActions`): começar no ciclismo ou na corrida, mudar o nome, o
  objetivo (completar até à data X e/ou em X tempo, por desporto), associar a um evento em
  configuração (Iron Challenge ou Perennia Games), criar um segmento, converter para um
  treino manual (pela inclinação máxima da passadeira ou pelos níveis do rolo), abrir a rota,
  desativar/ativar e apagar.

Um .gpx desativado não aparece para escolher (sessões, eventos, conversor); continua aqui.
As etapas dos eventos (rotas cortadas de um .gpx) não são .gpx teus: não aparecem.
Um .gpx carregado em qualquer sítio (aqui, na preparação da sessão, ou arrastado para a
janela) fica logo nesta lista.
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
from perennia.ui.route_screens import delete_route, route_bands
from perennia.ui.segment_screens import SegmentsScreen
from perennia.ui.sport_screens import EditPopup
from perennia.ui.widgets import DIM, PANEL, TEXT, Dropdown, Item, _line, fit_text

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


def events_of(db, rid: str, sport: str | None = None) -> list[str]:
    """Os eventos (Iron Challenge, Perennia Games) que usam este .gpx (num desporto ou nos
    dois que andam em rotas)."""
    out = []
    for s in ((sport,) if sport else rg.SPORTS):
        for ch in iron.challenges(db, s):
            if ch.get("route_id") == rid:
                out.append(f"Iron · {ch['name']}")
        for ev in pg.events(db, s):
            if any(c["kind"] == pg.ROUTE and c.get("ref_id") == rid
                   for c in pg.challenges(db, ev["id"])):
                out.append(f"Perennia Games · {ev['name']}")
    return out


def new_segment(app, rid: str) -> None:
    from perennia.ui.segment_screens import SegmentEditor
    app.push(SegmentEditor(app, None, route_id=rid))


def start_free(app, sport: str, rid: str) -> None:
    from perennia.ui.session_setup import SessionSetup
    # (ronda 50) começar a partir de uma rota: a rota fica fixa na preparação
    app.push(SessionSetup(app, sport, kind="free", route_id=rid, locked_route=True))


def manual_limit(app, sport: str) -> str:
    from perennia.core import workout_meta as wm
    lim = wm.device_limits(app.db)
    if sport == "running":
        return tr("passadeira até {g:g} % de inclinação", "treadmill up to {g:g} % incline",
                  g=lim["treadmill_max_incline"])
    return tr("rolo com {n} níveis", "trainer with {n} levels", n=lim["trainer_levels"])


def convert_to_manual(app, sport: str, rid: str) -> None:
    """(Ronda 50) O GPX Conversor sobre este .gpx: sai uma rota «GPX - MANUAL CONVERTED» com
    a posição do aparelho (nível do rolo / inclinação da passadeira) em cada troço."""
    from perennia.ui.gpx_convert_screens import GpxConverter
    conv = GpxConverter(app, None, sport=sport)
    conv.set_route(rid)
    app.push(conv)


# ================================================================== o menu Rotas


class RoutesScreen(SegmentsScreen):
    """O menu Rotas: os .gpx (o primeiro separador) e os segmentos (os outros)."""

    TAB_KEYS = ("routes", "all", "perennia", "strava", "library")

    def __init__(self, app, tab: str = "routes"):
        super().__init__(app)
        self.info = [make_label("", font_size=12, color=TEXT, anchor_y="top", batch=self.batch)
                     for _ in range(INFO_LINES)]
        self.map_bg = pyglet.shapes.Rectangle(0, 0, 1, 1, color=PANEL, batch=self.batch)
        self.map_note = make_label("", font_size=11, color=DIM, anchor_x="center",
                                   anchor_y="center", batch=self.batch)
        self.map_lines: list = []
        self._last_rid: str | None = None
        if tab in self.TAB_KEYS and tab != "routes":
            self.tab = self.TAB_KEYS.index(tab)
            if self.tabs is not None:
                self.tabs.select(self.tab)

    def tab_labels(self) -> list[str]:
        return [tr("Rotas (.gpx)", "Routes (.gpx)"), tr("Segmentos", "Segments"), "Perennia",
                "Strava", tr("Biblioteca", "Library")]

    @property
    def view(self) -> str:
        return self.TAB_KEYS[self.tab % len(self.TAB_KEYS)]

    def screen_title(self) -> str:
        return tr("Rotas", "Routes")

    def _list_width(self, w: int) -> int:
        pct = float(opt_mod.get(self.app.db, "gpx_list_pct")) / 100.0
        return int((w - 96) * pct)

    def on_tab(self) -> None:
        super().on_tab()
        self._clear_map()

    # ---------------------------------------------------------------- linhas

    def selected_rid(self, remembered: bool = False) -> str | None:
        """O .gpx da linha escolhida. `remembered`: num botão de cima («+ Segmento»), o último
        .gpx que esteve escolhido (o teclado passa pelos botões ao subir na lista)."""
        if self.view != "routes":
            return None
        item = self.list.selected
        d = item.data if item is not None else None
        if isinstance(d, str) and d not in ("load", "segment"):
            self._last_rid = d
            return d
        if remembered and self._last_rid and self.app.db.route(self._last_rid) is not None:
            return self._last_rid
        return None

    def enter(self) -> None:
        self.list.detail_below = True if self.view == "routes" else None
        if self.view != "routes":
            super().enter()
            return
        a = self.app
        rows = a.db.routes(everything=True)
        items = [Item(tr("+ Carregar .gpx", "+ Load .gpx"), top=True, data="load",
                      detail=tr("os .gpx que estão em data/in/gpx (ou arrasta um .gpx para a "
                                "janela)", "the .gpx files in data/in/gpx (or drag a .gpx onto "
                                "the window)"), action=self._load),
                 Item(tr("+ Segmento", "+ Segment"), top=True, data="segment",
                      action=self._segment)]
        for row in rows:
            s = rg.summary(a.db, row["id"])
            bits = [f"↑ {row['ascent_m']:.0f} m",
                    tr("completado {n}×", "completed {n}×", n=s["count"]) if s["count"]
                    else tr("nunca completado", "never completed")]
            for g in rg.goals(a.db, row["id"]):
                bits.append(tr("objetivo ({s}): {st}", "goal ({s}): {st}",
                               s=sp.name(g["sport"]).lower(),
                               st=status_text(rg.status(a.db, g))))
            if not row["active"]:
                bits.insert(0, tr("desativado", "disabled"))
            items.append(Item(("★ " if row["favorite"] else "") + row["name"],
                              value=km_text(a, row["distance_m"]), detail=" · ".join(bits),
                              action=lambda r=row["id"]: a.push(GpxActions(a, r)),
                              data=row["id"]))
        if not rows:
            items.append(Item(tr("Ainda não tens rotas", "No routes yet"),
                              detail=tr("«+ Carregar .gpx» (em cima, à direita)",
                                        "«+ Load .gpx» (top right)"), enabled=False))
        n = len(rows)
        off = sum(1 for r in rows if not r["active"])
        sub = (tr("1 rota", "1 route") if n == 1 else tr("{n} rotas", "{n} routes", n=n))
        if off:
            sub += tr(" · {k} desativadas", " · {k} disabled", k=off) if off > 1 else \
                tr(" · 1 desativada", " · 1 disabled")
        sub += tr(" · para o ciclismo e a corrida · Enter: ações",
                  " · for cycling and running · Enter: actions")
        self.chrome.set(self.screen_title(), sub, self.footer())
        self.list.set_items(items, keep_index=True)
        self._shown = ()

    def footer(self) -> str:
        if self.view != "routes":
            return super().footer()
        return tr("Tab separador · ↑↓ mover · Enter ações · F favorita · Del apagar · Esc voltar",
                  "Tab next tab · ↑↓ move · Enter actions · F favourite · Del delete · Esc back")

    # ---------------------------------------------------------------- ações

    def _load(self) -> None:
        from perennia.ui.session_setup import GpxPickerPopup
        self.app.push(GpxPickerPopup(self.app, self.on_gpx_imported))

    def on_gpx_imported(self, rid: str | None) -> None:
        """Um .gpx novo (do seletor ou arrastado para a janela): aparece já escolhido."""
        if self.view != "routes":
            self.set_tab(0)
        self.enter()
        if rid:
            self.list.select_data(rid)

    def _segment(self) -> None:
        rid = self.selected_rid(remembered=True)
        if rid is None:
            self.app.message(tr("Escolhe primeiro uma rota na lista", "Pick a route first"))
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
        if self.view != "routes":
            self._clear_map()
            super()._side()
            return
        rid = self.selected_rid()
        key_ = ("routes", rid, id(self.list.items))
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
                       empty=tr("Escolhe uma rota para ver o perfil",
                                "Pick a route to see its profile"))
        my = top - 30 - ch - 16 - mh
        self._map(rid, x, my, cw, mh)
        lines = self.info_lines(row) if row is not None else []
        for k, lab in enumerate(self.info):
            lab.text = fit_text(lines[k], cw, 12) if k < len(lines) else ""
            lab.x, lab.y = x, my - 12 - k * 22

    def info_lines(self, row) -> list[str]:
        a, rid = self.app, row["id"]
        s = rg.summary(a.db, rid)
        lines = [tr("Completada {n}× · última vez {d}", "Completed {n}× · last {d}",
                    n=s["count"], d=s["last"]) if s["count"]
                 else tr("Ainda não completada", "Not completed yet")]
        if s["best"]:
            lines.append(tr("Melhor: ", "Best: ") + " · ".join(
                f"{sp.name(k)} {hms(v)}" for k, v in sorted(s["best"].items())))
        for g in rg.goals(a.db, rid):
            lines.append(tr("Objetivo ({s}): {g} · {st}", "Goal ({s}): {g} · {st}",
                            s=sp.name(g["sport"]), g=goal_text(g),
                            st=status_text(rg.status(a.db, g))))
        evs = events_of(a.db, rid)
        if evs:
            lines.append(tr("Eventos: ", "Events: ") + " · ".join(evs))
        lines.append(f"{km_text(a, row['distance_m'])} · ↑ {row['ascent_m']:.0f} m · "
                     + tr("inclinação máx. {g:.1f} %", "max grade {g:.1f} %",
                          g=row["max_grade_pct"] or 0))
        if not row["active"]:
            lines.append(tr("Desativada: não aparece para escolher (Enter → Ativar)",
                            "Disabled: not offered to pick (Enter → Enable)"))
        return lines[:INFO_LINES]

    def _clear_map(self) -> None:
        for ln in getattr(self, "map_lines", []):
            try:
                ln.delete()
            except Exception:
                pass
        self.map_lines = []
        if hasattr(self, "map_bg"):
            self.map_bg.width = self.map_bg.height = 0
            self.map_note.text = ""

    def _map(self, rid: str | None, x: float, y: float, w: float, h: float) -> None:
        """O traçado do .gpx, à escala (o norte para cima), com o início e o fim."""
        self._clear_map()
        self.map_bg.x, self.map_bg.y, self.map_bg.width, self.map_bg.height = x, y, w, h
        self.map_note.x, self.map_note.y = x + w / 2, y + h / 2
        pts = self.app.db.route_xy(rid, int(opt_mod.get(self.app.db, "gpx_map_points"))) \
            if rid else []
        if len(pts) < 2:
            self.map_note.text = tr("sem traçado", "no trace") if rid else ""
            return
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


# ================================================================ as ações


class GpxActions(PopupMixin, Screen):
    """As ações de um .gpx (Enter numa rota do menu Rotas)."""

    W, H = 760, 640

    def __init__(self, app, rid: str):
        super().__init__(app)
        self.rid = rid
        self._init_popup()

    def enter(self) -> None:
        a = self.app
        row = a.db.route(self.rid)
        if row is None:
            a.pop()
            return
        active = bool(row["active"])
        goals = rg.goals(a.db, self.rid)
        off = tr("ativa-a primeiro", "enable it first")
        items = [Item(tr("▶ Começar no ciclismo", "▶ Start cycling"), data="start_cycling",
                      enabled=active, detail=tr("uma sessão livre nesta rota",
                                                "a free session on this route")
                      if active else off,
                      action=lambda: self._go(lambda: start_free(a, "cycling", self.rid))),
                 Item(tr("▶ Começar na corrida", "▶ Start running"), data="start_running",
                      enabled=active, detail=tr("passadeira com o declive da rota",
                                                "treadmill with the route's gradient")
                      if active else off,
                      action=lambda: self._go(lambda: start_free(a, "running", self.rid))),
                 Item(tr("Mudar o nome", "Rename"), value=row["name"], data="rename",
                      action=lambda: self._go(lambda: a.push(GpxRename(a, self.rid)))),
                 Item(tr("Objetivo", "Goal"),
                      value=" · ".join(f"{sp.name(g['sport'])}: {goal_text(g)}"
                                       for g in goals) or "—", data="goal",
                      detail="" if goals else tr("data e/ou tempo", "date and/or time"),
                      action=lambda: self._go(lambda: a.push(GpxGoalEditor(
                          a, goals[0]["sport"] if goals else "cycling", self.rid)))),
                 Item(tr("Associar a um evento", "Add to an event"), data="event",
                      enabled=active,
                      detail=tr("um evento em configuração", "an event being set up"),
                      action=self._event),
                 Item(tr("Criar um segmento", "Create a segment"), data="segment",
                      action=lambda: self._go(lambda: new_segment(a, self.rid))),
                 Item(tr("Converter para modo manual", "Convert to manual mode"),
                      data="convert",
                      detail=tr("uma rota «GPX - MANUAL CONVERTED»: as posições da passadeira "
                                "ou do rolo", "a «GPX - MANUAL CONVERTED» route: the treadmill "
                                "or trainer settings"),
                      action=self._convert),
                 Item(tr("Explorar: mapa, 3D e altimetria", "Explore: map, 3D and profile"),
                      data="viewer", detail=tr("como no VeloViewer: arrasta no perfil para "
                                               "cortar um troço", "like VeloViewer: drag on "
                                               "the profile to cut a section"),
                      action=lambda: self._go(lambda: self._viewer())),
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
                        f"{row['ascent_m']:.0f} m"
                        + ("" if active else " · " + tr("desativada", "disabled")), "")
        self.list.set_items(items, keep_index=True)

    def _go(self, fn) -> None:
        self.app.pop()
        fn()

    def _open(self) -> None:
        from perennia.ui.route_screens import RouteOverview
        self.app.push(RouteOverview(self.app, self.rid))

    def _viewer(self) -> None:
        from perennia.ui.segment_view_screens import open_viewer
        open_viewer(self.app, "route", self.rid)

    def _toggle(self) -> None:
        a = self.app
        row = a.db.route(self.rid)
        if row is None:
            return
        a.db.set_route_active(self.rid, not row["active"])
        a.message(tr("Desativada", "Disabled") if row["active"] else tr("Ativada", "Enabled"))
        self.enter()

    def _delete(self) -> None:
        a = self.app
        row = a.db.route(self.rid)
        a.pop()
        delete_route(a, self.rid, row["name"] if row else "", then=None)

    def _convert(self) -> None:
        from perennia.ui.pickers import ChoicePopup
        a = self.app
        sports = list(rg.SPORTS)

        def pick(k: int) -> None:
            a.pop()                               # as ações
            convert_to_manual(a, sports[k], self.rid)
        a.push(ChoicePopup(a, tr("Converter para modo manual", "Convert to manual mode"),
                           [f"{sp.name(s)} · {manual_limit(a, s)}" for s in sports], -1,
                           pick))

    # ------------------------------------------------------------ eventos

    def event_choices(self) -> list[tuple[str, object]]:
        """(rótulo, ação) — os eventos em configuração (ciclismo e corrida) e «Novo Iron»."""
        a, rid = self.app, self.rid
        out: list[tuple[str, object]] = []
        for s in rg.SPORTS:
            out.append((tr("Novo Iron Challenge de {s} com esta rota",
                           "New {s} Iron Challenge with this route", s=sp.name(s).lower()),
                        lambda s=s: self._new_iron(s)))
        for s in rg.SPORTS:
            for ch in iron.challenges(a.db, s):
                if iron.is_ready(ch):
                    continue
                label = f"Iron Challenge · {ch['name']} ({sp.name(s).lower()})"
                if ch.get("route_id") == rid:
                    label += tr(" — já é esta", " — already this one")
                out.append((label, lambda c=ch: self._to_iron(c)))
            for ev in pg.events(a.db, s):
                if pg.is_ready(ev):
                    continue
                out.append((f"Perennia Games · {ev['name']} ({sp.name(s).lower()})",
                            lambda e=ev: self._to_pg(e)))
        return out

    def _event(self) -> None:
        from perennia.ui.pickers import ChoicePopup
        choices = self.event_choices()
        self.app.push(ChoicePopup(self.app, tr("Associar a um evento", "Add to an event"),
                                  [c[0] for c in choices], -1,
                                  lambda k: choices[k][1]()))

    def _new_iron(self, sport: str) -> None:
        from perennia.ui.iron_screens import IronEditor
        a = self.app
        a.pop()                                   # as ações
        ed = IronEditor(a, sport)
        ed.route_id = self.rid
        a.push(ed)

    def _to_iron(self, ch: dict) -> None:
        a = self.app
        if ch.get("route_id") == self.rid:
            a.message(tr("O Iron Challenge já usa esta rota", "The Iron Challenge already uses "
                         "this route"))
            return

        def go() -> None:
            if iron.set_route(a.db, ch["id"], self.rid):
                a.message(tr("«{n}» passa a usar esta rota: traça as etapas", "«{n}» now uses "
                             "this route: set the stages", n=ch["name"]))
            else:
                a.message(tr("Já não dá: o evento está Pronto", "Not possible: the event is "
                             "Ready"))
            self.enter()
        if iron.stages(a.db, ch["id"]):
            a.confirm(tr("Trocar a rota de «{n}»?", "Change the route of «{n}»?", n=ch["name"]),
                      tr("As etapas traçadas saem; voltas a traçá-las nesta rota.",
                         "The stages you set go away; you set them again on this route."),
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
            a.message(tr("Juntada a «{e}» como desafio", "Added to «{e}» as a challenge",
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
        return tr("O nome da rota", "The route name")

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
    """O objetivo da rota num desporto: completá-la até à data e/ou em X tempo."""
    W = 1000                               # a ajuda do rodapé cabe ao lado dos três botões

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
        return tr("Completar a rota até uma data, em X tempo, ou os dois",
                  "Finish the route by a date, within X time, or both")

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
