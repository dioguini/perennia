"""Ecrãs da força, dos construtores de treino, das estatísticas gerais e da
recuperação de sessões interrompidas.

Ficam num módulo à parte para o `app.py` não crescer sem fim. Importam os
blocos de base do `app.py`; este importa-os só quando é preciso.
"""
from __future__ import annotations

import time
from pathlib import Path

import pyglet
from pyglet.window import key

from perennia.core import stats
from perennia.core import strength as st
from perennia.core import workout_export as wx
from perennia.core import workouts
from perennia.gfx.compat import scale_factor
from perennia.core.i18n import t, tr
from perennia.core.units import hms, km, parse_number, zone_text
from perennia.gfx.compat import label as make_label
from perennia.ui.app import (DeviceScreen, RideScreen, Screen, StatsScreen, SummaryScreen,
                         WorkoutRouteChoice)
from perennia.gfx import theme as _theme
from perennia.ui.brief import GymBrief
from perennia.ui.session_flow import FinishFlow
from perennia.ui.session_panels import ArrangedPanels
from perennia.ui.widgets import ACCENT, BAD, DIM, GOOD, PANEL, TEXT, Item, text_px

NUM_CHARS = "0123456789.,"


def _kg(v: float | None) -> str:
    if v is None:
        return "—"
    return f"{v:g} kg" if abs(v - round(v, 1)) < 1e-9 else f"{v:.2f} kg"


def _rpe(v: float | None) -> str:
    return "—" if v is None else f"{v:g}"


def _amount(reps: int, measure: str) -> str:
    return f"{reps} s" if measure == "time" else f"{reps}"


# =========================================================== ecrã de edição


class EditScreen(Screen):
    """Lista com linhas de números e de escolhas.

    - «num:campo»: ←/→ mudam o valor (Shift: passo maior); escrever números
      substitui-o; Backspace apaga o que se escreveu.
    - «cyc:campo»: uma lista pendente («▾»): Enter ou um clique abrem a lista com pesquisa;
      ←/→ passam à opção seguinte. Para listas compridas, o ecrã pode definir
      `choice_options(campo) -> (opções, atual)` e `choice_pick(campo, índice)`.
    - «text:campo»: texto livre (como no resto da aplicação).
    """

    def __init__(self, app):
        super().__init__(app)
        self._buf = ""
        self._buf_index = -1
        self.list.cyc_dropdown = True            # as linhas «cyc:» mostram «▾» e abrem a lista

    # para redefinir
    def num_adjust(self, field: str, steps: int, big: bool) -> None: ...
    def num_set(self, field: str, value: float | None) -> None: ...
    def cycle(self, field: str, step: int) -> None: ...

    def _field(self, prefix: str) -> str | None:
        item = self.list.selected
        if item is not None and isinstance(item.data, str) and item.data.startswith(prefix):
            return item.data[len(prefix):]
        return None

    def refresh(self) -> None:
        self.enter()

    def on_key(self, symbol: int, modifiers: int) -> bool:
        if self._buf_index != self.list.index:
            self._buf, self._buf_index = "", self.list.index
        num = self._field("num:")
        cyc = self._field("cyc:")
        big = bool(modifiers & key.MOD_SHIFT)
        if num is not None:
            if symbol in (key.LEFT, key.RIGHT):
                self._buf = ""
                self.num_adjust(num, 1 if symbol == key.RIGHT else -1, big)
                self.refresh()
                return True
            if symbol == key.BACKSPACE:
                self._buf = self._buf[:-1]
                self.num_set(num, parse_number(self._buf) if self._buf else None)
                self.refresh()
                return True
        # as escolhas mudam-se só com as setas (Enter não muda valores)
        if cyc is not None and symbol in (key.LEFT, key.RIGHT):
            self.cycle(cyc, -1 if symbol == key.LEFT else 1)
            self.refresh()
            return True
        if cyc is not None and symbol in (key.ENTER, key.RETURN, key.SPACE) and \
                (self.list.selected is None or self.list.selected.action is None):
            self.row_activate(self.list.selected)       # a lista pendente (ou o calendário)
            return True
        return super().on_key(symbol, modifiers)

    def row_activate(self, item) -> bool:
        """Enter ou clique numa linha «cyc:»: o calendário (datas) ou a lista com pesquisa."""
        if item is not None and item.dropdown is not None:
            return self.open_dropdown(item)
        cyc = item.data[4:] if item is not None and isinstance(item.data, str) and \
            item.data.startswith("cyc:") else None
        if cyc is None:
            return False
        if cyc in self.DATE_FIELDS:
            self.open_date(cyc)
            return True
        from perennia.ui.pickers import open_choices
        return open_choices(self, item, lambda s=1, f=cyc: self.cycle(f, s))

    # ------------------------------------------------------------- datas
    #
    # As linhas de data (`cyc:date`, `cyc:day`…) abrem o calendário com Enter;
    # ←/→ continuam a mudar um dia. Um editor pode ter `date_get`/`date_set`
    # próprios; por omissão lê-se o valor da linha e anda-se dia a dia.

    DATE_FIELDS = ("date", "day", "done_on", "deadline", "purchase_date", "start", "end")

    def date_get(self, field: str) -> str | None:
        from perennia.ui.pickers import _value_of
        return _value_of(self, "cyc:" + field)

    def date_set(self, field: str, iso: str) -> None:
        from perennia.ui.pickers import parse_date
        cur = parse_date(self.date_get(field) or "")
        want = parse_date(iso)
        if cur is None or want is None:
            return
        n = (want - cur).days
        for _ in range(min(abs(n), 20000)):
            self.cycle(field, 1 if n > 0 else -1)
        self.refresh()

    def open_date(self, field: str) -> None:
        from perennia.ui.pickers import pick_date
        item = self.list.selected
        pick_date(self.app, item.label if item else tr("Data", "Date"), self.date_get(field),
                  lambda iso, f=field: self.date_set(f, iso))

    def on_text(self, text: str) -> bool:
        num = self._field("num:")
        if num is None:
            return super().on_text(text)
        if self._buf_index != self.list.index:
            self._buf, self._buf_index = "", self.list.index
        chars = "".join(c for c in text if c in NUM_CHARS)
        if chars:
            self._buf += chars
            self.num_set(num, parse_number(self._buf))
            self.refresh()
        return True


# ====================================================== edição numa janela


from perennia.ui.app import PopupMixin, SnapshotUnsaved  # noqa: E402


class EditPopup(PopupMixin, EditScreen):
    """Criar ou editar alguma coisa (um artigo, um exercício, um desafio…)
    numa janela por cima da lista.

    Em baixo, à direita: **Cancelar** · **Guardar** (fica na janela; só ativo
    quando alguma coisa mudou) · **Guardar e sair**. Cancelar, Esc ou clicar
    fora com alterações por guardar perguntam: Sair sem guardar · Cancelar ·
    Sair e guardar.

    Para redefinir: `rows()` (as linhas a editar), `state()` (o que conta como
    alteração), `commit()` (grava; devolve False se faltar alguma coisa) e,
    se quiser, `title()` / `subtitle()`."""

    W = 860
    MIN_H, MAX_H = 300, 680

    def __init__(self, app):
        super().__init__(app)
        self.back_button = None
        self._init_popup()
        self._saved_state = None

    # para redefinir
    def rows(self) -> list[Item]:
        return []

    def state(self):
        return repr(getattr(self, "v", None))

    def commit(self) -> bool:
        return True

    def title(self) -> str:
        return ""

    def subtitle(self) -> str:
        return ""

    def saved_message(self) -> str:
        return tr("Guardado", "Saved")

    # -------------------------------------------------------------- estado

    @property
    def dirty(self) -> bool:
        if self._saved_state is None:
            return False
        return self.state() != self._saved_state

    def has_unsaved(self) -> bool:
        return self.dirty

    def buttons(self) -> list[Item]:
        return [Item(tr("Cancelar", "Cancel"), action=self.cancel, button=True),
                Item(tr("Guardar", "Save"), action=self.save, button=True,
                     enabled=self.dirty),
                Item(tr("Guardar e sair", "Save and close"), action=self.save_exit,
                     button=True, primary=True)]

    def enter(self) -> None:
        if self._saved_state is None:
            self._saved_state = self.state()
        rows = self.rows()
        # a janela cresce com as linhas (sem passar do ecrã)
        h = max(self.MIN_H, min(self.MAX_H, 92 + 96 + len(rows) * 38))
        self.set_popup_size(self.W, h)
        self.chrome.set(self.title(), self.subtitle(),
                        tr("↑↓ linha · ←/→ mudar · Esc cancelar",
                           "↑↓ row · ←/→ change · Esc cancel"))
        self.list.set_items(rows + self.buttons(), keep_index=True)

    # -------------------------------------------------------------- ações

    def save(self) -> bool:
        if not self.commit():
            return False
        self._saved_state = self.state()
        self.app.message(self.saved_message())
        if self.app.current is self:
            self.enter()
        return True

    def save_exit(self) -> None:
        if self.commit():
            self._saved_state = self.state()
            self.app.message(self.saved_message())
            self.close()

    def close(self) -> None:
        if self in self.app.stack:
            while self.app.current is not self:
                self.app.pop(force=True)
            self.app.pop(force=True)

    def cancel(self) -> None:
        if self.dirty:
            self.app.ask_unsaved(self)
        else:
            self.close()

    def on_save(self) -> bool:
        self.save()
        return True

    def close_outside(self) -> None:
        self.cancel()

    def on_key(self, symbol: int, modifiers: int) -> bool:
        if symbol == key.ESCAPE and self._field("text:") is None:
            self.cancel()
            return True
        if symbol == key.ESCAPE:
            self.cancel()
            return True
        return super().on_key(symbol, modifiers)


class LiveEditPopup(PopupMixin, EditScreen):
    """Editar, numa janela, uma parte de um treino que se está a construir (um
    passo, um exercício do plano). As mudanças veem-se logo no treino; em
    baixo, à direita: Cancelar (repõe o que estava) e Guardar e sair.
    Cancelar ou Esc com alterações perguntam primeiro."""

    W, H = 860, 600

    def __init__(self, app):
        super().__init__(app)
        self.back_button = None
        self._init_popup()
        self._snap = None

    # para redefinir: o objeto editado (no editor de cima) e como repô-lo
    def live_get(self):
        return None

    def live_set(self, value) -> None: ...

    def _start_live(self) -> None:
        import copy
        self._snap = copy.deepcopy(self.live_get())
        self._parent_dirty = getattr(self._parent(), "dirty", None)

    def _parent(self):
        return getattr(self, "editor", None) or getattr(self, "ed", None)

    def has_unsaved(self) -> bool:
        cur = self.live_get()
        return self._snap is not None and cur is not None and repr(cur) != repr(self._snap)

    def discard(self) -> None:
        import copy
        if self._snap is not None and self.live_get() is not None:
            self.live_set(copy.deepcopy(self._snap))
            par = self._parent()
            if par is not None and self._parent_dirty is not None and \
                    hasattr(par, "dirty") and not isinstance(type(par).__dict__.get("dirty"),
                                                             property):
                par.dirty = self._parent_dirty

    def on_save(self) -> bool:
        import copy
        self._snap = copy.deepcopy(self.live_get())
        return True

    def accept(self) -> None:
        self.on_save()
        self.app.pop(force=True)

    def cancel(self) -> None:
        if self.has_unsaved():
            self.app.ask_unsaved(self)
        else:
            self.app.pop(force=True)

    def close_outside(self) -> None:
        self.cancel()

    def live_buttons(self, extra: list[Item] | None = None) -> list[Item]:
        return list(extra or []) + [
            Item(tr("Cancelar", "Cancel"), action=self.cancel, button=True),
            Item(tr("Guardar e sair", "Save and close"), action=self.accept, button=True,
                 primary=True)]

    def fit_rows(self, n: int) -> None:
        self.set_popup_size(self.W, max(300, min(680, 92 + 96 + n * 38)))

    def on_key(self, symbol: int, modifiers: int) -> bool:
        if symbol == key.ESCAPE:
            self.cancel()
            return True
        return super().on_key(symbol, modifiers)


# ================================================================ força


def _gym_hub():
    from perennia.ui.gym_screens import GymHub
    return GymHub


class StrengthMenu(Screen):
    """Menu da força: treinar (a partir de um plano), construtor, histórico
    e estatísticas."""

    def enter(self) -> None:
        a = self.app
        from perennia.ui.workout_translator_screens import translator_item
        self.chrome.set(t("home.strength"), self._hr_status(), self.footer())
        self.list.set_items([
            Item(t("str.train"), detail=t("str.train_detail"),
                 action=lambda: a.push(StrengthWorkoutPicker(a))),
            Item(t("laps.mode.free"), detail=t("laps.free_detail"),
                 action=lambda: a.push(LapSessionScreen(a, "free"))),
            Item(t("laps.mode.conditioning"), detail=t("laps.cond_detail"),
                 action=lambda: a.push(LapSessionScreen(a, "conditioning"))),
            Item(t("menu.builder"), detail=t("str.builder_detail"),
                 action=lambda: a.push(StrengthBuilder(a))),
            translator_item(a, "strength", top=False),
            Item(t("str.history"), action=lambda: a.push(StrengthHistory(a))),
            Item(t("menu.statistics"), action=lambda: a.push(StrengthStatsScreen(a))),
            Item(t("menu.devices"), detail=t("str.hr_hint"),
                 action=lambda: a.push(DeviceScreen(a))),
        ], keep_index=True)

    def _hr_status(self) -> str:
        hub = self.app.hub
        try:
            hr = hub.reading().hr_bpm
            src = hub.source_of("hr")
        except Exception:
            hr, src = None, None
        if hr:
            return t("str.hr_on", bpm=hr, src=src or "—")
        return t("str.hr_off")

    def update(self, dt: float) -> None:
        self.app.hub.tick(dt)
        self._t = getattr(self, "_t", 0.0) + dt
        if self._t >= 1.0:
            self._t = 0.0
            self.chrome.subtitle.text = self._hr_status()


class StrengthWorkoutPicker(Screen):
    """Escolher o plano. Só se treina a partir de um plano lido antes."""

    def enter(self) -> None:
        a = self.app
        items = []
        secs = st.plan_seconds_all(a.db)                # uma consulta para todos (ronda 40)
        for w in st.workouts(a.db):
            last = f" · {t('str.last')} {w['last_done'][:10]}" if w.get("last_done") else ""
            items.append(Item(w["name"], value=st.duration_text(secs.get(w["id"], 0)),
                              detail=f"{w['n_items']} {t('str.exercises')} · "
                                     f"{w['n_sets']} {t('str.sets').lower()}{last}",
                              action=lambda wid=w["id"]: a.push(StrengthPreview(a, wid))))
        if not items:
            items = [Item(t("str.no_workouts"), enabled=False),
                     Item(t("menu.builder"), action=lambda: a.push(StrengthBuilder(a)))]
        self.chrome.set(t("str.train"), t("str.pick"), self.footer())
        self.list.set_items(items, keep_index=True)


class StrengthPreview(GymBrief):
    """O plano antes de começar: objetivo e exercícios com o alvo de cada um
    (cartão em perennia.ui.brief)."""

    def start(self) -> None:
        """«Configurar sessão de treino»: a janela com os aparelhos (e o auto lap bloqueado)."""
        from perennia.ui.gym_screens import GymSessionSetup
        self.app.push(GymSessionSetup(self.app, self.wid))

    def edit(self) -> None:
        """«Editar»: abre o treino no construtor por blocos do ginásio."""
        from perennia.ui.strength_builder_screens import StrengthBuilder
        self.app.push(StrengthBuilder(self.app, "strength", self.wid))

    @property
    def workout_id(self):                  # compatibilidade
        return self.wid


class StrengthSessionScreen(FinishFlow, ArrangedPanels, EditScreen):
    """A sessão de força, como as dos outros desportos (os mesmos botões em baixo, à
    direita, o mesmo diálogo de terminar e a mesma janela de etiquetas).

    À esquerda, o treino numa lista só: cada exercício com as séries, as repetições e a carga
    à frente e, a seguir, o **descanso** (com o tempo na coluna das repetições). Enter começa (ou
    termina) a série desse exercício. ←/→ mudam as repetições do exercício em curso e `[` `]` a
    carga. À direita, o painel com a série, o descanso, a FC e as séries já feitas."""
    KEY_SCOPE = "gym"

    AGENT = False
    IN_SESSION = True
    SET_LINES = 3

    def __init__(self, app, workout_id: str | None = None, resume: dict | None = None,
                 free: bool = False, challenge: str | None = None):
        super().__init__(app)
        self.chrome.title.font_size = 18
        a = app
        athlete = a.db.athlete()
        wid = workout_id or (resume or {}).get("config", {}).get("workout_id")
        self.session = st.StrengthSession(a.db, athlete, wid, sensors=a.hub,
                                          out_dir=_session_dir(a, "gym"), resume=resume,
                                          free=free, challenge=challenge)
        self.start_countdown(resume)
        self.init_finish()                    # o diálogo de terminar, como no ciclismo
        self._plan_asked = False
        self._here = None
        self._sig = None
        self.batch = pyglet.graphics.Batch()
        b = self.batch
        self.panel = pyglet.shapes.Rectangle(0, 0, 10, 10, color=PANEL, batch=b)   # estado
        self.panel_m = pyglet.shapes.Rectangle(0, 0, 10, 10, color=PANEL, batch=b)  # métricas
        self.panel_s = pyglet.shapes.Rectangle(0, 0, 10, 10, color=PANEL, batch=b)  # séries
        # (ronda 41) como na imagem «sessao_treino_gym»: o nome do exercício por cima e, na
        # linha de baixo, «SÉRIE 1/3», as repetições e o tempo
        self.name_label = make_label("", font_size=18, bold=True, color=GOOD, anchor_y="top",
                                     batch=b)
        self.phase_label = make_label("", font_size=28, bold=True, color=ACCENT,
                                      anchor_y="baseline", batch=b)
        self.target_label = make_label("", font_size=18, bold=True, color=GOOD,
                                       anchor_y="baseline", batch=b)
        self.hr_label = make_label("", font_size=34, bold=True, color=TEXT, anchor_y="top",
                                   batch=b)
        self.hr_zone_label = make_label("", font_size=13, color=DIM, anchor_y="top", batch=b)
        self.hr_segs = [pyglet.shapes.Rectangle(0, 0, 1, 10, color=(80, 80, 80), batch=b)
                        for _ in range(5)]
        self.hr_marker = pyglet.shapes.Rectangle(0, 0, 3, 18, color=TEXT[:3], batch=b)
        self.session_label = make_label("", font_size=13, color=DIM, anchor_y="top", batch=b)
        # os quadrados escolhidos no editor do ecrã (Definições → Desportos → Ginásio):
        # o número é o das métricas escolhidas, em filas de 4
        from perennia.core import layouts
        self.tile_keys = layouts.keys(app.db, "gym")
        self.tiles = [(pyglet.shapes.Rectangle(0, 0, 10, 10, color=_theme.P.panel2, batch=b),
                       make_label("", font_size=9, color=DIM, anchor_y="top", batch=b),
                       make_label("", font_size=20, bold=True, color=TEXT, anchor_y="top",
                                  batch=b)) for _ in range(max(1, len(self.tile_keys)))]
        self.sets_title = make_label("", font_size=13, bold=True, color=TEXT, anchor_y="top",
                                     batch=b)
        self.set_lines = [make_label("", font_size=13, color=TEXT, anchor_y="top", batch=b)
                          for _ in range(self.SET_LINES)]
        self.next_label = make_label("", font_size=13, color=DIM, anchor_y="top", batch=b,
                                     multiline=True, width=400)
        # o tempo da série (ou do descanso) logo a seguir às repetições
        self.time_label = make_label("", font_size=28, bold=True, color=GOOD,
                                     anchor_y="baseline", batch=b)
        from perennia.core import block_bar as _bb
        from perennia.ui.widgets import BlockBar
        self.block_bar = BlockBar(batch=b, height=7)       # só nas séries e descansos por tempo
        self.block_cfg = _bb.Config.from_db(app.db)
        self.list.max_columns = 1
        self.arr_load("gym")                  # Definições → Ginásio → Disposição dos painéis
        # Sem relógio no topo. A contagem decrescente da série (por tempo) e do descanso vai para a
        # métrica «Série / descanso»; se ela não estiver no ecrã, abre-se este aviso ao centro.
        from perennia.ui.widgets import CenterNotice
        self.notice = CenterNotice(app.window)
        self._cue_n: int | None = None
        self._notice_kind = None
        self._layout_panel()
        if resume is None and not self.counting:      # sem contagem (0 s): começa já
            self._auto_start()

    # --------------------------------------------------- começar sozinho

    def _auto_start(self) -> None:
        """Como nas outras sessões: passados os 15 s (ou sem contagem) a sessão **começa**, com
        o 1.º exercício; daí em diante o botão é só o «Lap»."""
        if not self.session.started:
            self.session.start_set()

    def countdown_done(self) -> None:
        self._auto_start()
        self.enter()

    # ------------------------------------------------------------ medidas

    def _list_width(self, w: int) -> int:
        return w - 96

    def _layout_panel(self) -> None:
        """Os quatro painéis, onde Definições → Ginásio → Disposição dos painéis os pôs: o
        estado da série (fase, alvo e tempo), os quadrados de métricas com as zonas de FC, as
        séries do exercício com o que vem a seguir, e o treino em lista."""
        from perennia.core import layouts
        OFFX = -4000
        cols, rows = layouts.grid_for(len(self.tiles), "gym")
        st, me, se, li = (self.arr_rect(k) for k in ("status", "metrics", "sets", "list"))
        # ---- estado
        for r in (self.panel,):
            r.x = r.y = OFFX if st is None else 0
        if st is not None:
            x, y, w, h = st
            self.panel.x, self.panel.y, self.panel.width, self.panel.height = x, y, w, h
            top = y + h
            # as letras pela altura do painel (a disposição é tua: pode ser baixo)
            self._name_fs = max(11, min(20, int(h * 0.2)))
            self._big_fs = max(16, min(30, int(h * 0.36)))
            self._mid_fs = max(12, min(18, int(h * 0.22)))
            self.name_label.font_size = self._name_fs
            self.phase_label.font_size = self.time_label.font_size = self._big_fs
            self.target_label.font_size = self._mid_fs
            self.name_label.x, self.name_label.y = x + 20, top - 6
            self.phase_label.x = x + 20
            self.phase_label.y = y + 18                      # por cima da barra do bloco
            self.target_label.y = self.time_label.y = self.phase_label.y
            self.block_bar.place(x + 20, y + 8, w - 40)
        else:
            self.phase_label.x = self.target_label.x = self.name_label.x = OFFX
            self.block_bar.place(OFFX, OFFX, 10)
        # FC e zona passaram para os quadrados; as etiquetas antigas ficam fora do ecrã
        self.hr_label.x, self.hr_label.y = OFFX, OFFX
        self.hr_zone_label.anchor_x = "right"
        self.hr_zone_label.x, self.hr_zone_label.y = OFFX, OFFX
        # ---- métricas (quadrados, zonas de FC e a linha da sessão)
        if me is not None:
            x, y, w, h = me
            self.panel_m.x, self.panel_m.y, self.panel_m.width, self.panel_m.height = x, y, w, h
            top = y + h
            th = max(30.0, min(54.0, (h - 56) / rows - 8))
            tw = (w - 40 - (cols - 1) * 8) / cols
            for i, (bg, cap, val) in enumerate(self.tiles):
                r, c = divmod(i, cols)
                tx = x + 20 + c * (tw + 8)
                ty = top - 10 - th - r * (th + 8)
                bg.x, bg.y, bg.width, bg.height = tx, ty, tw, th
                cap.x, cap.y = tx + 8, ty + th - 4
                val.x, val.y = tx + 8, ty + th - 18
            bottom = top - 10 - rows * (th + 8)
            seg_w = (w - 40) / 5
            for i, r_ in enumerate(self.hr_segs):
                r_.x, r_.y, r_.width, r_.height = x + 20 + i * seg_w, bottom - 4, seg_w - 2, 10
            self.hr_marker.y = bottom - 8
            self.session_label.x, self.session_label.y = x + 20, bottom - 22
        else:
            self.panel_m.x = OFFX
            for bg, cap, val in self.tiles:
                bg.x = cap.x = val.x = OFFX
            for r_ in self.hr_segs:
                r_.x = OFFX
            self.hr_marker.x = OFFX
            self.session_label.x = OFFX
        # ---- séries do exercício e o que vem a seguir
        if se is not None:
            x, y, w, h = se
            self.panel_s.x, self.panel_s.y, self.panel_s.width, self.panel_s.height = x, y, w, h
            top = y + h
            self.sets_title.x, self.sets_title.y = x + 20, top - 8
            for i, lab in enumerate(self.set_lines):
                ly = top - 34 - i * 22
                lab.x, lab.y = (x + 20, ly) if ly > y + 6 else (OFFX, ly)
            self.next_label.x = x + int(w * 0.5)
            self.next_label.y = top - 8
            self.next_label.width = max(200, int(w * 0.5) - 20)
        else:
            self.panel_s.x = OFFX
            self.sets_title.x = self.next_label.x = OFFX
            for lab in self.set_lines:
                lab.x = OFFX
        # ---- o treino em lista
        if li is not None:
            x, y, w, h = li
            self.list.x, self.list.y = x, y + h
            self.list.width = w
            self.list.set_visible_rows(max(2, int(h // 38)))
        else:
            self.list.x = OFFX
        self.notice.layout()
        self._layout_finish()

    def on_resize(self, w: int, h: int) -> None:
        super().on_resize(w, h)
        self._layout_panel()

    # ------------------------------------------------------------- linhas

    def _action_label(self) -> str:
        s = self.session
        if s.phase == st.WORK:
            return t("str.end_set", n=s.set_no)
        if s.phase == st.DONE or (s.phase == st.REST and s.all_done):
            return t("str.all_done")
        n = s.set_no if s.remaining(s.item_idx) > 0 else 1
        if s.phase == st.REST:
            nxt = s.item_idx
            return t("str.next_set", n=s.done_sets(nxt) + 1, name=s.items[nxt].name)
        return t("str.start_set", n=n)

    def _short_action(self) -> str:
        """Um só botão para avançar: **Lap** termina a série (ou o exercício) e passa ao descanso,
        e do descanso passa à série seguinte. O ícone diz o resto."""
        return "Lap"

    def _shown(self) -> int:
        """No descanso mostra-se o exercício que acabou de ser feito (é a série
        dele que os campos corrigem); fora dele, o que vem a seguir."""
        s = self.session
        return s.sets[-1].item_idx if s.editing_last else s.item_idx

    def _cols_of(self, i: int, shown: int) -> tuple[str, str]:
        """Repetições e carga que aparecem à frente de cada exercício: os da série em curso (os
        campos), os da última série feita, ou o que o plano pede."""
        s = self.session
        ex = s.items[i]
        if i == shown:
            reps, load = s.field_value("reps"), s.field_value("load_kg")
        else:
            mine = [x for x in s.sets if x.item_idx == i]
            if mine:
                reps, load = mine[-1].reps, mine[-1].load_kg
            elif s.free:
                reps, load = None, None
            else:
                reps, load = ex.reps, ex.load_kg
        return (_amount(reps, ex.measure) if reps else "—", _kg(load) if load else "—")

    def _field(self, prefix: str) -> str | None:
        """As repetições do exercício em curso mudam-se na própria linha dele (←/→ ou escrever o
        número) e a carga com `[` e `]`: já não há linhas à parte para os campos."""
        if prefix == "num:":
            item = self.list.selected
            if item is not None and item.data == ("ex", self._shown()):
                return "reps"
            return None
        return super()._field(prefix)

    def _exercise_rows(self) -> list[Item]:
        """O treino todo em lista, para só o seguir. Cada exercício com as repetições e a carga
        **à frente**, o alvo e as séries feitas; o exercício em curso traz por baixo os campos
        da série; e a seguir a cada um o **descanso**."""
        s = self.session
        shown = self._shown()
        resting = s.phase == st.REST and bool(s.sets)
        rest_of = s.sets[-1].item_idx if resting else None
        rows = [Item(tr("Treino", "Workout"), header=True, value=tr("Séries", "Sets"),
                     cols=(tr("Repetições", "Reps"), tr("Carga", "Load")))]
        for i, ex in enumerate(s.items):
            done, planned = s.done_sets(i), s.planned_sets(i)
            lab = (s.labels[i] + " · ") if getattr(s, "labels", None) else ""
            value = f"{done}/{planned}" if not s.free else (f"×{done}" if done else "")
            if i in s.skipped:
                mark, value = "– ", tr("saltado", "skipped")
            elif i == shown and not resting:
                mark = "▶ "
            elif s.remaining(i) == 0:
                mark = "✓ "
            else:
                mark = "   "
            comps = s.complex_now(i) if ex.exercise_id in s.complex_text else None
            base = "" if s.free else self._target_text(ex)
            rows.append(Item(f"{mark}{lab}{ex.name}", value=value,
                             detail=(base + " · " if base and comps else base) + (comps or ""),
                             cols=self._cols_of(i, shown),
                             action=lambda k=i: self._start_exercise(k), data=("ex", i)))
            if i in s.skipped or (s.free and rest_of != i):
                continue
            if not ex.rest_s and not s.free:
                continue
            last = i == len(s.items) - 1
            detail = (tr("entre as séries", "between sets") if last else
                      tr("entre as séries e até ao exercício seguinte",
                         "between sets and until the next exercise"))
            # o tempo do descanso vai na coluna das repetições (a que o resto da linha usa)
            if rest_of == i:
                if s.free:
                    rows.append(Item("▶ " + tr("Descanso", "Rest"),
                                     cols=("+" + hms(max(0.0, s.t - s.sets[-1].end_t)), ""),
                                     detail=tr("Lap para o exercício seguinte",
                                               "Lap for the next exercise"),
                                     action=self._action, data=("rest", i)))
                    continue
                left = s.rest_until - s.t
                rows.append(Item("▶ " + tr("Descanso", "Rest"),
                                 cols=(f"+{hms(-left)}" if left < 0 else hms(left), ""),
                                 detail=detail, action=self._action, data=("rest", i)))
            else:
                rows.append(Item("      " + tr("Descanso", "Rest"), cols=(hms(ex.rest_s), ""),
                                 detail=detail, enabled=False, data=("rest", i)))
        return rows

    @staticmethod
    def _target_text(ex) -> str:
        """O alvo do exercício (séries × repetições @ carga), sem o RPE: a sessão já não o pede."""
        unit = "s" if ex.measure == "time" else ""
        load = f" @ {ex.load_kg:g} kg" if ex.load_kg else ""
        return f"{ex.sets} × {ex.reps}{unit}{load}"

    def _buttons(self) -> list[Item]:
        """Em baixo, à direita, como nos outros desportos: a ação principal da série,
        mais uma série, saltar, Pausa e Terminar."""
        s = self.session
        return [Item(self._short_action(), button=True, primary=True, action=self._action,
                     data="action"),
                Item(tr("+ Série", "+ Set"), button=True, action=self._add_set),
                Item(tr("Saltar", "Skip"), button=True, action=self._skip),
                Item(tr("Séries", "Sets"), button=True, action=self._edit_sets),
                Item(tr("Retomar", "Resume") if s.paused else tr("Pausa", "Pause"),
                     button=True, action=self._flow_toggle_pause),
                Item(tr("Terminar", "Finish"), button=True, danger=True,
                     action=self.ask_finish)]

    def _edit_sets(self) -> None:
        """Corrigir as repetições (ou os segundos) de qualquer série já feita nesta sessão. O
        plano e o que foi registado na hora ficam guardados."""
        from perennia.ui.strength_analysis_screens import FreeSetsScreen
        s = self.session
        if not s.sets:
            self.app.message(tr("Ainda não há séries feitas", "No sets done yet"))
            return
        s.flush()
        self.app.push(FreeSetsScreen(self.app, s.session_id, session=s))

    def enter(self) -> None:
        s = self.session
        items = self._exercise_rows() + self._buttons()
        # sem título em cima: o painel já diz o exercício, a série e o alvo
        self.chrome.set("", "", self.footer())
        self.list.set_items(items, keep_index=True)
        # a seleção acompanha o treino: o exercício (ou o descanso) em curso
        here = ("rest", s.sets[-1].item_idx) if (s.phase == st.REST and s.sets) \
            else ("ex", self._shown())
        if here != getattr(self, "_here", None):
            self._here = here
            self.list.select_data(here)
        self.place_session_buttons()
        self._sig = self._signature()

    def _signature(self):
        s = self.session
        rest_tick = int(s.rest_until - s.t) if s.phase == st.REST else None
        return (s.phase, s.item_idx, len(s.sets), s.paused, self.confirming, self.pause_popup,
                rest_tick, s.field_value("reps"), s.field_value("load_kg"), s._fix_closed)

    def footer(self) -> str:
        return t("str.footer")

    # -------------------------------------------------------------- ações

    def _action(self) -> None:
        """Lap. No treino livre, ao fechar o exercício abre-se logo a janela das repetições (o
        descanso continua a contar por baixo)."""
        s = self.session
        was_work = s.phase == st.WORK
        s.action()
        self.enter()
        if s.free and was_work and s.phase == st.REST and s.sets:
            self.app.push(FreeSetPopup(self.app, s))

    def _add_set(self) -> None:
        self.session.add_set()
        self.app.message(t("str.set_added", name=self.session.item.name))
        self.enter()

    def _skip(self, block: bool = False) -> bool:
        """Saltar o exercício (ou, com `block`, o bloco inteiro: superset, circuito…). A meio de
        uma série cancela-a (não fica gravada)."""
        s = self.session
        was = s.items[s.item_idx].name
        moved = s.skip_block() if block else s.skip_item()
        self.enter()
        if moved is None:
            return False
        _gone, nxt = moved
        self.app.message(tr("«{a}» saltado · a seguir: {b}", "«{a}» skipped · next: {b}", a=was,
                            b=s.items[nxt].name) if nxt is not None else
                         tr("«{a}» saltado · não há mais exercícios", "«{a}» skipped · no more "
                            "exercises", a=was))
        return True

    def _start_exercise(self, idx: int) -> None:
        """Enter numa linha do treino: vai para esse exercício e começa a série (ou, se
        for o da série a correr, termina-a)."""
        s = self.session
        if s.phase == st.WORK:
            if idx == s.item_idx:
                self._action()
            else:
                self._flow_toast(tr("Termina primeiro a série em curso.",
                                    "Finish the set in progress first."))
            return
        if idx != s.item_idx:
            s.goto_item(idx - s.item_idx)
        self._action()

    # --- o fluxo de terminar é o dos outros desportos (session_flow.FinishFlow)

    def _flow_can_pause(self) -> bool:
        return bool(self.session.started)

    def _flow_paused(self) -> bool:
        return bool(self.session.paused)

    def _flow_set_paused(self, paused: bool) -> None:
        if bool(self.session.paused) != paused:
            self.session.toggle_pause()
        self.enter()

    def _flow_toast(self, text: str) -> None:
        self.app.message(text)

    def _tag_context(self):
        s = self.session
        if not s.sets:
            return None
        summ = s.summary()
        return ("strength", getattr(s, "workout_id", None), False,
                {"load": summ.get("load"), "elapsed_s": summ.get("elapsed_s")})

    def _tags_done(self, info: dict) -> None:
        self.session.tags_chosen = info
        self._finish()

    def cancel_finish(self) -> None:
        super().cancel_finish()
        self.enter()

    def _finish(self) -> None:
        result = self.session.finish()
        self.app.replace(StrengthSummaryScreen(self.app, result))

    def num_adjust(self, field: str, steps: int, big: bool) -> None:
        mult = {"reps": 5, "load_kg": 4}.get(field, 1) if big else 1
        self.session.adjust(field, steps * mult)

    def num_set(self, field: str, value: float | None) -> None:
        self.session.set_field(field, value)

    def cycle(self, field: str, step: int) -> None:
        if field == "item":
            self.session.goto_item(step)

    def on_key(self, symbol: int, modifiers: int) -> bool:
        if self.confirming or self.pause_popup:   # o diálogo de terminar e o popup «PAUSA»
            return self.finish_key(symbol)
        if symbol in (key.SPACE, key.L):      # Lap (o atalho «Marcar volta» de todos os desportos)
            self._action()
            return True
        if symbol == key.N:                   # saltar o bloco (ou o exercício)
            self._skip(block=True)
            return True
        if symbol == key.P:
            self._flow_toggle_pause()
            return True
        if symbol in (key.BRACKETLEFT, key.BRACKETRIGHT):    # a carga da série
            self.num_adjust("load_kg", 1 if symbol == key.BRACKETRIGHT else -1,
                            bool(modifiers & key.MOD_SHIFT))
            self.enter()
            return True
        if symbol in (key.ESCAPE, key.F10):   # Esc pausa · F10 pergunta (como no ciclismo)
            return self.finish_key(symbol)
        return super().on_key(symbol, modifiers)

    def on_text(self, text: str) -> bool:
        if self.confirming:
            return True
        return super().on_text(text) or True

    def on_mouse(self, x: int, y: int) -> bool:
        handled = self.finish_mouse(x, y)    # o diálogo e o «voltar» (que pergunta primeiro)
        return handled if handled is not None else self.list.on_mouse_press(x, y)

    def leave(self) -> None:
        if not self.session.finished:
            self.session.suspend()

    # ------------------------------------------------------------- ciclo

    def update(self, dt: float) -> None:
        a = self.app
        a.hub.tick(dt)
        s = self.session
        s.update(dt)
        for kind, data in s.drain_events():
            if kind == "rest_done":
                a.message(t("str.rest_over"))
            elif kind == "recovered":
                a.message(t("recover.toast"))
            elif kind == "fit_error":
                a.message(f"{t('common.error')}: {data.get('message', '')}")
        if self._signature() != self._sig:
            self.enter()
        self._update_panel()
        self._update_cues()
        self._update_notice()
        self._check_plan_done()

    def _update_cues(self) -> None:
        """Bips e contagem dos últimos segundos de cada série cronometrada e de cada descanso.
        Uma série por tempo (prancha 40 s) conta **para trás**, como o descanso."""
        from perennia.ui.session_flow import drive_cues
        s = self.session
        n = None
        if s.paused or s.finished or not s.started:
            n = None
        elif s.phase == st.WORK:
            left = s.phase_seconds if (s.timed_set and s.timed_target_s > 0
                                       and not s.free) else None
            n = drive_cues(self, ("set", len(s.sets)), "work", s.t - s.set_start_t, left)
        elif s.phase == st.REST and s.sets and not s.free:
            gone = s.t - s.sets[-1].end_t
            n = drive_cues(self, ("rest", len(s.sets)), "rest", gone,
                           None if s.all_done else s.rest_until - s.t)
        elif s.phase == st.REST and s.sets:
            n = drive_cues(self, ("rest", len(s.sets)), "rest", s.t - s.sets[-1].end_t, None)
        else:
            n = drive_cues(self, None, "work", 0.0, None)
        self._cue_n = n

    def phase_time_on_screen(self) -> bool:
        return "phase_time" in self.tile_keys

    @staticmethod
    def _phase_text(v: float) -> str:
        return f"+{hms(-v)}" if v < 0 else hms(v)

    def _update_notice(self) -> None:
        """A contagem decrescente vai para a métrica «Série / descanso»; sem ela no ecrã, abre-se
        um aviso ao centro com a descrição (o descanso, ou o exercício e a série)."""
        s = self.session
        show = (s.started and s.counting_down and not s.paused and not s.free
                and not self.phase_time_on_screen() and not self.confirming
                and not self.pause_popup and s.phase != st.DONE)
        if not show:
            if self.notice.visible:
                self.notice.hide()
                self._notice_kind = None
            return
        v = s.phase_seconds
        if s.phase == st.REST:
            title = tr("DESCANSO", "REST")
            nxt = s.items[s.item_idx].name if not s.all_done else ""
            sub = tr("A seguir: {n}", "Next: {n}", n=nxt) if nxt else ""
            color = _theme.P.bad if v < 0 else _theme.P.accent
        else:
            title = s.item.name.upper()
            sub = tr("Série {n} de {m}", "Set {n} of {m}", n=s.set_no,
                     m=s.planned_sets(s.item_idx))
            color = _theme.P.bad if v < 0 else _theme.P.good
        kind = (s.phase, s.item_idx, s.set_no)
        if kind != self._notice_kind or not self.notice.visible:
            self._notice_kind = kind
            self.notice.show(title, self._phase_text(v), sub, color)
        else:
            self.notice.update_big(self._phase_text(v), color)

    def _check_plan_done(self) -> None:
        """Treino planeado cumprido (a última série acabou): o tempo pára e abre-se o diálogo
        de terminar, como se tivesses carregado em «Terminar». (No treino livre és tu que
        decides quando acaba.)"""
        s = self.session
        if s.free or s.finished or not s.sets:
            return
        done = s.all_done and s.phase in (st.REST, st.DONE)
        if done and not self._plan_asked and not self.confirming:
            self._plan_asked = True
            self.plan_complete()
        elif not done:
            self._plan_asked = False

    def cancel_countdown(self) -> None:
        self._discard()

    def _discard(self) -> None:
        s = self.session
        try:
            s.abort()
            s.db.conn.execute("DELETE FROM strength_sessions WHERE id = ?", (s.session_id,))
            s.db.conn.commit()
        except Exception:
            pass
        self.app.message(tr("Sessão terminada sem guardar.", "Session ended without saving."))
        self.app.pop()

    def _update_panel(self) -> None:
        from perennia.gfx.hud import zone_color
        s = self.session
        shown = self._shown()
        it = s.items[shown]
        secs = s.phase_seconds
        lab = (s.labels[shown] + " · ") if getattr(s, "labels", None) else ""
        self.name_label.text = _fit_text(f"{lab}{it.name}", max(200, self.panel.width - 40),
                                         getattr(self, "_name_fs", 18))
        total = max(int(it.sets or 0), s.done_sets(shown) + (1 if s.phase == st.WORK else 0), 1)
        n_set = min(s.set_no, total) if s.phase != st.DONE else total
        set_txt = tr("SÉRIE {n}/{t}", "SET {n}/{t}", n=n_set, t=total)
        tg = s.target(shown, s.done_sets(shown)) if hasattr(s, "target") else None
        unit = "s" if it.measure == "time" else ""
        reps = (tg.get("reps") if tg else None) or it.reps
        load = (tg.get("load_kg") if tg else None) or getattr(it, "load_kg", None)
        amount = (tr("{n} s", "{n} s", n=reps) if unit else
                  tr("{n} Repetições", "{n} Reps", n=reps)) if reps else ""
        if load:
            amount += f" · {load:g} kg"
        if s.paused:
            self.phase_label.text, self.phase_label.color = t("str.paused"), DIM
            self.target_label.text, self.time_label.text = set_txt, ""
        elif s.phase == st.WORK:
            self.phase_label.text = set_txt
            self.phase_label.color = GOOD
            self.target_label.text = amount
            self.time_label.text = self._phase_text(secs) if s.counting_down \
                else hms(s.t - s.set_start_t)
            self.time_label.color = BAD if (s.counting_down and secs < 0) else GOOD
        elif s.phase == st.REST and s.free:            # treino livre: o descanso conta para cima
            gone = max(0.0, s.t - s.sets[-1].end_t) if s.sets else 0.0
            self.phase_label.text, self.phase_label.color = t("str.resting"), ACCENT
            self.target_label.text = tr("a seguir: {s}", "next: {s}", s=set_txt.lower())
            self.time_label.text, self.time_label.color = hms(gone), ACCENT
        elif s.phase == st.REST:
            over = secs < 0
            self.phase_label.text, self.phase_label.color = t("str.resting"), ACCENT
            self.target_label.text = tr("a seguir: {s}", "next: {s}", s=set_txt.lower()) + (
                f" · {amount}" if amount else "")
            self.time_label.text = f"+{hms(-secs)}" if over else hms(secs)
            self.time_label.color = BAD if over else ACCENT
        elif s.phase == st.DONE:
            self.phase_label.text, self.phase_label.color = t("str.complete"), GOOD
            self.target_label.text = self.time_label.text = ""
        else:
            self.phase_label.text, self.phase_label.color = t("str.ready"), TEXT
            self.target_label.text, self.time_label.text = amount, ""
        self.target_label.color = self.phase_label.color if s.phase != st.WORK else GOOD
        # na mesma linha: «SÉRIE 1/3   10 Repetições   2:37» (o que não couber encolhe)
        room = max(200, self.panel.width - 40)
        big, mid = getattr(self, "_big_fs", 28), getattr(self, "_mid_fs", 18)
        px = self.phase_label.x + text_px(self.phase_label.text, big, True) + 30
        self.target_label.text = _fit_text(self.target_label.text,
                                           max(60, room * 0.55 - (px - self.phase_label.x)), mid)
        self.target_label.x = px
        self.time_label.x = px + text_px(self.target_label.text, mid, True) + 30
        prog = s.block_progress()            # a barra do tempo: só séries e descansos por tempo
        if prog is None:
            self.block_bar.hide()
        else:
            self.block_bar.cfg = self.block_cfg
            self.block_bar.set(prog, base=ACCENT if s.phase == st.REST else GOOD)
        hr = s.hr_bpm
        zone = s.hr_zone
        if hr:
            self.hr_label.text = f"{hr} bpm"
            self.hr_label.color = _theme.ink(zone_color(zone or 1, "hr"))
            self.hr_zone_label.text = zone_text(zone, "hr") if zone else ""
        else:
            self.hr_label.text, self.hr_label.color = "— bpm", DIM
            self.hr_zone_label.text = t("str.no_hr")
        self._update_tiles()
        for i, r in enumerate(self.hr_segs):
            r.color = zone_color(i + 1, "hr")[:3]
            r.opacity = 255 if zone == i + 1 else 90
        if hr and s.lthr:
            lo, hi = 0.5 * s.lthr, 1.15 * s.lthr
            frac = max(0.0, min(1.0, (hr - lo) / (hi - lo)))
            seg0 = self.hr_segs[0]
            total_w = self.hr_segs[-1].x + self.hr_segs[-1].width - seg0.x
            self.hr_marker.x = seg0.x + frac * total_w
            self.hr_marker.opacity = 255
        else:
            self.hr_marker.opacity = 0
        summ_vol = sum(st.set_volume(x.load_kg, x.reps, s.items[x.item_idx].bodyweight,
                                     s.athlete.weight_kg, s.items[x.item_idx].measure)
                       for x in s.sets)
        planned = sum(s.planned_sets(i) for i in range(len(s.items))
                      if i not in s.skipped)
        if s.free:
            planned = max(planned, len(s.sets))
        self.session_label.text = t("str.session_line", time=hms(s.t), sets=len(s.sets),
                                    planned=planned if not s.free else len(s.sets), vol=f"{summ_vol:,.0f}".replace(",", " "),
                                    hr=f"{s.avg_hr:.0f}" if s.avg_hr else "—")
        mine = [x for x in s.sets if x.item_idx == shown]
        self.sets_title.text = t("str.sets_of", name=it.name) if mine else t("str.no_sets_yet")
        for i, lab in enumerate(self.set_lines):
            k = len(mine) - len(self.set_lines) + i if len(mine) > len(self.set_lines) else i
            if 0 <= k < len(mine):
                x = mine[k]
                lab.text = (f"{x.set_no}.  {_amount(x.reps, it.measure)}"
                            + (f" × {_kg(x.load_kg)}" if x.load_kg else "")
                            + (f" · {x.avg_hr:.0f} bpm" if x.avg_hr else "")
                            + f" · {hms(x.end_t - x.start_t)}")
                lab.color = TEXT
            else:
                lab.text = ""
        nxt = s.item_idx if shown != s.item_idx else s.next_item()
        goal = self._exercise_goal(s.item_idx)
        lines = [tr("Objetivo: ", "Goal: ") + goal] if goal else []
        bnote = self.block_note(s.item_idx)          # (ronda 43) as notas do bloco, do construtor
        if bnote:
            lines.insert(0, tr("Notas do bloco: ", "Block notes: ") + bnote)
        comps = s.complex_now(s.item_idx)
        if comps:                                    # um complexo: os exercícios que o compõem
            lines.insert(0, tr("Complexo: ", "Complex: ") + comps)
        if nxt is not None and nxt != shown and s.remaining(nxt) > 0:
            n_it = s.items[nxt]
            lines.append(f"{t('str.up_next')}: {n_it.name} — {n_it.target_text()}")
        self.next_label.text = "\n".join(lines)

    def tile_value(self, k: str) -> str:
        s = self.session
        if k == "hr":
            return f"{s.hr_bpm} bpm" if s.hr_bpm else "—"
        if k == "hr_zone":
            return f"Z{s.hr_zone}" if s.hr_zone else "—"
        if k == "avg_hr":
            return f"{s.avg_hr:.0f}" if s.avg_hr else "—"
        if k == "sets":
            if s.free:
                return str(len(s.sets))
            total = sum(s.planned_sets(i) for i in range(len(s.items)))
            return f"{len(s.sets)}/{total}"
        if k == "reps":
            return str(sum(x.reps for x in s.sets))
        if k == "volume":
            v = sum((x.load_kg or 0) * x.reps for x in s.sets)
            return f"{v:,.0f} kg".replace(",", " ")
        if k == "exercise":
            return f"{s.item_idx + 1}/{len(s.items)}"
        if k == "session_time":
            return hms(s.t)
        if k == "phase_time":
            if s.phase not in (st.WORK, st.REST):
                return "—"
            return self._phase_text(s.phase_seconds) if s.counting_down else \
                hms(s.phase_seconds)
        return "—"

    def _update_tiles(self) -> None:
        from perennia.core import layouts
        for (bg, cap, val), k in zip(self.tiles, self.tile_keys + [None] * len(self.tiles)):
            if k is None:
                bg.opacity = 0
                cap.text = val.text = ""
                continue
            bg.opacity = 255
            cap.text = layouts.label("gym", k).upper()
            v = self.tile_value(k)
            val.text = v
            size = 20
            while size > 11 and len(v) * size * scale_factor() * 0.66 > bg.width - 14:
                size -= 1
            val.font_size = size
            if k in ("hr", "hr_zone") and s_zone(self.session):
                val.color = _theme.ink(_hr_color(s_zone(self.session)))
            elif k == "phase_time" and self._cue_n is not None:
                import time as _t
                on = int(_t.monotonic() * 3) % 2 == 0          # os últimos segundos: piscam
                val.color = BAD if on else TEXT
            else:
                val.color = TEXT

    def block_note(self, idx: int) -> str:
        """(Ronda 43) As notas que escreveste para o bloco deste exercício no construtor (o
        «⋮ → Notas» do bloco). Vazio se não há."""
        notes = getattr(self, "_block_notes", None)
        if notes is None:
            notes = self._block_notes = block_notes(self.app.db,
                                                    getattr(self.session, "workout_id", None))
        return notes[idx] if 0 <= idx < len(notes) else ""

    def _exercise_goal(self, idx: int) -> str:
        """O objetivo do exercício em curso (escrito no plano, ou a nota)."""
        if getattr(self, "_gym_brief", None) is None:
            self._gym_brief = False
            wid = getattr(self.session, "workout_id", None)
            if wid:
                try:
                    from perennia.core import objectives as ob
                    wk = st.workout(self.app.db, wid) or {}
                    self._gym_brief = ob.gym_brief(self.app.db, wid, wk.get("name", ""),
                                                   self.session.items)
                except Exception:
                    self._gym_brief = False
        b = self._gym_brief
        if not b or not (0 <= idx < len(b.raw_blocks)):
            return ""
        return b.raw_blocks[idx].goal

    def draw(self) -> None:
        super().draw()
        self.batch.draw()
        self.notice.draw()                    # a contagem ao centro (se a métrica não está no ecrã)
        self.draw_finish()


def block_notes(db, wid: str | None) -> list[str]:
    """As notas do bloco de cada exercício (pela ordem da lista simples do treino)."""
    if not wid:
        return []
    try:
        from perennia.core import strength_builder as sb
        got = sb.stored(db, wid)
    except Exception:
        return []
    out: list[str] = []
    for b in (got or {}).get("blocks") or []:
        note = " ".join(str(b.get("notes") or "").split())
        out += [note] * len(b.get("exercises") or [])
    return out


class FreeSetPopup(EditPopup):
    """Treino livre: ao fechar um exercício com **Lap** abre esta janela para dizer quantas
    repetições fizeste (e, se quiseres, a carga). O descanso continua a contar por baixo; Enter
    fecha e o Lap seguinte passa ao exercício seguinte. (Mais tarde, na análise da sessão, ainda
    se corrige.)"""

    W = 640

    def __init__(self, app, session):
        super().__init__(app)
        self.session = session
        self.last = session.sets[-1]
        self.ex = session.items[self.last.item_idx]

    def title(self) -> str:
        return tr("Quantas repetições?", "How many reps?")

    def subtitle(self) -> str:
        secs = max(0, self.last.end_t - self.last.start_t)
        return f"{self.ex.name} · {tr('durou', 'took')} {hms(secs)}"

    def has_unsaved(self) -> bool:
        return False

    def state(self):
        return (self.last.reps, self.last.load_kg)

    def rows(self) -> list[Item]:
        unit = t("str.seconds") if self.ex.measure == "time" else t("str.reps")
        return [Item(unit, value=_amount(self.last.reps or 0, self.ex.measure),
                     data="num:reps",
                     detail=tr("escreve o número · ←/→ ±1 · Enter fecha",
                               "type the number · ←/→ ±1 · Enter closes")),
                Item(t("str.load"), value=_kg(self.last.load_kg), data="num:load_kg",
                     detail=tr("opcional · ←/→ muda", "optional · ←/→ changes"))]

    def buttons(self) -> list[Item]:
        return [Item("OK", button=True, primary=True, action=self.save_exit)]

    def num_adjust(self, field: str, steps: int, big: bool) -> None:
        self.session.adjust(field, steps * (5 if big else 1))

    def num_set(self, field: str, value: float | None) -> None:
        self.session.set_field(field, value)

    def commit(self) -> bool:
        return True

    def on_key(self, symbol: int, modifiers: int) -> bool:
        if symbol in (key.ENTER, key.RETURN):
            self.save_exit()
            return True
        if symbol == key.ESCAPE:
            self.app.pop(force=True)
            return True
        return super().on_key(symbol, modifiers)


class StrengthSummaryScreen(Screen):
    def __init__(self, app, result: dict):
        super().__init__(app)
        self.result = result

    def go_back(self) -> None:
        self.app.reset_to_menu(_gym_hub())

    def enter(self) -> None:
        a = self.app
        r = self.result
        if not r:
            a.reset_to_menu(_gym_hub())
            return
        items = []                 # «Voltar» (em baixo) leva ao menu do ginásio

        def add(label: str, value: str) -> None:
            items.append(Item(label, value=value, enabled=False))

        add(t("metric.elapsed"), hms(r["elapsed_s"]))
        add(t("str.sets"), f"{r['total_sets']} · {r['total_reps']} {t('str.reps').lower()}")
        add(t("str.volume"), f"{r['volume_kg']:,.0f} kg".replace(",", " "))
        if r.get("avg_rpe"):
            add(t("str.avg_rpe"), f"{r['avg_rpe']:.1f}")
        if r.get("avg_hr"):
            add(t("metric.avg_hr"), f"{r['avg_hr']:.0f} bpm · máx {r.get('max_hr') or '—'}")
        if r.get("load"):
            add(t("str.load_total"), f"{r['load']:.0f} · "
                + t("str.load_src_hr" if r.get("load_source") == "hr" else "str.load_src_rpe"))
        tz = r.get("hr_zone_s") or []
        if sum(tz):
            total = sum(tz)
            add(t("tiz.hr"), "  ".join(f"Z{i + 1} {v / total * 100:.0f}%"
                                       for i, v in enumerate(tz) if v))
        for ex in r.get("exercises", []):
            est = f" · 1RM {t('str.est')} {ex['best_e1rm']:.0f} kg" if ex.get("best_e1rm") else ""
            vol = f" · {ex['volume']:,.0f} kg".replace(",", " ") if ex["volume"] else ""
            items.append(Item(f"  {ex['name']}", value=f"{ex['sets']} × · {ex['reps']}"
                              + (" s" if ex.get("measure") == "time" else ""),
                              detail=(" · ".join(
                                  _amount(x.reps, ex.get("measure", "reps"))
                                  + (f"×{x.load_kg:g}" if x.load_kg else "")
                                  for x in ex["lines"])) + vol + est, enabled=False))
        sub = (t("summary.saved_fit", path=r["fit_path"]) if r.get("fit_path")
               else f"{t('common.error')}: o .fit não foi escrito")
        self.chrome.set(t("summary.title"), f"{r.get('name', '')} · {sub}", self.footer())
        fb_item = _feedback().summary_item(self.app, "strength", self.result.get("session_id"))
        if fb_item is not None:
            items.insert(0, fb_item)
        _sid = self.result.get("session_id")
        if _sid:
            items.insert(1 if fb_item is not None else 0, Item(
                tr("Análise pós-treino", "Post-workout analysis"),
                detail=tr("Cumprimento, repetições, volume e 1RM de cada exercício",
                          "Compliance, reps, volume and 1RM per exercise"),
                action=lambda: self.app.push(_analysis_screen(self.app, _sid))))
        self.list.set_items(items)
        _feedback().maybe_ask(self, "strength", self.result.get("session_id"))


class StrengthHistory(Screen):
    def enter(self) -> None:
        a = self.app
        items = []
        for s in st.sessions(a.db, 200):
            items.append(Item(f"{str(s['started_at'])[:10]}  {s['plan_name'] or s['name'] or ''}",
                              value=hms(s["elapsed_s"] or 0),
                              detail=f"{s['total_sets'] or 0} {t('str.sets').lower()} · "
                                     f"{(s['volume_kg'] or 0):,.0f} kg".replace(",", " ")
                                     + (f" · {s['avg_hr']:.0f} bpm" if s["avg_hr"] else "")
                                     + (f" · {t('str.load_total')} {s['load']:.0f}"
                                        if s["load"] else ""),
                              action=lambda sid=s["id"]: a.push(StrengthSessionDetail(a, sid))))
        if not items:
            items = [Item(t("str.no_history"), enabled=False)]
        self.chrome.set(t("str.history"), f"{len(items)}", self.footer())
        self.list.set_items(items, keep_index=True)


def StrengthSessionDetail(app, session_id: str):          # noqa: N802 — compatibilidade
    """Uma sessão de ginásio do histórico: a análise em separadores."""
    from perennia.ui.session_analysis import SessionAnalysis
    return SessionAnalysis(app, "strength", session_id)


# ------------------------------------------------------------ construtor


def _block_builder(app, wid: str | None):
    from perennia.ui.strength_builder_screens import StrengthBuilder as _SB
    return _SB(app, "strength", wid)


class StrengthBuilder(Screen):
    """Lista de planos de força. Del apaga (carregando duas vezes)."""

    def enter(self) -> None:
        a = self.app
        # (ronda 26) criar e editar é no construtor por blocos (tem tags); o editor simples
        # deixou de se abrir daqui
        items = [Item(t("str.new_workout"), action=lambda: a.push(_block_builder(a, None)))]
        secs = st.plan_seconds_all(a.db)                # uma consulta para todos (ronda 40)
        for w in st.workouts(a.db):
            items.append(Item(w["name"], value=st.duration_text(secs.get(w["id"], 0)),
                              detail=f"{w['n_items']} {t('str.exercises')} · "
                                     f"{w['n_sets']} {t('str.sets').lower()}"
                                     + (f" · {w['description']}" if w.get("description")
                                        else ""),
                              action=lambda wid=w["id"]: a.push(_block_builder(a, wid)),
                              data=("sworkout", w["id"])))
        self.chrome.set(t("menu.builder"), t("home.strength"), t("str.builder_footer"))
        self.list.set_items(items, keep_index=True)
        self._armed = None

    def on_key(self, symbol: int, modifiers: int) -> bool:
        item = self.list.selected
        if symbol == key.DELETE and item is not None and isinstance(item.data, tuple):
            wid = item.data[1]

            def gone(wid=wid, name=item.label) -> None:
                st.delete_workout(self.app.db, wid)
                self.app.message(t("str.deleted", name=name))
                self.enter()
            self.app.confirm(tr("Apagar o treino «{n}»?", "Delete the workout «{n}»?",
                                n=item.label), tr("Tens a certeza? Não dá para desfazer.", "Are you sure? This cannot be undone."), gone,
                             yes=tr("Apagar", "Delete"))
            return True
        return super().on_key(symbol, modifiers)


class StrengthWorkoutEditor(EditScreen):
    """Editar um plano: nome, descrição e a lista de exercícios. ←/→ num
    exercício muda-o de lugar; Enter abre-o."""

    def __init__(self, app, workout_id: str | None):
        super().__init__(app)
        self.workout_id = workout_id
        self.dirty = False                 # só o que mudares conta como por guardar
        db = app.db
        wk = st.workout(db, workout_id) if workout_id else None
        self.name = wk["name"] if wk else t("str.new_name")
        self.description = (wk or {}).get("description") or ""
        from perennia.core import objectives as ob
        self.wnotes = ob.notes(db, "gym", workout_id) if workout_id else ""
        self.items: list[dict] = []
        if workout_id:
            for it in st.workout_items(db, workout_id):
                d = it.as_dict()
                d.update(name=it.name, measure=it.measure, bodyweight=it.bodyweight)
                self.items.append(d)
        self._esc_armed = False

    def enter(self) -> None:
        from perennia.ui.goal_popup import notes_item
        rows = [Item(t("str.name"), value=self.name, data="text:name"),
                Item(t("str.description"), value=self.description or "—",
                     data="text:description"),
                notes_item(self.wnotes, self._edit_notes)]
        for i, it in enumerate(self.items):
            rows.append(Item(f"{i + 1}. {it['name']}", value=self._target(it),
                             detail=f"{t('str.rest')} {hms(it['rest_s'])}"
                                    + (f" · {it['notes']}" if it.get("notes") else ""),
                             action=lambda k=i: self.app.push(StrengthItemEditor(self, k)),
                             data=f"item:{i}"))
        rows += [
            Item(t("str.add_exercise"), action=lambda: self.app.push(
                ExercisePicker(self.app, self._add_exercise))),
            Item(t("str.save_train"), action=self._save_and_train,
                 enabled=bool(self.items), button=True),
            Item(t("str.save"), action=self._save, button=True, primary=True),
        ]
        plan = [st.PlanItem(exercise_id=it["exercise_id"], name=it["name"], sets=it["sets"],
                            reps=it["reps"], rest_s=it["rest_s"],
                            measure=it.get("measure", "reps")) for it in self.items]
        sets = sum(it["sets"] for it in self.items)
        self.chrome.set(t("menu.builder") + (" *" if self.dirty else ""),
                        " · ".join(x for x in (
                            f"{len(self.items)} {t('str.exercises')}",
                            f"{sets} {t('str.sets').lower()}",
                            st.duration_text(st.plan_seconds(plan))) if x),
                        t("str.editor_footer"))
        self.list.set_items(rows, keep_index=True)

    @staticmethod
    def _target(it: dict) -> str:
        unit = " s" if it.get("measure") == "time" else ""
        load = f" @ {it['load_kg']:g} kg" if it.get("load_kg") else ""
        rpe = f" · RPE {it['rpe']:g}" if it.get("rpe") else ""
        return f"{it['sets']} × {it['reps']}{unit}{load}{rpe}"

    def text_input(self, field: str, text: str) -> None:
        if field == "wnotes":
            self._edit_notes(text)               # as notas escrevem-se numa janela
            return
        setattr(self, field, (getattr(self, field) or "") + text)
        self.dirty = True
        self.enter()

    def text_backspace(self, field: str) -> None:
        if field == "wnotes":
            return
        setattr(self, field, (getattr(self, field) or "")[:-1])
        self.dirty = True
        self.enter()

    def _add_exercise(self, ex: dict) -> None:
        measure = ex.get("measure") or "reps"
        self.items.append({"exercise_id": ex["id"], "name": ex["name"], "sets": 3,
                           "reps": 30 if measure == "time" else 10, "load_kg": None,
                           "rpe": 7.0, "rest_s": 90, "notes": None, "measure": measure,
                           "bodyweight": ex.get("bodyweight") or 0.0})
        self.dirty = True
        self.list.index = 2 + len(self.items) - 1

    def move(self, idx: int, step: int) -> None:
        j = idx + step
        if 0 <= j < len(self.items):
            self.items[idx], self.items[j] = self.items[j], self.items[idx]
            self.list.index = 2 + j
            self.dirty = True

    def on_key(self, symbol: int, modifiers: int) -> bool:
        item = self.list.selected
        data = item.data if item is not None else None
        if isinstance(data, str) and data.startswith("item:"):
            idx = int(data[5:])
            if symbol in (key.LEFT, key.RIGHT):
                self.move(idx, 1 if symbol == key.RIGHT else -1)
                self.enter()
                return True
            if symbol == key.DELETE:
                def gone(idx=idx) -> None:
                    del self.items[idx]
                    self.dirty = True
                    self.enter()
                self.app.confirm(tr("Tirar este exercício do treino?",
                                    "Remove this exercise from the workout?"),
                                 tr("Até guardares, sair sem guardar desfaz.",
                                    "Until you save, leaving without saving undoes it."),
                                 gone, yes=tr("Tirar", "Remove"))
                return True
        return super().on_key(symbol, modifiers)

    def has_unsaved(self) -> bool:
        return self.dirty

    def on_save(self) -> bool:
        self._save()
        return True

    def _edit_notes(self, extra: str = "") -> None:
        """As notas do treinador (pré-treino), à parte da descrição."""
        from perennia.ui.goal_popup import edit_notes

        def save(value: str) -> None:
            if value != self.wnotes:
                self.wnotes = value
                self.dirty = True
            self.enter()
        edit_notes(self.app, self.name, self.wnotes + extra, save)

    def _save(self, popup: bool = True) -> str | None:
        if not self.items:
            self.app.message(t("str.empty_plan"))
            return None
        self.workout_id = st.save_workout(self.app.db, self.workout_id, self.name,
                                          self.description or None, self.items)
        from perennia.core import objectives as ob
        ob.save_notes(self.app.db, "gym", self.workout_id, self.wnotes)
        self.dirty = False
        self._esc_armed = False
        self.enter()
        if popup:
            self.app.workout_saved(self.name, self)
        else:
            self.app.message(t("str.saved", name=self.name))
        return self.workout_id

    def _save_and_train(self) -> None:
        wid = self._save(popup=False)
        if wid:
            self.app.replace(StrengthPreview(self.app, wid))


class StrengthItemEditor(LiveEditPopup):
    """Um exercício do plano: séries, repetições (ou segundos), carga, RPE
    alvo e descanso — numa janela."""

    def __init__(self, editor: StrengthWorkoutEditor, idx: int):
        self.editor = editor
        self.idx = idx
        super().__init__(editor.app)
        self._start_live()

    def live_get(self):
        return self.editor.items[self.idx] if self.idx < len(self.editor.items) else None

    def live_set(self, value) -> None:
        self.editor.items[self.idx] = value

    @property
    def it(self) -> dict:
        return self.editor.items[self.idx]

    def enter(self) -> None:
        if self.idx >= len(self.editor.items):
            self.app.pop(force=True)
            return
        it = self.it
        timed = it.get("measure") == "time"
        rows = [
            Item(t("str.exercise"), value=it["name"], action=lambda: self.app.push(
                ExercisePicker(self.app, self._replace))),
            Item(t("str.sets"), value=str(it["sets"]), data="num:sets"),
            Item(t("str.seconds") if timed else t("str.reps"),
                 value=_amount(it["reps"], it.get("measure", "reps")), data="num:reps"),
            Item(t("str.load"), value=_kg(it.get("load_kg")), data="num:load_kg",
                 detail=t("str.load_hint")),
            Item(t("str.target_rpe"), value=_rpe(it.get("rpe")), data="num:rpe",
                 detail=t("str.rpe_hint")),
            Item(t("str.rest"), value=hms(it["rest_s"]), data="num:rest_s"),
            Item(t("str.notes"), value=it.get("notes") or "—", data="text:notes"),
        ]
        self.fit_rows(len(rows))
        rows += self.live_buttons([Item(t("str.duplicate"), action=self._duplicate, button=True),
                                   Item(t("str.remove"), action=self._remove, button=True)])
        self.chrome.set(f"{self.idx + 1}. {it['name']}",
                        StrengthWorkoutEditor._target(it), t("str.item_footer"))
        self.list.set_items(rows, keep_index=True)

    def num_adjust(self, field: str, steps: int, big: bool) -> None:
        it = self.it
        if field == "sets":
            it["sets"] = max(1, it["sets"] + steps)
        elif field == "reps":
            step = (15 if big else 5) if it.get("measure") == "time" else (5 if big else 1)
            it["reps"] = max(1, it["reps"] + steps * step)
        elif field == "load_kg":
            v = (it.get("load_kg") or 0.0) + steps * (10.0 if big else 2.5)
            it["load_kg"] = round(v, 2) if v > 0 else None
        elif field == "rpe":
            v = (it.get("rpe") or 6.5) + steps * 0.5
            it["rpe"] = None if v < 1 else min(10.0, v)
        elif field == "rest_s":
            it["rest_s"] = max(0, it["rest_s"] + steps * (60 if big else 15))
        self.editor.dirty = True

    def num_set(self, field: str, value: float | None) -> None:
        it = self.it
        if field in ("sets", "reps"):
            it[field] = max(1, int(value or 1))
        elif field == "load_kg":
            it["load_kg"] = round(value, 2) if value else None
        elif field == "rpe":
            it["rpe"] = max(1.0, min(10.0, value)) if value else None
        elif field == "rest_s":
            it["rest_s"] = int(round((value or 0) * 60)) if value is not None and value < 15 \
                else int(value or 0)          # «2» = 2 minutos; «90» = 90 segundos
        self.editor.dirty = True

    def text_input(self, field: str, text: str) -> None:
        self.it[field] = (self.it.get(field) or "") + text
        self.editor.dirty = True
        self.enter()

    def text_backspace(self, field: str) -> None:
        self.it[field] = (self.it.get(field) or "")[:-1] or None
        self.editor.dirty = True
        self.enter()

    def _replace(self, ex: dict) -> None:
        self.it.update(exercise_id=ex["id"], name=ex["name"],
                       measure=ex.get("measure") or "reps",
                       bodyweight=ex.get("bodyweight") or 0.0)
        self.editor.dirty = True

    def _duplicate(self) -> None:
        self.editor.items.insert(self.idx + 1, dict(self.it))
        self.editor.dirty = True
        self.app.message(t("str.duplicated"))

    def _remove(self) -> None:
        del self.editor.items[self.idx]
        self.editor.dirty = True
        self._snap = None
        self.app.pop(force=True)


class ExercisePicker(EditScreen):
    """Escolher um exercício, filtrado por grupo, ou criar um novo."""

    def __init__(self, app, on_pick):
        super().__init__(app)
        self.on_pick = on_pick
        self.group: str | None = None

    def enter(self) -> None:
        a = self.app
        rows = [Item(t("str.group"), value=t(f"str.group.{self.group or 'all'}"),
                     data="cyc:group"),
                Item(t("str.new_exercise"), action=lambda: a.push(
                    ExerciseCreate(a, self._created)))]
        for ex in st.exercises(a.db, self.group):
            rows.append(Item(ex["name"], value=t(f"str.group.{ex['category']}"),
                             detail=(t("str.timed") if ex.get("measure") == "time" else "")
                             + (" · " + t("str.custom") if ex["custom"] else ""),
                             action=lambda e=ex: self._pick(e)))
        self.chrome.set(t("str.pick_exercise"), f"{len(rows) - 2}", self.footer())
        self.list.set_items(rows, keep_index=True)

    def cycle(self, field: str, step: int) -> None:
        opts = [None] + list(st.GROUPS)
        i = opts.index(self.group) if self.group in opts else 0
        self.group = opts[(i + step) % len(opts)]
        self.list.index = 0

    def _pick(self, ex: dict) -> None:
        self.on_pick(ex)
        self.app.pop()

    def _created(self, ex_id: int) -> None:
        ex = st.exercise(self.app.db, ex_id)
        if ex:
            self.on_pick(ex)
            self.app.pop()               # sai também do seletor


class ExerciseCreate(SnapshotUnsaved, EditScreen):
    BW = (0.0, 0.5, 0.65, 1.0)

    def __init__(self, app, on_created):
        super().__init__(app)
        self.on_created = on_created
        self.name = ""
        self.group = "full"
        self.measure = "reps"
        self.bw = 0.0
        self.mark_saved()             # voltar com alterações pergunta

    def snapshot_state(self):
        return (self.name, self.group, self.measure, self.bw)

    def on_save(self) -> bool:
        self._create()
        return True

    def enter(self) -> None:
        rows = [Item(t("str.name"), value=self.name or "—", data="text:name"),
                Item(t("str.group"), value=t(f"str.group.{self.group}"), data="cyc:group"),
                Item(t("str.measure"), value=t(f"str.measure.{self.measure}"),
                     data="cyc:measure"),
                Item(t("str.bodyweight"), value=f"{self.bw * 100:.0f} %", data="cyc:bw",
                     detail=t("str.bodyweight_hint")),
                Item(t("str.create"), action=self._create)]
        self.chrome.set(t("str.new_exercise"), "", self.footer())
        self.list.set_items(rows, keep_index=True)

    def cycle(self, field: str, step: int) -> None:
        if field == "group":
            gs = list(st.GROUPS)
            self.group = gs[(gs.index(self.group) + step) % len(gs)]
        elif field == "measure":
            self.measure = "time" if self.measure == "reps" else "reps"
        elif field == "bw":
            self.bw = self.BW[(self.BW.index(self.bw) + step) % len(self.BW)]

    def text_input(self, field: str, text: str) -> None:
        self.name += text
        self.enter()

    def text_backspace(self, field: str) -> None:
        self.name = self.name[:-1]
        self.enter()

    def _create(self) -> None:
        if not self.name.strip():
            self.app.message(t("str.need_name"))
            return
        ex_id = st.add_exercise(self.app.db, self.name, self.group, self.bw, self.measure)
        self.mark_saved()
        self.app.pop()
        self.on_created(ex_id)


# ============================================================ estatísticas


class StrengthStatsScreen(StatsScreen):
    """Estatísticas da força: evolução por período, progressão de cada
    exercício (1RM estimada, carga máxima, volume), tempo em zona de FC e a
    carga (fitness, fadiga e forma) só da força."""

    VIEWS = ("general", "evolution", "exercise", "hr_zones", "load")
    VIEW_KEY = "str.view."
    RECORD_ROWS = 5
    STATS_SPORT = "gym"
    SPORTS = ("strength",)
    MEASURES = ("best_e1rm", "max_load", "volume")

    def __init__(self, app):
        super().__init__(app)
        self.metric = "volume"
        self.measure = "best_e1rm"
        self.exercise_idx = 0

    def _exercises(self) -> list[dict]:
        return st.exercises_with_history(self.app.db)

    def enter(self) -> None:
        if self.special_view():
            self.enter_special()
            return
        a = self.app
        sess = st.sessions(a.db, 100000)
        vol = sum(s["volume_kg"] or 0 for s in sess)
        hours = sum(s["elapsed_s"] or 0 for s in sess) / 3600.0
        self.chrome.set(f"{t('menu.statistics')} · {t('home.strength')}",
                        t("str.stats_sub", n=len(sess), h=f"{hours:.1f}",
                          vol=f"{vol:,.0f}".replace(",", " ")),
                        "←/→ mudar · ↑↓ escolher a linha · clica no gráfico para ver um ponto")
        view = self.VIEWS[self.view]
        rows = [self.sport_row()]
        if view == "evolution":
            rows.append(Item(t("stats.row.metric"), value=t(f"str.metric.{self.metric}"),
                             data="smetric"))
        elif view == "exercise":
            exs = self._exercises()
            name = exs[self.exercise_idx % len(exs)]["name"] if exs else "—"
            rows.append(Item(t("str.exercise"), value=name, data="exercise"))
        else:
            rows.append(Item(t("stats.row.metric"), value="—", enabled=False))
        if view == "exercise":
            rows.append(Item(t("stats.row.metric"), value=t(f"str.measure_{self.measure}"),
                             data="measure"))
            rows.append(Item(t("stats.row.range"), value="—", enabled=False))
        else:
            rows.append(Item(t("stats.row.group"), value=t(f"stats.group.{self.grouping}"),
                             data="group"))
            rows.append(Item(t("stats.row.range"),
                             value=t("stats.range", n=self.count,
                                     unit=t(f"stats.unit.{self.grouping}")), data="range"))
        rows.append(Item(tr("Por exercício: carga, RPE e tempo", "Per exercise: load, RPE, time"),
                         value="›", action=lambda: a.push(_exercise_stats_screen(a))))
        self.list.set_items(rows, keep_index=True)
        self.list.y = self.content_top(self.app.window.height)
        self.list.set_visible_rows(self.RECORD_ROWS)
        self._refresh_chart()

    def _cycle(self, which: str, step: int) -> None:
        if which == "smetric":
            ms = stats.STRENGTH_METRICS
            self.metric = ms[(ms.index(self.metric) + step) % len(ms)]
            self.enter()
            return
        if which == "exercise":
            n = max(1, len(self._exercises()))
            self.exercise_idx = (self.exercise_idx + step) % n
            self.enter()
            return
        if which == "measure":
            self.measure = self.MEASURES[(self.MEASURES.index(self.measure) + step)
                                         % len(self.MEASURES)]
            self.enter()
            return
        super()._cycle(which, step)

    def _fmt(self, v: float, metric: str | None = None) -> str:
        m = metric or self.metric
        if m in ("volume", "best_e1rm", "max_load"):
            return f"{v:,.0f} kg".replace(",", " ")
        if m == "time":
            return f"{v:.1f} h"
        if m in ("avg_rpe",):
            return f"{v:.1f}"
        if m == "avg_hr":
            return f"{v:.0f} bpm"
        return f"{v:.0f}"

    def _bar_tip(self, idx: int) -> str:
        view = self.VIEWS[self.view]
        data = getattr(self, "_series", [])
        if not data or idx >= len(data):
            return ""
        if view == "exercise":
            label, value = data[idx]
            return f"{label}: {self._fmt(value, self.measure)}"
        if view == "evolution":
            label, value = data[idx]
            return f"{label}: {self._fmt(value)}"
        return super()._bar_tip(idx)

    def on_mouse(self, x: int, y: int) -> bool:
        idx = self.chart.hit(x, y)
        if idx is not None:
            self.chart.select(idx, self._bar_tip(idx))
            return True
        return Screen.on_mouse(self, x, y)

    def _refresh_chart(self) -> None:
        from perennia.gfx.hud import zone_color
        a = self.app
        view = self.VIEWS[self.view]
        empty = t("str.no_history")
        self.bars.set_rows([])
        self.summary[0].text = self.summary[1].text = ""
        self._series = []
        if view == "evolution":
            self._series = stats.strength_series(a.db, self.metric, self.grouping, self.count)
            self.chart.show_bars(
                f"{t(f'str.metric.{self.metric}')} · {t(f'stats.group.{self.grouping}')}",
                [v for _, v in self._series], [lab for lab, _ in self._series], empty,
                fmt=lambda v: self._fmt(v))
            if self.chart.points:
                self.chart.select(len(self._series) - 1, self._bar_tip(len(self._series) - 1))
            tot = stats.strength_series(a.db, "sessions", self.grouping, self.count)
            self.summary[0].text = t("str.period", n=self.count,
                                     unit=t(f"stats.unit.{self.grouping}"),
                                     sessions=f"{sum(v for _, v in tot):.0f}")
        elif view == "exercise":
            exs = self._exercises()
            if not exs:
                self.chart.show_line(t("str.view.exercise"), [], [], empty)
                return
            ex = exs[self.exercise_idx % len(exs)]
            prog = st.exercise_progress(a.db, ex["id"])
            vals = [p[self.measure] or 0.0 for p in prog]
            self._series = [(p["date"][5:], v) for p, v in zip(prog, vals)]
            title = f"{ex['name']} · {t(f'str.measure_{self.measure}')}"
            if len(vals) >= 2:
                self.chart.show_line(title, vals, [lab for lab, _ in self._series], empty,
                                     fmt=lambda v: self._fmt(v, self.measure))
            else:
                self.chart.show_bars(title, vals, [lab for lab, _ in self._series], empty,
                                     fmt=lambda v: self._fmt(v, self.measure))
            if self.chart.points:
                self.chart.select(len(vals) - 1, self._bar_tip(len(vals) - 1))
            best = max((p["best_e1rm"] or 0 for p in prog), default=0)
            if best:
                self.summary[0].text = t("str.best_e1rm", kg=f"{best:.0f}",
                                         n=len(prog))
            self.summary[1].text = t("str.e1rm_hint")
        elif view == "hr_zones":
            self._series = stats.zones_series(a.db, "hr", self.grouping, self.count,
                                              self.SPORTS)
            n = len(self._series[0][1]) if self._series else 0
            self.chart.show_stacked(
                f"{t('tiz.hr')} · {t(f'stats.group.{self.grouping}')}",
                [[v / 3600.0 for v in z] for _, z in self._series],
                [zone_color(i + 1, "hr") for i in range(n)],
                [lab for lab, _ in self._series], empty, fmt=lambda v: f"{v:.1f} h")
            self.view_hint_zones()
        else:
            super()._refresh_chart()

    def view_hint_zones(self) -> None:
        total = [0.0] * 5
        for _, z in self._series:
            for i, v in enumerate(z[:5]):
                total[i] += v
        s = sum(total)
        if s:
            self.summary[0].text = "  ".join(f"Z{i + 1} {v / s * 100:.0f}%"
                                             for i, v in enumerate(total))


class GeneralStatsScreen(StatsScreen):
    """Estatísticas de todos os desportos: carga total (fitness, fadiga e
    forma), tempo/sessões/carga por desporto e tempo em zona de FC."""

    VIEWS = ("general", "load", "sports", "hr_zones", "adhoc")
    VIEW_KEY = "gen.view."
    RECORD_ROWS = 5
    STATS_SPORT = None
    SPORTS = stats.SPORTS

    @staticmethod
    def sport_rgb(sport: str) -> tuple:
        """(Ronda 50) A cor do desporto é a das Definições (Ecrã e idioma → Cores dos
        desportos): a mesma dos calendários, dos blocos do Conditioning e destes gráficos."""
        from perennia.core import calendar_view as cv
        return cv.sport_color("gym" if sport == "strength" else sport)

    def __init__(self, app):
        super().__init__(app)
        self.smetric = "time"

    @classmethod
    def labels(cls) -> list[str]:
        """Os nomes dos separadores (o ecrã «AdHoc Analysis» usa os mesmos)."""
        from perennia.ui.adhoc_screens import ADHOC_TAB
        names = {"general": tr("Geral", "Overview"), "adhoc": ADHOC_TAB}
        return [names.get(v) or t(f"{cls.VIEW_KEY}{v}") for v in cls.VIEWS]

    def tab_labels(self) -> list[str]:
        return self.labels()

    def set_tab(self, i: int) -> None:
        """O último separador é outro ecrã (o centro exploratório, com os seus controlos)."""
        if self.VIEWS[i % len(self.VIEWS)] == "adhoc":
            self._open_adhoc()
            return
        super().set_tab(i)

    def _open_adhoc(self) -> None:
        from perennia.ui.adhoc_screens import AdHocScreen
        self.app.replace(AdHocScreen(self.app))

    def enter(self) -> None:
        if self.VIEWS[self.view % len(self.VIEWS)] == "adhoc":
            self._open_adhoc()
            return
        if self.special_view():
            self.enter_special()
            return
        a = self.app
        stk = stats.streaks(a.db)
        self.chrome.set(t("home.stats"),
                        t("home.streak_days", n=stk["days"]) + " · "
                        + t("home.streak_weeks", n=stk["weeks"]),
                        "←/→ mudar · ↑↓ escolher a linha · clica no gráfico para ver um ponto")
        view = self.VIEWS[self.view]
        rows = [self.sport_row()]
        if view == "sports":
            rows.append(Item(t("stats.row.metric"), value=t(f"gen.metric.{self.smetric}"),
                             data="smetric"))
        else:
            rows.append(Item(t("stats.row.metric"), value="—", enabled=False))
        rows.append(Item(t("stats.row.group"), value=t(f"stats.group.{self.grouping}"),
                         data="group"))
        rows.append(Item(t("stats.row.range"),
                         value=t("stats.range", n=self.count,
                                 unit=t(f"stats.unit.{self.grouping}")), data="range"))
        rows.append(Item(tr("Métricas de evolução", "Progress metrics"),
                         value="›", detail=tr("Forma, fadiga e fitness (como o TrainingPeaks), "
                                              "corrida, previsões e prontidão",
                                              "Form, fatigue and fitness (like TrainingPeaks), "
                                              "running, predictions and readiness"),
                         action=lambda: a.push(_evolution().EvolutionScreen(a))))
        rows.append(Item(tr("Carga e prontidão", "Load and readiness"),
                         value="›", detail=tr("O gráfico de fitness, fadiga, forma e ramp",
                                              "The fitness, fatigue, form and ramp chart"),
                         action=lambda: a.push(_load_screens().LoadReadinessScreen(a))))
        self.list.set_items(rows, keep_index=True)
        self.list.y = self.content_top(self.app.window.height)
        self.list.set_visible_rows(self.RECORD_ROWS)
        self._refresh_chart()

    def _cycle(self, which: str, step: int) -> None:
        if which == "smetric":
            ms = stats.GENERAL_METRICS
            self.smetric = ms[(ms.index(self.smetric) + step) % len(ms)]
            self.enter()
            return
        super()._cycle(which, step)

    def on_mouse(self, x: int, y: int) -> bool:
        idx = self.chart.hit(x, y)
        if idx is not None:
            self.chart.select(idx, self._bar_tip(idx))
            return True
        return Screen.on_mouse(self, x, y)

    def _fmt_general(self, v: float) -> str:
        return {"time": f"{v:.1f} h", "sessions": f"{v:.0f}", "load": f"{v:.0f}"}[self.smetric]

    def _bar_tip(self, idx: int) -> str:
        view = self.VIEWS[self.view]
        data = getattr(self, "_series", [])
        if view == "sports" and data and idx < len(data):
            label, by = data[idx]
            return f"{label}: " + " · ".join(
                f"{t(f'gen.sport.{s}')} {self._fmt_general(by[s])}" for s in self.SPORTS)
        if view == "hr_zones":
            label, value = data[idx] if data and idx < len(data) else ("", [0])
            return f"{label}: {sum(value) / 3600.0:.1f} h"
        return super()._bar_tip(idx)

    def _refresh_chart(self) -> None:
        from perennia.gfx.hud import zone_color
        a = self.app
        view = self.VIEWS[self.view]
        empty = t("stats.no_data")
        self.bars.set_rows([])
        self.summary[0].text = self.summary[1].text = ""
        self._series = []
        if view == "sports":
            self._series = stats.sport_series(a.db, self.smetric, self.grouping, self.count)
            self.chart.show_stacked(
                f"{t(f'gen.metric.{self.smetric}')} · {t(f'stats.group.{self.grouping}')}",
                [[by[s] for s in self.SPORTS] for _, by in self._series],
                [self.sport_rgb(s) for s in self.SPORTS],
                [lab for lab, _ in self._series], empty, fmt=self._fmt_general,
                legend=[t(f"gen.sport.{s}") for s in self.SPORTS])
            if self.chart.points:
                self.chart.select(len(self._series) - 1, self._bar_tip(len(self._series) - 1))
            tot = stats.sport_totals(a.db, self.grouping, self.count)
            self.summary[0].text = " · ".join(
                f"{t(f'gen.sport.{s}')}: {tot[s]['sessions']:.0f} · {tot[s]['time']:.1f} h · "
                f"{t('gen.metric.load').lower()} {tot[s]['load']:.0f}" for s in self.SPORTS)
        elif view == "hr_zones":
            self._series = stats.zones_series(a.db, "hr", self.grouping, self.count,
                                              self.SPORTS)
            n = len(self._series[0][1]) if self._series else 0
            self.chart.show_stacked(
                f"{t('tiz.hr')} · {t('gen.all_sports')} · {t(f'stats.group.{self.grouping}')}",
                [[v / 3600.0 for v in z] for _, z in self._series],
                [zone_color(i + 1, "hr") for i in range(n)],
                [lab for lab, _ in self._series], empty, fmt=lambda v: f"{v:.1f} h")
            StrengthStatsScreen.view_hint_zones(self)
        else:
            super()._refresh_chart()
            if self.summary[1].text:
                self.summary[1].text = t("gen.load_hint")


# ======================================================= construtor ciclismo


class CyclingBuilder(Screen):
    """Lista de treinos de ciclismo para editar, criar e exportar."""

    HAS_BOARD = False

    def enter(self) -> None:
        a = self.app
        ftp = a.db.athlete().ftp_w
        items = [Item(t("bld.new"), action=lambda: a.push(WorkoutEditor(a, None)))]
        for w in a.db.workouts():
            tss = f" · TSS ≈ {w['est_tss']:.0f}" if w["est_tss"] else ""
            items.append(Item(w["name"], value=hms(w["total_seconds"] or 0),
                              detail=(w["description"] or w["source_format"] or "") + tss,
                              action=lambda wid=w["id"]: a.push(WorkoutEditor(a, wid)),
                              data=("workout", w["id"])))
        self.chrome.set(t("menu.builder"), f"{t('home.cycling')} · FTP {ftp} W",
                        t("bld.list_footer"))
        self.list.set_items(items, keep_index=True)
        self._armed = None

    def on_key(self, symbol: int, modifiers: int) -> bool:
        item = self.list.selected
        if item is not None and isinstance(item.data, tuple):
            wid = item.data[1]
            if symbol == key.E:
                self.app.push(ExportScreen(self.app, wid))
                return True
            if symbol == key.DELETE:
                def gone(wid=wid, name=item.label) -> None:
                    self.app.db.delete_workout(wid)
                    self.app.message(t("str.deleted", name=name))
                    self.enter()
                from perennia.ui.builder_screens import DELETE_SUB
                self.app.confirm(tr("Apagar o treino «{n}»?", "Delete the workout «{n}»?",
                                    n=item.label), tr(*DELETE_SUB), gone,
                                 yes=tr("Apagar", "Delete"))
                return True
        return super().on_key(symbol, modifiers)


def _steps_from_db(db, workout_id: str) -> list[workouts.Step]:
    return [workouts.Step(kind=r["kind"], duration_s=r["duration_s"] or 0,
                          target_type=r["target_type"], target_lo=r["target_lo"],
                          target_hi=r["target_hi"], cadence_lo=r["cadence_lo"],
                          cadence_hi=r["cadence_hi"], text_cue=r["text_cue"])
            for r in db.workout_steps(workout_id)]


def step_text(s: workouts.Step, ftp: int) -> str:
    unit = "%" if s.target_type == "pct_ftp" else " W"
    if s.kind == "freeride" or s.target_type == "none":
        what = t("bld.free")
    elif s.kind == "ramp":
        what = f"{t('bld.ramp')} {s.target_lo:.0f}→{(s.target_hi or s.target_lo):.0f}{unit}"
    else:
        what = f"{s.target_lo:.0f}{unit}"
        if s.target_type == "pct_ftp":
            what += f" ({s.target_lo / 100 * ftp:.0f} W)"
    cad = f" · {s.cadence_lo} rpm" if s.cadence_lo else ""
    return f"{wx.duration_text(s.duration_s)} · {what}{cad}"


class WorkoutEditor(EditScreen):
    """Construtor de treinos de ciclismo: passos, rampas, livres e blocos de
    repetição. ←/→ num passo muda-o de lugar; Enter abre-o; Del apaga."""

    def __init__(self, app, workout_id: str | None):
        super().__init__(app)
        self.workout_id = workout_id
        row = app.db.workout(workout_id) if workout_id else None
        self.name = row["name"] if row else t("bld.new_name")
        self.description = (row["description"] if row else "") or ""
        self.steps: list[workouts.Step] = _steps_from_db(app.db, workout_id) \
            if workout_id else [
            workouts.Step("ramp", 600, "pct_ftp", 50, 75, text_cue="Aquecimento"),
            workouts.Step("steady", 1200, "pct_ftp", 88, 88, cadence_lo=90,
                          cadence_hi=90, text_cue="Sweet spot"),
            workouts.Step("ramp", 300, "pct_ftp", 65, 45, text_cue="Retorno à calma")]
        self.dirty = False                 # só o que mudares conta como por guardar
        self._esc_armed = False

    @property
    def ftp(self) -> int:
        return self.app.db.athlete().ftp_w

    def workout(self) -> workouts.Workout:
        return workouts.Workout(self.name, self.steps, self.description or None, "builder")

    def enter(self) -> None:
        ftp = self.ftp
        rows = [Item(t("str.name"), value=self.name, data="text:name"),
                Item(t("str.description"), value=self.description or "—",
                     data="text:description")]
        for i, s in enumerate(self.steps):
            rows.append(Item(f"{i + 1}. {step_text(s, ftp)}", value=s.text_cue or "",
                             action=lambda k=i: self.app.push(StepEditor(self, k)),
                             data=f"step:{i}"))
        rows += [
            Item(t("bld.add_steady"), action=lambda: self._add("steady")),
            Item(t("bld.add_ramp"), action=lambda: self._add("ramp")),
            Item(t("bld.add_free"), action=lambda: self._add("freeride")),
            Item(t("bld.add_repeat"), action=lambda: self.app.push(RepeatEditor(self))),
            Item(t("bld.export"), action=self._export, button=True),
            Item(t("bld.save_ride"), action=self._save_and_ride, button=True),
            Item(t("str.save"), action=self._save, button=True, primary=True),
        ]
        wk = self.workout()
        tss = wk.estimated_tss(ftp)
        hours = max(wk.total_seconds / 3600.0, 1e-6)
        if_ = (tss / 100.0 / hours) ** 0.5 if tss else 0
        self.chrome.set(t("menu.builder") + (" *" if self.dirty else ""),
                        t("bld.summary", n=len(self.steps), time=hms(wk.total_seconds),
                          tss=f"{tss:.0f}", if_=f"{if_:.2f}", ftp=ftp),
                        t("bld.editor_footer"))
        self.list.set_items(rows, keep_index=True)

    def _add(self, kind: str) -> None:
        if kind == "steady":
            s = workouts.Step("steady", 300, "pct_ftp", 75, 75)
        elif kind == "ramp":
            s = workouts.Step("ramp", 300, "pct_ftp", 60, 90)
        else:
            s = workouts.Step("freeride", 300, "none")
        self.steps.append(s)
        self.dirty = True
        self.app.push(StepEditor(self, len(self.steps) - 1))

    def text_input(self, field: str, text: str) -> None:
        setattr(self, field, (getattr(self, field) or "") + text)
        self.dirty = True
        self.enter()

    def text_backspace(self, field: str) -> None:
        setattr(self, field, (getattr(self, field) or "")[:-1])
        self.dirty = True
        self.enter()

    def on_key(self, symbol: int, modifiers: int) -> bool:
        item = self.list.selected
        data = item.data if item is not None else None
        if isinstance(data, str) and data.startswith("step:"):
            idx = int(data[5:])
            if symbol in (key.LEFT, key.RIGHT):
                j = idx + (1 if symbol == key.RIGHT else -1)
                if 0 <= j < len(self.steps):
                    self.steps[idx], self.steps[j] = self.steps[j], self.steps[idx]
                    self.list.index = 2 + j
                    self.dirty = True
                self.enter()
                return True
            if symbol == key.DELETE:
                def gone(idx=idx) -> None:
                    del self.steps[idx]
                    self.dirty = True
                    self.enter()
                self.app.confirm(tr("Apagar o passo {n}?", "Delete step {n}?", n=idx + 1),
                                 tr("Até guardares, sair sem guardar desfaz.",
                                    "Until you save, leaving without saving undoes it."),
                                 gone, yes=tr("Apagar", "Delete"))
                return True
        return super().on_key(symbol, modifiers)

    def has_unsaved(self) -> bool:
        return self.dirty

    def on_save(self) -> bool:
        self._save()
        return True

    def _save(self, popup: bool = True) -> str | None:
        if not self.steps:
            self.app.message(t("bld.empty"))
            return None
        db = self.app.db
        wk = self.workout()
        tss = wk.estimated_tss(self.ftp)
        steps = [s.as_dict() for s in self.steps]
        if self.workout_id:
            db.update_workout(self.workout_id, self.name, steps, self.description or None, tss)
        else:
            self.workout_id = db.insert_workout(self.name, steps, "builder",
                                                self.description or None, tss)
        self.dirty = False
        self._esc_armed = False
        self.enter()
        if popup:
            self.app.workout_saved(self.name, self)
        else:
            self.app.message(t("str.saved", name=self.name))
        return self.workout_id

    def _save_and_ride(self) -> None:
        wid = self._save(popup=False)
        if wid:
            self.app.push(WorkoutRouteChoice(self.app, wid))     # a janela da sessão

    def _export(self) -> None:
        wid = self._save(popup=False)
        if wid:
            self.app.push(ExportScreen(self.app, wid))


class StepEditor(LiveEditPopup):
    """Um passo do treino de ciclismo, numa janela."""

    KINDS = ("steady", "ramp", "freeride")

    def __init__(self, editor: WorkoutEditor, idx: int):
        self.editor = editor
        self.idx = idx
        super().__init__(editor.app)
        self._start_live()

    def live_get(self):
        return self.editor.steps[self.idx] if self.idx < len(self.editor.steps) else None

    def live_set(self, value) -> None:
        self.editor.steps[self.idx] = value

    @property
    def s(self) -> workouts.Step:
        return self.editor.steps[self.idx]

    def enter(self) -> None:
        if self.idx >= len(self.editor.steps):
            self.app.pop(force=True)
            return
        s = self.s
        ftp = self.editor.ftp
        pct = s.target_type == "pct_ftp"
        unit = "%" if pct else " W"
        rows = [Item(t("bld.kind"), value=t(f"bld.kind.{s.kind}"), data="cyc:kind"),
                Item(t("bld.duration"), value=wx.duration_text(s.duration_s),
                     data="num:duration", detail=t("bld.duration_hint"))]
        if s.kind != "freeride":
            lo = s.target_lo or 0
            watts = lo / 100 * ftp if pct else lo
            rows.append(Item(t("bld.target_start") if s.kind == "ramp" else t("bld.target"),
                             value=f"{lo:.0f}{unit}" + (f" · {watts:.0f} W" if pct else ""),
                             data="num:lo"))
            if s.kind == "ramp":
                hi = s.target_hi if s.target_hi is not None else lo
                rows.append(Item(t("bld.target_end"),
                                 value=f"{hi:.0f}{unit}"
                                 + (f" · {hi / 100 * ftp:.0f} W" if pct else ""),
                                 data="num:hi"))
            rows.append(Item(t("bld.unit"), value=t("bld.unit.pct") if pct
                             else t("bld.unit.watts"), data="cyc:unit"))
        rows += [
            Item(t("bld.cadence"), value=f"{s.cadence_lo} rpm" if s.cadence_lo else "—",
                 data="num:cad"),
            Item(t("bld.cue"), value=s.text_cue or "—", data="text:cue"),
        ]
        self.fit_rows(len(rows))
        rows += self.live_buttons([Item(t("str.duplicate"), action=self._duplicate, button=True),
                                   Item(t("str.remove"), action=self._remove, button=True)])
        self.chrome.set(f"{t('bld.step')} {self.idx + 1}", step_text(s, ftp),
                        t("str.item_footer"))
        self.list.set_items(rows, keep_index=True)

    def cycle(self, field: str, step: int) -> None:
        s = self.s
        ftp = max(1, self.editor.ftp)
        if field == "kind":
            k = self.KINDS[(self.KINDS.index(s.kind) + step) % len(self.KINDS)]
            s.kind = k
            if k == "freeride":
                s.target_type, s.target_lo, s.target_hi = "none", None, None
            elif s.target_type == "none":
                s.target_type, s.target_lo, s.target_hi = "pct_ftp", 75.0, 75.0
            if k == "steady":
                s.target_hi = s.target_lo
        elif field == "unit":
            if s.target_type == "pct_ftp":
                s.target_type = "watts"
                s.target_lo = round((s.target_lo or 0) / 100 * ftp)
                s.target_hi = round((s.target_hi or 0) / 100 * ftp) if s.target_hi else None
            else:
                s.target_type = "pct_ftp"
                s.target_lo = round((s.target_lo or 0) / ftp * 100)
                s.target_hi = round((s.target_hi or 0) / ftp * 100) if s.target_hi else None
        self.editor.dirty = True

    def num_adjust(self, field: str, steps: int, big: bool) -> None:
        s = self.s
        pct = s.target_type == "pct_ftp"
        if field == "duration":
            s.duration_s = max(5, s.duration_s + steps * (60 if big else 15))
        elif field in ("lo", "hi"):
            step = (5 if big else 1) if pct else (25 if big else 5)
            cur = s.target_lo if field == "lo" else (s.target_hi if s.target_hi is not None
                                                     else s.target_lo)
            v = max(0.0, (cur or 0) + steps * step)
            if field == "lo":
                s.target_lo = v
                if s.kind == "steady":
                    s.target_hi = v
            else:
                s.target_hi = v
        elif field == "cad":
            v = (s.cadence_lo or 85) + steps * (10 if big else 5) if s.cadence_lo or steps > 0 \
                else 0
            s.cadence_lo = s.cadence_hi = int(v) if v >= 40 else None
        self.editor.dirty = True

    def num_set(self, field: str, value: float | None) -> None:
        s = self.s
        if field == "duration":
            s.duration_s = max(5, int(round((value or 0) * 60)))   # em minutos: «2,5» = 2:30
        elif field == "lo":
            s.target_lo = value or 0.0
            if s.kind == "steady":
                s.target_hi = s.target_lo
        elif field == "hi":
            s.target_hi = value or 0.0
        elif field == "cad":
            s.cadence_lo = s.cadence_hi = int(value) if value and value >= 40 else None
        self.editor.dirty = True

    def text_input(self, field: str, text: str) -> None:
        self.s.text_cue = (self.s.text_cue or "") + text
        self.editor.dirty = True
        self.enter()

    def text_backspace(self, field: str) -> None:
        self.s.text_cue = (self.s.text_cue or "")[:-1] or None
        self.editor.dirty = True
        self.enter()

    def _duplicate(self) -> None:
        self.editor.steps.insert(self.idx + 1, workouts.Step(**self.s.as_dict()))
        self.editor.dirty = True
        self.app.message(t("str.duplicated"))

    def _remove(self) -> None:
        del self.editor.steps[self.idx]
        self.editor.dirty = True
        self._snap = None
        self.app.pop(force=True)


class RepeatEditor(EditScreen):
    """Bloco de repetição: N × (esforço + recuperação), expandido em passos."""

    def __init__(self, editor: WorkoutEditor):
        super().__init__(editor.app)
        self.editor = editor
        self.v = {"times": 5, "on_s": 180, "on_pct": 110.0, "off_s": 120, "off_pct": 55.0,
                  "cad": 0}

    def enter(self) -> None:
        v = self.v
        ftp = self.editor.ftp
        rows = [
            Item(t("bld.rep.times"), value=f"{v['times']} ×", data="num:times"),
            Item(t("bld.rep.on"), value=wx.duration_text(v["on_s"]), data="num:on_s"),
            Item(t("bld.rep.on_pct"), value=f"{v['on_pct']:.0f}% · {v['on_pct'] / 100 * ftp:.0f} W",
                 data="num:on_pct"),
            Item(t("bld.rep.off"), value=wx.duration_text(v["off_s"]), data="num:off_s"),
            Item(t("bld.rep.off_pct"),
                 value=f"{v['off_pct']:.0f}% · {v['off_pct'] / 100 * ftp:.0f} W",
                 data="num:off_pct"),
            Item(t("bld.cadence"), value=f"{v['cad']} rpm" if v["cad"] else "—",
                 data="num:cad"),
            Item(t("bld.rep.add"), action=self._add),
        ]
        total = v["times"] * (v["on_s"] + v["off_s"])
        self.chrome.set(t("bld.add_repeat"),
                        f"{v['times']} × ({wx.duration_text(v['on_s'])} @ {v['on_pct']:.0f}% + "
                        f"{wx.duration_text(v['off_s'])} @ {v['off_pct']:.0f}%) = {hms(total)}",
                        t("str.item_footer"))
        self.list.set_items(rows, keep_index=True)

    def num_adjust(self, field: str, steps: int, big: bool) -> None:
        v = self.v
        if field == "times":
            v["times"] = max(1, v["times"] + steps)
        elif field in ("on_s", "off_s"):
            v[field] = max(5, v[field] + steps * (60 if big else 15))
        elif field in ("on_pct", "off_pct"):
            v[field] = max(0.0, v[field] + steps * (5 if big else 1))
        elif field == "cad":
            v["cad"] = 0 if v["cad"] + steps * 5 < 40 and steps < 0 else max(
                40, (v["cad"] or 85) + steps * 5)

    def num_set(self, field: str, value: float | None) -> None:
        v = self.v
        if field == "times":
            v["times"] = max(1, int(value or 1))
        elif field in ("on_s", "off_s"):
            v[field] = max(5, int(round((value or 0) * 60)))
        elif field in ("on_pct", "off_pct"):
            v[field] = value or 0.0
        elif field == "cad":
            v["cad"] = int(value) if value and value >= 40 else 0

    def _add(self) -> None:
        v = self.v
        cad = v["cad"] or None
        on = workouts.Step("steady", v["on_s"], "pct_ftp", v["on_pct"], v["on_pct"], cad, cad,
                           text_cue=f"Esforço ({v['on_pct']:.0f}%)")
        off = workouts.Step("steady", v["off_s"], "pct_ftp", v["off_pct"], v["off_pct"],
                            text_cue="Recuperação")
        steps = wx.expand_repeat(v["times"], [on, off])
        for i in range(v["times"]):
            steps[2 * i].text_cue = f"{i + 1}/{v['times']} · esforço {v['on_pct']:.0f}%"
        # inserir antes do retorno à calma, se o último passo for uma rampa a descer
        last = self.editor.steps[-1] if self.editor.steps else None
        at = len(self.editor.steps)
        if last is not None and last.kind == "ramp" and (last.target_hi or 0) < (
                last.target_lo or 0):
            at -= 1
        self.editor.steps[at:at] = steps
        self.editor.dirty = True
        self.app.message(t("bld.rep.added", n=len(steps)))
        self.app.pop()


class ExportScreen(Screen):
    """Exportar um treino para .zwo, .erg, .mrc ou .fit (ou todos)."""

    def __init__(self, app, workout_id: str):
        super().__init__(app)
        self.workout_id = workout_id

    def folder(self) -> Path:
        """`data/out/treinos`."""
        return self.app.out_dir("workouts")

    def enter(self) -> None:
        a = self.app
        row = a.db.workout(self.workout_id)
        if row is None:
            a.pop()
            return
        items = [Item(wx.FORMAT_LABELS[f], action=lambda f=f: self._export([f]))
                 for f in wx.FORMATS]
        items.append(Item(t("bld.export_all"), action=lambda: self._export(list(wx.FORMATS))))
        # (ronda 44) o .fit diretamente no aparelho ligado por USB (Definições → Treinos e
        # importação → Pasta de treinos do aparelho): o Edge comanda o rolo sozinho
        dev = str(a.db.get("device_workouts_dir", "") or "").strip()
        if dev:
            items.append(Item(tr("Enviar para o aparelho (.fit) → {p}",
                                 "Send to the device (.fit) → {p}", p=dev),
                              action=self._send_device, data="device"))
        self.chrome.set(f"{t('bld.export')} · {row['name']}",
                        t("bld.export_where", path=_shown(self.folder(), self.app.data_dir)),
                        self.footer())
        self.list.set_items(items, keep_index=True)

    def _export(self, fmts: list[str]) -> list[Path]:
        a = self.app
        row = a.db.workout(self.workout_id)
        wk = workouts.Workout(row["name"], _steps_from_db(a.db, self.workout_id),
                              row["description"], row["source_format"])
        ftp = a.db.athlete().ftp_w
        out = []
        for f in fmts:
            try:
                out.append(wx.export(wk, f, self.folder(), ftp))
            except Exception as e:
                a.message(f"{t('common.error')}: {e}")
                return out
        a.message(t("bld.exported", files=", ".join(p.name for p in out)))
        self.last_exported = out
        return out

    def _send_device(self) -> Path | None:
        a = self.app
        row = a.db.workout(self.workout_id)
        wk = workouts.Workout(row["name"], _steps_from_db(a.db, self.workout_id),
                              row["description"], row["source_format"])
        folder = str(a.db.get("device_workouts_dir", "") or "").strip()
        try:
            path = wx.send_to_device(wk, folder, a.db.athlete().ftp_w)
        except FileNotFoundError:
            a.message(tr("O aparelho não está ligado (não há a pasta {p})",
                         "The device is not plugged in (no folder {p})", p=folder))
            return None
        except OSError as e:
            a.message(f"{t('common.error')}: {e}")
            return None
        a.message(tr("Enviado para o aparelho: {f} — desliga-o e liga-o para aparecer nos "
                     "treinos", "Sent to the device: {f} — unplug it and turn it on to see it "
                     "in the workouts", f=path.name))
        self.last_exported = [path]
        return path


# ============================================================ recuperação


class RecoveryScreen(Screen):
    """A aplicação fechou a meio de uma sessão: retomar, guardar ou descartar."""

    AGENT = False
    def enter(self) -> None:
        a = self.app
        cps = a.db.checkpoints()
        if not cps:
            a.pop()
            return
        items = []
        for cp in cps:
            sid = cp["session_id"]
            items.append(Item(self._describe(cp), enabled=False))
            items.append(Item(t("recover.resume"), action=lambda c=cp: self._resume(c),
                              data=("resume", sid)))
            items.append(Item(t("recover.save"), action=lambda c=cp: self._save(c),
                              data=("save", sid)))
            items.append(Item(t("recover.discard"), action=lambda c=cp: self._discard(c),
                              data=("discard", sid)))
        self.chrome.set(t("recover.title"), t("recover.sub"), self.footer())
        self.list.set_items(items)
        self.list.index = 1
        self.list._sync()

    def _describe(self, cp: dict) -> str:
        db = self.app.db
        sid = cp["session_id"]
        state = cp["state"]
        when = time.strftime("%Y-%m-%d %H:%M",
                             time.localtime(float(cp["config"].get("start_unix") or 0)))
        if cp["sport"] == "rowing":
            return (f"{t('home.rowing')} · {cp['config'].get('name', '')} · {when} · "
                    f"{hms(state.get('t', 0))} · {state.get('distance_m', 0):.0f} m")
        if cp["sport"] == "endurance":
            from perennia.core import sports as sp
            return (f"{sp.name(cp['config'].get('sport', 'running'))} · "
                    f"{cp['config'].get('name', '')} · {when} · {hms(state.get('t', 0))} · "
                    f"{state.get('distance_m', 0):.0f} m")
        if cp["sport"] == "strength_laps":
            n = db.conn.execute("SELECT COUNT(*) AS n FROM strength_laps WHERE session_id = ?",
                                (sid,)).fetchone()["n"]
            return (f"{t('home.strength')} · {cp['config'].get('name', '')} · {when} · "
                    f"{hms(state.get('t', 0))} · {n} {t('laps.laps')}")
        if cp["sport"] == "strength":
            n = db.conn.execute("SELECT COUNT(*) AS n FROM strength_sets WHERE session_id = ?",
                                (sid,)).fetchone()["n"]
            return (f"{t('home.strength')} · {cp['config'].get('name', '')} · {when} · "
                    f"{hms(state.get('t', 0))} · {n} {t('str.sets').lower()}")
        dv, du = km(state.get("dist_m", 0.0), self.app.units)
        return (f"{t('home.cycling')} · {when} · {hms(state.get('t', 0))} · "
                f"{dv:.2f} {du}")

    def _resume(self, cp: dict) -> None:
        a = self.app
        if cp["sport"] == "endurance":
            from perennia.ui import endurance_screens as es
            a.replace(es.EnduranceSession(a, cp["config"].get("sport", "running"), resume=cp))
        elif cp["sport"] == "rowing":
            from perennia.ui import rowing_screens as rs
            if a.rower is None:
                rs.start_session(a, replace=True, resume=cp)
            else:
                a.replace(rs.RowingSessionScreen(a, resume=cp))
        elif cp["sport"] == "strength_laps":
            from perennia.ui import conditioning_session as cs_
            a.replace(cs_.make(a, cp["config"].get("mode", "free"), resume=cp,
                               plan=cp["config"].get("plan")))
        elif cp["sport"] == "strength":
            a.replace(StrengthSessionScreen(a, resume=cp))
        else:
            a.replace(RideScreen.from_checkpoint(a, cp))

    def _save(self, cp: dict) -> None:
        """Terminar com o que ficou gravado: .fit, resumo e estatísticas."""
        a = self.app
        if cp["sport"] == "endurance":
            from perennia.core import endurance as en
            from perennia.ui import endurance_screens as es
            eng = en.EnduranceEngine(a.db, a.db.athlete(), cp["config"].get("sport", "running"),
                                     workout_id=cp["config"].get("workout_id"),
                                     out_dir=_session_dir(
                                         a, cp["config"].get("sport", "running")), resume=cp)
            a.replace(es.EnduranceSummary(a, eng.finish()))
        elif cp["sport"] == "rowing":
            from perennia.core import rowing as rw
            from perennia.ui import rowing_screens as rs
            cfg = cp["config"]
            eng = rw.RowEngine(a.db, a.db.athlete(), None, workout_id=cfg.get("workout_id"),
                               protocol=cfg.get("protocol"), game_spec=cfg.get("game"),
                               out_dir=_session_dir(a, "rowing"), resume=cp)
            a.replace(rs.RowSummaryScreen(a, eng.finish()))
        elif cp["sport"] == "strength_laps":
            from perennia.core import laps_session as ls
            ses = ls.LapSession(a.db, a.db.athlete(), cp["config"].get("mode", "free"),
                                out_dir=_session_dir(a, "gym"), resume=cp)
            a.replace(LapSummaryScreen(a, ses.finish()))
        elif cp["sport"] == "strength":
            ses = st.StrengthSession(a.db, a.db.athlete(), cp["config"].get("workout_id"),
                                     out_dir=_session_dir(a, "gym"), resume=cp)
            result = ses.finish()
            a.replace(StrengthSummaryScreen(a, result))
        else:
            screen = RideScreen.from_checkpoint(a, cp)
            engine = screen.build_engine()
            result = engine.finish()
            a.replace(SummaryScreen(a, result, None))

    def _discard(self, cp: dict) -> None:
        a = self.app
        sid = cp["session_id"]
        if cp["sport"] in ("strength", "strength_laps"):
            a.db.conn.execute("UPDATE strength_sessions SET status='aborted' WHERE id = ?",
                              (sid,))
            a.db.conn.commit()
        elif cp["sport"] == "rowing":
            a.db.conn.execute("UPDATE row_sessions SET status='aborted' WHERE id = ?", (sid,))
            a.db.conn.commit()
        elif cp["sport"] == "endurance":
            a.db.conn.execute("UPDATE endurance_sessions SET status='aborted' WHERE id = ?",
                              (sid,))
            a.db.conn.commit()
        else:
            a.db.abort_ride(sid)
        a.db.delete_checkpoint(sid)
        a.message(t("recover.discarded"))
        self.enter()

    def on_key(self, symbol: int, modifiers: int) -> bool:
        if symbol == key.ESCAPE:
            return True                       # decidir primeiro
        return super().on_key(symbol, modifiers)

    def on_mouse(self, x: int, y: int) -> bool:
        return self.list.on_mouse_press(x, y)


# ================================================================ Challenge


class ChallengeMenu(Screen):
    """Modo Challenge do ciclismo: fuga, desafio adaptativo e mini-jogos."""

    HAS_BOARD = True

    def side_board(self):
        from perennia.core import boards as boards_mod
        from perennia.core import games as games_mod
        item = self.list.selected
        data = item.data if item is not None else None
        if data == "chase":
            return boards_mod.chase_board(self.app.db, self.app.db.get("chase_level", "normal"))
        if data in games_mod.CLASSES:
            return games_mod.leaderboard(self.app.db, data)
        return boards_mod.Board(t("menu.challenge"), empty=t("board.empty"))

    def enter(self) -> None:
        from perennia.core import games as games_mod
        from perennia.core.i18n import tr
        from perennia.ui.app import ChaseScreen
        a = self.app
        lvl = a.db.get("adaptive_level", 0.9)
        items = [
            Item(t("menu.chase"), detail=tr("foge ao pelotão que acelera a cada minuto",
                                            "escape a bunch that speeds up every minute"),
                 action=lambda: a.push(ChaseScreen(a)), data="chase"),
            Item(t("game.adaptive"), value=tr("nível {l}", "level {l}", l=f"{lvl:.2f}"),
                 detail=t("game.adaptive.desc"),
                 action=lambda: a.push(GameSetup(a, "adaptive")), data="adaptive"),
        ]
        from perennia.core import track_games as tg_
        for key_ in games_mod.GAMES[1:]:                  # a Eliminação clássica fica aqui
            items.append(Item(t(f"game.{key_}"), detail=t(f"game.{key_}.desc"),
                              action=lambda k=key_: a.push(GameSetup(a, k)), data=key_))
        # (ronda 43) a Pista (velódromo de 250 m) e os Crits
        for head, keys in ((tr("Pista", "Track"), tg_.TRACK_GAMES),
                           (tr("Crits", "Crits"), tg_.CRIT_GAMES)):
            items.append(Item(head, header=True))
            for key_ in keys:
                items.append(Item(t(f"game.{key_}"), detail=t(f"game.{key_}.desc"),
                                  action=lambda k=key_: a.push(GameSetup(a, k)), data=key_))
        items.append(Item(tr("Outros", "Others"), header=True))
        from perennia.core import segment_pace as sp_mod
        for key_ in (sp_mod.PACE, sp_mod.KOM):            # Segment Pace e Segment KOM
            items.append(Item(t(f"game.{key_}"), detail=t(f"game.{key_}.desc"),
                              action=lambda k=key_: self._open_pace(k), data=key_))
        self.chrome.set(t("menu.challenge"),
                        tr("Tudo à medida da tua FTP e da tua curva de potência",
                           "All scaled to your FTP and power curve"), self.footer())
        self.list.set_items(items, keep_index=True)


    def _open_pace(self, key_: str) -> None:
        from perennia.ui.pace_screens import PaceSetup
        self.app.push(PaceSetup(self.app, key_))


# o Challenge do ciclismo prepara-se na janela da sessão (nome e «como se
# joga» em cima; duração, bots, rota .gpx com os segmentos do Strava, auto lap)
from perennia.ui.session_setup import GameSetup  # noqa: E402,F401


# ======================================================= treino livre / conditioning


class LapSessionScreen(FinishFlow, EditScreen):
    """Sessão por voltas. À esquerda: abrir voltas e os campos da volta atual;
    à direita: a volta a contar, a FC e as voltas já feitas."""
    KEY_SCOPE = "gym"

    AGENT = False
    IN_SESSION = True
    LAP_LINES = 10

    def __init__(self, app, mode: str = "free", resume: dict | None = None,
                 plan: list | None = None, autolap: dict | None = None,
                 plan_id: str | None = None, challenge: str | None = None):
        super().__init__(app)
        from perennia.core import laps_session as ls
        self.ls = ls
        self.session = ls.LapSession(app.db, app.db.athlete(), mode, sensors=app.hub,
                                     out_dir=_session_dir(app, "gym"), resume=resume,
                                     rower=getattr(app, "rower", None), plan=plan,
                                     autolap=autolap, plan_id=plan_id, challenge=challenge)
        self.start_countdown(resume)
        self.chrome.title.font_size = 18
        self.init_finish()                    # o diálogo de terminar, como no ciclismo
        self._sig = None
        b = self.batch = pyglet.graphics.Batch()
        self.panel = pyglet.shapes.Rectangle(0, 0, 10, 10, color=PANEL, batch=b)
        self.phase_label = make_label("", font_size=26, bold=True, color=ACCENT,
                                      anchor_y="top", batch=b)
        self.hr_label = make_label("", font_size=32, bold=True, color=TEXT, anchor_y="top",
                                   batch=b)
        self.hr_zone_label = make_label("", font_size=13, color=DIM, anchor_y="top",
                                        anchor_x="right", batch=b)
        self.session_label = make_label("", font_size=13, color=DIM, anchor_y="top", batch=b)
        self.lap_lines = [make_label("", font_size=12, color=TEXT, anchor_y="top", batch=b)
                          for _ in range(self.LAP_LINES)]
        # sem relógio no topo: o tempo está no painel e a contagem decrescente das voltas do
        # plano (com bips) abre-se ao centro
        from perennia.ui.widgets import CenterNotice
        self.notice = CenterNotice(app.window)
        self._cue_n: int | None = None
        self._notice_kind = None
        self._layout_panel()
        if resume is None and not self.counting:       # sem contagem (0 s): começa já
            self._auto_start()

    def _auto_start(self) -> None:
        """Como em todas as sessões de ginásio: passados os 15 s o relógio arranca (e, num plano
        de voltas, começa a 1.ª volta)."""
        s = self.session
        if s.started:
            return
        if s.next_planned is not None:
            s.start_planned()
        else:
            s.start()

    def countdown_done(self) -> None:
        self._auto_start()
        self.enter()

    def _list_width(self, w: int) -> int:
        return int(w * 0.44) - 48

    def _layout_panel(self) -> None:
        w, h = self.app.window.width, self.app.window.height
        x = int(w * 0.44) + 24
        top = h - 120
        pw = w - 48 - x
        self.panel.x, self.panel.y, self.panel.width, self.panel.height = x, 96, pw, top - 96
        self.phase_label.x, self.phase_label.y = x + 20, top - 16
        self.hr_label.x, self.hr_label.y = x + 20, top - 60
        self.hr_zone_label.x, self.hr_zone_label.y = x + pw - 20, top - 78
        self.session_label.x, self.session_label.y = x + 20, top - 112
        for i, lab in enumerate(self.lap_lines):
            lab.x, lab.y = x + 20, top - 144 - i * 22
        self.notice.layout()
        self._layout_finish()

    def on_resize(self, w: int, h: int) -> None:
        super().on_resize(w, h)
        self._layout_panel()

    def footer(self) -> str:
        from perennia.core.i18n import tr
        return tr("Espaço/L trabalho ↔ descanso · ←/→ ajustar · escreve números · N saltar "
                  "volta do plano · P pausa · F10 terminar", "Space/L work ↔ rest · ←/→ adjust "
                  "· type numbers · N skip planned lap · P pause · F10 finish")

    def kind_name(self, k: str) -> str:
        return t(f"laps.kind.{k}")

    def enter(self) -> None:
        from perennia.core.i18n import tr
        s = self.session
        order = ("bike", "treadmill", "rowing", "strength", "rest", "cardio") \
            if s.mode == "conditioning" else ("strength", "rest", "treadmill", "rowing", "cardio")
        rows = []
        nxt = s.next_planned
        if not s.started and nxt is None:
            rows.append(Item(tr("▶ Começar", "▶ Start"), action=self._start_clock,
                             detail=tr("o relógio só arranca agora", "the clock starts now")))
        if nxt is not None:
            rows.append(Item(tr("▶ Volta do plano: {k}", "▶ Planned lap: {k}",
                                k=self.ls_text(nxt)),
                             detail=tr("{i} de {n} · Espaço", "{i} of {n} · Space",
                                       i=s.plan_idx + 1, n=len(s.plan)),
                             action=self._next_planned, data="planned"))
        rows += [Item(tr("▶ Nova volta: {k}", "▶ New lap: {k}", k=self.kind_name(k)),
                      action=lambda kk=k: self._new(kk), data=f"new:{k}") for k in order]
        lap = s.editable()
        if lap is not None:
            state = tr("a decorrer", "running") if lap.open else tr("fechada", "closed")
            rows.append(Item(tr("— Volta {n} · {k} · {s} —", "— Lap {n} · {k} · {s} —",
                                n=lap.no, k=self.kind_name(lap.kind), s=state), enabled=False))
            if lap.kind == "strength":
                rows.append(Item(t("str.exercise"), value=lap.name or "—",
                                 action=self._pick_exercise))
                unit = " s" if lap.measure == "time" else ""
                rows.append(Item(t("str.seconds") if lap.measure == "time" else t("str.reps"),
                                 value=f"{lap.reps}{unit}" if lap.reps is not None else "—",
                                 data="num:reps"))
                rows.append(Item(t("str.load"), value=_kg(lap.load_kg), data="num:load_kg"))
            elif lap.kind == "treadmill":
                rows.append(Item(tr("Total no visor (km)", "Total on the display (km)"),
                                 value=f"{lap.odometer_km:.2f} km" if lap.odometer_km is not None
                                 else "—", data="num:odometer_km",
                                 detail=tr("a distância da volta calcula-se: {d}",
                                           "the lap distance is worked out: {d}",
                                           d=f"{lap.distance_km:.2f} km" if lap.distance_km
                                           is not None else "—")))
                rows.append(Item(tr("Velocidade", "Speed"), value=f"{lap.speed_kmh:.1f} km/h"
                                 if lap.speed_kmh is not None else "—", data="num:speed_kmh"))
                rows.append(Item(tr("Inclinação", "Incline"), value=f"{lap.incline_pct:.1f} %"
                                 if lap.incline_pct is not None else "—", data="num:incline_pct"))
            elif lap.kind == "rowing":
                from perennia.io.rower import pace_text
                auto = lap.row.get("auto")
                rows.append(Item(tr("Distância (km)", "Distance (km)"),
                                 value=f"{lap.distance_km:.3f} km" if lap.distance_km else "—",
                                 data="num:distance_km",
                                 detail=(tr("da máquina de remo", "from the rowing machine")
                                         if auto else tr("o que o visor da máquina mostra",
                                                         "what the machine display shows"))
                                 + (f" · {pace_text(lap.pace_s)} /500 m" if lap.pace_s else "")))
                rows.append(Item(tr("Resistência (1–15)", "Resistance (1–15)"),
                                 value=str(lap.resistance or "—"), data="num:resistance"))
                rows.append(Item(tr("Voga (remadas/min)", "Stroke rate (spm)"),
                                 value=f"{lap.spm:.0f}" if lap.spm else "—", data="num:spm"))
            elif lap.kind == "cardio":
                rows.append(Item(tr("Distância (km, opcional)", "Distance (km, optional)"),
                                 value=f"{lap.distance_km:.2f} km" if lap.distance_km else "—",
                                 data="num:distance_km"))
            rows.append(Item(tr("Notas", "Notes"), value=lap.notes or "—", data="text:notes"))
            if lap.open:
                rows.append(Item(tr("Fechar a volta", "Close the lap"), action=self._close))
            rows.append(Item(tr("Apagar a última volta", "Delete the last lap"),
                             action=self._delete_last))
        rows += [Item(tr("Retomar", "Resume") if s.paused else tr("Pausa", "Pause"),
                      button=True, action=self._flow_toggle_pause),
                 Item(tr("Terminar", "Finish"), button=True, primary=True,
                      action=self.ask_finish)]
        self.chrome.set(s.title, tr("{n} voltas · {t}", "{n} laps · {t}", n=len(s.laps),
                                    t=hms(s.t)), self.footer())
        self.list.set_items(rows, keep_index=True)
        self._sig = self._signature()

    def ls_text(self, it: dict) -> str:
        bits = [self.kind_name(it["kind"])]
        if it.get("control") == "erg":
            bits[0] += " · ERG"
        if it.get("name") and it["name"] != self.kind_name(it["kind"]):
            bits.append(it["name"])
        if it.get("seconds"):
            bits.append(hms(it["seconds"]))
        if it.get("km"):
            bits.append(f"{it['km']:g} km")
        if it.get("reps") and it.get("kind") == "strength":
            bits.append(f"{it['reps']}" + (" s" if it.get("measure") == "time" else ""))
        return " · ".join(bits)

    def _start_clock(self) -> None:
        self.session.start()
        self.enter()

    def _next_planned(self) -> None:
        self.session.start_planned()
        self.enter()

    def cancel_countdown(self) -> None:
        self._discard()

    def _discard(self) -> None:
        s = self.session
        s.abort()
        try:
            s.db.conn.execute("DELETE FROM strength_sessions WHERE id = ?", (s.session_id,))
            s.db.conn.commit()
        except Exception:
            pass
        from perennia.core.i18n import tr
        self.app.message(tr("Sessão terminada sem guardar.", "Session ended without saving."))
        self.app.pop()

    def _signature(self):
        s = self.session
        lap = s.editable()
        live = None
        if lap is not None and lap.kind == "rowing" and lap.row.get("auto"):
            live = (round(lap.distance_km or 0, 2), lap.resistance, round(lap.spm or 0))
        return (len(s.laps), s.paused, self.confirming, lap.open if lap else None,
                lap.kind if lap else None, live, s.started, s.plan_idx)

    # ações
    def _new(self, kind: str) -> None:
        self.session.start_lap(kind)
        if kind == "strength" and self.session.current.exercise_id is None:
            self._pick_exercise()
            return
        self._focus_fields()
        self.enter()

    def _focus_fields(self) -> None:
        self.list.index = 5            # o primeiro campo da volta, logo a seguir ao título

    def _pick_exercise(self) -> None:
        def picked(ex):
            self.session.set_exercise(ex)
        self.app.push(ExercisePicker(self.app, picked))

    def _close(self) -> None:
        self.session.close_lap()
        self.enter()

    def _delete_last(self) -> None:
        self.session.delete_last()
        self.enter()

    # --- o fluxo de terminar é o dos outros desportos (session_flow.FinishFlow)

    def _flow_can_pause(self) -> bool:
        return bool(self.session.started)

    def _flow_paused(self) -> bool:
        return bool(self.session.paused)

    def _flow_set_paused(self, paused: bool) -> None:
        if bool(self.session.paused) != paused:
            self.session.toggle_pause()
        self.enter()

    def _flow_toast(self, text: str) -> None:
        self.app.message(text)

    def _skip_block(self) -> None:
        """Saltar a volta do plano que vem a seguir (sem a começar)."""
        skipped = self.session.skip_block()
        if skipped is None:
            self.app.message(tr("Não há volta do plano para saltar", "No planned lap to skip"))
        else:
            self.app.message(tr("Volta do plano saltada: {k}", "Planned lap skipped: {k}",
                                k=self.ls_text(skipped)))
        self.enter()

    def _tag_context(self):
        s = self.session
        if not s.laps:
            return None
        summ = s.summary()
        return ("strength", s.plan_id, False,
                {"load": summ.get("load"), "elapsed_s": summ.get("elapsed_s")})

    def _tags_done(self, info: dict) -> None:
        self.session.tags_chosen = info
        self._finish()

    def cancel_finish(self) -> None:
        super().cancel_finish()
        self.enter()

    def _finish(self) -> None:
        result = self.session.finish()
        self.app.replace(LapSummaryScreen(self.app, result))

    def num_adjust(self, field: str, steps: int, big: bool) -> None:
        self.session.adjust(field, steps, big)

    def num_set(self, field: str, value) -> None:
        self.session.set_field(field, value)

    def text_input(self, field: str, text: str) -> None:
        lap = self.session.editable()
        if lap is not None:
            self.session.set_field("notes", (lap.notes or "") + text)
        self.enter()

    def text_backspace(self, field: str) -> None:
        lap = self.session.editable()
        if lap is not None:
            self.session.set_field("notes", (lap.notes or "")[:-1] or None)
        self.enter()

    def on_key(self, symbol: int, modifiers: int) -> bool:
        if self.confirming or self.pause_popup:   # o diálogo de terminar e o popup «PAUSA»
            return self.finish_key(symbol)
        if self._field("text:") is None:
            if symbol in (key.SPACE, key.L):      # trabalho ↔ descanso (= «Marcar volta»)
                lap = self.session.toggle()
                if lap.kind == "strength" and lap.exercise_id is None:
                    self._pick_exercise()
                    return True
                self.enter()
                return True
            if symbol == key.N:                   # saltar a volta do plano
                self._skip_block()
                return True
            if symbol == key.P:
                self._flow_toggle_pause()
                return True
        if symbol in (key.ESCAPE, key.F10):   # Esc pausa · F10 pergunta (como no ciclismo)
            return self.finish_key(symbol)
        return super().on_key(symbol, modifiers)

    def on_text(self, text: str) -> bool:
        if self.confirming:
            return True
        return super().on_text(text) or True

    def on_mouse(self, x: int, y: int) -> bool:
        handled = self.finish_mouse(x, y)
        return handled if handled is not None else self.list.on_mouse_press(x, y)

    def leave(self) -> None:
        if not self.session.finished:
            self.session.suspend()

    def update(self, dt: float) -> None:
        a = self.app
        a.hub.tick(dt)
        s = self.session
        s.update(dt)
        for kind, data in s.drain_events():
            if kind == "recovered":
                a.message(t("recover.toast"))
            elif kind == "plan_next":
                a.message(tr("Volta seguinte do plano: {k}", "Next planned lap: {k}",
                             k=self.kind_name(data["kind"])))
            elif kind == "plan_done":
                a.message(tr("Plano cumprido!", "Plan done!"))
                self.plan_complete("plan")          # o tempo pára e abre-se o ecrã «concluído»
        if self._signature() != self._sig:
            self.enter()
        self._update_panel()
        self._update_countdown()

    def _update_countdown(self) -> None:
        """Uma volta do plano com duração conta **para trás** (bips nos últimos segundos): o
        número aparece ao centro, com o que é e o que vem a seguir."""
        from perennia.ui.session_flow import drive_cues
        s = self.session
        cur, lp = s.current, getattr(s, "_lap_plan", None)
        live = (s.started and not s.paused and not s.finished and cur is not None
                and lp is not None and lp.get("seconds") and not self.confirming
                and not self.pause_popup and not self.counting)
        if not live:
            drive_cues(self, None, "work", 0.0, None)
            self._cue_n = None
            if self.notice.visible:
                self.notice.hide()
                self._notice_kind = None
            return
        # o bloco do plano conta desde que começou, mesmo que lá dentro abras outras voltas do
        # mesmo desporto (num bloco de ginásio: um exercício, um descanso, outro exercício…)
        done = s.t - getattr(s, "_block_t0", cur.start_t)
        left = float(lp["seconds"]) - done
        kind = "rest" if lp.get("kind") == "rest" else "work"
        self._cue_n = drive_cues(self, ("block", s.plan_idx), kind, done, left)
        nxt = s.next_planned
        sub = tr("A seguir: {k}", "Next: {k}", k=self.ls_text(nxt)) if nxt else \
            tr("Última volta do plano", "Last planned lap")
        step = s.current_step()          # (ronda 26) o passo do bloco em curso e o alvo dele
        if step is not None:
            i, st_, st_left = step
            sub = tr("Passo {i}: {t} · {l}", "Step {i}: {t} · {l}", i=i + 1,
                     t=st_.get("text") or "—", l=hms(float(st_.get("seconds") or 0))) \
                + "  ·  " + sub
            if self._notice_kind != (s.plan_idx, i):
                self._notice_kind = None          # o passo mudou: o aviso refaz-se
        color = _theme.P.accent if lp.get("kind") == "rest" else _theme.P.good
        key_ = (s.plan_idx, step[0]) if step is not None else s.plan_idx
        if self._notice_kind != key_ or not self.notice.visible:
            self._notice_kind = key_
            self.notice.show(self.kind_name(lp.get("kind") or cur.kind).upper(),
                             hms(max(0.0, left)), sub, color)
        else:
            self.notice.update_big(hms(max(0.0, left)), color)

    def _update_panel(self) -> None:
        from perennia.core.i18n import tr
        from perennia.gfx.hud import zone_color
        s = self.session
        cur = s.current
        if s.paused:
            self.phase_label.text, self.phase_label.color = t("str.paused"), DIM
        elif cur is None:
            self.phase_label.text = tr("SEM VOLTA ABERTA", "NO LAP RUNNING")
            self.phase_label.color = TEXT
        else:
            self.phase_label.text = (f"{tr('VOLTA', 'LAP')} {cur.no} · "
                                     f"{self.kind_name(cur.kind).upper()} · "
                                     f"{hms(s.t - cur.start_t)}")
            self.phase_label.color = ACCENT if cur.kind == "rest" else GOOD
        hr, zone = s.hr_bpm, s.hr_zone
        if hr:
            self.hr_label.text = f"{hr} bpm"
            self.hr_label.color = _theme.ink(zone_color(zone or 1, "hr"))
            self.hr_zone_label.text = zone_text(zone, "hr") if zone else ""
        else:
            self.hr_label.text, self.hr_label.color = "— bpm", DIM
            self.hr_zone_label.text = t("str.no_hr")
        summ = s.summary()
        self.session_label.text = tr(
            "Tempo {t} · força {sets} séries, {vol} kg · passadeira {km} km · FC média {hr}",
            "Time {t} · strength {sets} sets, {vol} kg · treadmill {km} km · avg HR {hr}",
            t=hms(s.t), sets=summ["total_sets"], vol=f"{summ['volume_kg']:,.0f}".replace(",", " "),
            km=f"{summ['distance_km']:.2f}", hr=f"{s.avg_hr:.0f}" if s.avg_hr else "—")
        laps = s.laps[-self.LAP_LINES:]
        for i, lab in enumerate(self.lap_lines):
            if i < len(laps):
                lap = laps[len(laps) - 1 - i]
                lab.text = f"{lap.no}. {self.kind_name(lap.kind)} · {hms(lap.seconds)} · " + \
                    lap_text(lap)
                lab.color = TEXT if i else ACCENT
            else:
                lab.text = ""

    def draw(self) -> None:
        super().draw()
        self.batch.draw()
        self.notice.draw()
        self.draw_finish()


def lap_text(lap) -> str:
    parts = []
    if lap.kind == "strength":
        if lap.name:
            parts.append(lap.name)
        if lap.reps is not None:
            parts.append(_amount(lap.reps, lap.measure)
                         + (f" × {_kg(lap.load_kg)}" if lap.load_kg else ""))
        if lap.rpe:
            parts.append(f"RPE {_rpe(lap.rpe)}")
    elif lap.kind == "treadmill":
        if lap.distance_km is not None:
            parts.append(f"{lap.distance_km:.2f} km")
        if lap.speed_kmh:
            parts.append(f"{lap.speed_kmh:.1f} km/h")
        if lap.incline_pct:
            parts.append(f"{lap.incline_pct:.1f} %")
    elif lap.kind == "cardio" and lap.distance_km:
        parts.append(f"{lap.distance_km:.2f} km")
    elif lap.kind == "rowing":
        from perennia.io.rower import pace_text
        if lap.distance_km:
            parts.append(f"{lap.distance_km * 1000:.0f} m")
        if getattr(lap, "pace_s", None):
            parts.append(f"{pace_text(lap.pace_s)} /500 m")
        if getattr(lap, "spm", None):
            parts.append(f"{lap.spm:.0f} spm")
        if getattr(lap, "resistance", None):
            parts.append(f"nível {lap.resistance}")
    if lap.avg_hr:
        parts.append(f"{lap.avg_hr:.0f} bpm")
    return " · ".join(parts)


class LapSummaryScreen(Screen):
    def __init__(self, app, result: dict):
        super().__init__(app)
        self.result = result

    def go_back(self) -> None:
        self.app.reset_to_menu(_gym_hub())

    def enter(self) -> None:
        from perennia.core.i18n import tr
        a = self.app
        r = self.result
        if not r:
            a.reset_to_menu(_gym_hub())
            return
        items = []                 # «Voltar» (em baixo) leva ao menu do ginásio

        def add(label, value):
            items.append(Item(label, value=value, enabled=False))
        add(t("metric.elapsed"), hms(r["elapsed_s"]))
        for k, secs in r["time_by_kind"].items():
            if secs:
                add(f"  {t(f'laps.kind.{k}')}", hms(secs))
        if r["total_sets"]:
            add(t("str.sets"), f"{r['total_sets']} · {r['volume_kg']:,.0f} kg".replace(",", " "))
        if r["distance_km"]:
            add(tr("Distância", "Distance"), f"{r['distance_km']:.2f} km")
        if r.get("avg_hr"):
            add(t("metric.avg_hr"), f"{r['avg_hr']:.0f} bpm · máx {r.get('max_hr') or '—'}")
        if r.get("load"):
            add(t("str.load_total"), f"{r['load']:.0f} · " + t(
                "str.load_src_hr" if r.get("load_source") == "hr" else "str.load_src_rpe"))
        items += conditioning_part_items(r.get("parts") or [])
        for lap in r["laps"]:
            items.append(Item(f"  {lap.no}. {t(f'laps.kind.{lap.kind}')}",
                              value=hms(lap.seconds), detail=lap_text(lap), enabled=False))
        sub = (t("summary.saved_fit", path=r["fit_path"]) if r.get("fit_path")
               else f"{t('common.error')}: o .fit não foi escrito")
        self.chrome.set(t("summary.title"), f"{r.get('title', '')} · {sub}", self.footer())
        fb_item = _feedback().summary_item(self.app, "strength", self.result.get("session_id"))
        if fb_item is not None:
            items.insert(0, fb_item)
        self.list.set_items(items)
        _feedback().maybe_ask(self, "strength", self.result.get("session_id"))


def conditioning_part_items(parts: list[dict]) -> list[Item]:
    """Conditioning (ronda 25): uma linha por desporto — o tempo, os blocos, a distância, a FC
    e o .fit desse desporto (o total tem o seu, no subtítulo)."""
    from pathlib import Path

    from perennia.core import sports as sp_mod
    from perennia.core.i18n import tr
    if not parts:
        return []
    out = [Item(tr("Por desporto · um .fit cada", "By sport · one .fit each"), header=True)]
    for p in parts:
        bits = [tr("{n} blocos", "{n} blocks", n=p.get("blocks") or 0) if (p.get("blocks") or 0)
                != 1 else tr("1 bloco", "1 block")]
        if p.get("distance_km"):
            bits.append(f"{p['distance_km']:.2f} km")
        if p.get("sets"):
            bits.append(tr("{n} séries", "{n} sets", n=p["sets"]))
        if p.get("avg_hr"):
            bits.append(tr("FC {h:.0f}", "HR {h:.0f}", h=p["avg_hr"]))
        bits.append(Path(p["fit_path"]).name if p.get("fit_path")
                    else tr("sem .fit", "no .fit"))
        out.append(Item(f"  {sp_mod.name(p['sport'])} · {p.get('tag', '')}",
                        value=hms(p.get("timer_s") or 0), detail=" · ".join(bits),
                        enabled=False))
    return out


def _feedback():
    from perennia.ui import feedback_screens
    return feedback_screens


def s_zone(session) -> int | None:
    try:
        return session.hr_zone
    except Exception:
        return None


def _hr_color(zone: int):
    from perennia.gfx.hud import zone_color
    return zone_color(zone or 1, "hr")


def _load_screens():
    from perennia.ui import load_screens
    return load_screens


def _evolution():
    from perennia.ui import evolution_screens
    return evolution_screens


def _analysis_screen(app, sid: str):
    from perennia.ui.strength_analysis_screens import StrengthAnalysisScreen
    return StrengthAnalysisScreen(app, sid)


def _exercise_stats_screen(app, eid: int | None = None):
    from perennia.ui.exercise_stats_screens import ExerciseStatsScreen
    return ExerciseStatsScreen(app, eid)


def _fit_text(text: str, width_px: float, size: float) -> str:
    n = max(6, int(width_px / (size * 0.62)))
    return text if len(text) <= n else text[:n - 1].rstrip() + "…"


def _shown(p, data_dir) -> str:
    from perennia.core import folders
    return folders.shown(p, data_dir)


def _session_dir(app, sport: str):
    """`data/out/sessoes/<desporto>`: onde fica o .fit da sessão."""
    from perennia.core import folders
    return folders.session_dir(sport, app.data_dir)
