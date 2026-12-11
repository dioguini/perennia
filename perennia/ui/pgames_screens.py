"""Perennia Games (ronda 45): o grande evento — ver `perennia.core.pgames`.

- **PGamesListScreen** — os eventos de um desporto, com o progresso e o tempo total.
- **PGEventScreen** — os desafios do evento (✓ e o melhor tempo); Enter abre o desafio.
- **PGAddPopup** — juntar um desafio: construir (Conditioning no ginásio; o construtor de
  treinos nos outros), copiar um dos teus treinos, ou um/vários .gpx (ciclismo e corrida).
- **PGChallengePopup** — Começar (as vezes que quiseres), Editar, as tentativas, Tirar.

Ronda 46: os eventos vivem no separador **Eventos** (`pg_items`) e têm um estado — em
configuração (edita-se, não se começa) e **Pronto** (faz-se, já não se edita).
- **PGEventEditor** — o nome do evento. **PGTourEditor** — um .gpx partido em etapas.
"""
from __future__ import annotations

from perennia.core import pgames as pg
from perennia.core import sports as sp
from perennia.core import stages as stg
from perennia.core.i18n import tr
from perennia.core.units import hms
from perennia.ui.app import PopupMixin, Screen
from perennia.ui.iron_screens import EventDateMixin, IronEditor, _km
from perennia.ui.sport_screens import EditPopup
from perennia.ui.widgets import Item


def kind_text(kind: str) -> str:
    return {pg.WORKOUT: tr("treino", "workout"), pg.ROUTE: tr("rota .gpx", ".gpx route"),
            pg.CONDITIONING: "Conditioning"}.get(kind, kind)


def standings_text(st: dict) -> str:
    if not st["challenges"]:
        return tr("sem desafios", "no challenges")
    if st["complete"]:
        return tr("✓ completo · {t}", "✓ complete · {t}", t=hms(st["seconds"]))
    return tr("{d}/{n} desafios", "{d}/{n} challenges", d=st["done"], n=st["challenges"])


def start_challenge(app, sport: str, c: dict) -> None:
    """A sessão de um desafio — a preparação de sempre do desporto (um .gpx fica fixo)."""
    ref = c.get("ref_id")
    if not ref:
        app.message(tr("O desafio ainda não tem treino: «Editar».",
                       "The challenge has no workout yet: «Edit»."))
        return
    if c["kind"] == pg.CONDITIONING:
        from perennia.core import laps_session as ls
        from perennia.ui import gym_screens as gs
        p = ls.plan(app.db, ref)
        if p is None:
            app.message(tr("O treino deste desafio já não existe.",
                           "This challenge's workout no longer exists."))
            return
        gs.start_laps(app, "conditioning", [dict(x) for x in p["items"]], plan_id=ref)
        return
    from perennia.ui.session_setup import SessionSetup
    if c["kind"] == pg.ROUTE:
        app.push(SessionSetup(app, sport, kind="free", route_id=ref, title=c.get("name"),
                              locked_route=True))
    elif sport == "swimming":
        from perennia.ui.endurance_screens import start
        start(app, sport, ref)
    else:
        app.push(SessionSetup(app, sport, kind="workout", workout_id=ref))


def edit_challenge(app, sport: str, c: dict) -> None:
    """Abre o treino do desafio no construtor (escondido: fica só no evento)."""
    ref = c.get("ref_id")
    if c["kind"] == pg.CONDITIONING:
        from perennia.ui.conditioning_builder import ConditioningBuilder
        b = ConditioningBuilder(app, ref, draft=False)
        b.hidden = True
        b.on_saved = lambda pid, name, cid=c["id"]: pg.set_ref(app.db, cid, pid, name)
        app.push(b)
    elif c["kind"] == pg.WORKOUT and ref:
        from perennia.ui.builder_screens import BlockBuilder
        b = BlockBuilder(app, sport, ref)
        b.on_saved = lambda wid, name, cid=c["id"]: pg.set_ref(app.db, cid, wid, name)
        app.push(b)


# ================================================================ a lista


def event_value(st: dict, ev: dict) -> str:
    return standings_text(st) if pg.is_ready(ev) else tr("em configuração", "being set up")


def pg_items(app, sport: str) -> list[Item]:
    """(Ronda 46) A lista dos eventos de um desporto (no separador Eventos)."""
    a = app
    items = [Item(tr("+ Novo evento", "+ New event"), top=True,
                  action=lambda: a.push(PGEventEditor(a, sport)), data="new_event")]
    evs = pg.events(a.db, sport)
    for ev in evs:
        st = pg.standings(a.db, ev["id"])
        if not pg.is_ready(ev):
            n = len(st["rows"])
            detail = tr("{n} desafios · «Pronto» para começar", "{n} challenges · «Ready» "
                        "to start", n=n) if n != 1 else tr("1 desafio · «Pronto» para "
                                                           "começar", "1 challenge · «Ready» "
                                                           "to start")
        elif st["done"] and not st["complete"]:
            detail = tr("melhores somados: {t}", "best times added: {t}", t=hms(st["seconds"]))
        else:
            detail = ""
        items.append(Item(ev["name"], value=event_value(st, ev), detail=detail,
                          action=lambda e=ev["id"]: a.push(PGEventScreen(a, e)),
                          data=ev["id"]))
    if not evs:
        items.append(Item(tr("Ainda não tens eventos", "No events yet"),
                          detail=tr("«+ Novo evento»: dá-lhe um nome e junta os desafios",
                                    "«+ New event»: name it and add the challenges"),
                          enabled=False))
    return items


class PGamesListScreen(Screen):
    """Os eventos de um desporto (sozinhos; no menu estão no separador Eventos)."""

    def __init__(self, app, sport: str):
        super().__init__(app)
        self.sport = sport

    def enter(self) -> None:
        self.chrome.set(f"Perennia Games · {sp.name(self.sport)}",
                        tr("O grande evento: vários desafios, quantas vezes quiseres",
                           "The big event: several challenges, as often as you like"),
                        self.footer())
        self.list.set_items(pg_items(self.app, self.sport), keep_index=True)


# ================================================================ o evento


class PGEventScreen(Screen):
    def __init__(self, app, eid: str):
        super().__init__(app)
        self.eid = eid

    def enter(self) -> None:
        a = self.app
        ev = pg.event(a.db, self.eid)
        if ev is None:
            a.pop()
            return
        sport = ev["sport"]
        ready = pg.is_ready(ev)
        if ready:                               # Pronto: faz-se, já não se edita
            items = [Item(tr("Apagar", "Delete"), top=True, action=self._delete)]
            if pg.can_reopen(a.db, self.eid):
                items.insert(0, Item(tr("Voltar a configurar", "Back to set-up"), top=True,
                                     action=self._reopen, data="reopen"))
        else:
            items = [Item(tr("+ Desafio", "+ Challenge"), top=True, data="add",
                          action=lambda: a.push(PGAddPopup(a, self.eid))),
                     Item(tr("Editar", "Edit"), top=True, data="edit",
                          action=lambda: a.push(PGEventEditor(a, sport, ev))),
                     Item(tr("Pronto", "Ready"), top=True, primary=True, data="ready",
                          action=self._ready),
                     Item(tr("Apagar", "Delete"), top=True, action=self._delete)]
        st = pg.standings(a.db, self.eid)
        for c, best, n in st["rows"]:
            bits = [kind_text(c["kind"])]
            if c.get("length_m"):
                bits.append(_km(a, c["length_m"]))
            if n:
                bits.append(tr("{n} vezes", "{n} times", n=n) if n > 1
                            else tr("1 vez", "once"))
            if not c.get("ref_id"):
                bits.append(tr("sem treino: Editar", "no workout: Edit"))
            items.append(Item(f"{c['no']}. {c['name']}",
                              value=f"✓ {hms(best['seconds'])}" if best else "—",
                              detail=" · ".join(bits),
                              action=lambda cid=c["id"]: a.push(PGChallengePopup(a, cid)),
                              data=c["id"]))
        if not st["rows"]:
            items.append(Item(tr("Sem desafios", "No challenges"),
                              detail=tr("«+ Desafio» junta o primeiro", "«+ Challenge» adds "
                                        "the first"), enabled=False))
        sub = standings_text(st)
        if st["done"] and not st["complete"]:
            sub += "  ·  " + tr("melhores somados: {t}", "best times added: {t}",
                                t=hms(st["seconds"]))
        if not ready:
            sub = tr("Em configuração: junta os desafios e carrega em «Pronto» para começar",
                     "Being set up: add the challenges and press «Ready» to start")
        self.chrome.set(f"{ev['name']} · {sp.name(sport)}", sub, self.footer())
        self.list.set_items(items, keep_index=True)

    def _ready(self) -> None:
        a = self.app
        why = pg.can_ready(a.db, self.eid)
        if why:
            a.message(why)
            return

        def go() -> None:
            pg.set_ready(a.db, self.eid)
            a.message(tr("Pronto: já podes fazer os desafios",
                         "Ready: you can do the challenges now"))
            self.enter()
        a.confirm(tr("Marcar como Pronto?", "Mark as Ready?"),
                  tr("Pronto é o estado final: os desafios ficam fixos e começas a fazê-los. "
                     "Enquanto nenhum tiver sessões ainda podes voltar a configurar.",
                     "Ready is the final state: the challenges are fixed and you start doing "
                     "them. While none has sessions you can still go back to set-up."),
                  go, yes=tr("Pronto", "Ready"))

    def _reopen(self) -> None:
        if pg.reopen(self.app.db, self.eid):
            self.app.message(tr("De volta à configuração", "Back to set-up"))
        self.enter()

    def _delete(self) -> None:
        a = self.app
        ev = pg.event(a.db, self.eid) or {}

        def go() -> None:
            pg.delete_event(a.db, self.eid)
            a.message(tr("Evento apagado", "Event deleted"))
            a.pop()
        a.confirm(tr("Apagar «{n}»?", "Delete «{n}»?", n=ev.get("name", "")),
                  tr("Os desafios saem com ele; as sessões feitas ficam no histórico.",
                     "Its challenges go with it; the sessions you did stay in history."),
                  go, yes=tr("Apagar", "Delete"))


# ============================================================ um desafio


class PGChallengePopup(PopupMixin, Screen):
    W, H = 760, 520

    def __init__(self, app, cid: str):
        super().__init__(app)
        self.cid = cid
        self._init_popup()

    def enter(self) -> None:
        a = self.app
        c = pg.challenge(a.db, self.cid)
        ev = pg.event(a.db, c["event_id"]) if c else None
        if c is None or ev is None:
            a.pop()
            return
        sport = ev["sport"]
        ready = pg.is_ready(ev)
        tries = pg.attempts(a.db, sport, c)
        best = stg.best(tries)
        items = []
        if ready:
            items.append(Item(tr("▶ Começar", "▶ Start"), data="start", action=lambda: self._go(
                lambda: start_challenge(a, sport, c)),
                detail=tr("faz-se quantas vezes quiseres: fica o melhor",
                          "do it as often as you like: the best one counts")))
        else:
            items.append(Item(tr("▶ Começar", "▶ Start"), data="start", enabled=False,
                              detail=tr("primeiro «Pronto» no evento",
                                        "first «Ready» on the event")))
        if not ready and c["kind"] in (pg.WORKOUT, pg.CONDITIONING):
            items.append(Item(tr("Editar o treino", "Edit the workout"), data="edit",
                              action=lambda: self._go(lambda: edit_challenge(a, sport, c))))
        if tries:
            items.append(Item(tr("Tentativas", "Attempts"), header=True))
            for r in tries[:20]:
                d = float(r.get("distance_m") or 0.0)
                items.append(Item(str(r["started_at"])[:16].replace("T", " "),
                                  value=("★ " if r is best else "") + hms(r["seconds"] or 0),
                                  detail=_km(a, d) if d else "", enabled=False))
        if not ready:
            items.append(Item(tr("Tirar do evento", "Remove from the event"), button=True,
                              danger=True, action=self._remove, data="remove"))
        self.chrome.set(f"{c['no']}. {c['name']}",
                        f"{ev['name']} · {kind_text(c['kind'])}"
                        + (f" · {tr('melhor', 'best')} {hms(best['seconds'])}" if best else ""),
                        "")
        self.list.set_items(items, keep_index=True)

    def _go(self, fn) -> None:
        self.app.pop()
        fn()

    def _remove(self) -> None:
        a = self.app

        def go() -> None:
            pg.remove_challenge(a.db, self.cid)
            a.pop()
        a.confirm(tr("Tirar este desafio do evento?", "Remove this challenge from the event?"),
                  tr("As sessões feitas ficam no histórico.",
                     "The sessions you did stay in history."), go, yes=tr("Tirar", "Remove"))


# ======================================================= juntar um desafio


class PGAddPopup(PopupMixin, Screen):
    W, H = 760, 460

    def __init__(self, app, eid: str):
        super().__init__(app)
        self.eid = eid
        self._init_popup()

    @property
    def sport(self) -> str:
        return (pg.event(self.app.db, self.eid) or {}).get("sport", "cycling")

    def enter(self) -> None:
        sport = self.sport
        items = []
        if sport == "gym":
            items += [Item(tr("Construir no Conditioning", "Build in Conditioning"),
                           detail=tr("blocos de vários desportos", "blocks of several sports"),
                           action=self._build_conditioning),
                      Item(tr("Copiar um treino de Conditioning", "Copy a Conditioning workout"),
                           detail=tr("uma cópia só para o evento", "a copy just for the event"),
                           action=self._copy_conditioning)]
        else:
            items += [Item(tr("Construir um treino", "Build a workout"),
                           detail=tr("o construtor de treinos (blocos)",
                                     "the workout builder (blocks)"), action=self._build),
                      Item(tr("Copiar um dos teus treinos", "Copy one of your workouts"),
                           detail=tr("uma cópia só para o evento", "a copy just for the event"),
                           action=self._copy_workout)]
        if sport in stg.ROUTE_SPORTS:
            items += [Item(tr("Uma etapa: um .gpx", "One stage: a .gpx"),
                           detail=tr("um desafio · repete para vários (um Tour)",
                                     "one challenge · repeat for several (a Tour)"),
                           action=self._one_gpx),
                      Item(tr("Etapas: um .gpx partido", "Stages: a .gpx cut up"),
                           detail=tr("como uma Volta: N etapas, de X em X km…",
                                     "like a Tour: N stages, every X km…"), action=self._tour)]
        self.chrome.set(tr("Juntar um desafio", "Add a challenge"),
                        tr("{s} · cada desafio faz-se quantas vezes quiseres",
                           "{s} · each challenge can be done as often as you like",
                           s=sp.name(sport)), "")
        self.list.set_items(items, keep_index=True)

    # ------------------------------------------------------------- ginásio

    def _build_conditioning(self) -> None:
        from perennia.ui.conditioning_builder import ConditioningBuilder
        a, eid = self.app, self.eid
        a.pop()
        b = ConditioningBuilder(a, None, draft=False)
        b.hidden = True
        made: dict = {}

        def saved(pid: str, name: str) -> None:
            if "cid" in made:
                pg.set_ref(a.db, made["cid"], pid, name)
            else:
                made["cid"] = pg.add_challenge(a.db, eid, name, pg.CONDITIONING, pid)
        b.on_saved = saved
        a.push(b)

    def _copy_conditioning(self) -> None:
        from perennia.core import laps_session as ls
        from perennia.ui.pickers import ChoicePopup
        a, eid = self.app, self.eid
        plans = ls.plans(a.db, "conditioning")
        if not plans:
            a.message(tr("Ainda não tens treinos de Conditioning.",
                         "No Conditioning workouts yet."))
            return

        def pick(k: int) -> None:
            p = plans[k]
            pid = ls.save_plan(a.db, None, p["name"], "conditioning",
                               [dict(x) for x in p["items"]], hidden=True)
            pg.add_challenge(a.db, eid, p["name"], pg.CONDITIONING, pid)
            a.pop()                      # a janela «Juntar»
            a.message(tr("Desafio juntado", "Challenge added"))
        a.push(ChoicePopup(a, tr("Copiar um treino de Conditioning",
                                 "Copy a Conditioning workout"),
                           [p["name"] for p in plans], 0, pick))

    # ------------------------------------------------------------- treinos

    def _build(self) -> None:
        from perennia.core import session_workouts as sw
        from perennia.ui.builder_screens import new_workout
        a, eid, sport = self.app, self.eid, self.sport
        a.pop()
        made: dict = {}

        def saved(wid: str, name: str) -> None:
            sw.set_status(a.db, sport, wid, sw.SESSION)      # só do evento, fora da lista
            if "cid" in made:
                pg.set_ref(a.db, made["cid"], wid, name)
            else:
                made["cid"] = pg.add_challenge(a.db, eid, name, pg.WORKOUT, wid)
        new_workout(a, sport, on_saved=saved)

    def _workouts(self) -> list[tuple[str, str]]:
        db, sport = self.app.db, self.sport
        if sport == "cycling":
            return [(r["id"], r["name"]) for r in db.workouts()]
        if sport == "rowing":
            from perennia.core import rowing as rw
            return [(w["id"], w["name"]) for w in rw.workouts(db)]
        from perennia.core import endurance as en
        return [(w["id"], w["name"]) for w in en.workouts(db, sport)]

    def _copy_workout(self) -> None:
        from perennia.core import session_workouts as sw
        from perennia.ui.pickers import ChoicePopup
        a, eid, sport = self.app, self.eid, self.sport
        ws = self._workouts()
        if not ws:
            a.message(tr("Ainda não tens treinos neste desporto.",
                         "No workouts in this sport yet."))
            return

        def pick(k: int) -> None:
            wid, name = ws[k]
            new = sw.copy_workout(a.db, sport, wid, sw.SESSION)
            if new is None:
                a.message(tr("Não deu para copiar o treino.", "Could not copy the workout."))
                return
            pg.add_challenge(a.db, eid, name, pg.WORKOUT, new)
            a.pop()
            a.message(tr("Desafio juntado", "Challenge added"))
        a.push(ChoicePopup(a, tr("Copiar um dos teus treinos", "Copy one of your workouts"),
                           [n for _w, n in ws], 0, pick))

    # ---------------------------------------------------------------- .gpx

    def _one_gpx(self) -> None:
        from perennia.ui.session_setup import GpxPickerPopup, RoutePickerPopup
        a, eid = self.app, self.eid

        def chosen(rid: str | None) -> None:
            r = a.db.route(rid) if rid else None
            if r is None:
                return
            pg.add_challenge(a.db, eid, r["name"], pg.ROUTE, rid, float(r["distance_m"]))
            a.message(tr("Etapa juntada: {n}", "Stage added: {n}", n=r["name"]))
            cur = a.current
            if cur is not None and hasattr(cur, "enter"):
                cur.enter()
        a.pop()
        a.push(RoutePickerPopup(a, chosen, optional=False,
                                on_new=lambda: a.push(GpxPickerPopup(a, chosen))))

    def _tour(self) -> None:
        a, eid, sport = self.app, self.eid, self.sport
        a.pop()
        a.push(PGTourEditor(a, sport, eid))


# ============================================================== editores


class PGEventEditor(EventDateMixin, EditPopup):
    """O nome do evento (novo ou já feito) e a data (opcional, ronda 50)."""

    DATE_KIND = "pgames"

    def __init__(self, app, sport: str, ev: dict | None = None):
        super().__init__(app)
        self.sport = sport
        self.eid = ev["id"] if ev else None
        self.name_text = ev["name"] if ev else ""
        self._load_day(self.eid)

    def state(self):
        return (self.name_text, self.event_day)

    def cycle(self, field: str, step: int) -> None:
        if field == "event_day":
            self.cycle_day(step)

    def on_key(self, symbol: int, modifiers: int) -> bool:
        if self.clear_day_key(symbol):
            return True
        return super().on_key(symbol, modifiers)

    def title(self) -> str:
        return (tr("O evento", "The event") if self.eid else tr("Novo evento", "New event")) \
            + f" · Perennia Games · {sp.name(self.sport)}"

    def subtitle(self) -> str:
        return tr("Dá-lhe um nome; depois juntas os desafios",
                  "Give it a name; then add the challenges")

    def rows(self) -> list[Item]:
        return [Item(tr("Nome", "Name"), value=(self.name_text or "") + "▏",
                     detail=tr("escreve · ex.: Perennia Games de inverno",
                               "type · e.g. Winter Perennia Games"), data="text:name"),
                self.date_row()]

    def text_input(self, field: str, text: str) -> None:
        self.name_text = (self.name_text + text)[:60]
        self.enter()

    def text_backspace(self, field: str) -> None:
        self.name_text = self.name_text[:-1]
        self.enter()

    def commit(self) -> bool:
        a = self.app
        if not self.name_text.strip():
            a.message(tr("Escreve o nome do evento", "Type the event name"))
            return False
        if self.eid is None:
            self.eid = pg.create_event(a.db, self.name_text, self.sport)
        else:
            pg.rename_event(a.db, self.eid, self.name_text)
        self.save_day(self.eid)
        return True

    def save_exit(self) -> None:
        new = self.eid is None
        if self.commit():
            self._saved_state = self.state()
            self.app.message(self.saved_message())
            self.close()
            if new:                               # um evento novo abre logo
                self.app.push(PGEventScreen(self.app, self.eid))


class PGTourEditor(IronEditor):
    """Um .gpx partido em etapas, como uma Volta: um desafio por etapa."""

    HAS_DATE = False                     # a data é a do evento (no editor do evento)

    def __init__(self, app, sport: str, eid: str):
        super().__init__(app, sport, None)
        self.eid = eid

    def title(self) -> str:
        return tr("Etapas de um .gpx", "Stages from a .gpx") + f" · {sp.name(self.sport)}"

    def subtitle(self) -> str:
        return tr("Cada etapa é um desafio do evento, com o teu melhor tempo",
                  "Each stage is a challenge of the event, with your best time")

    def commit(self) -> bool:
        a = self.app
        if not self.route_id or a.db.route(self.route_id) is None:
            a.message(tr("Escolhe a rota (.gpx)", "Pick the route (.gpx)"))
            return False
        if getattr(self, "_done", False):          # já juntou as etapas (Guardar duas vezes)
            return True
        pg.add_route_stages(a.db, self.eid, self.route_id, self.cuts(), self.name_text.strip())
        self._done = True
        return True

    def save_exit(self) -> None:
        if self.commit():
            self._saved_state = self.state()
            self.app.message(tr("Etapas juntadas", "Stages added"))
            self.close()
