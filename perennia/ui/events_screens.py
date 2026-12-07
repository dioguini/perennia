"""O separador **Eventos** do menu de cada desporto (ronda 46).

Os Perennia Games (todos os desportos) e os Iron Challenges (ciclismo e corrida) saíram do
Challenge: gerem-se aqui, cada um no seu separador. Um evento nasce **em configuração**
(edita-se, ainda não se faz) e passa a **Pronto** quando está para ser feito.
"""
from __future__ import annotations

from pyglet.window import key

from perennia.core import sports as sp
from perennia.core import stages as stg
from perennia.core.i18n import tr
from perennia.ui.app import Screen


class EventsScreen(Screen):
    TABBED = True
    HUB_TAB = "events"

    def __init__(self, app, sport: str):
        self.sport = sport
        super().__init__(app)

    def views(self) -> tuple[str, ...]:
        return ("pgames", "iron") if self.sport in stg.ROUTE_SPORTS else ("pgames",)

    def tab_labels(self) -> list[str]:
        return [{"pgames": "Perennia Games", "iron": "Iron Challenges"}[v] for v in self.views()]

    @property
    def view(self) -> str:
        vs = self.views()
        return vs[self.tab % len(vs)]

    def enter(self) -> None:
        a = self.app
        if self.view == "iron":
            from perennia.ui.iron_screens import iron_items
            items = iron_items(a, self.sport)
            sub = tr("Iron Challenges: um .gpx enorme, por etapas, quando quiseres",
                     "Iron Challenges: one huge .gpx, in stages, whenever you like")
        else:
            from perennia.ui.pgames_screens import pg_items
            items = pg_items(a, self.sport)
            sub = tr("Perennia Games: vários desafios, quantas vezes quiseres",
                     "Perennia Games: several challenges, as often as you like")
        title = self.titles(f"{tr('Eventos', 'Events')} · {sp.name(self.sport)}", sub)[0]
        self.chrome.set(title, sub, self.footer())
        self.list.set_items(items, keep_index=True)

    def on_key(self, symbol: int, modifiers: int) -> bool:
        # Tab no último separador (Shift+Tab no primeiro) passa ao separador vizinho do menu
        if symbol == key.TAB and self.hub is not None:
            back = bool(modifiers & key.MOD_SHIFT)
            n = len(self.views())
            if (back and self.tab % n == 0) or (not back and self.tab % n == n - 1):
                return self.hub_step(-1 if back else 1)
        return super().on_key(symbol, modifiers)

    def footer(self) -> str:
        return tr("Tab separador · ↑↓ mover · Enter abrir · Esc voltar",
                  "Tab next tab · ↑↓ move · Enter open · Esc back")
