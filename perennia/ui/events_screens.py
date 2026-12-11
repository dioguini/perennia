"""O separador **Eventos** do menu de cada desporto (ronda 46).

Os Perennia Games (todos os desportos) e os Iron Challenges (ciclismo e corrida) saíram do
Challenge: gerem-se aqui, cada um no seu separador. Um evento nasce **em configuração**
(edita-se, ainda não se faz) e passa a **Pronto** quando está para ser feito.

(Ronda 50) O primeiro separador, **Únicos**, tem os eventos com data deste desporto (o tipo
novo «Único» e os do Treinador): ficam destacados nos calendários e o Treinador planeia-os.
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
        return ("single", "pgames", "iron") if self.sport in stg.ROUTE_SPORTS \
            else ("single", "pgames")

    def tab_labels(self) -> list[str]:
        return [{"single": tr("Únicos", "Single"), "pgames": "Perennia Games",
                 "iron": "Iron Challenges"}[v] for v in self.views()]

    @property
    def view(self) -> str:
        vs = self.views()
        return vs[self.tab % len(vs)]

    def enter(self) -> None:
        a = self.app
        if self.view == "single":
            items = single_items(a, self.sport)
            sub = tr("Eventos com data: destacados nos calendários e planeados pelo Treinador",
                     "Dated events: highlighted in the calendars and planned by the coach")
        elif self.view == "iron":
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


def single_items(app, sport: str) -> list:
    """Os eventos com data do Treinador neste desporto (Únicos, de resistência, de força)."""
    from datetime import date
    from perennia.core import coach
    from perennia.ui.coach_screens import EventEditor, _day_text, open_event
    from perennia.ui.widgets import Item
    key_ = "gym" if sport in ("gym", "strength") else sport
    today = date.today().isoformat()
    items = []
    evs = [e for e in coach.events(app.db) if (e.get("sport") or "") == key_]
    evs.sort(key=lambda e: (e["day"] < today, e["day"] if e["day"] >= today else
                            "~" + e["day"]))
    for e in evs:
        left = (date.fromisoformat(e["day"]) - date.today()).days
        when = tr("faltam {n} dias", "{n} days to go", n=left) if left >= 0 \
            else tr("passou", "past")
        kind = {"single": tr("Único", "Single"), "strength": tr("Força", "Strength")}.get(
            e["kind"], tr("Resistência", "Endurance"))
        target = (e.get("answers") or {}).get("target") or ""
        items.append(Item(f"★  {e['name']}", value=_day_text(e["day"]),
                          detail=" · ".join(x for x in (kind, when, target) if x),
                          action=lambda eid=e["id"]: open_event(app, eid),
                          data=("event", e["id"])))
    if not evs:
        items.append(Item(tr("Ainda sem eventos neste desporto", "No events in this sport yet"),
                          detail=tr("um evento Único: uma data a cumprir (uma prova, um teste, "
                                    "um objetivo)", "a Single event: a date to meet (a race, "
                                    "a test, a goal)"), enabled=False))
    items.append(Item(tr("+ Evento único", "+ Single event"), button=True, primary=True,
                      action=lambda: app.push(EventEditor(app, None, "single", sport=key_)),
                      data="new_single"))
    return items
