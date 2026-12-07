"""O ecrã da sessão de Conditioning com um treino (ronda 41).

Antes era uma lista de voltas igual para todos os desportos. Agora, como pedido (imagens
conditioning_1 e conditioning_2), o ecrã é o do desporto do bloco em curso:

* **em cima**, a faixa dos blocos do treino, com a cor de cada desporto: o bloco em curso
  **destacado** (cor cheia, contorno e a barra do que já passou), os outros **desvanecidos**
  (os feitos com «✓»);
* por baixo, **Tempo total de treino**, **Bloco N / M · <desporto>** e **Próximo bloco**;
* o corpo, conforme o desporto:
  - **passadeira, ciclismo, remo** — os números do bloco (tempo, o que falta, FC e zona,
    velocidade e inclinação / potência / distância e voga), o **passo** em curso com o alvo, e
    a caixa do aparelho: «8,2 km/h · 0 % → a seguir 9,4 km/h · 0 %» (o passo seguinte do bloco)
    ou, no último passo, o nome do bloco seguinte;
  - **ginásio** — como a sessão de ginásio: o **nome do exercício** por cima, **Série 1/3**,
    as **repetições** e o tempo; os números (séries feitas, exercício, repetições) e a lista
    dos exercícios do bloco (✓ feitos, ▶ o atual). Espaço acaba a série (e começa o
    descanso), outra vez Espaço começa a série seguinte; depois da última, o bloco seguinte;
  - **descanso** — o tempo que falta e o que vem a seguir.

O motor é o mesmo das voltas (perennia.core.laps_session): cada série do ginásio fica
registada como uma volta de força (exercício, repetições, carga), com a FC de toda a sessão.
"""
from __future__ import annotations

import pyglet
import pyglet.shapes
from pyglet.window import key

from perennia.core import conditioning as cnd
from perennia.core.i18n import tr
from perennia.core.units import hms
from perennia.gfx import theme as _theme
from perennia.gfx.compat import label as make_label
from perennia.ui.session_panels import ArrangedPanels
from perennia.ui.sport_screens import LapSessionScreen
from perennia.ui.widgets import (BlockBar, Item, LapPanel, fit_text, item_button_width,
                                 text_px)

# os campos que se escrevem em cada tipo de volta (Tab passa ao seguinte; número + Enter grava)
FIELDS = {"treadmill": (("speed_kmh", "Velocidade (km/h)", "Speed (km/h)"),
                        ("incline_pct", "Inclinação (%)", "Incline (%)"),
                        ("odometer_km", "Total no visor (km)", "Total on the display (km)")),
          "rowing": (("distance_km", "Distância (km)", "Distance (km)"),
                     ("resistance", "Resistência (1–15)", "Resistance (1–15)"),
                     ("spm", "Voga (remadas/min)", "Stroke rate (spm)")),
          "strength": (("reps", "Repetições", "Reps"), ("load_kg", "Carga (kg)", "Load (kg)"),
                       ("rpe", "RPE", "RPE")),
          "bike": (), "rest": (), "cardio": (("distance_km", "Distância (km)", "Distance (km)"),)}
NAME_FS = 20                # o nome do exercício
ROW_FS = 16                 # «SÉRIE 1/3 · 10 repetições · 0:16», todos iguais e menores
INFO_FS = 14                # tempo total · bloco · próximo bloco
FLOOR = 66                  # o corpo não desce abaixo disto (os botões / o rodapé)
BOX_H_NOTE = 98             # a caixa do aparelho: título · valor · a seguir
MAX_BLOCKS = 40
MAX_TILES = 12              # (ronda 44) o remo tem até 12 quadrados por página
MAX_EX_ROWS = 12
STRIP_H = 50
BTN_ROW = 150               # a linha dos botões (em cima, à direita): h − 150, por baixo do subtítulo
FADED = 85                   # a opacidade dos blocos que não estão a decorrer
DONE = 60

SPORT_OF_KIND = {"treadmill": "running", "bike": "cycling", "rowing": "rowing",
                 "strength": "gym", "cardio": "gym", "rest": "rest"}


def _kmh(v) -> str:
    return f"{v:.1f} km/h".replace(".", ",") if v is not None else "—"


def amount_text(n, measure: str | None, rounds: bool = False) -> str:
    """«1 repetição» / «8 repetições», «30 s», «3 rondas» (um complexo): com o singular."""
    if not n:
        return tr("repetições à escolha", "reps of your choice")
    if measure == "time":
        return tr("{n} s", "{n} s", n=n)
    if rounds:
        return tr("{n} ronda", "{n} round", n=n) if n == 1 else \
            tr("{n} rondas", "{n} rounds", n=n)
    return tr("{n} repetição", "{n} rep", n=n) if n == 1 else \
        tr("{n} repetições", "{n} reps", n=n)


def _dist(km) -> str:
    if not km:
        return "—"
    return f"{km:.2f} km".replace(".", ",") if km >= 1 else f"{km * 1000:.0f} m"


# (ronda 43) na Conditioning, a «volta» de um layout é o bloco
BLOCK_LABELS = {"lap": ("Bloco", "Block"), "lap_time": ("Tempo do bloco", "Block time"),
                "lap_dist": ("Distância do bloco", "Block distance"),
                "lap_pace": ("Ritmo do bloco", "Block pace")}


class _Tile:
    def __init__(self, batch):
        P = _theme.P
        self.bg = pyglet.shapes.Rectangle(0, 0, 0, 0, color=P.panel, batch=batch)
        self.cap = make_label("", font_size=9, color=_theme.rgba(P.dim), anchor_y="top",
                              batch=batch)
        self.val = make_label("", font_size=24, bold=True, color=_theme.rgba(P.text),
                              anchor_y="top", batch=batch)

    def set(self, x, y, w, h, cap: str, val: str) -> None:
        self.bg.x, self.bg.y, self.bg.width, self.bg.height = x, y, w, h
        self.bg.opacity = 255
        self.cap.text = fit_text(cap.upper(), w - 20, 9)
        self.cap.x, self.cap.y = x + 12, y + h - 8
        size = 24 if h >= 70 else 18
        self.val.font_size = size
        self.val.text = fit_text(val, w - 20, size, bold=True)
        self.val.x, self.val.y = x + 12, y + h - 26

    def hide(self) -> None:
        self.bg.opacity = 0
        self.bg.width = self.bg.height = 0
        self.cap.text = self.val.text = ""


class _SportPanels(ArrangedPanels):
    """(Ronda 44) A disposição de um desporto (Definições → Ecrã da sessão → Disposição) dentro
    do corpo da sessão de Conditioning: onde ficam os quadrados, o estado, as voltas, o gráfico
    ao vivo e as zonas. Um por desporto: o gráfico continua de um bloco para o outro."""

    def __init__(self, app, sport: str):
        self.app = app
        self.area = (0.0, 0.0, 10.0, 10.0)
        self.arr_load(sport)

    def arr_area(self) -> tuple[float, float, float, float]:
        return self.area


class ConditioningSessionScreen(LapSessionScreen):
    """Ver o módulo."""

    def __init__(self, app, mode: str = "conditioning", **kw):
        super().__init__(app, mode, **kw)
        self.list.y = -3000                    # as linhas não se veem; os botões sim
        P = _theme.P
        b = self.cbatch = pyglet.graphics.Batch()
        txt, dim = _theme.rgba(P.text), _theme.rgba(P.dim)
        self.blocks = [it.get("cond") if isinstance(it.get("cond"), dict)
                       else {"sport": SPORT_OF_KIND.get(it.get("kind"), "gym"),
                             "name": it.get("name") or ""}
                       for it in self.session.plan]
        self.strip_bg = pyglet.shapes.Rectangle(0, 0, 0, 0, color=P.panel2, batch=b)
        self.halo = pyglet.shapes.Rectangle(0, 0, 0, 0, color=P.text, batch=b)
        self.rects = [pyglet.shapes.Rectangle(0, 0, 0, 0, color=P.panel2, batch=b)
                      for _ in range(MAX_BLOCKS)]
        self.prog = pyglet.shapes.Rectangle(0, 0, 0, 0, color=(255, 255, 255), batch=b)
        self.prog.opacity = 90
        self.names = [make_label("", font_size=9, bold=True, color=(255, 255, 255, 255),
                                 anchor_x="center", anchor_y="center", batch=b)
                      for _ in range(MAX_BLOCKS)]
        self.times = [make_label("", font_size=8, color=(255, 255, 255, 255),
                                 anchor_x="center", anchor_y="center", batch=b)
                      for _ in range(MAX_BLOCKS)]
        # (ronda 43) tempo total, bloco e próximo bloco: o mesmo tamanho e a cor do texto
        self.info = [make_label("", font_size=INFO_FS, bold=True, color=txt, anchor_y="top",
                                batch=b) for k in range(3)]
        self.tiles = [_Tile(b) for _ in range(MAX_TILES)]
        # o passo (à esquerda) e a caixa do aparelho (à direita)
        self.step_head = make_label("", font_size=15, bold=True,
                                    color=_theme.rgba(P.accent), anchor_y="top", batch=b)
        self.step_lines = [make_label("", font_size=12, color=txt, anchor_y="top", batch=b)
                           for _ in range(3)]
        self.box = pyglet.shapes.Rectangle(0, 0, 0, 0, color=P.panel, batch=b)
        self.box_edge = pyglet.shapes.Rectangle(0, 0, 0, 3, color=P.accent, batch=b)
        self.box_title = make_label("", font_size=11, bold=True, color=dim, anchor_x="center",
                                    anchor_y="top", batch=b)
        self.box_main = make_label("", font_size=22, bold=True, color=txt, anchor_x="center",
                                   anchor_y="center", batch=b)
        self.box_note = make_label("", font_size=12, color=dim, anchor_x="center",
                                   anchor_y="center", batch=b)
        # o ginásio: o exercício, a série e as repetições; a lista dos exercícios do bloco
        self.ex_name = make_label("", font_size=20, bold=True, color=_theme.rgba(P.good),
                                  anchor_y="top", batch=b)
        # (ronda 43) «SÉRIE 1/3 · 10 repetições · 0:16»: os três com o mesmo tamanho, menor
        # do que o nome do exercício, por cima
        self.ex_set = make_label("", font_size=ROW_FS, bold=True, color=_theme.rgba(P.good),
                                 anchor_y="baseline", batch=b)
        self.ex_reps = make_label("", font_size=ROW_FS, bold=True, color=_theme.rgba(P.good),
                                  anchor_y="baseline", batch=b)
        self.ex_clock = make_label("", font_size=ROW_FS, bold=True, color=_theme.rgba(P.good),
                                   anchor_y="baseline", batch=b)
        self.ex_note = make_label("", font_size=12, color=dim, anchor_y="top", batch=b)
        self.ex_rows = [(make_label("", font_size=13, color=txt, anchor_y="center", batch=b),
                         make_label("", font_size=11, color=dim, anchor_y="center", batch=b),
                         make_label("", font_size=13, color=txt, anchor_x="right",
                                    anchor_y="center", batch=b))
                        for _ in range(MAX_EX_ROWS)]
        # (ronda 42) a barra do tempo do passo (ou do bloco), a encolher até ao fim, como na
        # sessão de corrida e de ciclismo, com o tempo que falta ao lado
        from perennia.core import block_bar as _bb
        self.tbar = BlockBar(batch=b, height=10)
        self.tbar.cfg = _bb.Config.from_db(app.db)
        self.tbar_label = make_label("", font_size=12, bold=True, color=txt, anchor_x="right",
                                     anchor_y="bottom", batch=b)
        # (ronda 44) corrida e remo: a disposição desse desporto (ver _SportPanels)
        self._arrs: dict[str, _SportPanels] = {}
        self._arr_cur: _SportPanels | None = None
        self._laps_rect = None
        self._lap_counts: dict[str, int] = {}
        self._reading = None
        self.laps_panel = LapPanel()
        self._row_page = 0                     # V muda a página dos quadrados do remo
        self._racc = {"t": 0.0, "p_sum": 0.0, "p_max": 0, "spm_sum": 0.0, "best": None,
                      "strokes": 0.0, "kcal": 0.0}
        self._btn_key = None
        self._pager_placed = True            # a linha dos botões usa a margem toda (ver abaixo)
        self.typed = ""                        # o número que se está a escrever
        self.field_i = 0                       # o campo (de FIELDS) onde vai o número
        self._spans_cache: list[float] | None = None
        self._last_sig = None
        self._layout_all()

    # ---------------------------------------------------------------- dados

    def spans(self) -> list[float]:
        if self._spans_cache is None:
            cache: dict = {}
            self._spans_cache = [max(1.0, float(cnd.seconds(self.app.db, b, cache) or 0.0))
                                 for b in self.blocks]
        return self._spans_cache

    def block_index(self) -> int | None:
        """O bloco do plano em curso (None antes do primeiro ou depois do último)."""
        s = self.session
        if s._lap_plan is None and not s.gym_q:
            # retomada (o bloco do plano não se guarda): a volta aberta é do último começado
            return (s.plan_idx - 1) if (s.current is not None and s.plan_idx > 0) else None
        return max(0, s.plan_idx - 1)

    def sport_of(self, i: int | None) -> str:
        if i is None or not (0 <= i < len(self.blocks)):
            return "rest"
        return self.blocks[i].get("sport") or "gym"

    def block_name(self, i: int) -> str:
        b = self.blocks[i]
        name = cnd.sport_name(b.get("sport") or "gym")
        if b.get("name") and b["name"] != name:
            name += f" · {b['name']}"
        return name

    def block_elapsed(self) -> float:
        return max(0.0, self.session.t - self.session._block_t0)

    def plan_steps(self) -> list[dict]:
        lp = self.session._lap_plan or {}
        return [x for x in (lp.get("steps") or []) if x.get("seconds")]

    # -------------------------------------------------------------- medidas

    def _layout_all(self) -> None:
        self.list.y = -3000
        self._place()

    def on_resize(self, w: int, h: int) -> None:
        super().on_resize(w, h)
        self.list.y = -3000
        self._refresh_buttons(force=True)        # (ronda 43) estreita: Pausa/Terminar só ícone
        self._place()

    # ---- (ronda 42) os botões, em cima à direita, como nas sessões dos outros desportos

    def steppers(self) -> list[tuple[str, str, str]]:
        """[(valor, campo, ícone)] dos seletores −/+ da volta em curso: passadeira —
        velocidade e inclinação; remo e ciclismo manual — resistência (nível)."""
        lap = self.session.current
        if lap is None:
            return []
        if lap.kind == "treadmill":
            inc = lap.incline_pct or 0.0
            return [(_kmh(lap.speed_kmh), "speed_kmh", "speed"),
                    (f"{inc:.1f} %".replace(".", ","), "incline_pct", "grade")]
        lp = self.session._lap_plan or {}
        if lap.kind == "rowing" or (lap.kind == "bike" and lp.get("control") != "erg"):
            return [(tr("nível {v}", "level {v}", v=lap.resistance or "—"), "resistance",
                     "zones")]
        return []

    def session_buttons(self) -> list[Item]:
        s = self.session
        items: list[Item] = []
        for text, field, icon in self.steppers():
            items += [Item("−", button=True, action=lambda f=field: self._step(f, -1)),
                      Item(text, button=True, enabled=False, data="value", icon=icon,
                           compact=True),
                      Item("+", button=True, action=lambda f=field: self._step(f, 1))]
        if s.gym_q:
            items.append(Item(tr("Lap", "Lap"), button=True, action=self._lap,
                              data="lap"))
        items += [Item(tr("Saltar bloco", "Skip block"), button=True, action=self._skip_part,
                       enabled=s.can_skip_part(), data="skip_part"),
                  Item(tr("Saltar bloco completo", "Skip whole block"), button=True,
                       action=self._skip_whole, data="skip_whole",
                       enabled=s._lap_plan is not None or bool(s.gym_q)),
                  Item(tr("Retomar", "Resume") if s.paused else tr("Pausa", "Pause"),
                       button=True, action=self._flow_toggle_pause, data="pause"),
                  Item(tr("Terminar", "Finish"), button=True, danger=True,
                       action=self.ask_finish, data="finish")]
        return self._narrow(items)

    def _narrow(self, items: list[Item]) -> list[Item]:
        """(Ronda 43) Numa janela estreita, a linha dos botões continua em cima (nunca por
        cima do corpo da sessão): a Pausa e o Terminar ficam só com o ícone, e o resto encolhe
        (os valores dos seletores nunca)."""
        from perennia.gfx import icons
        w = self.app.window.width
        btns = [i for i in items if i.button]
        total = sum(item_button_width(i) for i in btns) + 10 * max(0, len(btns) - 1)
        if (w - 24) - total >= 12:
            return items
        for it in btns:
            if it.data in ("pause", "finish"):
                it.icon = it.icon or icons.button_icon(it.label)
                it.label = ""
        return items

    def place_session_buttons(self) -> None:
        """Em cima, à direita (a linha por baixo do subtítulo), o Terminar a vermelho — como
        nos outros desportos. (Ronda 43) Numa janela estreita ficam na mesma linha (a Pausa e o
        Terminar só com o ícone, os outros encolhem): nunca descem para cima do corpo."""
        w, h = self.app.window.width, self.app.window.height
        lst = self.list
        # a linha é só deles (podem ir até à beira); se não cabem, encolhem nela
        lst.bar_right, lst.bar_y = w - 24, h - BTN_ROW
        lst.page_x = 12
        lst._sync_buttons()

    def _refresh_buttons(self, force: bool = False) -> None:
        items = self.session_buttons() if not self.confirming else []
        key_ = (tuple((i.label, i.enabled) for i in items), self.app.window.width)
        if key_ == self._btn_key and not force:
            return
        self._btn_key = key_
        self.list.set_items(items, keep_index=False)
        self.place_session_buttons()

    def _step(self, field: str, step: int) -> None:
        self.session.adjust(field, step)
        self._refresh_buttons()
        self._place()

    def _lap(self) -> None:
        self.session.toggle()
        self.enter()

    def _skip_part(self) -> None:
        if self.session.skip_part():
            self.app.message(tr("Parte do bloco saltada", "Part of the block skipped"))
        self.enter()

    def _skip_whole(self) -> None:
        if self.session.skip_whole_block():
            self.app.message(tr("Bloco saltado", "Block skipped"))
        self.enter()

    def enter(self) -> None:
        super().enter()
        self._lay_keys = {}              # voltar das Definições: relê os layouts
        # os botões da sessão (as linhas da lista de voltas não se usam aqui)
        self._refresh_buttons(force=True)
        self.list.y = -3000
        by = cnd.total_by_sport(self.app.db, self.blocks)
        self.chrome.set(tr("Treino de Conditioning", "Conditioning workout"),
                        " · ".join(f"{cnd.sport_name(s_)} {hms(v)}" for s_, v in by.items()),
                        self.footer())
        self._place()

    def footer(self) -> str:
        return tr("Espaço/L seguinte (série, descanso, bloco) · ←/→ e [ ] os seletores · "
                  "S saltar bloco · N saltar bloco completo · P pausa · F10 terminar",
                  "Space/L next (set, rest, block) · ←/→ and [ ] the selectors · S skip "
                  "block · N skip whole block · P pause · F10 finish")

    # ---- escrever os números da volta (velocidade, total no visor, repetições…)

    def fields(self) -> tuple:
        lap = self.session.editable()
        return FIELDS.get(lap.kind, ()) if lap is not None else ()

    def on_text(self, text: str) -> bool:
        if self.confirming or self.pause_popup:
            return True
        chars = "".join(c for c in text if c in "0123456789.,")
        if chars and self.fields():
            self.typed = (self.typed + chars)[:8]
            self._place()
        return True

    def _commit_typed(self) -> bool:
        fs = self.fields()
        if not self.typed or not fs:
            return False
        try:
            value = float(self.typed.replace(",", "."))
        except ValueError:
            value = None
        self.typed = ""
        if value is not None:
            self.session.set_field(fs[self.field_i % len(fs)][0], value)
        self._place()
        return True

    def _place(self) -> None:
        w, h = self.app.window.width, self.app.window.height
        x0, x1 = 48.0, float(w - 48)
        # a faixa por baixo da linha dos botões (sempre em cima: nada se sobrepõe ao corpo)
        top = h - BTN_ROW - 14
        self._strip(x0, x1, top - STRIP_H, STRIP_H)
        y = top - STRIP_H - 14
        i = self.block_index()
        n = len(self.blocks)
        nxt = (i + 1) if i is not None else self.session.plan_idx
        lines = [tr("Tempo total de treino: {t}", "Total workout time: {t}",
                    t=hms(self.session.t)),
                 (tr("Bloco {i} / {n} · {s}", "Block {i} / {n} · {s}", i=i + 1, n=n,
                     s=self.block_name(i)) if i is not None else
                  (tr("Treino concluído", "Workout done") if self.session.plan_idx >= n
                   else tr("A começar…", "Starting…"))),
                 (tr("Próximo bloco: {b} · {t}", "Next block: {b} · {t}",
                     b=self.block_name(nxt), t=hms(self.spans()[nxt])) if nxt < n
                  else tr("Próximo bloco: — (é o último)", "Next block: — (it is the last)"))]
        for k, lab in enumerate(self.info):
            lab.text = fit_text(lines[k], x1 - x0, INFO_FS, bold=True)
            lab.x, lab.y = x0, y - k * 24
        body_top = y - 3 * 24 - 10
        sport = self.sport_of(i)
        cur = self.session.current
        if sport == "gym" and self.session.gym_q:
            self._body_gym(x0, x1, body_top)
        else:
            self._body_endurance(x0, x1, body_top, sport, cur)

    def _strip(self, x0: float, x1: float, y: float, sh: float) -> None:
        spans = self.spans()
        n = min(len(spans), MAX_BLOCKS)
        gap = 3.0
        free = max(1.0, (x1 - x0) - gap * max(0, n - 1))
        total = sum(spans[:n]) or 1.0
        ws = [max(30.0, free * s_ / total) for s_ in spans[:n]]
        k = free / sum(ws) if ws and sum(ws) > free else 1.0
        ws = [v * k for v in ws]
        self.strip_bg.x, self.strip_bg.y = x0 - 4, y - 4
        self.strip_bg.width, self.strip_bg.height = x1 - x0 + 8, sh + 8
        cur = self.block_index()
        x = x0
        self.halo.opacity = 0
        self.prog.width = 0
        for j in range(MAX_BLOCKS):
            r, lab, tl = self.rects[j], self.names[j], self.times[j]
            if j >= n:
                r.width = r.height = 0
                lab.text = tl.text = ""
                continue
            b = self.blocks[j]
            sport = b.get("sport") or "gym"
            col = cnd.block_color(sport)
            r.color = col
            r.x, r.y, r.width, r.height = x, y, ws[j], sh
            done = j < (cur if cur is not None else self.session.plan_idx)
            on = cur == j
            r.opacity = 255 if on else (DONE if done else FADED)
            fg = (30, 30, 34, 255) if sport == "rest" else (255, 255, 255, 255)
            lab.color = tl.color = fg if on else (fg[0], fg[1], fg[2], 170)
            name = ("✓ " if done else "") + cnd.sport_name(sport)
            lab.text = fit_text(name, ws[j] - 6, 9, bold=True)
            tl.text = fit_text(hms(spans[j]), ws[j] - 6, 8)
            lab.x = tl.x = x + ws[j] / 2
            lab.y, tl.y = y + sh / 2 + 8, y + sh / 2 - 8
            if on:                               # o bloco em curso: contorno e o que já passou
                self.halo.x, self.halo.y = x - 3, y - 3
                self.halo.width, self.halo.height = ws[j] + 6, sh + 6
                self.halo.opacity = 255
                frac = min(1.0, self.block_elapsed() / max(1.0, spans[j]))
                self.prog.x, self.prog.y = x, y
                self.prog.width, self.prog.height = ws[j] * frac, 5
            x += ws[j] + gap

    def _tiles(self, x0, x1, top, cells: list[tuple[str, str]], cols: int = 4,
               th: float = 76) -> float:
        gap = 10.0
        cw = (x1 - x0 - gap * (cols - 1)) / cols
        for k, tile in enumerate(self.tiles):
            if k < len(cells):
                r, c = divmod(k, cols)
                tile.set(x0 + c * (cw + gap), top - (r + 1) * th - r * gap, cw, th,
                         *cells[k])
            else:
                tile.hide()
        rows = (len(cells) + cols - 1) // cols
        return top - rows * th - max(0, rows - 1) * gap

    def _hide_gym(self) -> None:
        self.ex_name.text = self.ex_set.text = self.ex_reps.text = self.ex_clock.text = ""
        self.ex_note.text = ""
        for a, b_, c in self.ex_rows:
            a.text = b_.text = c.text = ""

    def _hide_steps(self) -> None:
        self.step_head.text = ""
        for lab in self.step_lines:
            lab.text = ""
        self.box.opacity = self.box_edge.opacity = 0
        self.box.width = self.box_edge.width = 0
        self.box_title.text = self.box_main.text = self.box_note.text = ""

    # ------------------------------------------------- passadeira, ciclismo, remo, descanso

    def _body_endurance(self, x0, x1, top, sport, cur) -> None:
        self._hide_gym()
        s = self.session
        i = self.block_index()
        span = self.spans()[i] if i is not None and i < len(self.spans()) else 0.0
        el = self.block_elapsed() if i is not None else 0.0
        reading = None
        try:
            reading = self.app.hub.reading()
        except Exception:
            reading = None
        self._reading = reading
        # (ronda 44) corrida e remo: o ecrã desse desporto tal e qual está nas Definições —
        # a disposição (quadrados, estado, voltas, gráfico ao vivo, zonas) e as métricas
        if sport in ("running", "rowing") and cur is not None:
            self._body_arranged(x0, x1, top, sport, cur, el, span, i)
            return
        self._arr_off()
        hr = s.hr_bpm
        zone = s.hr_zone
        cells = [(tr("Tempo do bloco", "Block time"), hms(el)),
                 (tr("Falta no bloco", "Block left"), hms(max(0.0, span - el)) if span else "—"),
                 (tr("FC", "HR"), f"{hr}" if hr else "—"),
                 (tr("Zona de FC", "HR zone"), f"Z{zone}" if zone else "—")]
        if sport == "cycling":
            step = s.current_step()
            pw = getattr(reading, "power_w", None) if reading is not None else None
            cad = getattr(reading, "cadence_rpm", None) if reading is not None else None
            cells += [(tr("Potência", "Power"), f"{pw} W" if pw else "—"),
                      (tr("Alvo", "Target"), f"{step[1]['watts']:.0f} W"
                       if step and step[1].get("watts") else "—"),
                      (tr("Cadência", "Cadence"), f"{cad} rpm" if cad else "—"),
                      (tr("Tempo total", "Total time"), hms(s.t))]
        else:
            cells += [(tr("Tempo total", "Total time"), hms(s.t))]
        # quadrados mais baixos quando a janela é baixa: a barra, os passos e a caixa cabem
        # sempre acima dos botões (ou do rodapé)
        rows = -(-len(cells) // 4)
        need = rows * 76 + (rows - 1) * 10 + 48 + BOX_H_NOTE
        y = self._tiles(x0, x1, top, cells, th=76 if top - need >= FLOOR else 56)
        self._status(x0, x1, y, sport, cur, span, el, i, FLOOR)

    # ----------------------------- (ronda 44) a disposição do desporto (Definições)

    def _arr_for(self, sport: str) -> _SportPanels:
        arr = self._arrs.get(sport)
        if arr is None:
            arr = self._arrs[sport] = _SportPanels(self.app, sport)
        return arr

    def _arr_off(self) -> None:
        """Um bloco sem disposição própria (ciclismo, descanso, ginásio): sem os painéis."""
        self._arr_cur = None
        self._laps_rect = None

    def _body_arranged(self, x0, x1, top, sport, cur, el, span, i) -> None:
        from perennia.core import layouts
        arr = self._arr_for(sport)
        area = (float(x0), float(FLOOR), float(x1 - x0), max(40.0, float(top - FLOOR)))
        if area != arr.area or self._arr_cur is not arr:      # só quando muda (não a cada frame)
            arr.area = area
            arr.arr_layout_extras()
            if arr.arr_rect("chart") is not None:
                arr._draw_chart()
            self._laps_rect = None
        self._arr_cur = arr
        vals = (self._run_vals(cur, el) if sport == "running"
                else self._row_vals(cur, el, self._reading))
        cells = self.layout_cells(sport, vals)
        m = arr.arr_rect("metrics")
        if m is not None and cells:
            mx, my, mw, mh = m
            cols, rows = layouts.grid_for(len(cells), sport)
            gap = 10.0
            th = max(56.0, min(116.0, (mh - gap * (rows - 1)) / rows))
            self._tiles(mx, mx + mw, my + mh, cells, cols=cols, th=th)
        else:
            self._tiles(x0, x1, top, [])
        st = arr.arr_rect("status")
        if st is not None:
            sx, sy, sw, sh = st
            self._status(sx, sx + sw, sy + sh, sport, cur, span, el, i, sy)
        else:
            self._hide_steps()
            self.tbar.hide()
            self.tbar_label.text = ""
        lp = arr.arr_rect("laps")
        if lp is not None:
            if lp != self._laps_rect:
                lx, ly, lw, lh = lp
                self.laps_panel.layout(lx, ly + lh, lw, ly)
                self._laps_rect = lp
            self.laps_panel.set(*self._lap_panel_data(sport, cur))
        else:
            self._laps_rect = None

    def _lap_panel_data(self, sport: str, cur) -> tuple:
        """As voltas desse desporto no painel das voltas (como na sessão do desporto)."""
        from perennia.io.rower import pace_text
        s = self.session
        laps = self._sport_laps(cur)
        secs = s.t - cur.start_t
        hrs = [h for h in (cur.hr or []) if h]
        avg_hr = sum(hrs) / len(hrs) if hrs else None
        km = cur.distance_km or 0.0
        if sport == "rowing":
            pace = pace_text(cur.pace_s) if cur.pace_s else "—"
            last = (tr("Voga", "Rate"), f"{cur.spm:.0f} spm" if cur.spm else "—")
        else:
            pace = hms(secs / km) + " /km" if km and secs else "—"
            last = (tr("Velocidade", "Speed"), _kmh(cur.speed_kmh))
        cells = [(tr("Tempo", "Time"), hms(secs)), (tr("Distância", "Distance"), _dist(km)),
                 (tr("Ritmo", "Pace"), pace),
                 (tr("FC média", "Avg HR"), f"{avg_hr:.0f} bpm" if avg_hr else "—"),
                 (tr("FC máxima", "Max HR"), f"{max(hrs)} bpm" if hrs else "—"), last]
        prev = []
        done = [lp for lp in laps if not lp.open]
        for k, x in reversed(list(enumerate(done, 1))):
            d = x.distance_km or 0.0
            if sport == "rowing":
                p = pace_text(x.pace_s) if x.pace_s else ""
            else:
                p = hms(x.seconds / d) + " /km" if d and x.seconds else ""
            bits = [f"{k}.", hms(x.seconds), _dist(d) if d else "", p,
                    f"{x.avg_hr:.0f} bpm" if x.avg_hr else ""]
            prev.append("  ".join(b for b in bits if b))
        return (tr("Volta {n}", "Lap {n}", n=len(done) + 1), cells, prev,
                tr("VOLTAS FEITAS", "LAPS DONE"))

    def _status(self, x0, x1, y, sport, cur, span, el, i, floor) -> None:
        """A barra do tempo, o passo (à esquerda) e a caixa do aparelho (à direita), de `y`
        para baixo, sem descer abaixo de `floor`."""
        s = self.session
        # a barra do tempo: o passo em curso (ou, sem passos, o bloco), a encolher
        steps = self.plan_steps()
        cur_step = s.current_step() if steps else None
        if cur_step is not None and cur_step[1].get("seconds"):
            dur = float(cur_step[1]["seconds"])
            left_s = cur_step[2]
        elif span and i is not None:
            dur, left_s = span, max(0.0, span - el)
        else:
            dur = left_s = 0.0
        if dur > 0:
            self.tbar.place(x0, y - 22, x1 - x0 - 110)
            self.tbar.set(1.0 - left_s / dur, remaining=True)
            self.tbar_label.text = hms(left_s)
            self.tbar_label.x, self.tbar_label.y = x1, y - 24
            y -= 30
        else:
            self.tbar.hide()
            self.tbar_label.text = ""
        n = len(self.blocks)
        nxt_i = (i + 1) if i is not None else s.plan_idx
        nxt_name = self.block_name(nxt_i) if nxt_i < n else tr("fim do treino",
                                                                 "end of the workout")
        left_w = (x1 - x0) * 0.36
        by = y - 18
        if cur_step is not None:
            k, step, left = cur_step
            self.step_head.text = tr("PASSO {a}/{b} · {t}", "STEP {a}/{b} · {t}", a=k + 1,
                                     b=len(steps), t=hms(left))
            nxt_step = steps[k + 1] if k + 1 < len(steps) else None
            lines = [step.get("text") or "",
                     tr("duração {t}", "duration {t}", t=hms(step["seconds"])),
                     (tr("A seguir: {s}", "Next: {s}", s=nxt_step.get("text") or
                         hms(nxt_step["seconds"])) if nxt_step else
                      tr("A seguir: {b}", "Next: {b}", b=nxt_name))]
        elif sport == "rest":
            self.step_head.text = tr("DESCANSO", "REST")
            lines = [tr("Respira, bebe água, prepara o bloco seguinte.",
                        "Breathe, drink water, get the next block ready."),
                     "", tr("A seguir: {b}", "Next: {b}", b=nxt_name)]
            nxt_step = None
        else:
            self.step_head.text = ""
            lines = ["", "", ""]
            nxt_step = None
        self.step_head.x, self.step_head.y = x0, by
        for k, lab in enumerate(self.step_lines):
            ly = by - 26 - k * 22
            lab.text = fit_text(lines[k], left_w - 10, 12) if ly - 16 >= floor else ""
            lab.x, lab.y = x0, ly
        # a caixa: o que o aparelho deve ter agora → a seguir
        bx = x0 + left_w + 20
        bw = x1 - bx
        # (ronda 43) título, valor e «a seguir» empilhados, sem se tocarem; (ronda 44) num
        # painel baixo a caixa encolhe (sem a linha de baixo) e não passa do fundo
        bh = max(56.0, min(float(BOX_H_NOTE), by - floor))
        tall = bh >= 90
        self.box.x, self.box.y, self.box.width, self.box.height = bx, by - bh, bw, bh
        self.box_edge.x, self.box_edge.y, self.box_edge.width = bx, by - 3, bw
        self.box.opacity = self.box_edge.opacity = 255
        self.box_title.text = cnd.sport_name(sport).upper()
        self.box_title.x, self.box_title.y = bx + bw / 2, by - 12
        now_txt = self._now_text(sport, cur, cur_step[1] if cur_step else None)
        if nxt_step is not None:
            nxt_txt = nxt_step.get("text") or hms(nxt_step["seconds"])
            main = tr("{a} → a seguir {b}", "{a} → next {b}", a=now_txt, b=nxt_txt)
            note = ""
            if text_px(main, 22, bold=True) > bw - 30:       # não cabe numa linha: em duas
                main, note = now_txt, tr("→ a seguir: {b}", "→ next: {b}", b=nxt_txt)
        else:
            main = now_txt
            note = tr("A seguir: {b}", "Next: {b}", b=nxt_name)
        size = 22 if tall else 16
        self.box_main.font_size = size
        self.box_main.text = fit_text(main, bw - 30, size, bold=True)
        self.box_main.x = bx + bw / 2
        self.box_main.y = by - 50 if tall else by - 26 - (bh - 26) / 2
        self.box_note.text = fit_text(note, bw - 30, 12) if tall else ""
        self.box_note.x, self.box_note.y = bx + bw / 2, by - 82

    def _now_text(self, sport: str, cur, step: dict | None) -> str:
        if sport == "running" and cur is not None and cur.speed_kmh is not None:
            inc = f"{cur.incline_pct:.1f} %".replace(".", ",") if cur.incline_pct is not None \
                else "0 %"
            return f"{_kmh(cur.speed_kmh)} · {inc}"
        if step is not None and step.get("text"):
            return step["text"]
        if sport == "rest":
            i = self.block_index()
            span = self.spans()[i] if i is not None else 0.0
            return tr("descanso · falta {t}", "rest · {t} left",
                      t=hms(max(0.0, span - self.block_elapsed())))
        return cnd.sport_name(sport)

    # ------------------------------------------------------------------ ginásio

    def _body_gym(self, x0, x1, top) -> None:
        self._hide_steps()
        self.tbar.hide()
        self.tbar_label.text = ""
        s = self.session
        g = s.gym_set or {}
        cur = s.current
        resting = s.gym_rest
        el = (s.t - cur.start_t) if cur is not None else 0.0
        self.ex_name.text = fit_text(g.get("name") or "", x1 - x0, NAME_FS, bold=True)
        self.ex_name.x, self.ex_name.y = x0, top
        if resting:
            prev = s.gym_q[s.gym_pos - 1] if s.gym_pos > 0 else {}
            rest = float(prev.get("rest_s") or 0)
            self.ex_set.text = tr("DESCANSO", "REST")
            self.ex_reps.text = tr("a seguir: série {a}/{b}", "next: set {a}/{b}",
                                   a=g.get("set"), b=g.get("sets"))
            self.ex_clock.text = hms(max(0.0, rest - el)) if rest else hms(el)
        else:
            self.ex_set.text = tr("SÉRIE {a}/{b}", "SET {a}/{b}", a=g.get("set"),
                                  b=g.get("sets"))
            reps = cur.reps if cur is not None and cur.reps is not None else g.get("reps")
            unit = amount_text(reps, g.get("measure"), bool(g.get("rounds")))
            load = cur.load_kg if cur is not None else g.get("load_kg")
            self.ex_reps.text = unit + (f" · {load:g} kg" if load else "")
            self.ex_clock.text = hms(el)
        base = top - NAME_FS - 30                           # a linha por baixo do nome
        self.ex_set.x, self.ex_set.y = x0, base
        sx = x0 + text_px(self.ex_set.text, ROW_FS, bold=True) + 28
        self.ex_reps.x, self.ex_reps.y = sx, base
        self.ex_clock.x = sx + text_px(self.ex_reps.text, ROW_FS, bold=True) + 28
        self.ex_clock.y = base
        # as notas do bloco (do construtor), por baixo
        note = g.get("note") or ""
        self.ex_note.text = fit_text(tr("Notas do bloco: {n}", "Block notes: {n}", n=note),
                                     x1 - x0, 12) if note else ""
        self.ex_note.x, self.ex_note.y = x0, base - 10
        done = s.gym_pos + (0 if not resting else 0)
        names = []
        for q in s.gym_q:
            if q["name"] not in names:
                names.append(q["name"])
        reps_done = sum((lap.reps or 0) for lap in s.laps
                        if lap.kind == "strength" and lap.end_t is not None
                        and lap.start_t >= s._block_t0)
        vals = {"session_time": hms(s.t), "hr": f"{s.hr_bpm}" if s.hr_bpm else "—",
                "hr_zone": f"Z{s.hr_zone}" if s.hr_zone else "—",
                "avg_hr": f"{s.avg_hr:.0f}" if s.avg_hr else "—",
                "sets": f"{done}/{len(s.gym_q)}",
                "exercise": f"{names.index(g.get('name')) + 1}/{len(names)}"
                if g.get("name") in names else "—",
                "phase_time": hms(el), "reps": str(reps_done),
                "volume": f"{self._block_volume():.0f} kg"}
        # (ronda 43) os quadrados são os do layout do ginásio (Definições → Ecrã da sessão)
        cells = self.layout_cells("gym", vals) or [
            (tr("Tempo total", "Total time"), vals["session_time"]), (tr("FC", "HR"), vals["hr"]),
            (tr("Séries feitas", "Sets done"), vals["sets"])]
        y = self._tiles(x0, x1, top - NAME_FS - 30 - (30 if note else 16), cells,
                        cols=min(4, max(1, len(cells))), th=56)
        # a lista dos exercícios do bloco: feitos ✓, o atual ▶
        rows: list[tuple[str, str, str]] = []
        for nm in names:
            qs = [q for q in s.gym_q if q["name"] == nm]
            idx = [k for k, q in enumerate(s.gym_q) if q["name"] == nm]
            n_done = sum(1 for k in idx if k < s.gym_pos)
            mark = "✓ " if n_done == len(qs) else ("▶ " if nm == g.get("name") else "   ")
            q0 = qs[0]
            presc = f"{len(qs)} × {q0.get('reps') or '—'}" + (
                " s" if q0.get("measure") == "time" else "")
            if q0.get("load_kg"):
                presc += f" · {q0['load_kg']:g} kg"
            rows.append((mark + nm, presc, f"{n_done}/{len(qs)}"))
        ry = y - 22
        avail = max(1, int((ry - FLOOR) // 26))
        for k, (a, b_, c) in enumerate(self.ex_rows):
            if k < len(rows) and k < avail:
                a.text = fit_text(rows[k][0], (x1 - x0) * 0.4, 13)
                b_.text = fit_text(rows[k][1], (x1 - x0) * 0.4, 11)
                c.text = rows[k][2]
                a.x, b_.x, c.x = x0, x0 + (x1 - x0) * 0.42, x1
                a.y = b_.y = c.y = ry - k * 26
            else:
                a.text = b_.text = c.text = ""

    def _sport_laps(self, cur, block_only: bool = False) -> list:
        s = self.session
        return [lp for lp in s.laps if lp.kind == cur.kind
                and (not block_only or lp.start_t >= s._block_t0)]

    def _hr_vals(self) -> dict:
        s = self.session
        hrs = [h for h in s._hr_all if h]
        return {"hr": f"{s.hr_bpm}" if s.hr_bpm else "—",
                "hr_zone": f"Z{s.hr_zone}" if s.hr_zone else "—",
                "avg_hr": f"{s.avg_hr:.0f}" if s.avg_hr else "—",
                "max_hr": f"{max(hrs):.0f}" if hrs else "—"}

    def _step_vals(self) -> dict:
        step = self.session.current_step()
        if step is None:
            return {"step_left": "—", "target": "—"}
        _k, st, left = step
        tgt = st.get("text") or "—"
        if st.get("speed_kmh"):
            tgt = _kmh(st["speed_kmh"])
        return {"step_left": hms(left) if left is not None else "—", "target": tgt}

    def _run_vals(self, cur, el: float) -> dict:
        """Os valores das métricas da corrida (o layout da corrida) para o bloco em curso."""
        s = self.session
        laps = self._sport_laps(cur)
        km = sum(lp.distance_km or 0.0 for lp in laps)
        secs = sum(lp.seconds if not lp.open else s.t - lp.start_t for lp in laps)
        bkm = sum(lp.distance_km or 0.0 for lp in self._sport_laps(cur, True))

        def pace(sec, dist):
            return hms(sec / dist) + " /km" if dist and sec else "—"
        v = {"distance": _dist(km), "time": hms(s.t), "avg_pace": pace(secs, km),
             "cur_pace": pace(3600.0, cur.speed_kmh) if cur.speed_kmh else "—",
             "speed": _kmh(cur.speed_kmh),
             "incline": f"{cur.incline_pct:.1f} %".replace(".", ",")
             if cur.incline_pct is not None else "—",
             "lap": f"{_dist(bkm)} · {hms(el)}", "lap_time": hms(el), "lap_dist": _dist(bkm),
             "lap_pace": pace(el, bkm)}
        v.update(self._hr_vals())
        v.update(self._step_vals())
        return v

    def _row_vals(self, cur, el: float, reading) -> dict:
        """Os valores das métricas do remo (o layout do remo) para o bloco em curso."""
        from perennia.io.rower import pace_text
        s = self.session
        laps = self._sport_laps(cur)
        m = sum((lp.distance_km or 0.0) for lp in laps) * 1000
        bm = sum((lp.distance_km or 0.0) for lp in self._sport_laps(cur, True)) * 1000
        pw = getattr(reading, "power_w", None) if reading is not None else None
        h = self._hr_vals()
        v = {"pace": pace_text(cur.pace_s) if cur.pace_s else "—",
             "spm": f"{cur.spm:.0f}" if cur.spm else "—",
             "power": f"{pw} W" if pw else "—", "distance": f"{m:.0f} m",
             "time": hms(s.t), "resistance": str(cur.resistance or "—"),
             "hr": h["hr"], "avg_hr": h["avg_hr"], "max_hr": h["max_hr"], "zone": h["hr_zone"],
             "lap": f"{bm:.0f} m · {hms(el)}", "lap_time": hms(el), "lap_dist": f"{bm:.0f} m",
             "lap_pace": pace_text(el / bm * 500) if bm and el else "—"}
        # (ronda 44) as outras métricas do layout do remo, das amostras deste remo
        acc = self._racc
        rt = acc["t"]
        secs = sum(lp.seconds if not lp.open else s.t - lp.start_t for lp in laps)
        avg_pace = secs / m * 500 if m > 5 and secs else None
        avg_w = acc["p_sum"] / rt if rt and acc["p_sum"] else None
        body = getattr(s.athlete, "weight_kg", None)
        ftp = self.__dict__.get("_row_ftp")
        if ftp is None:                          # lido uma vez (não a cada desenho)
            from perennia.core import rowing as rw
            ftp = self._row_ftp = rw.row_ftp(self.app.db)

        def kmh(pace):
            return _kmh(500.0 / pace * 3.6) if pace else "—"
        done = [lp for lp in laps if not lp.open and lp.pace_s]
        v.update({
            "avg_pace": pace_text(avg_pace) if avg_pace else "—",
            "best_pace": pace_text(acc["best"]) if acc["best"] else "—",
            "avg_spm": f"{acc['spm_sum'] / rt:.1f}" if rt and acc["spm_sum"] else "—",
            "avg_power": f"{avg_w:.0f} W" if avg_w else "—",
            "max_power": f"{acc['p_max']:.0f} W" if acc["p_max"] else "—",
            "pct_ftp": f"{pw / ftp * 100:.0f} %" if pw and ftp else "—",
            "wkg": f"{pw / body:.2f}" if pw and body else "—",
            "jps": f"{pw * 60.0 / cur.spm:.0f} J" if pw and cur.spm else "—",
            "strokes": f"{acc['strokes']:.0f}",
            "speed": kmh(cur.pace_s), "avg_speed": kmh(avg_pace), "max_speed": kmh(acc["best"]),
            "dps": f"{m / acc['strokes']:.1f} m" if acc["strokes"] > 5 and m else "—",
            "kcal": f"{acc['kcal']:.0f}",
            "kcal_h": f"{4 * pw * 0.8604 + 300:.0f}" if pw else "—",
            "last_lap_pace": pace_text(done[-1].pace_s) if done else "—",
            "projected": hms(avg_pace * 4) if avg_pace else "—"})
        v.update(self._step_vals())
        return v

    def _block_volume(self) -> float:
        from perennia.core import strength as st_
        s = self.session
        body = getattr(s.athlete, "weight_kg", None) or 0.0
        return sum(st_.set_volume(lap.load_kg, lap.reps or 0, lap.bodyweight, body, lap.measure)
                   for lap in s.laps if lap.kind == "strength" and lap.end_t is not None
                   and lap.start_t >= s._block_t0)

    def layout_cells(self, sport: str, vals: dict) -> list[tuple[str, str]]:
        """(Ronda 43) Os quadrados do bloco pelo layout desse desporto (Definições → Ecrã da
        sessão): a mesma escolha e a mesma ordem que na sessão do desporto. Só as métricas que
        a sessão de Conditioning sabe; no máximo `MAX_TILES`."""
        from perennia.core import layouts
        cache = self.__dict__.setdefault("_lay_keys", {})
        keys = cache.get(sport)
        if keys is None:                 # lido uma vez por sessão (não a cada desenho)
            try:
                keys = [k for k in layouts.keys(self.app.db, sport) if k]
            except Exception:
                keys = []
            cache[sport] = keys
        if sport == "rowing" and keys:          # (ronda 44) as páginas do remo (V muda)
            sizes = layouts.page_sizes("rowing", len(keys))
            pg = self._row_page % len(sizes)
            a = sum(sizes[:pg])
            keys = keys[a:a + sizes[pg]]
        out = []
        for k in keys[:MAX_TILES]:      # (ronda 44) todas, pela ordem do layout («—» sem dado)
            cap = tr(*BLOCK_LABELS[k]) if k in BLOCK_LABELS else layouts.label(sport, k)
            out.append((cap, vals.get(k, "—")))
        return out

    # ----------------------------------------------------------------- ciclo

    def update(self, dt: float) -> None:
        super().update(dt)
        self.list.y = -3000
        self._refresh_buttons()            # mudou o bloco, o passo ou a pausa: os botões também
        self._place()
        self._sample(dt)

    def _sample(self, dt: float) -> None:
        """(Ronda 44) O gráfico ao vivo, as zonas e as médias do remo, como na sessão do
        desporto: uma amostra por segundo, só com a sessão a andar."""
        import time as _time
        from types import SimpleNamespace
        s, arr, cur = self.session, self._arr_cur, self.session.current
        if arr is None or cur is None or not s.started or s.paused:
            return
        sport = arr.ARR_SPORT
        n = len([lp for lp in s.laps if lp.kind == cur.kind])
        if self._lap_counts.get(sport, n) != n:      # uma volta nova: um traço no gráfico
            arr.arr_lap_mark()
            self.laps_panel.pulse(_time.monotonic())
        self._lap_counts[sport] = n
        rd = self._reading
        pw = getattr(rd, "power_w", None) if rd is not None else None
        if sport == "rowing":
            a = self._racc
            a["t"] += dt
            if pw:
                a["p_sum"] += pw * dt
                a["p_max"] = max(a["p_max"], pw)
            if cur.spm:
                a["spm_sum"] += cur.spm * dt
                a["strokes"] += cur.spm * dt / 60.0
            if cur.pace_s:
                a["best"] = min(a["best"] or cur.pace_s, cur.pace_s)
            a["kcal"] += (4 * (pw or 0) * 0.8604 + 300) * dt / 3600.0
            src = SimpleNamespace(power_w=pw, pace_s=cur.pace_s, spm=cur.spm,
                                  hr_bpm=s.hr_bpm, resistance=cur.resistance)
        else:
            src = SimpleNamespace(hr_bpm=s.hr_bpm, speed_kmh=cur.speed_kmh,
                                  incline_pct=cur.incline_pct)
        arr.arr_sample(dt, src, s.hr_zone_s)
        self.laps_panel.update(_time.monotonic())

    def on_key(self, symbol: int, modifiers: int) -> bool:
        if self.confirming or self.pause_popup:
            return super().on_key(symbol, modifiers)
        if symbol in (key.ENTER, key.RETURN) and self._commit_typed():
            return True
        if symbol == key.BACKSPACE and self.typed:
            self.typed = self.typed[:-1]
            self._place()
            return True
        if symbol == key.TAB and self.fields():
            self.typed = ""
            self.field_i = (self.field_i + (-1 if modifiers & key.MOD_SHIFT else 1)) % \
                len(self.fields())
            self._place()
            return True
        if symbol in (key.SPACE, key.L, key.N, key.S):
            self.typed = ""                      # mudou de volta: o campo volta ao primeiro
            self.field_i = 0
        if symbol == key.S and self._field("text:") is None:
            self._skip_part()                    # «Saltar bloco»: a parte seguinte do bloco
            return True
        if symbol == key.N:
            self._skip_whole()                   # «Saltar bloco completo»
            return True
        if symbol == key.V and self.sport_of(self.block_index()) == "rowing":
            self._row_page += 1                  # (ronda 44) a página seguinte, como no remo
            self._place()
            return True
        s = self.session
        lap = s.editable()
        if lap is not None and symbol in (key.LEFT, key.RIGHT, key.BRACKETLEFT,
                                          key.BRACKETRIGHT):
            step = 1 if symbol in (key.RIGHT, key.BRACKETRIGHT) else -1
            big = bool(modifiers & key.MOD_SHIFT)
            arrows = symbol in (key.LEFT, key.RIGHT)
            field = {"strength": "reps" if arrows else "load_kg",
                     "treadmill": "speed_kmh" if arrows else "incline_pct",
                     "rowing": "resistance" if arrows else None}.get(lap.kind)
            if field:
                s.adjust(field, step, big)
                self._place()
                return True
        return super().on_key(symbol, modifiers)

    def _update_countdown(self) -> None:
        """Os bips dos últimos segundos de um bloco com tempo continuam; o número grande ao
        centro não (a faixa e «Falta no bloco» já o mostram). No ginásio, série a série, não
        há contagem: o bloco acaba quando acabam as séries."""
        from perennia.ui.session_flow import drive_cues
        if self.session.gym_q:
            drive_cues(self, None, "work", 0.0, None)
            self._cue_n = None
        else:
            super()._update_countdown()
        if self.notice.visible:
            self.notice.hide()
            self._notice_kind = None

    def draw(self) -> None:
        self.chrome.set_footer_limit(self.list.buttons_left)
        self.chrome.draw()
        self.cbatch.draw()
        if self._arr_cur is not None:            # (ronda 44) voltas, gráfico ao vivo, zonas
            if self._laps_rect is not None:
                self.laps_panel.draw()
            self._arr_cur.arr_draw()
        self.list.draw()                         # só os botões (as linhas estão fora do ecrã)
        self.draw_finish()


def make(app, mode: str, **kw):
    """O ecrã da sessão por voltas: com um treino de Conditioning, este; senão, o de sempre."""
    if mode == "conditioning" and kw.get("plan"):
        return ConditioningSessionScreen(app, mode, **kw)
    return LapSessionScreen(app, mode, **kw)
