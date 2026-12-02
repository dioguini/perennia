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
from perennia.core import strength_builder as sb
from perennia.core.i18n import tr
from perennia.core.units import hms
from perennia.gfx import theme as _theme
from perennia.gfx.compat import label as make_label
from perennia.ui.sport_screens import LapSessionScreen
from perennia.ui.widgets import (BUTTON_Y, BlockBar, Item, fit_text, item_button_width,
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
MAX_BLOCKS = 40
MAX_TILES = 8
MAX_EX_ROWS = 12
STRIP_H = 50
BTN_ROW = 150               # a linha dos botões (em cima, à direita): h − 150, por baixo do subtítulo
FADED = 85                   # a opacidade dos blocos que não estão a decorrer
DONE = 60

SPORT_OF_KIND = {"treadmill": "running", "bike": "cycling", "rowing": "rowing",
                 "strength": "gym", "cardio": "gym", "rest": "rest"}


def _kmh(v) -> str:
    return f"{v:.1f} km/h".replace(".", ",") if v is not None else "—"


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
        self.info = [make_label("", font_size=15 if k < 2 else 13, bold=k < 2,
                                color=txt if k < 2 else dim, anchor_y="top", batch=b)
                     for k in range(3)]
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
        self.ex_set = make_label("", font_size=30, bold=True, color=_theme.rgba(P.good),
                                 anchor_y="top", batch=b)
        self.ex_reps = make_label("", font_size=20, bold=True, color=_theme.rgba(P.good),
                                  anchor_y="baseline", batch=b)
        self.ex_clock = make_label("", font_size=30, bold=True, color=_theme.rgba(P.good),
                                   anchor_y="baseline", batch=b)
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
                       button=True, action=self._flow_toggle_pause),
                  Item(tr("Terminar", "Finish"), button=True, danger=True,
                       action=self.ask_finish)]
        return items

    def place_session_buttons(self) -> None:
        """Em cima, à direita (a linha por baixo do subtítulo), o Terminar a vermelho — como
        nos outros desportos. Numa janela estreita demais, descem para a barra de baixo."""
        w, h = self.app.window.width, self.app.window.height
        lst = self.list
        btns = [i for i in lst.items if i.button]
        total = sum(item_button_width(i) for i in btns) + 10 * max(0, len(btns) - 1)
        if btns and (w - 24) - total >= 12:       # a linha é só deles: podem ir até à beira
            lst.bar_right, lst.bar_y = w - 24, h - BTN_ROW
            lst.page_x = 12
        else:
            lst.bar_right, lst.bar_y = w - 48, BUTTON_Y
        lst._sync_buttons()

    def _refresh_buttons(self, force: bool = False) -> None:
        items = self.session_buttons() if not self.confirming else []
        key_ = tuple((i.label, i.enabled) for i in items)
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
        top = h - BTN_ROW - 14            # a faixa por baixo da linha dos botões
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
            lab.text = fit_text(lines[k], x1 - x0, lab.font_size, bold=k < 2)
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
        hr = s.hr_bpm
        zone = s.hr_zone
        cells = [(tr("Tempo do bloco", "Block time"), hms(el)),
                 (tr("Falta no bloco", "Block left"), hms(max(0.0, span - el)) if span else "—"),
                 (tr("FC", "HR"), f"{hr}" if hr else "—"),
                 (tr("Zona de FC", "HR zone"), f"Z{zone}" if zone else "—")]
        reading = None
        try:
            reading = self.app.hub.reading()
        except Exception:
            reading = None
        if sport == "running" and cur is not None:
            cells += [(tr("Velocidade", "Speed"), _kmh(cur.speed_kmh)),
                      (tr("Inclinação", "Incline"), f"{cur.incline_pct:.1f} %".replace(".", ",")
                       if cur.incline_pct is not None else "—"),
                      (tr("Distância", "Distance"), f"{cur.distance_km:.2f} km"
                       if cur.distance_km else "—"),
                      (tr("Tempo total", "Total time"), hms(s.t))]
        elif sport == "cycling":
            step = s.current_step()
            pw = getattr(reading, "power_w", None) if reading is not None else None
            cad = getattr(reading, "cadence_rpm", None) if reading is not None else None
            cells += [(tr("Potência", "Power"), f"{pw} W" if pw else "—"),
                      (tr("Alvo", "Target"), f"{step[1]['watts']:.0f} W"
                       if step and step[1].get("watts") else "—"),
                      (tr("Cadência", "Cadence"), f"{cad} rpm" if cad else "—"),
                      (tr("Tempo total", "Total time"), hms(s.t))]
        elif sport == "rowing" and cur is not None:
            from perennia.io.rower import pace_text
            cells += [(tr("Distância", "Distance"), f"{(cur.distance_km or 0) * 1000:.0f} m"),
                      (tr("Ritmo /500 m", "Pace /500 m"), pace_text(cur.pace_s)
                       if cur.pace_s else "—"),
                      (tr("Voga", "Rate"), f"{cur.spm:.0f} spm" if cur.spm else "—"),
                      (tr("Resistência", "Resistance"), str(cur.resistance or "—"))]
        else:
            cells += [(tr("Tempo total", "Total time"), hms(s.t))]
        y = self._tiles(x0, x1, top, cells)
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
            lab.text = fit_text(lines[k], left_w - 10, 12)
            lab.x, lab.y = x0, by - 26 - k * 22
        # a caixa: o que o aparelho deve ter agora → a seguir
        bx = x0 + left_w + 20
        bw = x1 - bx
        bh = min(130.0, max(80.0, by - 80))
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
        self.box_main.text = fit_text(main, bw - 30, 22, bold=True)
        self.box_main.x, self.box_main.y = bx + bw / 2, by - bh / 2 + (6 if note else -4)
        self.box_note.text = fit_text(note, bw - 30, 12)
        self.box_note.x, self.box_note.y = bx + bw / 2, by - bh + 20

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
        self.ex_name.text = fit_text(g.get("name") or "", x1 - x0, 20, bold=True)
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
            unit = (tr("{n} s", "{n} s", n=reps) if g.get("measure") == "time" else
                    tr("{n} repetições", "{n} reps", n=reps)) if reps else \
                tr("repetições à escolha", "reps of your choice")
            load = cur.load_kg if cur is not None else g.get("load_kg")
            self.ex_reps.text = unit + (f" · {load:g} kg" if load else "")
            self.ex_clock.text = hms(el)
        self.ex_set.x, self.ex_set.y = x0, top - 34
        sx = x0 + text_px(self.ex_set.text, 30, bold=True) + 34
        self.ex_reps.x, self.ex_reps.y = sx, top - 34 - 32
        self.ex_clock.x = sx + text_px(self.ex_reps.text, 20, bold=True) + 34
        self.ex_clock.y = top - 34 - 32
        done = s.gym_pos + (0 if not resting else 0)
        names = []
        for q in s.gym_q:
            if q["name"] not in names:
                names.append(q["name"])
        reps_done = sum((lap.reps or 0) for lap in s.laps
                        if lap.kind == "strength" and lap.end_t is not None
                        and lap.start_t >= s._block_t0)
        cells = [(tr("Tempo total", "Total time"), hms(s.t)),
                 (tr("FC", "HR"), f"{s.hr_bpm}" if s.hr_bpm else "—"),
                 (tr("Séries feitas", "Sets done"), f"{done}/{len(s.gym_q)}"),
                 (tr("Exercício", "Exercise"), f"{names.index(g.get('name')) + 1}/{len(names)}"
                  if g.get("name") in names else "—"),
                 (tr("Série / descanso", "Set / rest"), hms(el)),
                 (tr("Repetições", "Reps"), str(reps_done))]
        y = self._tiles(x0, x1, top - 84, cells, cols=3, th=56)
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
        avail = max(1, int((ry - 70) // 26))
        for k, (a, b_, c) in enumerate(self.ex_rows):
            if k < len(rows) and k < avail:
                a.text = fit_text(rows[k][0], (x1 - x0) * 0.4, 13)
                b_.text = fit_text(rows[k][1], (x1 - x0) * 0.4, 11)
                c.text = rows[k][2]
                a.x, b_.x, c.x = x0, x0 + (x1 - x0) * 0.42, x1
                a.y = b_.y = c.y = ry - k * 26
            else:
                a.text = b_.text = c.text = ""

    # ----------------------------------------------------------------- ciclo

    def update(self, dt: float) -> None:
        super().update(dt)
        self.list.y = -3000
        self._refresh_buttons()            # mudou o bloco, o passo ou a pausa: os botões também
        self._place()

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
        self.list.draw()                         # só os botões (as linhas estão fora do ecrã)
        self.draw_finish()


def make(app, mode: str, **kw):
    """O ecrã da sessão por voltas: com um treino de Conditioning, este; senão, o de sempre."""
    if mode == "conditioning" and kw.get("plan"):
        return ConditioningSessionScreen(app, mode, **kw)
    return LapSessionScreen(app, mode, **kw)
