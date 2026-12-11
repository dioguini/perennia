"""Iron Challenges (ronda 45): uma rota .gpx enorme feita por etapas, quando quiseres.

- **iron_items** — os teus Iron Challenges desse desporto (ciclismo ou corrida), com o
  progresso de cada um; «+ Novo» em cima. Ronda 46: vivem no separador **Eventos** do menu.
- **Estado** (ronda 46): em configuração edita-se (Editar, etapas); **Pronto** é o estado final
  — só então se fazem as etapas, e a rota de cada etapa fica fixa na preparação da sessão.
- **IronEditor** — nome, rota (.gpx: das tuas Rotas ou um novo) e as etapas: N iguais, de X
  em X km, ou nos km que escreveres. Mostra logo como ficam (quantas, a mais curta, a mais
  longa).
- **IronDetailScreen** — as etapas: ✓ e o melhor tempo nas feitas; Enter prepara a sessão na
  rota da etapa (a janela de sempre: modo, treino, máquina…). Quando todas estão feitas, o
  desafio está completo e mostra o tempo total.
"""
from __future__ import annotations

from perennia.core import iron
from perennia.core import options as opt_mod
from perennia.core import sports as sp
from perennia.core import stages as stg
from perennia.core.i18n import tr
from perennia.core.units import hms, km as km_of
from pyglet.window import key

from perennia.ui.app import Screen
from perennia.ui.sport_screens import EditPopup
from perennia.ui.widgets import Dropdown, Item

MODES = ("even", "km", "manual")


def _km(app, m: float) -> str:
    v, u = km_of(m, app.units)
    if v < 0.05:
        return f"0 {u}"
    return f"{v:.1f} {u}" if v < 100 else f"{v:.0f} {u}"


def progress_text(app, p: dict, ch: dict | None = None) -> str:
    if ch is not None and not iron.is_ready(ch):
        return tr("em configuração", "being set up")
    if not p["stages"]:
        return tr("etapas por traçar", "stages not set yet")
    if p["complete"]:
        return tr("✓ completo · {t}", "✓ complete · {t}", t=hms(p["seconds"]))
    return tr("{d}/{n} etapas", "{d}/{n} stages", d=p["done"], n=p["stages"])


def start_stage(app, sport: str, route_id: str, title: str | None = None) -> None:
    """A preparação da sessão (a janela de sempre) já com a rota da etapa — que fica fixa
    (ronda 46: não se escolhe outro .gpx)."""
    from perennia.ui.session_setup import SessionSetup
    app.push(SessionSetup(app, sport, kind="free", route_id=route_id, title=title,
                          locked_route=True))


def iron_items(app, sport: str) -> list[Item]:
    """(Ronda 46) A lista dos Iron Challenges de um desporto (no separador Eventos)."""
    a = app
    items = [Item(tr("+ Novo Iron Challenge", "+ New Iron Challenge"), top=True,
                  action=lambda: a.push(IronEditor(a, sport)), data="new_iron")]
    rows = iron.challenges(a.db, sport)
    for ch in rows:
        p = iron.progress(a.db, ch["id"])
        items.append(Item(ch["name"], value=progress_text(a, p, ch),
                          detail=tr("{d} de {t} feitos", "{d} of {t} done",
                                    d=_km(a, p["km_done"] * 1000),
                                    t=_km(a, p["km_total"] * 1000)),
                          action=lambda c=ch["id"]: a.push(IronDetailScreen(a, c)),
                          data=ch["id"]))
    if not rows:
        items.append(Item(tr("Ainda não tens Iron Challenges", "No Iron Challenges yet"),
                          detail=tr("«+ Novo»: um .gpx (ex.: a N2) partido em etapas",
                                    "«+ New»: a .gpx cut into stages"), enabled=False))
    return items


# ================================================================== a lista


class IronListScreen(Screen):
    """Os Iron Challenges de um desporto (sozinhos; no menu estão no separador Eventos)."""

    def __init__(self, app, sport: str = "cycling"):
        super().__init__(app)
        self.sport = sport if sport in stg.ROUTE_SPORTS else "cycling"

    def enter(self) -> None:
        self.chrome.set(f"Iron Challenges · {sp.name(self.sport)}",
                        tr("Uma rota enorme, por etapas, quando quiseres",
                           "One huge route, in stages, whenever you like"), self.footer())
        self.list.set_items(iron_items(self.app, self.sport), keep_index=True)


# ================================================================ o detalhe


class IronDetailScreen(Screen):
    """As etapas de um desafio; Enter prepara a sessão na etapa."""

    def __init__(self, app, cid: str):
        super().__init__(app)
        self.cid = cid
        self._first = True

    def enter(self) -> None:
        a = self.app
        ch = iron.get(a.db, self.cid)
        if ch is None:                         # apagado entretanto
            a.pop()
            return
        ready = iron.is_ready(ch)
        if ready:                               # Pronto: faz-se, já não se edita
            items = [Item(tr("Apagar", "Delete"), top=True, action=self._delete)]
            if iron.can_reopen(a.db, self.cid):
                items.insert(0, Item(tr("Voltar a configurar", "Back to set-up"), top=True,
                                     action=self._reopen, data="reopen"))
        else:
            items = [Item(tr("Editar", "Edit"), top=True,
                          action=lambda: a.push(IronEditor(a, ch["sport"], ch)), data="edit"),
                     Item(tr("Pronto", "Ready"), top=True, primary=True, action=self._ready,
                          data="ready"),
                     Item(tr("Apagar", "Delete"), top=True, action=self._delete)]
        nxt = None
        for st in iron.stages(a.db, self.cid):
            res = iron.stage_result(a.db, ch, st)
            tries = len(stg.sessions_for(a.db, ch["sport"], route_id=st["route_id"]))
            length = st["end_m"] - st["start_m"]
            bits = [_km(a, length), f"↑ {st.get('ascent_m') or 0:.0f} m"]
            if tries:
                bits.append(tr("{n} tentativas", "{n} attempts", n=tries) if tries > 1
                            else tr("1 tentativa", "1 attempt"))
            if res is None and nxt is None:
                nxt = st["no"]
            items.append(Item(tr("Etapa {k}", "Stage {k}", k=st["no"]) + "  ·  "
                              + f"{_km(a, st['start_m'])} → {_km(a, st['end_m'])}",
                              value=f"✓ {hms(res['seconds'])}" if res else "—",
                              detail=" · ".join(bits),
                              action=(lambda r=st["route_id"], k=st["no"]: start_stage(
                                  a, ch["sport"], r, f"{ch['name']} · "
                                  + tr("Etapa {k}", "Stage {k}", k=k))) if ready
                              else self._not_ready,
                              data=("stage", st["no"])))
        if not iron.stages(a.db, self.cid):
            items.append(Item(tr("Sem etapas", "No stages"),
                              detail=tr("«Editar» traça as etapas", "«Edit» sets the stages"),
                              enabled=False))
        p = iron.progress(a.db, self.cid)
        sub = progress_text(a, p) + "  ·  " + tr("{d} de {t}", "{d} of {t}",
                                                  d=_km(a, p["km_done"] * 1000),
                                                  t=_km(a, p["km_total"] * 1000))
        if p["done"] and not p["complete"]:
            sub += "  ·  " + hms(p["seconds"])
        if not ready:
            sub = tr("Em configuração: edita as etapas e carrega em «Pronto» para começar",
                     "Being set up: edit the stages and press «Ready» to start")
        self.chrome.set(f"{ch['name']} · {sp.name(ch['sport'])}", sub, self.footer())
        self.list.set_items(items, keep_index=not self._first)
        if self._first and nxt is not None:          # a próxima etapa por fazer
            self.list.select_data(("stage", nxt))
        self._first = False

    def _not_ready(self) -> None:
        self.app.message(tr("Ainda em configuração: carrega em «Pronto» para começar as etapas.",
                            "Still being set up: press «Ready» to start the stages."))

    def _ready(self) -> None:
        a = self.app
        why = iron.can_ready(a.db, self.cid)
        if why:
            a.message(why)
            return

        def go() -> None:
            iron.set_ready(a.db, self.cid)
            a.message(tr("Pronto: já podes fazer as etapas", "Ready: you can do the stages now"))
            self.enter()
        a.confirm(tr("Marcar como Pronto?", "Mark as Ready?"),
                  tr("Pronto é o estado final: as etapas ficam fixas e começas a fazê-las. "
                     "Enquanto nenhuma etapa tiver sessões ainda podes voltar a configurar.",
                     "Ready is the final state: the stages are fixed and you start doing them. "
                     "While no stage has sessions you can still go back to set-up."),
                  go, yes=tr("Pronto", "Ready"))

    def _reopen(self) -> None:
        if iron.reopen(self.app.db, self.cid):
            self.app.message(tr("De volta à configuração", "Back to set-up"))
        self.enter()

    def _delete(self) -> None:
        a = self.app
        ch = iron.get(a.db, self.cid)

        def go() -> None:
            iron.delete(a.db, self.cid)
            a.message(tr("Desafio apagado", "Challenge deleted"))
            a.pop()
        a.confirm(tr("Apagar «{n}»?", "Delete «{n}»?", n=ch["name"] if ch else ""),
                  tr("As rotas das etapas saem das Rotas; as sessões feitas ficam no histórico.",
                     "The stage routes leave Routes; the sessions you did stay in history."),
                  go, yes=tr("Apagar", "Delete"))


# ================================================================= o editor


class EventDateMixin:
    """(Ronda 50) A data (opcional) de um Iron Challenge ou de uns Perennia Games: com ela, o
    evento fica destacado nos calendários e o Treinador sabe dele. Enter abre o calendário,
    Del tira a data."""

    DATE_KIND = "iron"
    DATE_FIELDS = ("event_day",)

    def _load_day(self, ref_id) -> None:
        from perennia.core import event_days
        self.event_day = event_days.get_date(self.app.db, self.DATE_KIND, ref_id) or ""

    def date_row(self) -> Item:
        from perennia.ui.coach_screens import _day_text
        return Item(tr("Data (opcional)", "Date (optional)"),
                    value=_day_text(self.event_day) if self.event_day else tr("sem data",
                                                                              "no date"),
                    detail=tr("Enter: calendário · Del tira · destaca-o nos calendários",
                              "Enter: calendar · Del clears · highlights it in the calendars"),
                    data="cyc:event_day")

    def date_get(self, field: str) -> str | None:
        return self.event_day or None

    def date_set(self, field: str, iso: str) -> None:
        self.event_day = iso
        self.refresh()

    def cycle_day(self, step: int) -> None:
        from datetime import date as _d, timedelta as _td
        base = _d.fromisoformat(self.event_day) if self.event_day else _d.today()
        self.event_day = (base + _td(days=step)).isoformat()

    def clear_day_key(self, symbol: int) -> bool:
        if symbol == key.DELETE and self._field("cyc:") == "event_day":
            self.event_day = ""
            self.enter()
            return True
        return False

    def save_day(self, ref_id) -> None:
        from perennia.core import event_days
        if ref_id:
            event_days.set_date(self.app.db, self.DATE_KIND, ref_id, self.event_day or None)


class IronEditor(EventDateMixin, EditPopup):
    """Novo desafio, ou editar um: nome, data (opcional), rota e etapas."""

    HAS_DATE = True

    def __init__(self, app, sport: str = "cycling", challenge: dict | None = None):
        super().__init__(app)
        self.sport = sport
        self.cid = challenge["id"] if challenge else None
        self._load_day(self.cid)
        self.name_text = challenge["name"] if challenge else ""
        self.route_id = challenge["route_id"] if challenge else None
        db = app.db
        self.mode = "even"
        self.n = int(opt_mod.get(db, "iron_default_stages"))
        self.step_km = float(opt_mod.get(db, "iron_default_stage_km"))
        self.cuts_text = ""
        if self.cid:
            sts = iron.stages(db, self.cid)
            if sts:
                self.n = len(sts)
                lens = [round(s["end_m"] - s["start_m"]) for s in sts]
                if max(lens) - min(lens) <= 2:              # todas iguais
                    self.mode = "even"
                elif len(sts) > 2 and max(lens[:-1]) - min(lens[:-1]) <= 2:   # de X em X km
                    self.mode = "km"
                    self.step_km = round(lens[0] / 1000.0, 1)
                else:                                       # cortes à mão: mostra-os
                    self.mode = "manual"
                    self.cuts_text = ", ".join(f"{round(c / 1000.0, 1):g}"
                                               for c in iron.cuts_of(db, self.cid))

    def state(self):
        return (self.name_text, self.route_id, self.mode, self.n, self.step_km, self.cuts_text,
                self.event_day)

    def title(self) -> str:
        return (tr("Editar o Iron Challenge", "Edit the Iron Challenge") if self.cid
                else tr("Novo Iron Challenge", "New Iron Challenge")) + f" · {sp.name(self.sport)}"

    def subtitle(self) -> str:
        if self.cid is not None:
            return tr("As etapas que ficam iguais guardam o que já fizeste nelas",
                      "Stages that stay the same keep what you already did on them")
        return tr("Um .gpx enorme, partido em etapas que fazes quando quiseres",
                  "One huge .gpx, cut into stages you ride whenever you like")

    # ---------------------------------------------------------------- etapas

    def total_m(self) -> float:
        r = self.app.db.route(self.route_id) if self.route_id else None
        return float(r["distance_m"]) if r is not None else 0.0

    def cuts(self) -> list[float]:
        total = self.total_m()
        if total <= 0:
            return []
        if self.mode == "km":
            return stg.km_cuts(total, self.step_km)
        if self.mode == "manual":
            return stg.parse_cuts(self.cuts_text, total)
        return stg.even_cuts(total, self.n)

    def preview(self) -> str:
        total = self.total_m()
        if total <= 0:
            return tr("escolhe a rota primeiro", "pick the route first")
        sp_ = stg.spans(total, self.cuts())
        lens = [b - a for a, b in sp_]
        a = self.app
        if len(lens) == 1:
            return tr("1 etapa de {d}", "1 stage of {d}", d=_km(a, lens[0]))
        if max(lens) - min(lens) < 100:
            return tr("{n} etapas de {d}", "{n} stages of {d}", n=len(lens), d=_km(a, lens[0]))
        return tr("{n} etapas · de {lo} a {hi}", "{n} stages · {lo} to {hi}",
                  n=len(lens), lo=_km(a, min(lens)), hi=_km(a, max(lens)))

    def n_choices(self) -> list[int]:
        total_km = self.total_m() / 1000.0
        top = stg.MAX_STAGES
        if total_km > 0:
            top = max(1, min(top, int(total_km // max(stg.MIN_STAGE_KM, 0.1))))
        return list(range(1, top + 1))

    def km_choices(self) -> list[float]:
        lo = max(stg.MIN_STAGE_KM, 1.0)
        out = [float(v) for v in (1, 2, 5, 10, 15, 20, 25, 30, 40, 50, 60, 70, 80, 90, 100,
                                  120, 150, 180, 200, 250, 300) if v >= lo]
        if self.step_km not in out:
            out = sorted(set(out) | {float(self.step_km)})
        return out

    # ----------------------------------------------------------------- linhas

    def rows(self) -> list[Item]:
        a = self.app
        r = a.db.route(self.route_id) if self.route_id else None
        auto = r["name"] if r is not None else "—"
        rows = [Item(tr("Nome", "Name"),
                     value=(self.name_text + "▏") if self.name_text
                     else tr("(automático: {n})", "(automatic: {n})", n=auto),
                     detail=tr("escreve · ex.: N2 Chaves–Faro", "type · e.g. Route 66"),
                     data="text:name")]
        if self.HAS_DATE:
            rows.append(self.date_row())
        if self.cid is None:
            rows.append(Item(tr("Rota (.gpx)", "Route (.gpx)"),
                             value=(f"{r['name']} · {_km(a, r['distance_m'])}" if r is not None
                                    else tr("escolher…", "pick…")),
                             detail=tr("Enter: das tuas Rotas ou um .gpx novo",
                                       "Enter: from your Routes or a new .gpx"),
                             action=self._pick_route))
        else:
            rows.append(Item(tr("Rota (.gpx)", "Route (.gpx)"),
                             value=f"{r['name']} · {_km(a, r['distance_m'])}" if r is not None
                             else "—", enabled=False))
        labels = [tr("N etapas iguais", "N equal stages"), tr("De X em X km", "Every X km"),
                  tr("Nos km que escreveres", "At the km you type")]
        rows.append(Item(tr("Etapas", "Stages"), value=labels[MODES.index(self.mode)],
                         detail=tr("como partir a rota", "how to cut the route"),
                         data="cyc:mode",
                         dropdown=Dropdown(labels, MODES.index(self.mode),
                                           lambda k: setattr(self, "mode", MODES[k]))))
        if self.mode == "even":
            ns = self.n_choices()
            self.n = min(self.n, ns[-1])
            rows.append(Item(tr("Quantas", "How many"), value=str(self.n), data="cyc:n",
                             dropdown=Dropdown([str(v) for v in ns], ns.index(self.n),
                                               lambda k, ns=ns: setattr(self, "n", ns[k]))))
        elif self.mode == "km":
            ks = self.km_choices()
            rows.append(Item(tr("Cada etapa", "Each stage"), value=f"{self.step_km:g} km",
                             detail=tr("a última fica com o resto", "the last one takes the rest"),
                             data="cyc:km",
                             dropdown=Dropdown([f"{v:g} km" for v in ks],
                                               ks.index(self.step_km),
                                               lambda k, ks=ks: setattr(self, "step_km", ks[k]))))
        else:
            rows.append(Item(tr("Cortes (km)", "Cuts (km)"), value=(self.cuts_text or "") + "▏",
                             detail=tr("onde acaba cada etapa · ex.: 110, 230, 405",
                                       "where each stage ends · e.g. 110, 230, 405"),
                             data="text:cuts"))
        rows.append(Item(tr("Fica assim", "Result"), value=self.preview(), enabled=False))
        return rows

    def cycle(self, field: str, step: int) -> None:
        if field == "event_day":
            self.cycle_day(step)
        elif field == "mode":
            self.mode = MODES[(MODES.index(self.mode) + step) % len(MODES)]
        elif field == "n":
            ns = self.n_choices()
            i = ns.index(self.n) if self.n in ns else 0
            self.n = ns[max(0, min(len(ns) - 1, i + step))]
        elif field == "km":
            ks = self.km_choices()
            i = ks.index(self.step_km) if self.step_km in ks else 0
            self.step_km = ks[max(0, min(len(ks) - 1, i + step))]

    def text_input(self, field: str, text: str) -> None:
        if field == "name":
            self.name_text = (self.name_text + text)[:60]
        elif field == "cuts":
            self.cuts_text = (self.cuts_text + "".join(
                c for c in text if c in "0123456789.,; "))[:400]
        self.enter()

    def text_backspace(self, field: str) -> None:
        if field == "name":
            self.name_text = self.name_text[:-1]
        elif field == "cuts":
            self.cuts_text = self.cuts_text[:-1]
        self.enter()

    # ------------------------------------------------------------------ rota

    def _pick_route(self) -> None:
        from perennia.ui.session_setup import GpxPickerPopup, RoutePickerPopup
        a = self.app
        a.push(RoutePickerPopup(a, self._route_chosen, optional=False, current=self.route_id,
                                on_new=lambda: a.push(GpxPickerPopup(a, self._route_chosen))))

    def _route_chosen(self, route_id: str | None) -> None:
        if route_id:
            self.route_id = route_id
        self.enter()

    # ---------------------------------------------------------------- gravar

    def commit(self) -> bool:
        a = self.app
        if not self.route_id or a.db.route(self.route_id) is None:
            a.message(tr("Escolhe a rota (.gpx)", "Pick the route (.gpx)"))
            return False
        name = self.name_text.strip()
        if self.cid is None:
            self.cid = iron.create(a.db, name, self.sport, self.route_id)
        elif name:
            iron.rename(a.db, self.cid, name)
        iron.set_stages(a.db, self.cid, self.cuts())
        if self.HAS_DATE:
            self.save_day(self.cid)
        return True

    def on_key(self, symbol: int, modifiers: int) -> bool:
        if self.clear_day_key(symbol):
            return True
        return super().on_key(symbol, modifiers)

    def save_exit(self) -> None:
        new = self.cid is None
        if self.commit():
            self._saved_state = self.state()
            self.app.message(self.saved_message())
            self.close()
            if new:                               # um desafio novo abre logo nas etapas
                self.app.push(IronDetailScreen(self.app, self.cid))
