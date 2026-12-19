"""Blocos de interface mínimos, construídos sobre pyglet.

Navegação primeiro pelo teclado — quem está em cima da bicicleta não chega
bem ao rato. As setas movem, Enter escolhe, Esc volta atrás; o rato também
funciona para quem está a preparar a sessão.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

import pyglet
import pyglet.shapes
import pyglet.text

from perennia.core.curves import log_positions, monotone_cubic
from perennia.gfx.compat import label as make_label, line as _line_compat

from perennia.gfx import theme as _theme

# As cores vêm do tema (perennia.gfx.theme). Os nomes curtos são reatribuídos
# quando se muda de tema; os ecrãs novos já nascem com as cores certas.
_V = _theme.short_values()
BG, PANEL, PANEL2, BORDER, GRID = _V["BG"], _V["PANEL"], _V["PANEL2"], _V["BORDER"], _V["GRID"]
HEADER, HEADER_TEXT, HEADER_DIM = _V["HEADER"], _V["HEADER_TEXT"], _V["HEADER_DIM"]
TEXT, DIM, FAINT = _V["TEXT"], _V["DIM"], _V["FAINT"]
ACCENT, ACCENT_TEXT, SELECT = _V["ACCENT"], _V["ACCENT_TEXT"], _V["SELECT"]
GOOD, BAD, WARN, WARN_BG = _V["GOOD"], _V["BAD"], _V["WARN"], _V["WARN_BG"]
DANGER, DANGER_SOFT, TOOLTIP = _V["DANGER"], _V["DANGER_SOFT"], _V["TOOLTIP"]
del _V


def P():
    """A paleta em uso (para os papéis sem nome curto)."""
    return _theme.P

ROW_H = 38


def _scale() -> float:
    from perennia.gfx import compat
    return compat.scale_factor()


def row_height() -> int:
    """A altura de uma linha das listas: cresce com o tamanho da letra (nunca encolhe)."""
    from perennia.gfx import compat
    return int(round(ROW_H * max(1.0, compat.scale_factor())))

# ---------------------------------------------------------- medir o texto

_MEASURE: dict = {}
_FIT_CACHE: dict = {}


_PX_CACHE: dict = {}


def text_px(text: str, size: float, bold: bool = False) -> float:
    """A largura do texto em píxeis, medida com a letra a sério (sem pyglet
    real, uma estimativa por excesso, para nunca passar por cima de nada).
    Medir obriga a compor o texto; as listas medem as mesmas linhas a cada tecla, por isso o
    resultado guarda-se (por texto, tamanho, negrito e escala da letra)."""
    if not text:
        return 0.0
    from perennia.gfx import compat as _compat
    ck = (text, size, bool(bold), _compat.FONT_PCT)
    hit = _PX_CACHE.get(ck)
    if hit is not None:
        return hit
    if len(_PX_CACHE) > 30000:
        _PX_CACHE.clear()
    out = _PX_CACHE[ck] = _text_px(text, size, bold)
    return out


def _text_px(text: str, size: float, bold: bool) -> float:
    from perennia.gfx import compat as _compat
    if getattr(pyglet, "version", "") != "0.0-stub":
        k = (int(size), bool(bold), _compat.FONT_PCT)
        lab = _MEASURE.get(k)
        if lab is None:
            lab = _MEASURE[k] = make_label("", font_size=int(size), bold=bold)
        lab.text = text
        w = getattr(lab, "content_width", None)
        if isinstance(w, (int, float)) and w > 0:
            return float(w)
    return len(text) * size * _compat.scale_factor() * (0.78 if bold else 0.73)


def set_wrap(label, width: float | None) -> None:
    """Liga (com a largura) ou desliga as várias linhas de uma etiqueta. A
    pyglet quer a largura antes de ligar e sem várias linhas antes de a tirar."""
    try:
        if width:
            label.width = width
            label.multiline = True
        else:
            label.multiline = False
            label.width = None
    except Exception:
        pass


def fit_text(text: str, max_px: float, size: float, bold: bool = False) -> str:
    """Corta o texto (com reticências) para caber em `max_px` píxeis."""
    if not text or max_px <= 0:
        return "" if max_px <= 0 else text
    key_ = (text, int(max_px), int(size), bold)
    hit = _FIT_CACHE.get(key_)
    if hit is not None:
        return hit
    if text_px(text, size, bold) <= max_px:
        out = text
    else:
        lo, hi = 0, len(text)
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if text_px(text[:mid].rstrip() + "…", size, bold) <= max_px:
                lo = mid
            else:
                hi = mid - 1
        out = (text[:lo].rstrip() + "…") if lo > 0 else ""
    if len(_FIT_CACHE) > 4000:
        _FIT_CACHE.clear()
    _FIT_CACHE[key_] = out
    return out


def _line(x, y, x2, y2, color, batch):
    return _line_compat(x, y, x2, y2, thickness=2, color=color, batch=batch)


@dataclass
class Item:
    """Uma linha de uma lista: rótulo, valor opcional e ação.

    `button=True`: em vez de uma linha, é um botão de ação na faixa de baixo,
    à direita (Guardar, Cancelar…). Continua na lista para o teclado: ↑↓
    chegam lá e Enter carrega nele.

    `header=True`: um título de secção — numa faixa sombreada, a negrito, e
    as setas saltam-no. As linhas antigas «— Nome —» (desligadas) passam a
    títulos sozinhas."""
    label: str
    value: str = ""
    action: Callable[[], None] | None = None
    detail: str = ""
    enabled: bool = True
    data: object = None
    button: bool = False
    primary: bool = False         # o botão principal (Guardar) fica realçado
    danger: bool = False          # o botão que termina (vermelho, como o Terminar do ciclismo)
    top: bool = False             # botão no topo, à direita (Adicionar, filtros)
    header: bool = False          # título de secção (sombreado, saltado pelas setas)
    head: bool = False            # numa faixa à parte, por cima (ver ListView.head_y)
    cols: tuple = ()              # colunas à frente do valor (à direita): «10», «22 kg»…
    indent: int = 0               # recuo do rótulo (níveis): filhos de um título de secção
    dropdown: object = None       # uma lista de escolha (ver `Dropdown`): Enter/clique abre-a
    tip: str = ""                 # o texto que aparece ao passar o rato por cima (ver Tooltip)
    icon: str = ""                # (ronda 42) o ícone do botão, se não for o do texto
    compact: bool = False         # botão estreito (só o texto e o ícone): os indicadores −/+

    def __post_init__(self):
        if self.top:
            self.button = True
        lab = self.label or ""
        if not self.enabled and not self.button and lab.startswith("— ") and len(lab) > 2:
            self.header = True
        if self.header:
            self.enabled = False
            self.label = lab.removeprefix("— ").removesuffix(" —").strip()

    @property
    def selectable(self) -> bool:
        return not self.header


@dataclass
class Dropdown:
    """Uma lista pendente: as opções, a atual e o que fazer ao escolher.

    Põe-se numa linha (`Item(..., dropdown=Dropdown(...))`): a linha mostra «▾», e Enter ou um
    clique abrem a lista com pesquisa (escreve-se para filtrar). Para escolher entre muitas
    opções — um exercício, uma rota — em vez de andar às setas uma a uma.
    `options` pode ser uma função (a lista só se calcula ao abrir)."""
    options: object                       # list[str] ou função sem argumentos que a devolve
    current: int = 0
    on_pick: Callable[[int], None] | None = None
    title: str | None = None

    def labels(self) -> list[str]:
        opts = self.options() if callable(self.options) else self.options
        return [str(o) for o in opts]


DROPDOWN_MARK = "  ▾"


BUTTON_H = 36
BUTTON_Y = 14
TOP_BUTTON_H = 30


ICON_W = 18                    # o ícone de um botão e o espaço até à etiqueta (8)


def item_button_width(item) -> float:
    """A largura do botão de um Item: a de sempre ou, num indicador compacto, a justa."""
    if getattr(item, "compact", False):
        from perennia.gfx import icons
        label = icons.button_text(item.label)
        return text_px(label, 13, bold=True) + 24 + ICON_W + 8 if label else 46.0
    return button_width(item.label)


def button_width(text: str) -> float:
    """A largura de um botão: etiqueta + ícone (um botão só com ícone é estreito)."""
    from perennia.gfx import icons
    label = icons.button_text(text)
    if not label:
        return 46.0
    return max(116.0, text_px(label, 13, bold=True) + 36 + ICON_W + 8)


class ListView:
    """Lista com seleção, sem barra de deslocamento: quando as linhas não cabem
    na altura, continuam numa coluna ao lado (o ecrã é ocupado na largura).
    Só se nem assim couberem é que se passa à «página» seguinte.

    As linhas com `button=True` não aparecem na lista: são os botões de ação
    da faixa de baixo, à direita."""

    MIN_COL_W = 270
    COL_GAP = 28
    # a descrição de cada opção fica à frente dela, na mesma linha; nas listas
    # grandes (em várias colunas) fica por baixo. None: decide sozinha.
    detail_below: bool | None = None
    # as linhas `head=True` vão lado a lado numa faixa à parte (em `head_y`,
    # de `head_x` com a largura `head_w`), fora das colunas da lista
    head_y: float | None = None
    head_x: float = 48
    head_w: float = 800
    head_stack: bool = False      # as linhas `head` uma por baixo da outra
    head_value_x: float | None = None   # nas linhas `head`: o valor começa aqui (à esquerda,
    #                                   no mesmo sítio em todas), em vez de à direita
    head_cols: int = 1            # com `head_stack`: as linhas `head` numa grelha de N colunas

    def __init__(self, x: int, y: int, width: int, visible_rows: int = 10):
        self.x, self.y, self.width = x, y, width
        self.visible_rows = visible_rows
        self.row_h = row_height()     # a altura de cada linha (o construtor usa menos)
        self.items: list[Item] = []
        self.index = 0
        self.scroll = 0               # primeira linha da página à vista
        self.columns = 1
        self.max_columns: int | None = None    # None: as que couberem na largura
        self.bar_right: float | None = None    # onde acabam os botões (à direita)
        self.bar_y = BUTTON_Y
        self.top_y: float | None = None        # botões do topo (Adicionar, filtros)
        self.on_row: Callable[[Item], bool] | None = None   # Enter/clique numa linha sem ação
        self.cyc_dropdown = False     # as linhas «cyc:» são listas pendentes (ver EditScreen)
        self.batch = pyglet.graphics.Batch()
        self._rows = []
        self._buttons = []
        self._cells: list[tuple[int, float, float, float]] = []   # (índice, x, y, largura)
        self._button_rects: list[tuple[int, float, float, float]] = []
        self.page_label = make_label("", font_size=10, color=DIM, anchor_x="right",
                                     anchor_y="center", batch=self.batch)
        # a mudança de página (ronda 39): ◀ Página 1 de 3 ▶, sempre no mesmo sítio — na faixa
        # de baixo, logo à direita do «Voltar» (`page_x`). Clique, ou Ctrl+↓/↑ (Ctrl+PgDn/PgUp).
        self.page_x: float = 180
        self.last_row: Item | None = None
        self.pages = 1
        self._page_rects: list[tuple[int, float, float]] = []      # (passo, x, largura)
        self.pg_bg = [pyglet.shapes.Rectangle(0, 0, 0, BUTTON_H, color=PANEL, batch=self.batch)
                      for _ in range(2)]
        self.pg_edge = [pyglet.shapes.Rectangle(0, 0, 0, BUTTON_H + 2, color=BORDER,
                                                batch=self.batch) for _ in range(2)]
        for e, b in zip(self.pg_edge, self.pg_bg):      # a borda por baixo do fundo
            e.opacity = b.opacity = 0
        self.pg_arrow = [make_label("", font_size=13, bold=True, color=TEXT, anchor_x="center",
                                    anchor_y="center", batch=self.batch) for _ in range(2)]
        self.pg_text = make_label("", font_size=12, bold=True, color=TEXT, anchor_x="center",
                                  anchor_y="center", batch=self.batch)
        self._add_rows(visible_rows)

    COL_W = 112                       # a largura de cada coluna extra (`Item.cols`)
    INDENT_PX = 22                    # o recuo de um nível (`Item.indent`)

    def _place_cols(self, label, item: Item, x: float, col_w: float, row_y: float) -> None:
        """As colunas à frente do valor (por exemplo, repetições e carga de um exercício)."""
        cl = getattr(label, "_cols", None)
        if cl is None:
            cl = label._cols = []
        want = list(item.cols)
        while len(cl) < len(want):
            cl.append(make_label("", font_size=13, color=DIM, anchor_x="right",
                                 anchor_y="center", batch=self.batch))
        for j, lab in enumerate(cl):
            if j < len(want):
                lab.text = want[j]
                lab.x = x + col_w - 96 - (len(want) - 1 - j) * self.COL_W
                lab.y = row_y
                lab.bold = bool(item.header)
                lab.color = TEXT if (item.enabled and not item.header) else DIM
            else:
                lab.text = ""

    def _add_rows(self, n: int) -> None:
        for _ in range(n):
            highlight = pyglet.shapes.Rectangle(0, 0, self.width, row_height() - 4,
                                                color=SELECT, batch=self.batch)
            highlight.opacity = 0
            highlight._bar = pyglet.shapes.Rectangle(0, 0, 3, ROW_H - 4, color=ACCENT[:3],
                                                     batch=self.batch)
            highlight._bar.opacity = 0
            label = make_label("", font_size=14, color=TEXT,
                                      anchor_y="center", batch=self.batch)
            value = make_label("", font_size=13, color=DIM,
                                      anchor_x="right", anchor_y="center",
                                      batch=self.batch)
            detail = make_label("", font_size=11, color=DIM,
                                       anchor_y="center", batch=self.batch)
            # os títulos de secção: a negrito, numa faixa sombreada (`highlight`)
            label._head = make_label("", font_size=13, bold=True, color=TEXT,
                                     anchor_y="center", batch=self.batch)
            self._rows.append((highlight, label, value, detail))

    def _add_button(self) -> None:
        outline = pyglet.shapes.Rectangle(0, 0, 10, BUTTON_H + 2, color=BORDER, batch=self.batch)
        bg = pyglet.shapes.Rectangle(0, 0, 10, BUTTON_H, color=PANEL, batch=self.batch)
        lab = make_label("", font_size=13, bold=True, color=TEXT, anchor_x="left",
                         anchor_y="center", batch=self.batch)
        lab._icon = None                     # o ícone da ação (ver perennia.gfx.icons.button_icon)
        lab._icon_name = ""
        self._buttons.append((outline, bg, lab))

    def set_visible_rows(self, n: int) -> None:
        """Ao mudar o tamanho da janela: tantas linhas desenhadas quantas cabem."""
        n = max(1, n)
        if n > len(self._rows):
            self._add_rows(n - len(self._rows))
        elif n < len(self._rows):
            for highlight, label, value, detail in self._rows[n:]:
                for obj in (highlight, highlight._bar, label, label._head, value, detail):
                    try:
                        obj.delete()
                    except Exception:
                        pass
            self._rows = self._rows[:n]
        self.visible_rows = n
        self._sync()

    # ------------------------------------------------------------ pesquisa
    #
    # A pesquisa do canto superior direito filtra as linhas enquanto se
    # escreve: ficam as que têm o texto no rótulo, no valor ou na descrição
    # (sem ligar a maiúsculas nem a acentos), os títulos das secções onde
    # sobra alguma e os botões.

    query: str = ""
    all_items: list = []

    @staticmethod
    def norm(text: str) -> str:
        import unicodedata
        s = unicodedata.normalize("NFKD", str(text or "")).lower()
        return "".join(c for c in s if not unicodedata.combining(c))

    def matches(self, it: Item, words: list[str]) -> bool:
        hay = self.norm(" ".join((it.label or "", it.value or "", it.detail or "")))
        return all(w in hay for w in words)

    def _filtered(self, items: list[Item]) -> list[Item]:
        words = self.norm(self.query).split()
        if not words:
            return list(items)
        keep = [it.button or (not it.header and self.matches(it, words)) for it in items]
        # um título fica se alguma linha da sua secção ficou
        for i, it in enumerate(items):
            if it.header:
                j = i + 1
                while j < len(items) and not items[j].header:
                    if keep[j] and not items[j].button:
                        keep[i] = True
                        break
                    j += 1
        return [it for it, k in zip(items, keep) if k]

    def set_query(self, query: str) -> None:
        cur = self.selected
        self.query = query
        self.items = self._filtered(self.all_items)
        self.index = self.items.index(cur) if cur in self.items else 0
        self.scroll = 0
        if self.items and self.items[self.index].header:
            self.index = self._next_selectable(self.index, 1)
        self._sync()

    @property
    def hidden_count(self) -> int:
        return sum(1 for it in self.all_items if not it.button and not it.header) - \
            sum(1 for it in self.items if not it.button and not it.header)

    def set_items(self, items: list[Item], keep_index: bool = False) -> None:
        self.all_items = list(items)
        items = self._filtered(items)
        self.items = items
        if not keep_index or self.index >= len(items):
            self.index = 0
            self.scroll = 0
        if self.items and self.items[self.index].header:
            self.index = self._next_selectable(self.index, 1)
        self._sync()

    def _next_selectable(self, start: int, step: int) -> int:
        """O índice seguinte (ou anterior) que não é título; os títulos saltam-se."""
        n = len(self.items)
        i = start
        for _ in range(n):
            if not self.items[i].header:
                return i
            i = (i + (1 if step >= 0 else -1)) % n
        return start

    # ------------------------------------------------------------- arrumar

    def row_indices(self) -> list[int]:
        return [i for i, it in enumerate(self.items) if not it.button
                and not (it.head and self.head_y is not None)]

    def head_indices(self) -> list[int]:
        if self.head_y is None:
            return []
        return [i for i, it in enumerate(self.items) if it.head and not it.button]

    def button_indices(self) -> list[int]:
        return [i for i, it in enumerate(self.items) if it.button]

    def _columns_for(self, n: int) -> int:
        per = max(1, self.visible_rows)
        fit = max(1, int((self.width + self.COL_GAP) // (self.MIN_COL_W + self.COL_GAP)))
        if self.max_columns is not None:
            fit = max(1, min(fit, self.max_columns))
        return max(1, min(fit, -(-n // per)))

    def _sync(self) -> None:
        rows = self.row_indices()
        if 0 <= self.index < len(self.items) and not self.items[self.index].button:
            self.last_row = self.items[self.index]   # a última linha escolhida (não um botão)
        per = max(1, self.visible_rows)
        cols = self._columns_for(len(rows))
        self.columns = cols
        page = per * cols
        if self.index in rows:
            pos = rows.index(self.index)
            self.scroll = (pos // page) * page
        self.scroll = max(0, min(self.scroll, max(0, len(rows) - 1)))
        self.scroll -= self.scroll % page
        shown = rows[self.scroll:self.scroll + page]
        heads = self.head_indices()
        need = len(shown) + len(heads)
        if need > len(self._rows):
            self._add_rows(need - len(self._rows))
        col_w = (self.width - self.COL_GAP * (cols - 1)) / cols
        # onde vai cada linha: (índice, x, y, largura, coluna)
        slots = []
        for k, idx in enumerate(shown):
            c, r = divmod(k, per)
            slots.append((idx, self.x + c * (col_w + self.COL_GAP), self.y - r * self.row_h,
                          col_w, c))
        if heads and self.head_stack:
            hc = max(1, int(self.head_cols))
            hw = (self.head_w - self.COL_GAP * (hc - 1)) / hc
            for j, idx in enumerate(heads):
                r, c = divmod(j, hc)
                slots.append((idx, self.head_x + c * (hw + self.COL_GAP),
                              self.head_y - r * self.row_h, hw, "h"))
        elif heads:
            hw = (self.head_w - self.COL_GAP * (len(heads) - 1)) / len(heads)
            for j, idx in enumerate(heads):
                slots.append((idx, self.head_x + j * (hw + self.COL_GAP), self.head_y, hw,
                              "h"))
        below = self.detail_below if self.detail_below is not None else cols > 1
        # à frente das opções: as descrições de uma coluna começam todas no
        # mesmo sítio, logo a seguir ao rótulo mais comprido (até metade)
        detail_x: dict[int, float] = {}
        if not below:
            for c in range(cols):
                col = [self.items[i] for i in shown[c * per:(c + 1) * per]]
                widest = max([text_px(it.label, 14) + it.indent * self.INDENT_PX
                              for it in col if it.detail and not it.header] + [0.0])
                detail_x[c] = min(max(widest + 28, 150.0), col_w * 0.5)
        self._cells = []
        for k, (highlight, label, value, detail) in enumerate(self._rows):
            head = label._head
            if k >= len(slots):
                highlight.opacity = highlight._bar.opacity = 0
                label.text = value.text = detail.text = head.text = ""
                for lab in getattr(label, "_cols", ()):
                    lab.text = ""
                continue
            idx, x, row_y, col_w, c = slots[k]
            self._cells.append((idx, x, row_y, col_w))
            item = self.items[idx]
            highlight.x, highlight.y = x - 10, row_y - self.row_h // 2 + 2
            highlight.height = highlight._bar.height = self.row_h - 4
            highlight.width = col_w + 20
            if item.header:
                highlight.color = PANEL2
                highlight.opacity = 255
                highlight._bar.opacity = 0
            else:
                highlight.color = SELECT
                highlight.opacity = 255 if idx == self.index else 0
                highlight._bar.opacity = highlight.opacity
            highlight._bar.x, highlight._bar.y = highlight.x, highlight.y
            mark = DROPDOWN_MARK if item.value and self.is_dropdown(item) and item.enabled else ""
            # o valor nunca sai da linha: fica com o que o rótulo deixar (pelo menos 40 %) e, se
            # ainda for comprido, corta-se com reticências
            avail = col_w - 18 - self.COL_W * len(item.cols)
            lab_w = text_px(item.label, 13 if item.header else 14, item.header) \
                + item.indent * self.INDENT_PX
            v_max = min(avail * 0.8, max(avail * 0.4, avail - lab_w))
            head_left = c == "h" and self.head_stack and self.head_value_x is not None
            if head_left:                      # o valor vai do head_value_x até ao fim
                v_max = col_w - self.head_value_x - 8
            shown_value = (fit_text(item.value, v_max - text_px(mark, 13), 13) + mark
                           if item.value else "")
            value.text = shown_value
            if c == "h" and self.head_stack and self.head_value_x is not None:
                value.anchor_x = "left"
                value.x, value.y = x + self.head_value_x, row_y
            else:
                value.anchor_x = "right"
                value.x, value.y = x + col_w, row_y
            # o rótulo e a nota não podem passar por baixo do valor à direita
            free = col_w - text_px(shown_value, 13) - 18 - self.COL_W * len(item.cols)
            d = item.detail or ""
            if item.header:
                label.text = ""
                head.text = fit_text(item.label, free, 13, bold=True)
                head.x, head.y = x, row_y + (6 if d and below else 0)
                head.color = TEXT
            else:
                head.text = ""
                label.color = (TEXT if item.enabled else DIM) if idx != self.index \
                    else ACCENT
            ind = item.indent * self.INDENT_PX
            if head_left:                      # rótulo à esquerda, valor a seguir: sem nota
                label.text = fit_text(item.label, self.head_value_x - 12 - ind, 14)
                label.x, label.y = x + ind, row_y
                detail.text = ""
            elif below or not d:
                if not item.header:
                    label.text = fit_text(item.label, free - ind, 14)
                    label.x, label.y = x + ind, row_y + (6 if d else 0)
                detail.text = fit_text(d, free, 11)
                detail.x, detail.y = x, row_y - 12
            else:
                dx = x + (detail_x.get(c, 150.0) if not item.header and c != "h"
                          else text_px(item.label, 13 if item.header else 14,
                                       bold=item.header) + 24)
                if not item.header:
                    label.text = fit_text(item.label, dx - x - 12 - ind, 14)
                    label.x, label.y = x + ind, row_y
                room = x + free - dx
                detail.text = fit_text(d, room, 11) if room > 40 else ""
                detail.x, detail.y = dx, row_y
            self._place_cols(label, item, x, col_w, row_y)
        pages = -(-len(rows) // page) if rows else 1
        self.pages = pages
        self.page_label.text = ""
        self._place_pager(self.scroll // page + 1, pages)
        self._sync_buttons()

    PAGER_W = 220                     # a largura do «◀ Página 1 de 3 ▶»

    @property
    def page_w(self) -> float:
        """Quanto ocupa a mudança de página na faixa de baixo (0 sem páginas)."""
        return self.PAGER_W + 16 if self.pages > 1 else 0.0

    def _place_pager(self, cur: int, pages: int) -> None:
        from perennia.core.i18n import tr
        on = pages > 1
        self._page_rects = []
        x0, y = self.page_x, self.bar_y
        bw = 44
        for k, (step, x) in enumerate(((-1, x0), (1, x0 + self.PAGER_W - bw))):
            enabled = on and ((step < 0 and cur > 1) or (step > 0 and cur < pages))
            self.pg_bg[k].x, self.pg_bg[k].y, self.pg_bg[k].width = x, y, bw
            self.pg_edge[k].x, self.pg_edge[k].y, self.pg_edge[k].width = x - 1, y - 1, bw + 2
            self.pg_bg[k].opacity = 255 if on else 0
            self.pg_edge[k].opacity = 255 if on else 0
            self.pg_arrow[k].text = ("◀" if step < 0 else "▶") if on else ""
            self.pg_arrow[k].color = TEXT if enabled else DIM
            self.pg_arrow[k].x, self.pg_arrow[k].y = x + bw / 2, y + BUTTON_H / 2
            if on:
                self._page_rects.append((step, x, bw))
        self.pg_text.text = tr("Página {a} de {b}", "Page {a} of {b}", a=cur, b=pages) \
            if on else ""
        self.pg_text.x, self.pg_text.y = x0 + self.PAGER_W / 2, y + BUTTON_H / 2

    def page(self, step: int) -> bool:
        """Passa à página seguinte (+1) ou anterior (−1); False se não houver."""
        rows = self.row_indices()
        per = max(1, self.visible_rows) * max(1, self.columns)
        if len(rows) <= per:
            return False
        target = self.scroll + step * per
        if target < 0 or target >= len(rows):
            return False
        for idx in rows[target:target + per]:
            it = self.items[idx]
            if it.enabled and not it.header:
                self.index = idx
                break
        else:
            self.index = rows[target]
        self.scroll = target
        self._sync()
        return True

    def _sync_buttons(self) -> None:
        # todos os botões em baixo, à direita; os que eram «do topo» (Adicionar,
        # Novo…) ficam à esquerda dos outros
        bottom = [i for i in self.button_indices() if self.items[i].top] + \
            [i for i in self.button_indices() if not self.items[i].top]
        top: list[int] = []
        while len(self._buttons) < len(bottom) + len(top):
            self._add_button()
        self._button_rects = []
        right = self.bar_right if self.bar_right is not None else self.x + self.width
        places = []
        widths = [item_button_width(self.items[i]) for i in bottom]
        # (ronda 39) não passam por cima do «Voltar» nem da mudança de página: se não cabem,
        # encolhem todos por igual e a etiqueta fica com «…»
        left = self.page_x + (self.page_w if self.pages > 1 else 0)
        gaps = 10 * max(0, len(bottom) - 1)
        room = right - left - gaps
        if widths and sum(widths) > room > 0:
            # (ronda 43) os indicadores (os valores dos seletores) e os botões só com ícone
            # não encolhem — o número não pode ficar com «…»; encolhem os outros
            fixed = [getattr(self.items[i], "compact", False) or w <= 56.0
                     for i, w in zip(bottom, widths)]
            shrink = sum(w for w, f in zip(widths, fixed) if not f)
            k = (room - sum(w for w, f in zip(widths, fixed) if f)) / shrink if shrink else 1.0
            widths = [w if f else min(w, max(56.0, w * k))      # nunca alarga um botão
                      for w, f in zip(widths, fixed)]
        x = max(left, right - (sum(widths) + gaps))             # nunca sai pela esquerda
        for i, bw in zip(bottom, widths):
            places.append((i, x, bw, self.bar_y, BUTTON_H))
            x += bw + 10
        # em cima, à direita, alinhados à mesma margem dos de baixo
        ty = self.top_y if self.top_y is not None else self.y + 40
        widths = [max(90.0, button_width(self.items[i].label) - 16) for i in top]
        x = right - (sum(widths) + 8 * max(0, len(top) - 1))
        for i, bw in zip(top, widths):
            places.append((i, x, bw, ty, TOP_BUTTON_H))
            x += bw + 8
        for k, (outline, bg, lab) in enumerate(self._buttons):
            if k >= len(places):
                outline.opacity = bg.opacity = 0
                lab.text = ""
                if lab._icon is not None:
                    lab._icon.opacity = 0
                continue
            idx, x, bw, y, bh = places[k]
            item = self.items[idx]
            on = idx == self.index
            bg.x, bg.y, bg.width, bg.height = x, y, bw, bh
            outline.x, outline.y, outline.width = x - 1, y - 1, bw + 2
            outline.height = bh + 2
            hot = item.danger and item.enabled
            outline.color = _theme.P.danger[:3] if hot else \
                ACCENT[:3] if (on or item.primary) else BORDER
            bg.color = _theme.P.danger[:3] if hot else \
                ACCENT[:3] if item.primary and item.enabled else (SELECT if on else PANEL)
            outline.opacity = bg.opacity = 255
            from perennia.gfx import icons
            text = icons.button_text(item.label)
            lab.font_size = 13 if bh >= BUTTON_H else 11
            if text and item_button_width(item) > bw + 0.5:        # encolhido: cabe com «…»
                text = fit_text(text, max(20.0, bw - 36 - ICON_W - 8), lab.font_size,
                                bold=True)
            lab.text = text
            if (item.primary or item.danger) and item.enabled:
                lab.color = ACCENT_TEXT
            else:
                lab.color = ACCENT if on else (TEXT if item.enabled else DIM)
            # o ícone (sempre o mesmo para a mesma ação) e a etiqueta, juntos e ao centro
            size = ICON_W if bh >= BUTTON_H else 14
            content = size + (8 + text_px(text, lab.font_size, bold=True) if text else 0)
            start = x + (bw - content) / 2
            name = item.icon or icons.button_icon(item.label)
            if lab._icon_name != name:
                if lab._icon is not None:
                    try:
                        lab._icon.delete()
                    except Exception:
                        pass
                lab._icon = icons.sprite(name, 0, 0, size, batch=self.batch, opacity=235)
                lab._icon_name = name
            if lab._icon is not None:
                lab._icon.x, lab._icon.y = start, y + (bh - size) / 2
                lab._icon.opacity = 235 if item.enabled else 110
                icons.set_tint(lab._icon, ACCENT_TEXT if (item.primary or item.danger)
                               and item.enabled
                               else (ACCENT if on else (TEXT if item.enabled else DIM)))
            lab.x, lab.y = start + size + 8, y + bh / 2
            self._button_rects.append((idx, x, bw, y, bh))

    @property
    def buttons_left(self) -> float | None:
        """Onde começam os botões de ação (para o rodapé não lhes passar por cima)."""
        low = [r for r in self._button_rects if r[4] >= BUTTON_H and r[3] < 200]
        if not low:
            return None
        return min(r[1] for r in low)

    @property
    def has_top_buttons(self) -> bool:
        return False                  # os botões ficam todos em baixo, à direita

    @property
    def selected(self) -> Item | None:
        if 0 <= self.index < len(self.items):
            return self.items[self.index]
        return None

    def move(self, step: int) -> None:
        if not self.items:
            return
        self.index = self._next_selectable((self.index + step) % len(self.items), step)
        self._sync()

    def select_data(self, data) -> bool:
        for i, it in enumerate(self.items):
            if it.data == data:
                self.index = i
                self._sync()
                return True
        return False

    def is_dropdown(self, item: Item) -> bool:
        """A linha abre uma lista pendente (mostra «▾»)?"""
        if item.dropdown is not None:
            return True
        return bool(self.cyc_dropdown and item.action is None and isinstance(item.data, str)
                    and item.data.startswith("cyc:"))

    def activate(self) -> None:
        item = self.selected
        if item is None or not item.enabled or item.header:
            return
        if item.action is not None:
            item.action()
        elif self.on_row is not None:
            self.on_row(item)

    def press_button(self, which: str = "primary") -> bool:
        """Carrega no botão principal (Ctrl+S) — devolve False se não houver."""
        for i in self.button_indices():
            it = self.items[i]
            if (which == "primary" and it.primary) and it.enabled and it.action is not None:
                self.index = i
                self._sync()
                it.action()
                return True
        return False

    def item_at(self, mx: float, my: float) -> int | None:
        """O índice da linha (ou do botão) debaixo do rato, ou None."""
        for idx, x, bw, y, bh in self._button_rects:
            if x <= mx <= x + bw and y <= my <= y + bh:
                return idx
        for idx, x, row_y, col_w in self._cells:
            top = row_y + self.row_h // 2
            if top - self.row_h <= my <= top and x - 10 <= mx <= x + col_w + 10:
                return idx
        return None

    def tip_at(self, mx: float, my: float) -> str:
        """O texto do rato por cima (`Item.tip`) da linha debaixo do rato."""
        idx = self.item_at(mx, my)
        if idx is None or idx >= len(self.items):
            return ""
        return self.items[idx].tip or ""

    def on_mouse_press(self, mx: int, my: int) -> bool:
        for step, x, bw in self._page_rects:              # ◀ ▶ da mudança de página
            if x <= mx <= x + bw and self.bar_y <= my <= self.bar_y + BUTTON_H:
                self.page(step)
                return True
        for idx, x, bw, y, bh in self._button_rects:
            if x <= mx <= x + bw and y <= my <= y + bh:
                self.index = idx
                self._sync()
                self.activate()
                return True
        for idx, x, row_y, col_w in self._cells:
            top = row_y + self.row_h // 2
            bottom = top - self.row_h
            if bottom <= my <= top and x - 10 <= mx <= x + col_w + 10:
                if self.items[idx].header:
                    return True                  # um título não se escolhe
                self.index = idx
                self._sync()
                self.activate()
                return True
        return False

    def draw(self) -> None:
        self.batch.draw()


class SearchBox:
    """A pesquisa do canto superior direito: filtra a lista da tab enquanto se
    escreve. Ctrl+F (ou /, ou um clique) para escrever; Esc limpa; Enter ou ↓
    voltam à lista com o filtro."""

    W, H = 300, 30

    def __init__(self):
        from perennia.gfx import icons
        self.batch = pyglet.graphics.Batch()
        self.outline = pyglet.shapes.Rectangle(0, 0, self.W + 2, self.H + 2, color=BORDER,
                                               batch=self.batch)
        self.bg = pyglet.shapes.Rectangle(0, 0, self.W, self.H, color=PANEL, batch=self.batch)
        self.icon = icons.sprite("search", 0, 0, 16, batch=self.batch, opacity=200,
                                 tint=_theme.P.dim)
        self.label = make_label("", font_size=12, color=DIM, anchor_y="center",
                                batch=self.batch)
        self.count = make_label("", font_size=10, color=DIM, anchor_x="right",
                                anchor_y="center", batch=self.batch)
        self.focused = False
        self.text = ""
        self.x = self.y = 0.0
        self.h = self.H

    def place(self, right: float, top: float, width: float | None = None,
              height: float | None = None) -> None:
        w = width or self.W
        self.h = height or self.H
        self.x, self.y = right - w, top - self.h
        self.bg.x, self.bg.y, self.bg.width, self.bg.height = self.x, self.y, w, self.h
        self.outline.x, self.outline.y = self.x - 1, self.y - 1
        self.outline.width, self.outline.height = w + 2, self.h + 2
        if self.icon is not None:
            self.icon.x, self.icon.y = self.x + 8, self.y + (self.h - 16) / 2
        self.label.x, self.label.y = self.x + 32, self.y + self.h / 2
        self.count.x, self.count.y = self.x + w - 8, self.y + self.h / 2
        self._w = w

    def refresh(self, hidden: int = 0) -> None:
        from perennia.core.i18n import tr
        if self.text:
            shown = self.text + ("▏" if self.focused else "")
            self.label.color = TEXT
        else:
            shown = (tr("Escreve para filtrar…", "Type to filter…") if self.focused
                     else tr("Pesquisar · Ctrl+F", "Search · Ctrl+F"))
            # sem texto não há contagem à direita: o convite pode ir até perto da borda
            room = getattr(self, "_w", self.W) - 44
            if not self.focused and text_px(shown, 12) > room:
                shown = tr("Pesquisar", "Search")         # (ronda 56) estreita: sem o atalho
            self.label.color = DIM if not self.focused else TEXT
            self.label.text = fit_text(shown, room, 12)
            self.count.text = ""
            self.outline.color = ACCENT[:3] if self.focused else BORDER
            return
        self.label.text = fit_text(shown, getattr(self, "_w", self.W) - 84, 12)
        self.count.text = (f"−{hidden}" if hidden else "") if self.text else ""
        self.outline.color = ACCENT[:3] if self.focused else BORDER

    def hit(self, mx: float, my: float) -> bool:
        return self.x <= mx <= self.x + getattr(self, "_w", self.W) and \
            self.y <= my <= self.y + self.h

    def draw(self) -> None:
        self.batch.draw()


class Chrome:
    """Título, subtítulo e rodapé com as teclas disponíveis."""

    def __init__(self, window):
        self.window = window
        self.batch = pyglet.graphics.Batch()
        self.title = make_label("", font_size=26, bold=True,
                                       color=TEXT, anchor_y="top", batch=self.batch)
        self.subtitle = make_label("", font_size=13, color=DIM,
                                          anchor_y="top", batch=self.batch)
        self.footer = make_label("", font_size=11, color=DIM,
                                        batch=self.batch)
        self.agent_hint = make_label("", font_size=10, color=DIM, anchor_x="right",
                                     batch=self.batch)
        self.footer_x = 48
        self.footer_full = ""
        self.footer_limit: float | None = None      # onde começam os botões de ação
        self.layout()

    def layout(self) -> None:
        w, h = self.window.width, self.window.height
        self.title.x, self.title.y = 48, h - 40
        self.subtitle.x, self.subtitle.y = 48, h - 78
        self.footer.x, self.footer.y = self.footer_x, 26
        # a dica do agente fica em cima, à direita: em baixo estão os botões
        self.agent_hint.x, self.agent_hint.y = w - 48, h - 52

    def set(self, title: str, subtitle: str = "", footer: str = "") -> None:
        self.title.text = title
        self.subtitle.text = subtitle
        self.footer_full = footer
        self._fit_footer()

    def set_footer_limit(self, x_right: float | None) -> None:
        if x_right != self.footer_limit:
            self.footer_limit = x_right
            self._fit_footer()

    def _fit_footer(self) -> None:
        right = self.footer_limit if self.footer_limit is not None else self.window.width - 48
        self.footer.text = _fit(self.footer_full, max(60.0, right - 20 - self.footer_x), 11)

    def draw(self) -> None:
        self.batch.draw()


class Chart:
    """Gráfico de barras ou de linha para as estatísticas.

    Mostra os valores no eixo vertical (três marcas), as legendas no eixo do
    tempo, e deixa escolher um ponto — com o rato (`hit`) ou com as setas
    (`select`) — para ver o pormenor numa caixa por cima do gráfico.
    """

    MAX_MARKS = 64            # as voltas que cabem marcadas no gráfico (as mais recentes)

    def __init__(self, x: int, y: int, width: int, height: int, max_points: int = 120):
        self.x, self.y, self.width, self.height = x, y, width, height
        self.batch = pyglet.graphics.Batch()
        self._bg = pyglet.shapes.Rectangle(x, y, width, height, color=PANEL,
                                           batch=self.batch)
        self._grid = [pyglet.shapes.Rectangle(x, y, width, 1, color=GRID,
                                              batch=self.batch) for _ in range(3)]
        self._bars = [pyglet.shapes.Rectangle(0, 0, 1, 1, color=P().chart_bar,
                                              batch=self.batch)
                      for _ in range(max_points)]
        self._lines = [_line(0, 0, 0, 0, P().chart_line, self.batch)
                       for _ in range(max_points)]
        self._labels = [make_label("", font_size=9, color=DIM,
                                   anchor_x="center", batch=self.batch)
                        for _ in range(16)]
        self._yticks = [make_label("", font_size=9, color=DIM, anchor_x="right",
                                   anchor_y="center", batch=self.batch) for _ in range(3)]
        self._dots = [pyglet.shapes.Circle(0, 0, 0, color=P().chart_line,
                                           batch=self.batch) for _ in range(16)]
        self._sel_line = pyglet.shapes.Rectangle(0, 0, 2, height, color=TEXT[:3],
                                                 batch=self.batch)
        self._sel_line.opacity = 0
        self._sel_dot = pyglet.shapes.Circle(0, 0, 0, color=TEXT[:3],
                                             batch=self.batch)
        self._tip_bg = pyglet.shapes.Rectangle(0, 0, 10, 26, color=TOOLTIP,
                                               batch=self.batch)
        self._tip_bg.opacity = 0
        self._tip = make_label("", font_size=11, bold=True, color=TEXT,
                               anchor_y="center", batch=self.batch)
        self.title = make_label("", font_size=13, bold=True, color=TEXT, batch=self.batch)
        self.empty = make_label("", font_size=12, color=DIM, anchor_x="center",
                                anchor_y="center", batch=self.batch)
        self.points: list[tuple[float, float]] = []      # (x, y) de cada valor, para o rato
        self.selected: int | None = None
        self._series_lines: list[list] = []              # linhas extra (várias séries)
        self._stack: list = []                           # retângulos das barras empilhadas
        self._legend = [make_label("", font_size=10, color=TEXT, anchor_x="right",
                                   batch=self.batch) for _ in range(8)]
        self._scatter: list = []                         # os pontos da dispersão (cresce)
        self._xy = False                                 # a dispersão escolhe o ponto mais perto
        self._zero = pyglet.shapes.Rectangle(x, y, width, 1, color=DIM[:3],
                                             batch=self.batch)
        self._zero.opacity = 0
        # traços ao alto: onde foi marcada uma volta (gráfico ao vivo das sessões)
        self._marks = [pyglet.shapes.Rectangle(0, 0, 2, 1, color=TEXT[:3], batch=self.batch)
                       for _ in range(self.MAX_MARKS)]
        for m in self._marks:
            m.opacity = 0
        self._place_static()


    def _label_step(self, n: int, labels: list[str]) -> int:
        """(Ronda 44) De quantos em quantos pontos vai uma legenda do eixo de baixo: nunca mais
        do que as que cabem lado a lado (num gráfico estreito, «0:00 0:03 …» encavalitava-se)."""
        slots = len(self._labels)
        widest = max((text_px(t, 9) for t in labels[:n] if t), default=0.0)
        if widest > 0:
            slots = max(2, min(slots, int(self.width // (widest + 12)) + 1))
        return max(1, -(-n // slots))
    def _place_static(self) -> None:
        x, y, w, h = self.x, self.y, self.width, self.height
        self._bg.x, self._bg.y, self._bg.width, self._bg.height = x, y, w, h
        self.title.x, self.title.y = x, y + h + 10
        self.empty.x, self.empty.y = x + w // 2, y + h // 2
        for k, g in enumerate(self._grid):
            g.x, g.width = x, w
            g.y = y + 8 + (h - 16) * k / 2
        self._sel_line.height = h

    def _clear(self) -> None:
        for b in self._bars:
            b.height = 0
            b.width = 0
            b.color = P().chart_bar
            b.opacity = 255
        for ln in self._lines:
            ln.x = ln.x2 = ln.y = ln.y2 = 0
        for lab in self._labels + self._yticks:
            lab.text = ""
            lab.color = DIM
        for dot in self._dots:
            dot.radius = 0
        for pool in getattr(self, "_series_lines", []):
            for ln in pool:
                ln.x = ln.x2 = ln.y = ln.y2 = 0
        for rect in getattr(self, "_stack", []):
            rect.width = rect.height = 0
        for dot in getattr(self, "_scatter", []):
            dot.radius = 0
        self._xy = False
        for lab in getattr(self, "_legend", []):
            lab.text = ""
        if hasattr(self, "_zero"):
            self._zero.opacity = 0
        self.set_marks([])
        self.points = []
        self.selected = None
        self._hide_selection()

    def set_marks(self, fractions) -> None:
        """Um traço vertical em cada posição (0 = início, 1 = fim do gráfico): as voltas."""
        marks = getattr(self, "_marks", [])
        shown = list(fractions or [])[-len(marks):] if marks else []
        for i, m in enumerate(marks):
            if i < len(shown):
                f = max(0.0, min(1.0, shown[i]))
                m.x, m.y = self.x + self.width * f - 1, self.y
                m.height = self.height
                m.opacity = 190
            else:
                m.opacity = 0

    def _ticks(self, lo: float, hi: float, fmt) -> None:
        for k, lab in enumerate(self._yticks):
            v = lo + (hi - lo) * k / 2
            lab.text = fmt(v) if fmt else f"{v:.0f}"
            lab.x, lab.y = self.x - 6, self.y + 8 + (self.height - 16) * k / 2

    # ---------------------------------------------------------------- barras

    def show_bars(self, title: str, values: list[float], labels: list[str] | None = None,
                  empty_text: str = "", fmt=None, colors: list | None = None) -> None:
        self._clear()
        self.title.text = title
        if not values or max(values) <= 0:
            self.empty.text = empty_text
            return
        self.empty.text = ""
        n = min(len(values), len(self._bars))
        peak = max(values[:n]) or 1.0
        bar_w = self.width / n
        for i in range(n):
            bar = self._bars[i]
            bar.x = self.x + i * bar_w + 1
            bar.y = self.y
            bar.width = max(1.0, bar_w - 2)
            bar.height = max(1.0, values[i] / peak * (self.height - 16)) if values[i] else 0
            if colors and i < len(colors):
                bar.color = colors[i]
            self.points.append((bar.x + bar.width / 2, self.y + bar.height))
        self._ticks(0.0, peak, fmt)
        if labels:
            step = self._label_step(n, labels)
            for j, lab in enumerate(self._labels):
                i = j * step
                if i < n and i < len(labels):
                    lab.text = labels[i]
                    lab.x = self.x + i * bar_w + bar_w / 2
                    lab.y = self.y - 14
                    # com cores (zonas), a legenda de cada barra tem a cor dela
                    lab.color = _theme.ink(colors[i]) if colors and i < len(colors) else DIM

    # ----------------------------------------------------------------- linha

    def show_line(self, title: str, values: list[float], labels: list[str] | None = None,
                  empty_text: str = "", log_x: bool = False,
                  xs: list[float] | None = None, fmt=None) -> None:
        self._clear()
        self.title.text = title
        if len(values) < 2:
            self.empty.text = empty_text
            return
        self.empty.text = ""
        if log_x and xs and len(xs) == len(values):
            self._show_smooth_log(values, labels, xs, fmt)
            return
        n = min(len(values), len(self._lines) + 1)
        peak = max(values[:n]) or 1.0
        floor = min(values[:n])
        span = max(peak - floor, 1.0)
        for i in range(n):
            px = self.x + self.width * i / (n - 1)
            py = self.y + (values[i] - floor) / span * (self.height - 16) + 8
            self.points.append((px, py))
        for i in range(n - 1):
            ln = self._lines[i]
            ln.x, ln.y = self.points[i]
            ln.x2, ln.y2 = self.points[i + 1]
        self._ticks(floor, floor + span, fmt)
        if labels:
            step = self._label_step(n, labels)
            for j, lab in enumerate(self._labels):
                i = j * step
                if i < n and i < len(labels):
                    lab.text = labels[i]
                    lab.x = self.x + self.width * i / max(1, n - 1)
                    lab.y = self.y - 14

    def _show_smooth_log(self, values: list[float], labels: list[str] | None,
                         xs: list[float], fmt=None) -> None:
        """Curva suave em escala logarítmica, com área por baixo e os pontos
        medidos marcados. É assim que se lê uma curva de potência."""
        pos = log_positions(xs)
        n = len(self._lines) + 1
        sx, sy = monotone_cubic(pos, values, n)
        peak = max(max(values), 1.0)
        floor = min(min(values) * 0.9, peak)
        span = max(peak - floor, 1.0)
        top = self.height - 16

        def py(v: float) -> float:
            return self.y + 8 + (v - floor) / span * top

        for i in range(n - 1):
            ln = self._lines[i]
            ln.x, ln.x2 = self.x + sx[i] * self.width, self.x + sx[i + 1] * self.width
            ln.y, ln.y2 = py(sy[i]), py(sy[i + 1])
        cols = len(self._bars)
        for i, bar in enumerate(self._bars):
            v = sy[min(n - 1, int(i * (n - 1) / max(cols - 1, 1)))]
            bar.x = self.x + self.width * i / cols
            bar.y = self.y
            bar.width = self.width / cols + 1
            bar.height = max(0.0, py(v) - self.y)
            bar.color = P().chart_line
            bar.opacity = 46
        for i, (p, v) in enumerate(zip(pos, values)):
            x, y = self.x + p * self.width, py(v)
            self.points.append((x, y))
            if i < len(self._dots):
                dot = self._dots[i]
                dot.x, dot.y, dot.radius = x, y, 3.5
        self._ticks(floor, floor + span, fmt)
        if labels:
            for lab, p, text in zip(self._labels, pos, labels):
                lab.text = text
                lab.x = self.x + p * self.width
                lab.y = self.y - 14

    # ------------------------------------------------------ várias linhas

    def show_lines(self, title: str, series: list[tuple[str, list[float], tuple]],
                   labels: list[str] | None = None, empty_text: str = "",
                   fmt=None, markers=None) -> None:
        """Várias séries na mesma escala (fitness, fadiga e forma). `series`:
        [(nome, valores, cor)]. A linha do zero aparece se houver negativos."""
        self._clear()
        self.title.text = title
        series = [s for s in series if len(s[1]) >= 2]
        if not series:
            self.empty.text = empty_text
            return
        self.empty.text = ""
        n = min(min(len(v) for _, v, _ in series), len(self._lines) + 1)
        allv = [x for _, v, _ in series for x in v[:n]]
        peak, floor = max(allv), min(allv)
        floor = min(floor, 0.0) if floor < 0 else floor
        span = max(peak - floor, 1.0)

        def py(v: float) -> float:
            return self.y + 8 + (v - floor) / span * (self.height - 16)

        while len(self._series_lines) < len(series) - 1:
            self._series_lines.append([_line(0, 0, 0, 0, TEXT[:3], self.batch)
                                       for _ in range(len(self._lines))])
        for k, (name, values, color) in enumerate(series):
            pool = self._lines if k == 0 else self._series_lines[k - 1]
            pts = [(self.x + self.width * i / (n - 1), py(values[i])) for i in range(n)]
            if k == 0:
                self.points = pts
            for i in range(n - 1):
                ln = pool[i]
                ln.x, ln.y = pts[i]
                ln.x2, ln.y2 = pts[i + 1]
                ln.color = color[:3]
            if k < len(self._legend):
                lab = self._legend[k]
                lab.text = f"— {name}"
                lab.color = _theme.ink(color)
        for ln in self._lines[n - 1:]:
            ln.x = ln.x2 = ln.y = ln.y2 = 0
        self._place_legend()
        if floor < 0 < peak:
            self._zero.x, self._zero.y, self._zero.width = self.x, py(0.0), self.width
            self._zero.opacity = 160
        self.set_marks(markers)
        self._ticks(floor, floor + span, fmt)
        if labels:
            step = self._label_step(n, labels)
            for j, lab in enumerate(self._labels):
                i = j * step
                if i < n and i < len(labels):
                    lab.text = labels[i]
                    lab.x = self.x + self.width * i / max(1, n - 1)
                    lab.y = self.y - 14

    # ------------------------------------------------------ barras empilhadas

    def show_stacked(self, title: str, rows: list[list[float]], colors: list[tuple],
                     labels: list[str] | None = None, empty_text: str = "", fmt=None,
                     legend: list[str] | None = None) -> None:
        """Uma barra por período, partida em fatias (uma por zona ou desporto)."""
        self._clear()
        self.title.text = title
        totals = [sum(r) for r in rows]
        if not rows or max(totals or [0]) <= 0:
            self.empty.text = empty_text
            return
        self.empty.text = ""
        n = min(len(rows), len(self._bars))
        parts = max(len(r) for r in rows[:n])
        need = n * parts
        while len(self._stack) < need:
            self._stack.append(pyglet.shapes.Rectangle(0, 0, 0, 0, color=P().chart_bar,
                                                       batch=self.batch))
        peak = max(totals[:n]) or 1.0
        bar_w = self.width / n
        for i in range(n):
            y = self.y
            for k, v in enumerate(rows[i]):
                rect = self._stack[i * parts + k]
                h = v / peak * (self.height - 16) if v > 0 else 0.0
                rect.x, rect.y = self.x + i * bar_w + 1, y
                rect.width, rect.height = max(1.0, bar_w - 2) if h else 0, h
                rect.color = colors[k % len(colors)][:3]
                y += h
            self.points.append((self.x + i * bar_w + bar_w / 2, y))
        self._ticks(0.0, peak, fmt)
        if labels:
            step = self._label_step(n, labels)
            for j, lab in enumerate(self._labels):
                i = j * step
                if i < n and i < len(labels):
                    lab.text = labels[i]
                    lab.x = self.x + i * bar_w + bar_w / 2
                    lab.y = self.y - 14
        for k, name in enumerate((legend or [])[:len(self._legend)]):
            lab = self._legend[k]
            lab.text = f"■ {name}"
            lab.color = _theme.ink(colors[k % len(colors)])
        self._place_legend()

    def show_clustered(self, title: str, rows: list[list[float]], colors: list[tuple],
                       labels: list[str] | None = None, empty_text: str = "", fmt=None,
                       legend: list[str] | None = None) -> None:
        """Colunas lado a lado: um grupo por posição do eixo, uma coluna por série."""
        self._clear()
        self.title.text = title
        peak = max([v for r in rows for v in r] or [0])
        if not rows or peak <= 0:
            self.empty.text = empty_text
            return
        self.empty.text = ""
        n = min(len(rows), len(self._bars))
        parts = max(len(r) for r in rows[:n])
        while len(self._stack) < n * parts:
            self._stack.append(pyglet.shapes.Rectangle(0, 0, 0, 0, color=P().chart_bar,
                                                       batch=self.batch))
        group_w = self.width / n
        bar_w = max(1.0, (group_w - 4) / parts)
        for i in range(n):
            top = 0.0
            for k, v in enumerate(rows[i]):
                rect = self._stack[i * parts + k]
                h = v / peak * (self.height - 16) if v and v > 0 else 0.0
                rect.x, rect.y = self.x + i * group_w + 2 + k * bar_w, self.y
                rect.width, rect.height = (max(1.0, bar_w - 1) if h else 0), h
                rect.color = colors[k % len(colors)][:3]
                top = max(top, h)
            self.points.append((self.x + i * group_w + group_w / 2, self.y + top))
        self._ticks(0.0, peak, fmt)
        if labels:
            step = self._label_step(n, labels)
            for j, lab in enumerate(self._labels):
                i = j * step
                if i < n and i < len(labels):
                    lab.text = labels[i]
                    lab.x = self.x + i * group_w + group_w / 2
                    lab.y = self.y - 14
        for k, name in enumerate((legend or [])[:len(self._legend)]):
            lab = self._legend[k]
            lab.text = f"■ {name}"
            lab.color = _theme.ink(colors[k % len(colors)])
        self._place_legend()

    def show_scatter(self, title: str, points: list[tuple[float, float, int]],
                     colors: list[tuple], legend: list[str] | None = None,
                     empty_text: str = "", xfmt=None, yfmt=None) -> None:
        """Dispersão: um ponto por linha (x, y, índice da série, para a cor)."""
        self._clear()
        self.title.text = title
        if not points:
            self.empty.text = empty_text
            return
        self.empty.text = ""
        while len(self._scatter) < len(points):
            self._scatter.append(pyglet.shapes.Circle(0, 0, 0, color=P().chart_line,
                                                      batch=self.batch))
        xs = [p[0] for p in points]
        ys = [p[1] for p in points]
        lo_x, hi_x, lo_y, hi_y = min(xs), max(xs), min(ys), max(ys)
        span_x, span_y = (hi_x - lo_x) or 1.0, (hi_y - lo_y) or 1.0
        for i, (x, y, s) in enumerate(points):
            dot = self._scatter[i]
            dot.x = self.x + 8 + (x - lo_x) / span_x * (self.width - 16)
            dot.y = self.y + 8 + (y - lo_y) / span_y * (self.height - 16)
            dot.radius = 3.5
            dot.color = colors[s % len(colors)][:3]
            dot.opacity = 210
            self.points.append((dot.x, dot.y))
        self._xy = True
        self._ticks(lo_y, hi_y, yfmt)
        fx = xfmt or (lambda v: f"{v:.0f}")
        shown = min(5, len(self._labels))
        for j in range(shown):
            lab = self._labels[j]
            lab.text = fx(lo_x + span_x * j / max(1, shown - 1))
            lab.x = self.x + 8 + (self.width - 16) * j / max(1, shown - 1)
            lab.y = self.y - 14
        for k, name in enumerate((legend or [])[:len(self._legend)]):
            lab = self._legend[k]
            lab.text = f"● {name}"
            lab.color = _theme.ink(colors[k % len(colors)])
        self._place_legend()

    def _place_legend(self) -> None:
        """Legenda numa linha por cima do gráfico, encostada à direita (fora
        do caminho da caixa do ponto escolhido)."""
        x = self.x + self.width
        for lab in reversed(self._legend):
            if not lab.text:
                continue
            lab.x, lab.y = x, self.y + self.height + 10
            x -= len(lab.text) * 6.6 * _scale() + 18

    # ------------------------------------------------------------- seleção

    def hit(self, mx: float, my: float) -> int | None:
        """Índice do ponto mais perto de um clique dentro do gráfico."""
        if not self.points:
            return None
        if not (self.x - 10 <= mx <= self.x + self.width + 10
                and self.y - 20 <= my <= self.y + self.height + 10):
            return None
        if self._xy:
            return min(range(len(self.points)),
                       key=lambda i: (self.points[i][0] - mx) ** 2 + (self.points[i][1] - my) ** 2)
        return min(range(len(self.points)), key=lambda i: abs(self.points[i][0] - mx))

    def select(self, index: int | None, text: str = "") -> None:
        if index is None or not self.points:
            self.selected = None
            self._hide_selection()
            return
        index = max(0, min(len(self.points) - 1, index))
        self.selected = index
        x, y = self.points[index]
        self._sel_line.x, self._sel_line.y = x - 1, self.y
        self._sel_line.opacity = 120
        self._sel_dot.x, self._sel_dot.y, self._sel_dot.radius = x, y, 6
        # (ronda 50) a caixa mede o texto a sério e nunca passa da largura do gráfico
        text = fit_text(text, max(40.0, self.width - 20), 11, bold=True) if text else text
        self._tip.text = text
        tip_w = max(60.0, text_px(text, 11, bold=True) + 20)
        tx = min(max(self.x, x - tip_w / 2), self.x + self.width - tip_w)
        ty = min(self.y + self.height - 30, y + 14)
        self._tip_bg.x, self._tip_bg.y, self._tip_bg.width = tx, ty, tip_w
        self._tip_bg.opacity = 235 if text else 0
        self._tip.x, self._tip.y = tx + 10, ty + 13

    def _hide_selection(self) -> None:
        self._sel_line.opacity = 0
        self._sel_dot.radius = 0
        self._tip_bg.opacity = 0
        self._tip.text = ""

    def draw(self) -> None:
        self.batch.draw()


class StackedBars:
    """Barras horizontais empilhadas, uma por linha (tempo em zona, perfil de
    potência). Cada parte tem fração, cor e texto; cada linha tem um título
    e uma nota à direita."""

    ROWS = 4
    PARTS = 8

    def __init__(self):
        self.batch = pyglet.graphics.Batch()
        self.rows = []
        for _ in range(self.ROWS):
            self.rows.append({
                "title": make_label("", font_size=12, bold=True, color=TEXT,
                                    anchor_y="bottom", batch=self.batch),
                "note": make_label("", font_size=11, color=DIM, anchor_x="right",
                                   anchor_y="bottom", batch=self.batch),
                "track": pyglet.shapes.Rectangle(0, 0, 1, 1, color=PANEL2,
                                                 batch=self.batch),
                "parts": [pyglet.shapes.Rectangle(0, 0, 0, 1, color=P().chart_bar,
                                                  batch=self.batch)
                          for _ in range(self.PARTS)],
                "texts": [make_label("", font_size=9, color=(24, 30, 40, 255),
                                     anchor_x="center", anchor_y="center", batch=self.batch)
                          for _ in range(self.PARTS)],
            })
        self.geometry = (0, 0, 0, 0)
        self.visible = False

    def layout(self, x: float, top: float, width: float, row_h: float = 64) -> None:
        self.geometry = (x, top, width, row_h)

    def set_rows(self, rows: list[dict]) -> None:
        """rows: [{"title", "note", "parts": [(fração, cor, texto)]}]"""
        x, top, width, row_h = self.geometry
        self.visible = bool(rows)
        for i, row in enumerate(self.rows):
            data = rows[i] if i < len(rows) else None
            y = top - (i + 1) * row_h + 10
            row["title"].x, row["title"].y = x, y + 26
            row["note"].x, row["note"].y = x + width, y + 26
            row["track"].x, row["track"].y = x, y
            row["track"].width, row["track"].height = width, 22
            row["track"].opacity = 255 if data else 0
            row["title"].text = data["title"] if data else ""
            row["note"].text = data.get("note", "") if data else ""
            cx = x
            parts = data["parts"] if data else []
            for k, (rect, lab) in enumerate(zip(row["parts"], row["texts"])):
                if k < len(parts):
                    frac, color, text = parts[k]
                    w = max(0.0, frac) * width
                    rect.x, rect.y, rect.width, rect.height = cx, y, w, 22
                    rect.color = color[:3]
                    rect.opacity = 235 if w > 0 else 0
                    lab.text = text if w >= max(28, len(text) * 6.5) else ""
                    lab.x, lab.y = cx + w / 2, y + 11
                    cx += w
                else:
                    rect.opacity = 0
                    rect.width = 0
                    lab.text = ""

    def draw(self) -> None:
        if self.visible:
            self.batch.draw()


class BoardPanel:
    """Painel de classificação: título, subtítulo e até seis linhas.

    Serve os menus e o HUD. A linha do atleta («Tu») fica realçada.
    Recebe um `perennia.core.boards.Board` e só muda textos — não cria
    etiquetas novas a cada frame.
    """

    ROW = 24

    def __init__(self, x: int, top: int, width: int, max_rows: int = 6,
                 opacity: int = 235):
        self.x, self.top, self.width = x, top, width
        self.max_rows = max_rows
        self.visible = True
        self.batch = pyglet.graphics.Batch()
        self._bg = pyglet.shapes.Rectangle(0, 0, 1, 1, color=PANEL, batch=self.batch)
        self._bg.opacity = opacity
        self._me_bg = pyglet.shapes.Rectangle(0, 0, 1, self.ROW - 2, color=P().me_bg,
                                              batch=self.batch)
        self._me_bg.opacity = 0
        self.title = make_label("", font_size=14, bold=True, color=ACCENT,
                                anchor_y="top", batch=self.batch)
        self.subtitle = make_label("", font_size=10, color=DIM, anchor_y="top",
                                   batch=self.batch)
        self._rows = []
        for _ in range(max_rows):
            rank = make_label("", font_size=12, bold=True, color=DIM,
                              anchor_x="right", anchor_y="center", batch=self.batch)
            name = make_label("", font_size=11, color=TEXT, anchor_y="center",
                              batch=self.batch)
            value = make_label("", font_size=12, bold=True, color=TEXT,
                               anchor_x="right", anchor_y="center", batch=self.batch)
            self._rows.append((rank, name, value))
        self.empty = make_label("", font_size=11, color=DIM, anchor_y="center",
                                batch=self.batch)
        self.board = None
        self.layout(x, top, width)

    @property
    def height(self) -> int:
        return 58 + self.max_rows * self.ROW

    def layout(self, x: int, top: int, width: int) -> None:
        self.x, self.top, self.width = x, top, width
        self._bg.x, self._bg.y = x, top - self.height
        self._bg.width, self._bg.height = width, self.height
        self.title.x, self.title.y = x + 12, top - 10
        self.subtitle.x, self.subtitle.y = x + 12, top - 32
        self.empty.x, self.empty.y = x + 12, top - 58 - self.ROW // 2
        for i, (rank, name, value) in enumerate(self._rows):
            y = top - 58 - i * self.ROW - self.ROW // 2
            rank.x, rank.y = x + 36, y
            name.x, name.y = x + 44, y
            value.x, value.y = x + width - 12, y
        self.set(self.board)

    def set(self, board) -> None:
        self.board = board
        if board is None:
            self.title.text = self.subtitle.text = self.empty.text = ""
            for rank, name, value in self._rows:
                rank.text = name.text = value.text = ""
            self._me_bg.opacity = 0
            return
        self.title.text = _fit(board.title, self.width - 24, 14)
        self.subtitle.text = _fit(board.subtitle, self.width - 24, 10)
        rows = list(board.rows)[:self.max_rows]
        self.empty.text = board.empty if not rows else ""
        self._me_bg.opacity = 0
        for i, (rank, name, value) in enumerate(self._rows):
            if i < len(rows):
                r = rows[i]
                rank.text = f"{r.rank}." if r.rank else ("•" if not r.me else "")
                name.text = _fit(r.label, self.width - 140, 11)
                value.text = r.value
                color = ACCENT if r.me else TEXT
                name.color = color
                value.color = color
                if r.me:
                    self._me_bg.x = self.x + 4
                    self._me_bg.width = self.width - 8
                    self._me_bg.y = self.top - 58 - i * self.ROW - self.ROW + 1
                    self._me_bg.opacity = 200
            else:
                rank.text = name.text = value.text = ""

    def draw(self) -> None:
        if self.visible and self.board is not None:
            self.batch.draw()


def _fit(text: str, width_px: float, font_size: int) -> str:
    """Corta texto que não cabe, com reticências (medido a sério, ver fit_text)."""
    if not text:
        return ""
    return fit_text(text, max(20.0, width_px), font_size)


class ActionButtons:
    """(Ronda 41) Botões de ação em baixo, à esquerda, por cima do «Voltar» e com o estilo
    dele (contorno, ícone e texto a negrito), mas com um ligeiro preenchimento azul: as ações
    sobre o que está escolhido (no construtor de Conditioning: Adicionar, Editar, Duplicar e
    Eliminar bloco). `set([(chave, texto, ícone, ligado)])`, `place(x, y)`, `hit` → chave."""

    H = 36
    GAP = 8

    def __init__(self):
        self.batch = pyglet.graphics.Batch()
        self._items: list[tuple[str, str, str, bool]] = []
        self._shapes: list[tuple] = []
        self._rects: list[tuple[float, float, float, str, bool]] = []
        self.x, self.y = 40.0, BUTTON_Y + BUTTON_H + 10

    def set(self, items: list[tuple[str, str, str, bool]]) -> None:
        if items == self._items:
            return
        self._items = list(items)
        self._rebuild()

    def _rebuild(self) -> None:
        from perennia.gfx import icons
        for shapes in self._shapes:
            for o in shapes:
                try:
                    o.delete()
                except Exception:
                    pass
        self._shapes = []
        fill = _theme.mix(PANEL[:3], ACCENT[:3], 0.16)
        for _k, text, icon, on in self._items:
            outline = pyglet.shapes.Rectangle(0, 0, 10, self.H + 2, color=BORDER[:3],
                                              batch=self.batch)
            bg = pyglet.shapes.Rectangle(0, 0, 10, self.H, color=fill, batch=self.batch)
            lab = make_label(text, font_size=13, bold=True, color=TEXT if on else DIM,
                             anchor_y="center", batch=self.batch)
            ic = icons.sprite(icon, 0, 0, 18, batch=self.batch, opacity=235 if on else 90)
            if not on:
                bg.opacity = 120
            self._shapes.append((outline, bg, lab) + ((ic,) if ic is not None else ()))
        self.place(self.x, self.y)

    def width_of(self, text: str) -> float:
        return text_px(text, 13, bold=True) + 40 + 14

    def place(self, x: float, y: float) -> None:
        self.x, self.y = x, y
        self._rects = []
        cx = x
        for (k, text, _icon, on), shapes in zip(self._items, self._shapes):
            outline, bg, lab = shapes[:3]
            w = self.width_of(text)
            bg.x, bg.y, bg.width = cx, y, w
            outline.x, outline.y, outline.width = cx - 1, y - 1, w + 2
            lab.x, lab.y = cx + 38, y + self.H / 2
            if len(shapes) > 3:
                shapes[3].x, shapes[3].y = cx + 12, y + (self.H - 18) / 2
            self._rects.append((cx, y, w, k, on))
            cx += w + self.GAP

    @property
    def right(self) -> float:
        return (self._rects[-1][0] + self._rects[-1][2]) if self._rects else self.x

    def hit(self, mx: float, my: float) -> str | None:
        """A chave do botão tocado (só se estiver ligado)."""
        for x, y, w, k, on in self._rects:
            if x <= mx <= x + w and y <= my <= y + self.H:
                return k if on else ""
        return None

    def draw(self) -> None:
        self.batch.draw()


class BackButton:
    """«← Voltar» no canto de baixo, para voltar atrás com o rato."""

    W, H = 128, 36

    def __init__(self, window):
        from perennia.core.i18n import t
        from perennia.gfx import icons
        self.window = window
        self.batch = pyglet.graphics.Batch()
        self.outline = pyglet.shapes.Rectangle(0, 0, self.W + 2, self.H + 2, color=BORDER,
                                               batch=self.batch)
        self.bg = pyglet.shapes.Rectangle(0, 0, self.W, self.H, color=PANEL, batch=self.batch)
        self.label = make_label(t("common.back"), font_size=13, bold=True, color=TEXT,
                                anchor_y="center", batch=self.batch)
        self.icon = icons.sprite("back", 0, 0, 18, batch=self.batch, opacity=235)
        self.layout()

    def layout(self) -> None:
        x, y = 40, 14
        self.bg.x, self.bg.y = x, y
        self.outline.x, self.outline.y = x - 1, y - 1
        self.label.x, self.label.y = x + 40, y + self.H // 2
        if self.icon is not None:
            self.icon.x, self.icon.y = x + 12, y + (self.H - 18) // 2

    def hit(self, mx: float, my: float) -> bool:
        b = self.bg
        return b.x <= mx <= b.x + b.width and b.y <= my <= b.y + b.height

    def place(self, x: float, y: float, text: str | None = None) -> None:
        if text is not None:
            self.label.text = text
        self.bg.x, self.bg.y = x, y
        self.outline.x, self.outline.y = x - 1, y - 1
        self.label.x, self.label.y = x + 40, y + self.H // 2
        if self.icon is not None:
            self.icon.x, self.icon.y = x + 12, y + (self.H - 18) // 2

    def draw(self) -> None:
        self.batch.draw()


class Tile:
    """Cartão com ícone e título (ecrã inicial)."""

    ICON_MAX = 42           # o ícone é discreto: o título é o que se lê

    def __init__(self, title: str, icon_name: str, note: str = "", batch=None):
        from perennia.gfx import icons
        self.batch = batch
        self.outline = pyglet.shapes.Rectangle(0, 0, 10, 10, color=BORDER, batch=batch)
        self.bg = pyglet.shapes.Rectangle(0, 0, 10, 10, color=PANEL, batch=batch)
        self.border = pyglet.shapes.Rectangle(0, 0, 10, 4, color=ACCENT[:3], batch=batch)
        self.border.opacity = 0
        self.title = make_label(title, font_size=17, bold=True, color=TEXT,
                                anchor_x="center", anchor_y="center", batch=batch)
        self.title_text = title
        self.note = make_label(note, font_size=10, color=DIM, anchor_x="center",
                               anchor_y="center", batch=batch)
        self.icon_name = icon_name
        self.icon = icons.sprite(icon_name, 0, 0, 72, batch=batch, opacity=235)
        self.selected = False

    def delete(self) -> None:
        """Tira o cartão do desenho (a ordem dos cartões mudou)."""
        for part in (self.outline, self.bg, self.border, self.title, self.note, self.icon):
            if part is not None and hasattr(part, "delete"):
                try:
                    part.delete()
                except Exception:
                    pass

    def layout(self, x: float, y: float, w: float, h: float) -> None:
        self.bg.x, self.bg.y, self.bg.width, self.bg.height = x, y, w, h
        o = self.outline
        o.x, o.y, o.width, o.height = x - 1, y - 1, w + 2, h + 2
        self.border.x, self.border.y, self.border.width = x, y, w
        # o título tem de caber no cartão; se nem a 12 px couber, parte-se em
        # duas linhas (a letra não fica ilegível)
        size = 17 if h >= 120 else 15
        text = self.title_text
        while size > 12 and text_px(text, size, bold=True) > w - 20:
            size -= 1
        lines = [text]
        if text_px(text, size, bold=True) > w - 20 and " " in text:
            words = text.split(" ")
            cut = min(range(1, len(words)), key=lambda k: abs(
                text_px(" ".join(words[:k]), size, True) - text_px(" ".join(words[k:]), size,
                                                                       True)))
            lines = [" ".join(words[:cut]), " ".join(words[cut:])]
        self.title.font_size = size
        two = len(lines) > 1
        set_wrap(self.title, (w - 12) if two else None)
        self.title.text = "\n".join(lines)
        if two and hasattr(self.title, "set_style"):
            try:
                self.title.set_style("align", "center")
            except Exception:
                pass
        title_y = y + max(24.0, h * 0.2) + (8 if self.note.text else 0) + \
            (size * 0.7 if two else 0)
        self.title.x, self.title.y = x + w / 2, title_y
        # o ícone fica por cima do título, sem lhe tocar
        top_of_title = title_y + size * 0.8 + (size * 0.7 if two else 0)
        room = (y + h - 12) - (top_of_title + 10)
        icon = max(20.0, min(self.ICON_MAX, room, w * 0.5))
        if self.icon is not None:
            self.icon.scale = icon / 64
            self.icon.x = x + (w - icon) / 2
            self.icon.y = top_of_title + 10 + (room - icon) / 2
        self.note.x, self.note.y = x + w / 2, y + 14

    def set_selected(self, on: bool) -> None:
        self.selected = on
        self.bg.color = SELECT if on else PANEL
        self.border.opacity = 255 if on else 0
        self.outline.color = ACCENT[:3] if on else BORDER
        self.title.color = ACCENT if on else TEXT
        from perennia.gfx import icons
        icons.set_tint(self.icon, ACCENT if on else None)

    def hit(self, mx: float, my: float) -> bool:
        b = self.bg
        return b.x <= mx <= b.x + b.width and b.y <= my <= b.y + b.height


class Heatmap:
    """Dias treinados das últimas semanas: um quadrado por dia, mais forte
    quanto mais tempo se pedalou."""

    THRESHOLDS = (0, 1, 30, 60, 90)

    @property
    def LEVELS(self):
        return tuple(zip(self.THRESHOLDS, _theme.P.heat))

    def __init__(self, weeks: int = 16, batch=None):
        self.weeks = weeks
        self.cells = [[pyglet.shapes.Rectangle(0, 0, 1, 1, color=_theme.P.heat[0], batch=batch)
                       for _ in range(7)] for _ in range(weeks)]

    def layout(self, x: float, y: float, cell: float, gap: float = 3) -> None:
        for w, col in enumerate(self.cells):
            for d, r in enumerate(col):
                r.x = x + w * (cell + gap)
                r.y = y + (6 - d) * (cell + gap)          # segunda em cima
                r.width = r.height = cell

    def set(self, grid: list[list[float]]) -> None:
        for col, values in zip(self.cells, grid):
            for r, minutes in zip(col, values):
                if minutes < 0:                           # dia que ainda não chegou
                    r.opacity = 0
                    continue
                r.opacity = 255
                color = self.LEVELS[0][1]
                for threshold, c in self.LEVELS:
                    if minutes >= threshold and (threshold > 0 or minutes == 0):
                        color = c
                r.color = color


# ===================================================================== tabs


class TabBar:
    """Uma fila de separadores. Tab / Shift+Tab (ou o rato) mudam."""

    H = 34

    def __init__(self, labels: list[str], x: float = 48, top: float = 0, width: float = 600,
                 small: bool = False):
        self.batch = pyglet.graphics.Batch()
        self.labels_text = list(labels)
        self.index = 0
        self.small = small
        self.x, self.top, self.width = x, top, width
        self.base = pyglet.shapes.Rectangle(0, 0, 1, 2, color=BORDER, batch=self.batch)
        self.bgs: list = []
        self.marks: list = []
        self.labs: list = []
        self._build()

    def _build(self) -> None:
        for coll in (self.bgs, self.marks, self.labs):
            for o in coll:
                try:
                    o.delete()
                except Exception:
                    pass
            coll.clear()
        for text in self.labels_text:
            self.bgs.append(pyglet.shapes.Rectangle(0, 0, 10, 10, color=PANEL, batch=self.batch))
            m = pyglet.shapes.Rectangle(0, 0, 10, 3, color=ACCENT[:3], batch=self.batch)
            m.opacity = 0
            self.marks.append(m)
            self.labs.append(make_label(text, font_size=11 if self.small else 13, bold=True,
                                        color=DIM, anchor_x="center", anchor_y="center",
                                        batch=self.batch))
        self.layout(self.x, self.top, self.width)

    def set_labels(self, labels: list[str]) -> None:
        if list(labels) != self.labels_text:
            self.labels_text = list(labels)
            self.index = min(self.index, max(0, len(labels) - 1))
            self._build()

    def layout(self, x: float, top: float, width: float) -> None:
        self.x, self.top, self.width = x, top, width
        n = max(1, len(self.labels_text))
        h = self.H - (6 if self.small else 0)
        # largura proporcional ao texto, sem passar do espaço disponível
        size = 11 if self.small else 13
        want = [text_px(t, size, True) + 28 for t in self.labels_text]   # medido, a negrito
        scale = min(1.0, (width - 4 * (n - 1)) / max(1.0, sum(want)))
        cx = x
        for i, (bg, mark, lab) in enumerate(zip(self.bgs, self.marks, self.labs)):
            w = want[i] * scale
            bg.x, bg.y, bg.width, bg.height = cx, top - h, w, h
            mark.x, mark.y, mark.width = cx, top - h, w
            lab.x, lab.y = cx + w / 2, top - h / 2
            fs = size if scale > 0.8 else max(9, int(size * scale + 1))
            lab.font_size = fs
            lab.text = fit_text(self.labels_text[i], w - 8, fs, True)    # nunca sai do separador
            cx += w + 4
        self._right = cx - 4
        self.base.x, self.base.y, self.base.width = x, top - h - 2, width
        self.select(self.index)

    @property
    def height(self) -> int:
        return self.H - (6 if self.small else 0)

    def right_edge(self) -> float:
        """Onde acaba o último separador."""
        return getattr(self, "_right", self.x + self.width)

    def select(self, i: int) -> None:
        if not self.labels_text:
            return
        self.index = i % len(self.labels_text)
        for k, (bg, mark, lab) in enumerate(zip(self.bgs, self.marks, self.labs)):
            on = k == self.index
            bg.color = PANEL if on else PANEL2
            mark.opacity = 255 if on else 0
            lab.color = ACCENT if on else DIM

    def hit(self, mx: float, my: float) -> int | None:
        for i, bg in enumerate(self.bgs):
            if bg.x <= mx <= bg.x + bg.width and bg.y <= my <= bg.y + bg.height:
                return i
        return None

    @property
    def current(self) -> str:
        return self.labels_text[self.index] if self.labels_text else ""

    def draw(self) -> None:
        self.batch.draw()


# =================================================================== topo


def wrap_lines(text: str, max_px: float, size: float, bold: bool = False,
               max_lines: int = 3) -> list[str]:
    """Parte o texto em linhas que cabem em `max_px` (por palavras); a última
    leva reticências se ainda sobrar texto."""
    words, lines, cur = str(text).split(), [], ""
    for w in words:
        trial = (cur + " " + w).strip()
        if text_px(trial, size, bold) <= max_px or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] = fit_text(lines[-1] + " …", max_px, size, bold)
    return [fit_text(ln, max_px, size, bold) for ln in lines]


class MessageBar:
    """A mensagem do momento («Guardado», um erro, onde ficou um ficheiro…).
    Aparece sempre na mesma zona, ao centro e na linha do título, a bold, com
    um fundo escuro e a cor a destacar, para se ver em qualquer tema."""

    SIZE, LINE_H, PAD = 14, 20, 12
    TEXT = (255, 208, 70)

    def __init__(self, window):
        self.window = window
        self.batch = pyglet.graphics.Batch()
        self.edge = pyglet.shapes.Rectangle(0, 0, 10, 10, color=self.TEXT, batch=self.batch)
        self.bg = pyglet.shapes.Rectangle(0, 0, 10, 10, color=(20, 28, 44), batch=self.batch)
        self.lines = [make_label("", font_size=self.SIZE, bold=True, color=self.TEXT,
                                 anchor_x="center", anchor_y="center", batch=self.batch)
                      for _ in range(3)]
        self.active = False

    def show(self, text: str, left: float, right: float, max_lines: int | None = None) -> None:
        """Mostra `text` entre `left` e `right` (o espaço que o título deixa). `max_lines=1`
        (nas sessões, ronda 42): uma linha só, para não descer até aos botões do topo."""
        if not text:
            self.active = False
            return
        h = self.window.height
        room = max(160.0, right - left - 2 * self.PAD - 4)
        if max_lines == 1:
            lines = [fit_text(text, room, self.SIZE, bold=True)]
        else:
            lines = wrap_lines(text, room, self.SIZE, True, max_lines or len(self.lines))
        wid = max(text_px(ln, self.SIZE, True) for ln in lines) + 2 * self.PAD
        bh = len(lines) * self.LINE_H + 12
        cx = (left + right) / 2
        top = h - TopBar.H - 8
        dark = _theme.mix(_theme.P.header, (0, 0, 0), 0.3)
        self.bg.color = dark
        self.bg.x, self.bg.y, self.bg.width, self.bg.height = cx - wid / 2, top - bh, wid, bh
        self.edge.x, self.edge.y = cx - wid / 2 - 2, top - bh - 2
        self.edge.width, self.edge.height = wid + 4, bh + 4
        for k, lab in enumerate(self.lines):
            lab.text = lines[k] if k < len(lines) else ""
            lab.x, lab.y = cx, top - 6 - self.LINE_H / 2 - k * self.LINE_H
        self.active = True

    def draw(self) -> None:
        if self.active:
            self.batch.draw()


class FontPreview:
    """A pré-visualização do tamanho da letra (nas configurações de sessão): quatro valores de
    exemplo, desenhados já com o tamanho escolhido. `rebuild()` volta a criar as etiquetas com
    a escala em vigor (`compat.FONT_PCT`), por isso o efeito é imediato."""

    SAMPLES = (("POTÊNCIA", "245 W"), ("FC", "152 bpm"), ("RITMO", "2:05 /500 m"),
               ("TEMPO", "12:34"))

    def __init__(self):
        self.x = self.y = 0.0
        self.width, self.height = 400.0, 56.0
        self.rebuild()

    def rebuild(self) -> None:
        self.batch = pyglet.graphics.Batch()
        self.bg = pyglet.shapes.Rectangle(0, 0, 10, 10, color=P().panel2, batch=self.batch)
        self.cells = []
        for cap, val in self.SAMPLES:
            c = make_label(cap, font_size=8, color=DIM, anchor_y="top", batch=self.batch)
            v = make_label(val, font_size=15, bold=True, color=TEXT, anchor_y="top",
                           batch=self.batch)
            self.cells.append((c, v))
        self.layout(self.x, self.y, self.width, self.height)

    def layout(self, x: float, y: float, width: float, height: float = 56.0) -> None:
        self.x, self.y, self.width, self.height = x, y, width, height
        self.bg.x, self.bg.y, self.bg.width, self.bg.height = x, y, width, height
        n = len(self.cells)
        step = width / n
        for i, (c, v) in enumerate(self.cells):
            c.x, c.y = x + 10 + i * step, y + height - 6
            v.x, v.y = x + 10 + i * step, y + height - 6 - 14 * _scale() - 4

    def draw(self) -> None:
        self.batch.draw()


class BlockBar:
    """A barra do tempo do bloco: uma pista, o enchimento e — quando o bloco está a acabar —
    as cores de aviso (amarelo, vermelho, preto; ver `perennia.core.block_bar`). O preto leva
    um rebordo claro para se ver no tema escuro."""

    def __init__(self, batch=None, height: int = 8, normal=None):
        from perennia.core import block_bar
        self._bb = block_bar
        self.height = height
        self.normal = tuple((normal or ACCENT)[:3])
        self.cfg = block_bar.Config()
        self.stage = block_bar.NORMAL
        self.x = self.y = 0.0
        self.width = 10.0
        self.rim = pyglet.shapes.Rectangle(0, 0, 10, height + 4, color=DIM[:3], batch=batch)
        self.rim.opacity = 0
        self.track = pyglet.shapes.Rectangle(0, 0, 10, height, color=P().panel2, batch=batch)
        self.fill = pyglet.shapes.Rectangle(0, 0, 0, height, color=self.normal, batch=batch)

    def place(self, x: float, y: float, width: float) -> None:
        self.x, self.y, self.width = x, y, max(10.0, width)
        for r in (self.track,):
            r.x, r.y, r.width = x, y, self.width
        self.fill.x, self.fill.y = x, y
        self.rim.x, self.rim.y, self.rim.width = x - 2, y - 2, self.width + 4

    def hide(self) -> None:
        self.track.opacity = self.fill.opacity = self.rim.opacity = 0

    def set(self, done: float, base=None, remaining: bool = False) -> str:
        """Põe a barra a `done` (0–1) do bloco e devolve a fase de cor. `remaining=True`: a
        barra mostra o que **falta** (vai encolhendo até ao fim do bloco)."""
        done = max(0.0, min(1.0, done))
        self.stage = self._bb.stage(1.0 - done, self.cfg)
        self.track.opacity = 255
        self.fill.opacity = 255
        self.fill.width = max(1.0, self.width * ((1.0 - done) if remaining else done))
        self.fill.color = self._bb.color(self.stage, base or self.normal)
        self.rim.opacity = 255 if self.stage == self._bb.BLACK else 0
        return self.stage


class TopBar:
    """Faixa do topo, sempre à vista: os aparelhos e o estado de cada um, e os
    botões Dispositivos, Definições e Ligar/Desligar (sair)."""

    H = 32
    CHIPS = 6
    SEARCH_W = 270          # a pesquisa: sempre aqui, ao lado da data e hora

    def __init__(self, window):
        from perennia.gfx import icons
        self.window = window
        self.batch = pyglet.graphics.Batch()
        self.msg = MessageBar(window)
        self.bg = pyglet.shapes.Rectangle(0, 0, 10, self.H, color=HEADER, batch=self.batch)
        self.brand = make_label("Perennia", font_size=12, bold=True, color=HEADER_TEXT,
                                anchor_y="center", batch=self.batch)
        self.brand_dot = pyglet.shapes.Circle(0, 0, 4, color=_theme.mix(
            _theme.P.good, (255, 255, 255), 0.25), batch=self.batch)
        self.chips = []
        for _ in range(self.CHIPS):
            dot = pyglet.shapes.Rectangle(0, 0, 8, 8, color=GOOD[:3], batch=self.batch)
            lab = make_label("", font_size=11, color=HEADER_TEXT, anchor_y="center",
                             batch=self.batch)
            self.chips.append((dot, lab))
        self.more = make_label("", font_size=11, color=HEADER_DIM, anchor_y="center",
                               batch=self.batch)
        # a tarefa em segundo plano (a sincronização do GarminDB), ao lado de «Perennia»:
        # clica-se para ver o progresso (ronda 34)
        self.task_bg = pyglet.shapes.Rectangle(0, 0, 0, self.H - 8,
                                               color=_theme.mix(HEADER, (255, 255, 255), 0.13),
                                               batch=self.batch)
        self.task_dot = pyglet.shapes.Circle(0, 0, 4, color=ACCENT[:3], batch=self.batch)
        self.task_lab = make_label("", font_size=11, bold=True, color=HEADER_TEXT,
                                   anchor_y="center", batch=self.batch)
        self.task_text = ""
        self.task_state: str | None = None
        self._task_rect: tuple[float, float] | None = None
        self.task_bg.opacity = self.task_dot.opacity = 0
        self.buttons: dict[str, tuple] = {}
        for key_, icon in (("claude", "ui_edit"), ("glossary", "checklist"),
                           ("devices", "devices"),
                           ("backups", "recover"), ("settings", "gear"),
                           ("quit", "power_button")):
            r = pyglet.shapes.Rectangle(0, 0, 10, self.H - 6,
                                        color=_theme.mix(HEADER, (255, 255, 255), 0.13),
                                        batch=self.batch)
            lab = make_label("", font_size=11, bold=True, color=HEADER_TEXT, anchor_y="center",
                             batch=self.batch)
            ic = icons.sprite(icon, 0, 0, 18, batch=self.batch, opacity=235,
                              tint=HEADER_TEXT)
            self.buttons[key_] = (r, lab, ic)
        # (ronda 41) o tamanho da letra, à mão também durante uma sessão: «Aa 100 %»
        r = pyglet.shapes.Rectangle(0, 0, 10, self.H - 6,
                                    color=_theme.mix(HEADER, (255, 255, 255), 0.13),
                                    batch=self.batch)
        lab = make_label("Aa", font_size=11, bold=True, color=HEADER_TEXT, anchor_y="center",
                         batch=self.batch)
        self.buttons["font"] = (r, lab, None)
        self.enabled = {"glossary": True, "devices": True, "backups": True, "settings": True,
                        "quit": True, "font": True, "claude": True}
        # (ronda 56) os botões que as Definições escondem (o «Claude» dos pedidos de alteração)
        self.hidden: set[str] = set()
        self.devices: list[tuple[str, str]] = []
        self._chip_rects: list[tuple[float, float, float]] = []
        # data e hora, ao lado do botão Dispositivos
        self.clock = make_label("", font_size=11, bold=True, color=HEADER_TEXT,
                                anchor_x="right", anchor_y="center", batch=self.batch)
        self._clock_key = None
        self.now = None                       # para os testes: uma hora fixa
        self.update_clock()
        self.layout()

    def clock_text(self, compact: bool | None = None) -> str:
        """«sex 27/11/2026 · 10:15»; numa janela estreita, «27/11 · 10:15»."""
        import datetime as _dt
        from perennia.core.i18n import tr
        now = self.now or _dt.datetime.now()
        if compact if compact is not None else getattr(self, "compact", False):
            return f"{now.day:02d}/{now.month:02d} · {now.hour:02d}:{now.minute:02d}"
        days = tr("seg ter qua qui sex sáb dom", "Mon Tue Wed Thu Fri Sat Sun").split()
        return f"{days[now.weekday()]} {now.day:02d}/{now.month:02d}/{now.year} · " \
               f"{now.hour:02d}:{now.minute:02d}"

    def update_clock(self) -> bool:
        """Muda o texto quando muda o minuto (devolve True se mudou)."""
        text = self.clock_text()
        if text == self._clock_key:
            return False
        self._clock_key = text
        self.clock.text = text
        return True

    def set_texts(self, devices: str, settings: str, quit_: str, backups: str = "Backups",
                  glossary: str = "Glossário", font: str = "Aa", claude: str = "Claude") -> None:
        self.full_labels = {"devices": devices, "settings": settings, "quit": quit_,
                            "backups": backups, "glossary": glossary, "font": font,
                            "claude": claude}
        for k, txt in self.full_labels.items():
            self.buttons[k][1].text = txt
        self._clock_key = None
        self.update_clock()
        self.layout()

    SEARCH_MIN = 150
    GAP = 4                 # entre os botões da direita
    # numa janela estreita, o que encolhe (antes de a pesquisa tapar «Perennia» e a tarefa), por
    # passos: 1) «Backups» e a hora curta; 2) (ronda 56) «Claude» só com o ícone; 3) também o
    # «Glossário»; 4) «Aa» sem a percentagem. Vazio: só o ícone. Cada passo só se dá se a pesquisa
    # ficasse com menos de SEARCH_MIN (estreita, diz só «Pesquisar»).
    COMPACT_STEPS = ({}, {"backups": "Backups"},
                     {"backups": "Backups", "claude": ""},
                     {"backups": "Backups", "claude": "", "glossary": ""},
                     {"backups": "Backups", "claude": "", "glossary": "", "font": "Aa"})

    def _place_buttons(self, w: float, h: float) -> float:
        """Os botões da direita e a hora; devolve onde acaba a hora (à esquerda)."""
        x = w - 12
        for k in ("quit", "settings", "backups", "devices", "glossary", "claude", "font"):
            r, lab, ic = self.buttons[k]
            if k in self.hidden:
                r.width, r.opacity = 0, 0
                lab.x = -10000
                if ic is not None:
                    ic.x = -10000
                continue
            pad = 42 if ic is not None else 20
            bw = max(64 if ic is not None else 40, text_px(lab.text, 11, True) + pad)
            x -= bw
            r.x, r.y, r.width = x, h - self.H + 3, bw
            if ic is not None:
                # só o ícone (numa janela estreita): ao centro do botão
                ic.x = x + 7 if lab.text else x + (bw - 18) / 2
                ic.y = h - self.H + 7
            lab.x, lab.y = (x + 29 if ic is not None else x + 10), h - self.H / 2
            x -= self.GAP
        self.clock.x, self.clock.y = x - 8, h - self.H / 2
        return x - (8 + text_px(self.clock.text, 11, True) + 14)

    def layout(self) -> None:
        w, h = self.window.width, self.window.height
        self.bg.x, self.bg.y, self.bg.width = 0, h - self.H, w
        # à esquerda: «Perennia» e, se houver, a tarefa em segundo plano
        left = 26 + text_px(self.brand.text, 12, True) + 20
        if getattr(self, "task_text", ""):
            left += min(self.TASK_MAX_W, 40 + text_px(self.task_text, 11, True)) + 16
        full = getattr(self, "full_labels", {})
        for step, shorts in enumerate(self.COMPACT_STEPS):
            self.compact = step > 0
            for k in self.COMPACT_STEPS[-1]:
                lab = self.buttons[k][1]
                lab.text = shorts[k] if k in shorts else full.get(k, lab.text)
            self._clock_key = None
            self.update_clock()
            x = self._place_buttons(w, h)
            if x - 12 - left >= self.SEARCH_MIN:
                break                                 # senão, no último passo: 150 px no mínimo
        self._search_right = x
        # a pesquisa encolhe (até 150 px) antes de tapar «Perennia» e o indicador da tarefa
        self.search_w = max(self.SEARCH_MIN, min(self.SEARCH_W, x - 12 - left))
        x -= self.search_w + 12
        self._buttons_left = x
        self._place_chips()

    def search_slot(self) -> tuple[float, float, float, float]:
        """Onde fica a pesquisa: (direita, topo, largura, altura)."""
        return (getattr(self, "_search_right", self.window.width - 400),
                self.window.height - 4, getattr(self, "search_w", self.SEARCH_W), self.H - 8)

    def set_devices(self, devices: list[tuple[str, str]]) -> None:
        """[(nome, estado)] com estado em ok | lost | off."""
        if devices != self.devices:
            self.devices = list(devices)
            self._place_chips()

    TASK_MAX_W = 360

    def set_task(self, text: str, state: str | None) -> bool:
        """A tarefa em segundo plano: texto e estado (run | ok | fail | stop), ou nada.
        Devolve True quando a pesquisa mudou de tamanho (o ecrã volta a pô-la no sítio)."""
        if (text, state) == (self.task_text, self.task_state):
            return False
        grew = bool(text) != bool(self.task_text) or len(text) != len(self.task_text)
        self.task_text, self.task_state = text, state
        if grew:
            before = getattr(self, "search_w", None)
            self.layout()                 # a pesquisa abre (ou fecha) espaço para o indicador
            return self.search_w != before
        self._place_chips()
        return False

    def _place_task(self, x: float) -> float:
        """Põe o indicador da tarefa a partir de `x`; devolve onde começa o resto."""
        h = self.window.height
        if not self.task_text:
            self.task_lab.text = ""
            self.task_bg.opacity = self.task_dot.opacity = 0
            self._task_rect = None
            return x
        # nunca por cima da pesquisa: com pouco espaço o texto encolhe, e no limite fica só
        # o ponto (continua a dar para clicar)
        room = min(self.TASK_MAX_W, getattr(self, "_buttons_left", self.window.width) - 10 - x)
        text = fit_text(self.task_text, room - 40, 11, bold=True) if room >= 80 else ""
        wdt = 28 + (text_px(text, 11, True) + 12 if text else 0)
        self.task_bg.x, self.task_bg.y = x, h - self.H + 4
        self.task_bg.width = wdt
        self.task_bg.opacity = 255
        self.task_dot.x, self.task_dot.y = x + 14, h - self.H / 2
        self.task_dot.opacity = 255
        self.task_dot.color = {"run": ACCENT[:3], "ok": GOOD[:3], "fail": BAD[:3]}.get(
            self.task_state or "", HEADER_DIM[:3])
        self.task_lab.text = text
        self.task_lab.x, self.task_lab.y = x + 26, h - self.H / 2
        self.task_lab.color = (_theme.rgba(_theme.mix(BAD[:3], (255, 255, 255), 0.45))
                               if self.task_state == "fail" else HEADER_TEXT)
        self._task_rect = (x, x + wdt)
        return x + wdt + 16

    def _place_chips(self) -> None:
        h = self.window.height
        self.brand_dot.x, self.brand_dot.y = 16, h - self.H / 2
        self.brand.x, self.brand.y = 26, h - self.H / 2
        x = 26 + text_px(self.brand.text, 12, True) + 20
        x = self._place_task(x)
        limit = getattr(self, "_buttons_left", self.window.width) - 10
        self._chip_rects = []
        shown = 0
        for (dot, lab), dev in zip(self.chips, self.devices + [None] * self.CHIPS):
            if dev is None:
                lab.text = ""
                dot.opacity = 0
                continue
            name, state = dev
            text = name if len(name) <= 22 else name[:21] + "…"
            wdt = 18 + text_px(text, 11) + 16
            if x + wdt > limit:
                lab.text = ""
                dot.opacity = 0
                continue
            dot.opacity = 255
            dot.color = {"ok": _theme.mix(GOOD[:3], (255, 255, 255), 0.2),
                         "lost": _theme.mix(BAD[:3], (255, 255, 255), 0.2)}.get(
                state, HEADER_DIM[:3])
            dot.x, dot.y = x, h - self.H / 2 - 4
            lab.text = text
            lab.color = HEADER_TEXT if state == "ok" else (
                _theme.rgba(_theme.mix(BAD[:3], (255, 255, 255), 0.45)) if state == "lost"
                else HEADER_DIM)
            lab.x, lab.y = x + 14, h - self.H / 2
            self._chip_rects.append((x, x + wdt, shown))
            x += wdt
            shown += 1
        hidden = len(self.devices) - shown
        self.more.text = f"+{hidden}" if hidden > 0 else ""
        self.more.x, self.more.y = x, h - self.H / 2
        if not self.devices:
            self.more.text = ""

    def set_hidden(self, key_: str, hidden: bool) -> None:
        """Esconde (ou volta a mostrar) um botão; a pesquisa ganha o espaço."""
        if (key_ in self.hidden) == hidden:
            return
        if hidden:
            self.hidden.add(key_)
        else:
            self.hidden.discard(key_)
            self.set_enabled(key_, self.enabled.get(key_, True))
        self.layout()

    def set_enabled(self, key_: str, on: bool) -> None:
        self.enabled[key_] = on
        r, lab, ic = self.buttons[key_]
        if key_ in self.hidden:
            return
        lab.color = HEADER_TEXT if on else HEADER_DIM
        r.opacity = 255 if on else 110
        if ic is not None:
            ic.opacity = 235 if on else 70

    def hit(self, mx: float, my: float) -> str | None:
        if my < self.window.height - self.H:
            return None
        for k, (r, _lab, _ic) in self.buttons.items():
            if k not in self.hidden and r.x <= mx <= r.x + r.width:
                return k
        if self._task_rect is not None and self._task_rect[0] <= mx <= self._task_rect[1]:
            return "task"
        sr = getattr(self, "_search_right", None)
        if sr is not None and sr - getattr(self, "search_w", self.SEARCH_W) <= mx <= sr:
            return "search"
        for x0, x1, _i in self._chip_rects:
            if x0 <= mx <= x1:
                return "devices"
        return "bar"

    def draw(self) -> None:
        if self.update_clock():
            self.layout()
        if self.task_state == "run" and self.task_text:      # a pulsar enquanto corre
            import math
            import time as _time
            self.task_dot.opacity = int(130 + 125 * abs(math.sin(_time.monotonic() * 3)))
        self.batch.draw()


class Popup:
    """Fundo escurecido e um painel ao centro (diálogos e o gestor de aparelhos)."""

    def __init__(self, window, width: float = 720, height: float = 460):
        self.window = window
        self.batch = pyglet.graphics.Batch()
        self.shade = pyglet.shapes.Rectangle(0, 0, 10, 10, color=P().shade, batch=self.batch)
        self.shade.opacity = P().shade_alpha
        self.outline = pyglet.shapes.Rectangle(0, 0, 10, 10, color=BORDER, batch=self.batch)
        self.panel = pyglet.shapes.Rectangle(0, 0, 10, 10, color=PANEL, batch=self.batch)
        self.edge = pyglet.shapes.Rectangle(0, 0, 10, 4, color=HEADER, batch=self.batch)
        self.want = (width, height)
        self.layout()

    def layout(self) -> None:
        w, h = self.window.width, self.window.height
        pw = min(self.want[0], w - 60)
        ph = min(self.want[1], h - 80)
        self.shade.x, self.shade.y, self.shade.width, self.shade.height = 0, 0, w, h
        self.x, self.y, self.w, self.h = (w - pw) / 2, (h - ph) / 2 - 6, pw, ph
        self.panel.x, self.panel.y, self.panel.width, self.panel.height = (
            self.x, self.y, self.w, self.h)
        o = self.outline
        o.x, o.y, o.width, o.height = self.x - 1, self.y - 1, self.w + 2, self.h + 2
        self.edge.x, self.edge.y, self.edge.width = self.x, self.y + self.h - 4, self.w

    def inside(self, mx: float, my: float) -> bool:
        return self.x <= mx <= self.x + self.w and self.y <= my <= self.y + self.h

    def draw(self) -> None:
        self.batch.draw()


class SessionClock:
    """O tempo total da sessão, ao centro do topo e destacado; por baixo, o
    tempo da série / volta / passo em curso."""

    def __init__(self, window, batch=None):
        self.window = window
        self.batch = batch or pyglet.graphics.Batch()
        self._own = batch is None
        self.bg = pyglet.shapes.Rectangle(0, 0, 10, 10, color=HEADER, batch=self.batch)
        self.edge = pyglet.shapes.Rectangle(0, 0, 10, 3, color=ACCENT[:3], batch=self.batch)
        self.cap = make_label("", font_size=9, bold=True, color=HEADER_DIM, anchor_x="center",
                              anchor_y="top", batch=self.batch)
        self.value = make_label("0:00", font_size=28, bold=True, color=HEADER_TEXT,
                                anchor_x="center", anchor_y="top", batch=self.batch)
        self.sub = make_label("", font_size=11, color=HEADER_TEXT, anchor_x="center",
                              anchor_y="top", batch=self.batch)
        self.layout()

    def layout(self) -> None:
        w, h = self.window.width, self.window.height
        cw, ch = 230, 84
        x, top = w / 2 - cw / 2, h - 30
        self.bg.x, self.bg.y, self.bg.width, self.bg.height = x, top - ch, cw, ch
        self.edge.x, self.edge.y, self.edge.width = x, top - ch, cw
        self.cap.x, self.cap.y = w / 2, top - 5
        self.value.x, self.value.y = w / 2, top - 18
        self.sub.x, self.sub.y = w / 2, top - 60

    def set(self, total_s: float, sub: str = "", caption: str | None = None) -> None:
        from perennia.core.i18n import tr
        from perennia.core.units import hms
        self.cap.text = caption if caption is not None else tr("TEMPO TOTAL", "TOTAL TIME")
        self.value.text = hms(total_s)
        if self._alert is None:
            self.sub.text = sub

    _alert: int | None = None

    def alert(self, n: int | None) -> None:
        """Nos últimos segundos de um bloco, uma série ou um descanso: a caixa pisca a vermelho e
        mostra os segundos que faltam (5, 4, 3, 2, 1). `None` volta ao normal."""
        import time
        self._alert = n
        if n is None:
            self.bg.color = HEADER
            self.sub.font_size = 11
            return
        on = int(time.monotonic() * 3) % 2 == 0          # pisca três vezes por segundo
        self.bg.color = _theme.P.danger[:3] if on else HEADER
        self.sub.font_size = 22
        self.sub.text = str(n)

    def draw(self) -> None:
        if self._own:
            self.batch.draw()


class CountdownBadge:
    """Só os últimos segundos: um número grande, a vermelho e a piscar, ao centro do topo,
    quando falta pouco para o fim de um bloco (ver `perennia.core.cues`). Fora disso não se vê —
    é o que sobra do antigo contador do topo, que a corrida e o remo já não têm (o tempo total
    e o da volta são métricas). Mesma interface do `SessionClock` (`alert`, `layout`, `set`)."""

    def __init__(self, window, batch=None):
        self.window = window
        self.batch = batch or pyglet.graphics.Batch()
        self._own = batch is None
        self.bg = pyglet.shapes.Rectangle(0, 0, 10, 10, color=_theme.P.danger[:3],
                                          batch=self.batch)
        self.bg.opacity = 0
        self.value = make_label("", font_size=40, bold=True, color=HEADER_TEXT,
                                anchor_x="center", anchor_y="center", batch=self.batch)
        self._alert: int | None = None
        self.layout()

    def layout(self) -> None:
        w, h = self.window.width, self.window.height
        bw, bh = 110, 74
        self.bg.x, self.bg.y, self.bg.width, self.bg.height = w / 2 - bw / 2, h - 44 - bh, bw, bh
        self.value.x, self.value.y = w / 2, h - 44 - bh / 2

    def set(self, *_args, **_kw) -> None:
        pass                                          # já não há contador do tempo total

    def alert(self, n: int | None) -> None:
        import time
        self._alert = n
        if n is None:
            self.bg.opacity = 0
            self.value.text = ""
            return
        on = int(time.monotonic() * 3) % 2 == 0       # pisca três vezes por segundo
        self.bg.opacity = 255 if on else 90
        self.value.text = str(n)

    def draw(self) -> None:
        if self._own:
            self.batch.draw()


class CenterNotice:
    """Aviso ao centro do ecrã, sem escurecer o resto: um título, um número grande e uma linha
    por baixo. É onde a sessão de ginásio mostra a contagem decrescente da série (por tempo) ou
    do descanso quando a métrica «Série / descanso» não está no ecrã."""

    def __init__(self, window, batch=None):
        self.window = window
        self.batch = batch or pyglet.graphics.Batch()
        self._own = batch is None
        self.visible = False
        self.outline = pyglet.shapes.Rectangle(0, 0, 10, 10, color=_theme.P.border[:3],
                                               batch=self.batch)
        self.bg = pyglet.shapes.Rectangle(0, 0, 10, 10, color=PANEL, batch=self.batch)
        self.edge = pyglet.shapes.Rectangle(0, 0, 10, 5, color=ACCENT[:3], batch=self.batch)
        self.title = make_label("", font_size=18, bold=True, color=ACCENT, anchor_x="center",
                                anchor_y="center", batch=self.batch)
        self.big = make_label("", font_size=64, bold=True, color=TEXT, anchor_x="center",
                              anchor_y="center", batch=self.batch)
        self.sub = make_label("", font_size=13, color=DIM, anchor_x="center",
                              anchor_y="center", batch=self.batch)
        for r in (self.outline, self.bg, self.edge):
            r.opacity = 0
        self.layout()

    def layout(self) -> None:
        w, h = self.window.width, self.window.height
        bw, bh = min(460, w - 60), 230
        self._bw = bw
        x, y = (w - bw) / 2, (h - bh) / 2
        self.outline.x, self.outline.y = x - 1, y - 1
        self.outline.width, self.outline.height = bw + 2, bh + 2
        self.bg.x, self.bg.y, self.bg.width, self.bg.height = x, y, bw, bh
        self.edge.x, self.edge.y, self.edge.width = x, y + bh - 5, bw
        self.title.x, self.title.y = w / 2, y + bh - 34
        self.big.x, self.big.y = w / 2, y + bh / 2 - 6
        self.sub.x, self.sub.y = w / 2, y + 26

    def show(self, title: str, big: str, sub: str = "", color=None) -> None:
        self.visible = True
        col = color or _theme.P.accent
        for r in (self.outline, self.bg, self.edge):
            r.opacity = 255
        self.edge.color = tuple(col[:3])
        room = getattr(self, "_bw", 460) - 28          # o texto nunca sai da caixa
        self.title.text = fit_text(title, room, 18, True)
        self.sub.text = fit_text(sub, room, 13)
        self.title.color = _theme.rgba(col)
        self.update_big(big, col)

    def update_big(self, big: str, color=None) -> None:
        self.big.text = big
        if color is not None:
            self.big.color = _theme.rgba(color)
            self.edge.color = tuple(color[:3])

    def hide(self) -> None:
        self.visible = False
        for r in (self.outline, self.bg, self.edge):
            r.opacity = 0
        self.title.text = self.big.text = self.sub.text = ""

    def draw(self) -> None:
        if self._own and self.visible:
            self.batch.draw()


class GridView:
    """Cartões em grelha, a ocupar a área toda (sem deslocar): para escolher
    muitas coisas de uma vez, como as métricas disponíveis. Cada cartão tem
    um rótulo, uma nota pequena e um estado (ligado / desligado)."""

    GAP = 8

    def __init__(self):
        self.batch = pyglet.graphics.Batch()
        self.cells: list = []
        self.rects: list[tuple[float, float, float, float]] = []
        self.cols = 1
        self.index = 0
        self.geometry = (48, 600, 800, 80)

    def _cell(self):
        bg = pyglet.shapes.Rectangle(0, 0, 10, 10, color=PANEL, batch=self.batch)
        bar = pyglet.shapes.Rectangle(0, 0, 4, 10, color=GOOD[:3], batch=self.batch)
        lab = make_label("", font_size=12, bold=True, color=TEXT, anchor_y="center",
                         batch=self.batch)
        note = make_label("", font_size=9, color=DIM, anchor_y="center", batch=self.batch)
        mark = make_label("", font_size=12, bold=True, color=GOOD, anchor_x="right",
                          anchor_y="center", batch=self.batch)
        return bg, bar, lab, note, mark

    def layout(self, x: float, top: float, width: float, bottom: float) -> None:
        self.geometry = (x, top, width, bottom)

    def set(self, entries: list[tuple[str, str, bool, bool]], index: int = 0) -> None:
        """entries: [(rótulo, nota, ligado, ativo)]."""
        x, top, width, bottom = self.geometry
        n = len(entries)
        while len(self.cells) < n:
            self.cells.append(self._cell())
        h_all = max(40.0, top - bottom)
        best = None
        for cols in range(1, 9):
            rows = -(-n // cols) if n else 1
            tw = (width - self.GAP * (cols - 1)) / cols
            th = (h_all - self.GAP * (rows - 1)) / rows
            if tw < 150:
                break
            score = abs(tw / max(th, 1) - 4.5) + (100 if th < 30 else 0)
            if best is None or score < best[0]:
                best = (score, cols, tw, min(th, 64))
        _s, cols, tw, th = best or (0, 1, width, 40)
        self.cols = cols
        self.index = max(0, min(index, n - 1)) if n else 0
        self.rects = []
        for k, (bg, bar, lab, note, mark) in enumerate(self.cells):
            if k >= n:
                bg.opacity = bar.opacity = 0
                lab.text = note.text = mark.text = ""
                continue
            text, sub, on, enabled = entries[k]
            r, c = divmod(k, cols)
            cx = x + c * (tw + self.GAP)
            cy = top - (r + 1) * th - r * self.GAP
            self.rects.append((cx, cy, tw, th))
            sel = k == self.index
            bg.x, bg.y, bg.width, bg.height = cx, cy, tw, th
            bg.color = SELECT if sel else (PANEL if on else PANEL2)
            bg.opacity = 255
            bar.x, bar.y, bar.height = cx, cy, th
            bar.color = ACCENT[:3] if sel else GOOD[:3]
            bar.opacity = 255 if (on or sel) else 0
            size = 12 if th >= 40 else 11
            lab.font_size = size
            lab.text = _fit(text, tw - 46, size)
            lab.color = ACCENT if sel else (TEXT if enabled and on else DIM)
            lab.x, lab.y = cx + 14, cy + th / 2 + (7 if sub and th >= 40 else 0)
            note.text = _fit(sub, tw - 46, 9) if th >= 40 else ""
            note.x, note.y = cx + 14, cy + th / 2 - 9
            mark.text = "✓" if on else ""
            mark.x, mark.y = cx + tw - 10, cy + th / 2

    def hit(self, mx: float, my: float) -> int | None:
        for k, (cx, cy, tw, th) in enumerate(self.rects):
            if cx <= mx <= cx + tw and cy <= my <= cy + th:
                return k
        return None

    def draw(self) -> None:
        self.batch.draw()


class TextColumns:
    """Texto em colunas (grupos com título e linhas «tecla — o que faz»), a
    ocupar a área toda: os atalhos de teclado."""

    def __init__(self):
        self.batch = pyglet.graphics.Batch()
        self.labels: list = []
        self.geometry = (48, 600, 800, 80)

    def layout(self, x: float, top: float, width: float, bottom: float) -> None:
        self.geometry = (x, top, width, bottom)

    def set(self, groups: list[tuple[str, list[tuple[str, str]]]]) -> None:
        x, top, width, bottom = self.geometry
        lines = sum(len(rows) + 2 for _g, rows in groups)
        height = max(60.0, top - bottom)
        cols, row_h = 1, 22.0
        for cols in range(1, 6):
            # folga de 10 %: um grupo não se parte no fundo de uma coluna
            row_h = min(22.0, height / max(1, -(-int(lines * 1.1) // cols)))
            if row_h >= 17 or (width - 24 * cols) / (cols + 1) < 220:
                break
        per = max(1, int(height // row_h))
        col_w = (width - 24 * (cols - 1)) / cols
        need = sum(len(rows) * 2 + 1 for _g, rows in groups)
        while len(self.labels) < need:
            self.labels.append(make_label("", font_size=10, color=TEXT, anchor_y="center",
                                          batch=self.batch))
        k = 0
        slot = 0

        def place(text, xx, slot_, bold=False, color=TEXT, anchor="left", size=10):
            nonlocal k
            lab = self.labels[k]
            k += 1
            c, r = divmod(slot_, per)
            lab.text = text
            lab.font_size = size
            lab.color = color
            try:
                lab.bold = bold
                lab.anchor_x = anchor
            except Exception:
                pass
            lab.x = x + c * (col_w + 24) + xx
            lab.y = top - r * row_h - row_h / 2
            return lab

        size = 10 if row_h >= 18 else 9
        key_w = min(150.0, col_w * 0.38)
        for title, rows in groups:
            # um grupo não começa no fundo de uma coluna
            if slot % per and (slot % per) + 2 > per:
                slot += per - slot % per
            place(title, 0, slot, True, ACCENT, size=size + 1)
            slot += 1
            for key_, what in rows:
                place(key_, 0, slot, True, TEXT, size=size)
                place(_fit(what, col_w - key_w - 8, size), key_w, slot, False, DIM, size=size)
                slot += 1
            slot += 1
        for lab in self.labels[k:]:
            lab.text = ""

    def draw(self) -> None:
        self.batch.draw()


class LapPanel:
    """As voltas, sempre no mesmo sítio e da mesma maneira em todos os
    desportos (como no ecrã do ciclismo): em cima a volta em curso, com seis
    números, e por baixo as voltas já feitas. Pisca quando se marca uma."""

    CELL_H = 52
    PREV_ROW = 26
    MAX_PREV = 10

    def __init__(self):
        b = self.batch = pyglet.graphics.Batch()
        self.outline = pyglet.shapes.Rectangle(0, 0, 10, 10, color=BORDER, batch=b)
        self.bg = pyglet.shapes.Rectangle(0, 0, 10, 10, color=PANEL, batch=b)
        self.flash = pyglet.shapes.Rectangle(0, 0, 10, 10, color=ACCENT[:3], batch=b)
        self.flash.opacity = 0
        self.title = make_label("", font_size=17, bold=True, color=ACCENT, anchor_y="top",
                                batch=b)
        self.cells = [(make_label("", font_size=11, color=DIM, anchor_y="top", batch=b),
                       make_label("", font_size=19, bold=True, color=TEXT, anchor_y="top",
                                  batch=b)) for _ in range(6)]
        self.prev_title = make_label("", font_size=11, bold=True, color=DIM, anchor_y="top",
                                     batch=b)
        self.prev = [make_label("", font_size=14, color=TEXT, anchor_y="top", batch=b)
                     for _ in range(self.MAX_PREV)]
        self.geometry = (0, 0, 300, 0)
        self.rows = 0
        self._flash_at: float | None = None

    def layout(self, x: float, top: float, width: float, bottom: float) -> None:
        self.geometry = (x, top, width, bottom)
        h = top - bottom
        for r in (self.outline,):
            r.x, r.y, r.width, r.height = x - 1, bottom - 1, width + 2, h + 2
        for r in (self.bg, self.flash):
            r.x, r.y, r.width, r.height = x, bottom, width, h
        self.title.x, self.title.y = x + 12, top - 8
        for i, (cap, val) in enumerate(self.cells):
            c, r = i % 2, i // 2
            cx = x + 12 + c * (width / 2)
            cy = top - 36 - r * self.CELL_H
            cap.x, cap.y = cx, cy
            val.x, val.y = cx, cy - 15
        py = top - 36 - 3 * self.CELL_H - 4
        self.prev_title.x, self.prev_title.y = x + 12, py
        self.rows = max(0, min(self.MAX_PREV, int((py - 20 - bottom - 6) // self.PREV_ROW)))
        for i, lab in enumerate(self.prev):
            lab.x, lab.y = x + 12, py - 20 - i * self.PREV_ROW

    def set(self, title: str, cells: list[tuple[str, str]], prev: list[str],
            prev_title: str = "") -> None:
        """`prev`: as voltas feitas, da mais recente para a mais antiga."""
        x, top, width, bottom = self.geometry
        self.title.text = title
        for (cap, val), (c, v) in zip(self.cells, list(cells) + [("", "")] * 6):
            cap.text = c.upper()
            val.text = _fit(v, width / 2 - 18, 19)
        shown = prev[:self.rows]
        self.prev_title.text = prev_title if prev else ""
        for i, lab in enumerate(self.prev):
            lab.text = _fit(shown[i], width - 24, 14) if i < len(shown) else ""
            lab.color = ACCENT if i == 0 else TEXT

    def pulse(self, now: float) -> None:
        self._flash_at = now

    def update(self, now: float) -> None:
        if self._flash_at is not None and now - self._flash_at < 1.5:
            self.flash.opacity = int(90 * (1.5 - (now - self._flash_at)) / 1.5)
        else:
            self.flash.opacity = 0

    def draw(self) -> None:
        self.batch.draw()


class Table:
    """Uma tabela simples: cabeçalho e linhas; cada célula é um texto ou
    (texto, nota pequena por baixo). Ocupa a largura dada, linhas iguais."""

    MAX_COLS, MAX_ROWS = 8, 16

    def __init__(self):
        b = self.batch = pyglet.graphics.Batch()
        self.bg = pyglet.shapes.Rectangle(0, 0, 1, 1, color=PANEL, batch=b)
        self.head_bg = pyglet.shapes.Rectangle(0, 0, 1, 1, color=PANEL2, batch=b)
        self.title = make_label("", font_size=13, bold=True, color=TEXT, anchor_y="bottom",
                                batch=b)
        self.empty = make_label("", font_size=12, color=DIM, anchor_y="top", batch=b)
        self.stripes = [pyglet.shapes.Rectangle(0, 0, 1, 1, color=PANEL2, batch=b)
                        for _ in range(self.MAX_ROWS)]
        self.heads = [make_label("", font_size=10, bold=True, color=DIM, anchor_y="center",
                                 batch=b) for _ in range(self.MAX_COLS)]
        self.cells = [[(make_label("", font_size=12, bold=True, color=TEXT, anchor_y="center",
                                   batch=b),
                        make_label("", font_size=9, color=DIM, anchor_y="center", batch=b))
                       for _ in range(self.MAX_COLS)] for _ in range(self.MAX_ROWS)]
        self.geometry = (48, 500, 800, 60)
        self.rows: list = []

    def layout(self, x: float, top: float, width: float, bottom: float) -> None:
        self.geometry = (x, top, width, bottom)

    def set(self, columns: list[str], rows: list[list], title: str = "",
            empty: str = "") -> None:
        x, top, width, bottom = self.geometry
        self.rows = rows
        n = min(len(rows), self.MAX_ROWS)
        head_h = 30
        row_h = max(22.0, min(40.0, (top - bottom - head_h - 24) / max(1, n)))
        h = head_h + n * row_h
        self.title.text = title
        self.title.x, self.title.y = x, top - 18
        y0 = top - 24
        self.bg.x, self.bg.y, self.bg.width, self.bg.height = x, y0 - h, width, h
        self.head_bg.x, self.head_bg.y = x, y0 - head_h
        self.head_bg.width, self.head_bg.height = width, head_h
        ncols = min(len(columns), self.MAX_COLS)
        # cada coluna com a largura do texto mais largo (medido), e o que sobra
        # repartido; se não couber, encolhem todas e o texto é cortado
        need = []
        for c in range(ncols):
            vals = [columns[c].upper()] + [
                str(row[c][0] if isinstance(row[c], tuple) else row[c])
                for row in rows[:self.MAX_ROWS] if c < len(row)]
            need.append(max(text_px(v, 12, bold=True) for v in vals) + 24)
        room = width - 12
        total = sum(need) or 1.0
        widths = [w_ * room / total for w_ in need] if total > room else \
            [w_ + (room - total) / max(1, ncols) for w_ in need]
        starts = [x + 12 + sum(widths[:c]) for c in range(ncols)]
        self._widths = widths

        def col_x(c: int) -> float:
            return starts[c] if c < ncols else x + width
        for c, lab in enumerate(self.heads):
            lab.text = columns[c].upper() if c < ncols else ""
            lab.x, lab.y = col_x(c), y0 - head_h / 2
        for r, (stripe, cells) in enumerate(zip(self.stripes, self.cells)):
            ry = y0 - head_h - (r + 1) * row_h
            stripe.x, stripe.y, stripe.width, stripe.height = x, ry, width, row_h
            stripe.opacity = 120 if (r < n and r % 2) else 0
            for c, (main, note) in enumerate(cells):
                if r >= n or c >= ncols:
                    main.text = note.text = ""
                    continue
                v = rows[r][c] if c < len(rows[r]) else ""
                text, sub = (v if isinstance(v, tuple) else (v, ""))
                main.font_size = 12 if row_h >= 30 else 11
                main.text = fit_text(str(text), widths[c] - 14, main.font_size, bold=True)
                mark = main.text[:1]
                main.color = GOOD if mark == "✓" else BAD if mark == "✗" else \
                    WARN if mark == "~" else (TEXT if c else DIM)
                note.text = str(sub) if row_h >= 30 else ""
                cx = col_x(c)
                main.x, main.y = cx, ry + row_h / 2 + (5 if note.text else 0)
                note.x, note.y = cx, ry + row_h / 2 - 9
        self.empty.text = empty if not rows else ""
        self.empty.x, self.empty.y = x + 12, y0 - head_h - 10

    def draw(self) -> None:
        self.batch.draw()


class StartCountdown:
    """A contagem decrescente antes de qualquer sessão começar (15 s por
    omissão): um número grande ao centro. A sessão só arranca no fim."""

    SECONDS = 15.0

    def __init__(self, window, seconds: float | None = None):
        self.window = window
        self.left = float(self.SECONDS if seconds is None else seconds)
        b = self.batch = pyglet.graphics.Batch()
        self.shade = pyglet.shapes.Rectangle(0, 0, 1, 1, color=PANEL, batch=b)
        self.shade.opacity = 235
        self.edge = pyglet.shapes.Rectangle(0, 0, 1, 3, color=ACCENT[:3], batch=b)
        self.cap = make_label("", font_size=16, color=DIM, anchor_x="center",
                              anchor_y="center", batch=b)
        self.num = make_label("", font_size=96, bold=True, color=ACCENT, anchor_x="center",
                              anchor_y="center", batch=b)
        self.hint = make_label("", font_size=11, color=DIM, anchor_x="center",
                               anchor_y="center", batch=b)
        # (ronda 42) saltar a espera: «Começar já» (ou Espaço / Enter) e «Cancelar» (Esc)
        self._btns: list[tuple[str, object, object, object]] = []
        for kind, primary in (("cancel", False), ("skip", True)):
            edge = pyglet.shapes.Rectangle(0, 0, 10, 10, color=BORDER, batch=b)
            bg = pyglet.shapes.Rectangle(0, 0, 10, 10, color=ACCENT[:3] if primary else PANEL,
                                         batch=b)
            lab = make_label("", font_size=13, bold=True,
                             color=ACCENT_TEXT if primary else TEXT, anchor_x="center",
                             anchor_y="center", batch=b)
            self._btns.append((kind, edge, bg, lab))
        self._rects: list[tuple[str, float, float, float, float]] = []

    def hit(self, mx: float, my: float) -> str | None:
        """«skip» (Começar já), «cancel» ou None."""
        for kind, x, y, w, h in self._rects:
            if x <= mx <= x + w and y <= my <= y + h:
                return kind
        return None

    @classmethod
    def for_app(cls, app) -> "StartCountdown":
        return cls(app.window, float(app.db.get("session_countdown_s", cls.SECONDS)))

    @property
    def active(self) -> bool:
        return self.left > 0

    def update(self, dt: float) -> bool:
        """Desconta o tempo; devolve True no instante em que chega a zero."""
        if self.left <= 0:
            return False
        self.left = max(0.0, self.left - dt)
        return self.left <= 0

    def text(self) -> str:
        import math
        return str(max(1, math.ceil(self.left)))

    def draw(self) -> None:
        if not self.active:
            return
        from perennia.core.i18n import tr
        w, h = self.window.width, self.window.height
        bw, bh = 460, 300
        x, y = (w - bw) / 2, (h - bh) / 2
        self.shade.x, self.shade.y, self.shade.width, self.shade.height = x, y, bw, bh
        self.edge.x, self.edge.y, self.edge.width = x, y + bh - 3, bw
        self.cap.text = tr("A sessão começa em", "The session starts in")
        self.cap.x, self.cap.y = w / 2, y + bh - 36
        self.num.text = self.text()
        self.num.x, self.num.y = w / 2, y + bh / 2 + 14
        self.hint.text = tr("prepara-te · Espaço ou Enter começa já · Esc cancela",
                            "get ready · Space or Enter starts now · Esc cancels")
        self.hint.x, self.hint.y = w / 2, y + 78
        texts = {"cancel": tr("Cancelar", "Cancel"), "skip": tr("Começar já", "Start now")}
        bwid = (bw - 48 - 12) / 2
        self._rects = []
        for k, (kind, edge, bg, lab) in enumerate(self._btns):
            bx = x + 24 + k * (bwid + 12)
            by = y + 18
            edge.x, edge.y, edge.width, edge.height = bx - 1, by - 1, bwid + 2, BUTTON_H + 2
            bg.x, bg.y, bg.width, bg.height = bx, by, bwid, BUTTON_H
            lab.text = fit_text(texts[kind], bwid - 16, 13, bold=True)
            lab.x, lab.y = bx + bwid / 2, by + BUTTON_H / 2
            self._rects.append((kind, bx, by, bwid, BUTTON_H))
        self.batch.draw()


class Tooltip:
    """A caixa com a descrição que aparece ao deixar o rato parado em cima de uma coisa que a
    tem (`Item.tip`): ao lado do cursor, com várias linhas, sem sair da janela."""

    DELAY_S = 0.35
    MAX_W = 460
    PAD = 10

    def __init__(self, window):
        self.window = window
        self.batch = pyglet.graphics.Batch()
        self.border = pyglet.shapes.Rectangle(0, 0, 10, 10, color=BORDER, batch=self.batch)
        self.bg = pyglet.shapes.Rectangle(0, 0, 10, 10, color=TOOLTIP, batch=self.batch)
        self.label = make_label("", font_size=11, color=TEXT, anchor_y="top", batch=self.batch)
        self.text = ""

    @staticmethod
    def lines_of(text: str, width: float, size: float = 11) -> int:
        """Quantas linhas ocupa o texto partido em `width` píxeis (estimativa)."""
        n = 0
        for para in (text or "").split("\n"):
            px = text_px(para, size) if para else 0.0
            n += max(1, int(px // max(1.0, width)) + (1 if px % max(1.0, width) else 0))
        return max(1, n)

    def show(self, text: str, mx: float, my: float) -> None:
        self.text = text
        self.bg.color, self.border.color, self.label.color = TOOLTIP, BORDER, TEXT
        w_win, h_win = self.window.width, self.window.height
        widest = max((text_px(p, 11) for p in text.split("\n")), default=0.0)
        inner = min(self.MAX_W, max(80.0, widest + 4))
        lines = self.lines_of(text, inner)
        h = lines * 17 + 2 * self.PAD
        w = inner + 2 * self.PAD
        x = mx + 16
        if x + w > w_win - 8:
            x = max(8, mx - 16 - w)
        y_top = my - 14
        if y_top - h < 8:
            y_top = min(h_win - 8, my + 14 + h)
        self.bg.x, self.bg.y, self.bg.width, self.bg.height = x, y_top - h, w, h
        b = self.border
        b.x, b.y, b.width, b.height = x - 1, y_top - h - 1, w + 2, h + 2
        set_wrap(self.label, inner)
        self.label.text = text
        self.label.x, self.label.y = x + self.PAD, y_top - self.PAD

    def draw(self) -> None:
        if self.text:
            self.batch.draw()
