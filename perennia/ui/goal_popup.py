"""A janela onde se escreve o objetivo de um treino ou de um bloco (no
construtor de treinos, em todos os desportos)."""
from __future__ import annotations

import pyglet
import pyglet.shapes
from pyglet.window import key

from perennia.core.i18n import tr
from perennia.gfx.compat import label as make_label
from perennia.ui.app import PopupMixin, Screen, SnapshotUnsaved
from perennia.ui.widgets import ACCENT, DIM, PANEL, TEXT, Item, set_wrap


class GoalPopup(SnapshotUnsaved, PopupMixin, Screen):
    """Escreve-se o texto (várias linhas se for comprido); Enter guarda, Esc
    cancela (com alterações pergunta primeiro)."""

    W, H = 820, 380
    SEARCH = False
    TEXT_EDITOR = True          # é só para escrever: o Backspace carregado apaga seguido

    def __init__(self, app, title: str, subtitle: str, text: str, limit: int, on_save,
                 multiline: bool = False):
        super().__init__(app)
        self.multiline = multiline
        self.title_text, self.sub_text = title, subtitle
        self.text = text or ""
        self.limit = limit
        self.on_text_saved = on_save
        self.back_button = None
        self._init_popup()
        if multiline:                       # notas e comentários: uma janela maior
            self.set_popup_size(900, 600)
        self.batch = pyglet.graphics.Batch()
        self.box = pyglet.shapes.Rectangle(0, 0, 10, 10, color=PANEL, batch=self.batch)
        self.edge = pyglet.shapes.Rectangle(0, 0, 10, 2, color=ACCENT[:3], batch=self.batch)
        self.body = make_label("", font_size=15, color=TEXT, anchor_y="top", batch=self.batch)
        self.counter = make_label("", font_size=11, color=DIM, anchor_x="right",
                                  batch=self.batch)
        self._place_body()
        self.mark_saved()

    def snapshot_state(self):
        return self.text

    def _place_body(self) -> None:
        p = self.popup
        x, y, w, h = p.x + 24, p.y + 84, p.w - 48, p.h - 176
        self.box.x, self.box.y, self.box.width, self.box.height = x, y, w, h
        self.edge.x, self.edge.y, self.edge.width = x, y, w
        set_wrap(self.body, w - 28)
        self.body.x, self.body.y = x + 14, y + h - 12
        self.counter.x, self.counter.y = x + w - 8, y - 18

    def _place(self) -> None:
        super()._place()
        if hasattr(self, "box"):
            self._place_body()

    def enter(self) -> None:
        self.chrome.set(self.title_text, self.sub_text,
                        tr("Escreve · Enter muda de linha · Del limpa · Esc cancela",
                           "Type · Enter new line · Del clears · Esc cancels")
                        if self.multiline else
                        tr("Escreve · Enter guarda · Del limpa · Esc cancela", "Type · Enter "
                           "saves · Del clears · Esc cancels"))
        self.list.set_items([
            Item(tr("Cancelar", "Cancel"), button=True, action=self.cancel),
            Item(tr("Guardar", "Save"), button=True, primary=True, action=self.save)])
        self._render()

    def _render(self) -> None:
        self.body.text = self.text + "▏"
        self.counter.text = f"{len(self.text)} / {self.limit}"

    def on_text(self, text: str) -> bool:
        clean = "".join(c for c in text if c.isprintable() or (self.multiline and c == "\n")
                        ).replace("\r", "")
        if clean:
            self.text = (self.text + clean)[:self.limit]
            self._render()
        return True

    def on_key(self, symbol: int, modifiers: int) -> bool:
        if symbol == key.BACKSPACE:
            self.text = self.text[:-1]
            self._render()
            return True
        if symbol == key.DELETE:                  # Del limpa tudo (para escrever de novo)
            self.text = ""
            self._render()
            return True
        if symbol in (key.ENTER, key.RETURN):
            if self.multiline:
                self.text = (self.text + "\n")[:self.limit]
                self._render()
            else:
                self.save()
            return True
        if symbol == key.ESCAPE:
            self.cancel()
            return True
        if symbol in (key.UP, key.DOWN, key.TAB, key.LEFT, key.RIGHT):
            return super().on_key(symbol, modifiers)
        return True               # o resto é texto (o Espaço, J, K… não carregam em botões)

    def on_save(self) -> bool:
        self.save()
        return True

    def save(self) -> None:
        value = self.text.strip()
        self.mark_saved()
        self.app.pop(force=True)
        self.on_text_saved(value)

    def cancel(self) -> None:
        if self.has_unsaved():
            self.app.ask_unsaved(self)
        else:
            self.app.pop(force=True)

    def close_outside(self) -> None:
        self.cancel()

    def draw(self) -> None:
        super().draw()
        self.batch.draw()


class PasswordPopup(GoalPopup):
    """Escreve-se uma palavra-passe: aparece como «•••», não fica em lado nenhum (só passa à
    função `on_save` e esquece-se) e Esc cancela sem perguntar."""

    W, H = 640, 300

    def __init__(self, app, title: str, subtitle: str, on_save):
        super().__init__(app, title, subtitle, "", 200, on_save)

    def enter(self) -> None:
        super().enter()
        self.chrome.set(self.title_text, self.sub_text, tr("Esc cancela", "Esc cancels"))
        self.list.set_items([
            Item(tr("Cancelar", "Cancel"), button=True, action=self.cancel),
            Item(tr("Sincronizar", "Sync"), button=True, primary=True, action=self.save)])

    def _render(self) -> None:
        self.body.text = "•" * len(self.text) + "▏"
        self.counter.text = ""

    def has_unsaved(self) -> bool:            # nada a guardar: cancelar não pergunta
        return False

    def save(self) -> None:
        value, self.text = self.text, ""
        self.app.pop(force=True)
        if value:
            self.on_text_saved(value)

    def cancel(self) -> None:
        self.text = ""
        self.app.pop(force=True)


# ------------------------------------------------- notas do treinador (ronda 38)


def notes_item(text: str, on_edit, head: bool = False) -> Item:
    """A linha «Notas do treinador (pré-treino)» dos construtores: à parte do objetivo (o que o
    treino desenvolve), o que ler antes de o fazer — como as notas do treinador do
    TrainingPeaks."""
    first = (text or "").strip().splitlines()[0] if (text or "").strip() else ""
    return Item(tr("Notas do treinador", "Coach notes") if head else
                tr("Notas do treinador (pré-treino)", "Coach notes (pre-workout)"),
                value=(first[:70] + "…" if len(first) > 71 or "\n" in (text or "").strip()
                       else first) or tr("Enter escreve as notas", "Enter writes the notes"),
                data="text:wnotes", head=head, action=on_edit,
                detail="" if head else tr("à parte do objetivo: o que ler antes do treino",
                                          "apart from the goal: what to read before training"))


def edit_notes(app, subtitle: str, text: str, save) -> None:
    """A janela das notas do treinador (várias linhas)."""
    from perennia.core import objectives as ob
    app.push(GoalPopup(app, tr("Notas do treinador (pré-treino)", "Coach notes (pre-workout)"),
                       subtitle, text or "", int(ob.NOTES_LIMIT), save, multiline=True))
