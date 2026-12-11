"""(Ronda 50) Definições → Ecrã e idioma: a **ordem do menu principal** e as **cores dos
desportos**.

* **Ordem do menu principal** — uma linha por lugar (1.º, 2.º…), cada uma com uma lista
  pendente dos cartões: escolher um cartão para um lugar troca-o com o que lá estava. Grava
  logo (`home_tile_order`, uma lista das chaves de `HomeScreen.TILE_DEFS`). «Repor a ordem de
  origem» volta à do pedido (desportos e Rotas em cima; Treinador, Longevidade, Saúde,
  inventários e Estatísticas em baixo). Os cartões por fila são a opção `home_tiles_per_row`.
* **Cores dos desportos** — uma linha por desporto com a lista pendente das cores com nome.
  São as opções `calendar_color_*` (as mesmas de sempre): usadas nos calendários (o do ecrã
  inicial e os dos desportos), nos blocos do Conditioning e nos gráficos por desporto das
  Estatísticas gerais. Grava logo.
"""
from __future__ import annotations

from perennia.core import calendar_view as cv
from perennia.core import options as opt_mod
from perennia.core.i18n import t, tr
from perennia.ui.app import HomeScreen, Screen
from perennia.ui.widgets import Dropdown, Item


def _ordinal(n: int) -> str:
    return tr("{n}.º lugar", "Place {n}", n=n)


class TileOrderScreen(Screen):
    """A ordem dos cartões do ecrã inicial (listas pendentes, grava ao escolher)."""

    def _names(self) -> list[str]:
        return [t(HomeScreen.TILE_DEFS[k][0]) for k in HomeScreen.DEFAULT_ORDER]

    def enter(self) -> None:
        db = self.app.db
        order = list(HomeScreen.tile_order(db))
        per_row = int(opt_mod.get(db, "home_tiles_per_row"))
        self.chrome.set(tr("Ordem do menu principal", "Main menu order"),
                        tr("Escolhe o cartão de cada lugar (troca com o que lá estava) · "
                           "{n} cartões por fila", "Pick the tile for each place (it swaps "
                           "with the one there) · {n} tiles per row", n=per_row), "")
        keys = list(HomeScreen.DEFAULT_ORDER)
        names = self._names()
        items: list[Item] = []
        for i, k in enumerate(order):
            if i % per_row == 0:
                items.append(Item(tr("Fila {n}", "Row {n}", n=i // per_row + 1), header=True))
            items.append(Item(_ordinal(i + 1), value=t(HomeScreen.TILE_DEFS[k][0]),
                              data=("place", i),
                              dropdown=Dropdown(names, keys.index(k),
                                                lambda j, pos=i: self.put(pos, keys[j]),
                                                title=_ordinal(i + 1))))
        items.append(Item(tr("Repor a ordem de origem", "Restore the default order"),
                          button=True, action=self.reset))
        self.list.set_items(items, keep_index=True)

    def put(self, pos: int, k: str) -> None:
        order = list(HomeScreen.tile_order(self.app.db))
        j = order.index(k)
        order[pos], order[j] = order[j], order[pos]
        self.app.db.set("home_tile_order", order)
        self.enter()

    def reset(self) -> None:
        self.app.db.set("home_tile_order", list(HomeScreen.DEFAULT_ORDER))
        self.app.message(tr("Ordem de origem reposta", "Default order restored"))
        self.enter()


class SportColorsScreen(Screen):
    """A cor de cada desporto (calendários, blocos do Conditioning, gráficos)."""

    def enter(self) -> None:
        self.chrome.set(tr("Cores dos desportos", "Sport colours"),
                        tr("Usadas nos calendários, nos blocos do Conditioning e nos gráficos "
                           "por desporto", "Used in the calendars, the Conditioning blocks and "
                           "the per-sport charts"), "")
        names = list(cv.PALETTE)
        labels = [cv.palette_label(n) for n in names]
        items = []
        for sport in cv.COLOR_SPORTS:
            label = (tr("Outros desportos", "Other sports") if sport == "other"
                     else t(f"gen.sport.{'strength' if sport == 'gym' else sport}"))
            cur = cv.color_name(sport)
            items.append(Item(label, value=cv.palette_label(cur), data=("color", sport),
                              dropdown=Dropdown(labels, names.index(cur) if cur in names else 0,
                                                lambda j, s=sport: self.put(s, names[j]),
                                                title=label)))
        items.append(Item(tr("Repor as cores de origem", "Restore the default colours"),
                          button=True, action=self.reset))
        self.list.set_items(items, keep_index=True)

    def put(self, sport: str, name: str) -> None:
        db = self.app.db
        db.set(f"calendar_color_{sport}", name)
        opt_mod.apply(db)
        self.enter()

    def reset(self) -> None:
        db = self.app.db
        for sport in cv.COLOR_SPORTS:
            db.set(f"calendar_color_{sport}", opt_mod.BY_KEY[f"calendar_color_{sport}"].default)
        opt_mod.apply(db)
        self.app.message(tr("Cores de origem repostas", "Default colours restored"))
        self.enter()
