"""O separador «Treinar» de cada desporto, sempre pela mesma ordem —
Sessão de treino · Challenge · Desafios (e depois os Testes) — e o modo
Challenge da corrida, da natação e do ginásio.

O Challenge do ciclismo (fuga, desafio adaptativo, jogos) e o do remo
(Regata e jogos) já existiam; aqui juntam-se:

* corrida e natação: provas contra o relógio («5 km contra o relógio»,
  «30 min: o mais longe possível», escadas de ritmo), com a tua tabela de
  melhores resultados em cada uma;
* ginásio: treino surpresa de cada modalidade e formatos de Conditioning
  (EMOM, Tabata, pirâmide), que correm na sessão por voltas.
"""
from __future__ import annotations

from perennia.core import boards
from perennia.core import endurance as en
from perennia.core import sports as sp
from perennia.core.i18n import t, tr
from perennia.core.units import hms
from datetime import date, timedelta

from pyglet.window import key

from perennia.core import sport_challenges as sc
from perennia.core.units import parse_number
from perennia.ui.app import ChallengeScreen, Screen
from perennia.ui.sport_screens import EditPopup
from perennia.ui.widgets import Item

S = en.Step
# (chave, nome PT, nome EN, descrição PT, descrição EN, passos, mede)
# «mede»: "time" — ganha o menor tempo; "distance" — ganha a maior distância
ENDURANCE_CHALLENGES = {
    "running": (
        ("run_5k", "5 km contra o relógio", "5 km time trial",
         "5 km no máximo. A tabela guarda os teus melhores tempos.",
         "5 km all out. The table keeps your best times.",
         [S("active", "distance", 5000, None, None, "5 km no máximo")], "time"),
        ("run_10k", "10 km contra o relógio", "10 km time trial",
         "10 km a ritmo de prova.", "10 km at race pace.",
         [S("active", "distance", 10000, None, None, "10 km a ritmo de prova")], "time"),
        ("run_hour", "1 hora: o mais longe possível", "1 hour: as far as you can",
         "60 minutos; conta a distância.", "60 minutes; distance counts.",
         [S("active", "time", 3600, None, None, "O mais longe possível")], "distance"),
        ("run_ladder", "Escada de ritmo", "Pace ladder",
         "7 × 1 km, cada um mais rápido (80 % → 110 % do limiar).",
         "7 × 1 km, each faster (80 % → 110 % of threshold).",
         [S("active", "distance", 1000, p, p + 2, f"Degrau {i + 1}")
          for i, p in enumerate(range(80, 111, 5))], "time"),
    ),
    "swimming": (
        ("swim_400", "400 m contra o relógio", "400 m time trial",
         "400 m no máximo, ritmo constante.", "400 m all out, even pace.",
         [S("active", "distance", 400, None, None, "400 m no máximo")], "time"),
        ("swim_1500", "1500 m contra o relógio", "1500 m time trial",
         "1500 m sem parar.", "1500 m non-stop.",
         [S("active", "distance", 1500, None, None, "1500 m sem parar")], "time"),
        ("swim_30min", "30 min: o mais longe possível", "30 min: as far as you can",
         "30 minutos sem parar; conta a distância.", "30 minutes non-stop; distance counts.",
         [S("active", "time", 1800, None, None, "O mais longe possível")], "distance"),
        ("swim_pyramid", "Pirâmide 100-200-300-200-100", "Pyramid 100-200-300-200-100",
         "900 m em pirâmide, 20 s de descanso entre séries.",
         "900 m pyramid, 20 s rest between sets.",
         [x for i, d in enumerate((100, 200, 300, 200, 100))
          for x in ((S("active", "distance", d, 92, 96, f"{d} m"),) +
                    ((S("rest", "time", 20, 40, 45, "Descanso"),) if i < 4 else ()))], "time"),
    ),
}

# formatos de Conditioning (voltas da sessão por voltas)
GYM_FORMATS = (
    ("emom20", "EMOM 20 min", "EMOM 20 min",
     "20 minutos: 40 s a trabalhar e 20 s a descansar, em cada minuto.",
     "20 minutes: 40 s work and 20 s rest every minute.",
     [x for _ in range(20) for x in ({"kind": "cardio", "seconds": 40},
                                     {"kind": "rest", "seconds": 20})]),
    ("tabata", "Tabata × 3", "Tabata × 3",
     "3 blocos de 8 × (20 s a fundo + 10 s), 1 min entre blocos.",
     "3 blocks of 8 × (20 s all out + 10 s), 1 min between blocks.",
     [x for b in range(3) for x in (
         [y for _ in range(8) for y in ({"kind": "cardio", "seconds": 20},
                                        {"kind": "rest", "seconds": 10})]
         + ([{"kind": "rest", "seconds": 60}] if b < 2 else []))]),
    ("tread_pyramid", "Pirâmide na passadeira", "Treadmill pyramid",
     "1-2-3-4-3-2-1 min forte na passadeira, 1 min de descanso entre cada.",
     "1-2-3-4-3-2-1 min hard on the treadmill, 1 min rest in between.",
     [x for i, m in enumerate((1, 2, 3, 4, 3, 2, 1))
      for x in ([{"kind": "treadmill", "seconds": m * 60}]
                + ([{"kind": "rest", "seconds": 60}] if i < 6 else []))]),
    ("row_pyramid", "Pirâmide no remo", "Rowing pyramid",
     "250-500-750-500-250 m de remo (em tempo: 1-2-3-2-1 min), 1 min entre cada.",
     "250-500-750-500-250 m of rowing (by time: 1-2-3-2-1 min), 1 min in between.",
     [x for i, m in enumerate((1, 2, 3, 2, 1))
      for x in ([{"kind": "rowing", "seconds": m * 60}]
                + ([{"kind": "rest", "seconds": 60}] if i < 4 else []))]),
)


# ============================================================ separador Treinar


def train_items(app, sport: str, session: Item | None, tests: bool = True) -> list[Item]:
    """O separador Treinar: **Sessão de treino** (que também leva ao Challenge e
    aos Testes, na mesma janela) e **Desafios**. Na natação, que não tem sessão
    de treino, ficam os Desafios e os Testes."""
    a = app
    from perennia.ui import app as app_mod
    n = len(a.db.challenges(sport))
    desafios = Item(t("menu.challenges"),
                    value=tr("{n} em curso", "{n} active", n=n) if n else "",
                    detail=tr("Objetivos acumulados, com data limite se quiseres",
                              "Cumulative goals, with a deadline if you like"),
                    action=lambda: a.push(ChallengeScreen(a, sport)), data="challenges")
    items = ([] if session is None else [session]) + [desafios]
    if tests and sport == "swimming":
        items.append(Item(t("menu.tests"), detail=t("menu.tests_detail"),
                          action=lambda: a.push(app_mod._extra_health().TestsMenu(
                              a, sport)), data="ftp"))
    return items


def challenge_detail(sport: str) -> str:
    return {"cycling": t("menu.challenge_detail"),
            "rowing": tr("Desafio adaptativo, jogos e a Regata contra bots",
                         "Adaptive challenge, games and the Regatta vs bots"),
            "running": tr("Provas contra o relógio e escadas de ritmo",
                          "Time trials and pace ladders"),
            "swimming": tr("Provas contra o relógio e pirâmides",
                           "Time trials and pyramids"),
            "gym": tr("Treino surpresa, EMOM, Tabata e pirâmides",
                      "Surprise workout, EMOM, Tabata and pyramids")}.get(sport, "")


def event_items(app, sport: str) -> list[Item]:
    """(Ronda 45) No fim do Challenge de cada desporto: os **Perennia Games** (o grande evento)
    e, no ciclismo e na corrida, os **Iron Challenges** (uma rota .gpx enorme, por etapas)."""
    from perennia.core import iron
    from perennia.core import pgames as pg
    from perennia.core import stages as stg
    a = app
    items = [Item(tr("Eventos", "Events"), header=True)]
    n = len(pg.events(a.db, sport))
    from perennia.ui.pgames_screens import PGamesListScreen
    items.append(Item("Perennia Games", value=(tr("{n} eventos", "{n} events", n=n) if n > 1 else
                             tr("1 evento", "1 event")) if n else "",
                      detail=tr("O grande evento: vários desafios, repetíveis",
                                "The big event: several repeatable challenges"),
                      action=lambda: a.push(PGamesListScreen(a, sport)), data="pgames"))
    if sport in stg.ROUTE_SPORTS:
        from perennia.ui.iron_screens import IronListScreen
        n = len(iron.challenges(a.db, sport))
        items.append(Item("Iron Challenges",
                          value=(tr("{n} desafios", "{n} challenges", n=n) if n > 1 else
                                 tr("1 desafio", "1 challenge")) if n else "",
                          detail=tr("Um .gpx enorme (ex.: a N2), por etapas",
                                    "One huge .gpx, in stages"),
                          action=lambda: a.push(IronListScreen(a, sport)), data="iron"))
    return items


def challenge_menu(app, sport: str):
    if sport == "cycling":
        from perennia.ui.sport_screens import ChallengeMenu
        return ChallengeMenu(app)
    if sport == "rowing":
        from perennia.ui.rowing_screens import RowChallengeMenu
        return RowChallengeMenu(app)
    if sport == "gym":
        return GymChallengeMenu(app)
    return EnduranceChallengeMenu(app, sport)


# ======================================================== corrida e natação


def ensure_endurance(db, sport: str) -> dict[str, str]:
    """Cria (uma vez) os treinos das provas; devolve {chave: id do treino}."""
    ids = dict(db.get("challenge_workouts", {}) or {})
    changed = False
    for i, (key_, pt, en_, dpt, den, steps, _m) in enumerate(ENDURANCE_CHALLENGES.get(sport, ())):
        wid = ids.get(key_)
        if wid and en.workout(db, wid) is not None:
            continue
        ids[key_] = en.save_workout(db, None, sport, tr(pt, en_), tr(dpt, den), steps,
                                    mode="pace", builtin=en.CHALLENGE, sort=i)
        changed = True
    if changed:
        db.set("challenge_workouts", ids)
    return ids


def results(db, wid: str, measure: str, limit: int = 10) -> list[dict]:
    """As melhores tentativas de uma prova (sessões concluídas desse treino)."""
    en.ensure(db)
    order = "COALESCE(moving_s, elapsed_s) ASC" if measure == "time" else "distance_m DESC"
    return [dict(r) for r in db.conn.execute(
        "SELECT * FROM endurance_sessions WHERE status='completed' AND workout_id = ?"
        f" ORDER BY {order} LIMIT ?", (wid, limit))]


def result_text(r: dict, measure: str) -> str:
    if measure == "time":
        return hms(r.get("moving_s") or r.get("elapsed_s") or 0)
    d = r.get("distance_m") or 0
    return f"{d / 1000:.2f} km" if d >= 1000 else f"{d:.0f} m"


class EnduranceChallengeMenu(Screen):
    """Challenge da corrida e da natação: provas, com a tabela de cada uma."""

    HAS_BOARD = True

    def __init__(self, app, sport: str):
        super().__init__(app)
        self.sport = sport

    def _spec(self, key_: str):
        return next(c for c in ENDURANCE_CHALLENGES[self.sport] if c[0] == key_)

    def side_board(self):
        item = self.list.selected
        if item is None or not isinstance(item.data, tuple):
            return boards.Board(t("menu.challenge"), empty=t("board.empty"))
        key_, wid = item.data
        spec = self._spec(key_)
        rows = [boards.Row(i, result_text(r, spec[6]), str(r["started_at"])[:10])
                for i, r in enumerate(results(self.app.db, wid, spec[6], boards.MAX_ROWS), 1)]
        return boards.Board(tr(spec[1], spec[2]), rows,
                            tr("os teus melhores", "your best"),
                            empty=tr("Ainda sem tentativas.", "No attempts yet."))

    def enter(self) -> None:
        a = self.app
        ids = ensure_endurance(a.db, self.sport)
        items = []
        for key_, pt, en_, dpt, den, _steps, measure in ENDURANCE_CHALLENGES[self.sport]:
            wid = ids[key_]
            best = results(a.db, wid, measure, 1)
            items.append(Item(tr(pt, en_), value=result_text(best[0], measure) if best else "—",
                              detail=tr(dpt, den),
                              action=lambda w=wid: self._start(w), data=(key_, wid)))
        items += event_items(a, self.sport)
        self.chrome.set(f"{t('menu.challenge')} · {sp.name(self.sport)}",
                        tr("Contra o relógio e contra ti mesmo",
                           "Against the clock and against yourself"), self.footer())
        self.list.set_items(items, keep_index=True)

    def _start(self, wid: str) -> None:
        from perennia.ui.endurance_screens import start
        start(self.app, self.sport, wid)


# ================================================================== ginásio


class GymChallengeMenu(Screen):
    """Challenge do ginásio: treino surpresa de cada modalidade e formatos de
    Conditioning, que correm na sessão por voltas."""

    def enter(self) -> None:
        from perennia.core import gym
        from perennia.ui import gym_screens as gs
        a = self.app
        items = []
        for m in gym.modalities():
            if m.laps:
                continue
            items.append(Item(tr("Surpresa · {m}", "Surprise · {m}", m=m.name),
                              detail=tr("Exercícios à sorte, só com o teu material",
                                        "Random exercises, only with your equipment"),
                              action=lambda k=m.key: a.push(gs.SurpriseScreen(a, k))))
        for key_, pt, en_, dpt, den, plan in GYM_FORMATS:
            from perennia.core import laps_session as ls
            items.append(Item(tr(pt, en_), value=f"≈ {hms(ls.plan_seconds(plan))}",
                              detail=tr(dpt, den),
                              action=lambda p=plan, k=key_: gs.start_laps(
                                  a, "conditioning", [dict(x) for x in p], challenge=k)))
        items += event_items(a, "gym")
        self.chrome.set(f"{t('menu.challenge')} · {sp.name('gym')}",
                        tr("Para quando te apetece ser surpreendido",
                           "For when you want to be surprised"), self.footer())
        self.list.set_items(items, keep_index=True)


class GymSessionPicker(Screen):
    """«Sessão de treino» do ginásio: escolhe a modalidade."""

    def enter(self) -> None:
        from perennia.core import gym
        from perennia.core import laps_session as ls
        from perennia.ui import gym_screens as gs
        a = self.app
        items = []
        for m in gym.modalities():
            n = len(gym.workouts(a.db, m.key)) if not m.laps else len(ls.plans(a.db, m.key))
            items.append(Item(m.name, value=tr("{n} treinos", "{n} workouts", n=n) if n else "",
                              detail=m.desc, action=lambda k=m.key: a.push(
                                  gs.ModalityScreen(a, k)), data=("modality", m.key)))
        self.chrome.set(tr("Sessão de treino", "Training session") + " · " + sp.name("gym"),
                        tr("Escolhe a modalidade", "Pick the modality"), self.footer())
        self.list.set_items(items, keep_index=True)


# ================================================================ desafios


class ChallengePopup(EditPopup):
    """Novo desafio (ou editar um): tipo, objetivo escrito à mão, unidade, data
    limite e nome. O objetivo aceita decimais nos dois formatos («5000.34» ou
    «5000,34») e a linha mostra logo como foi lido. A data limite é opcional:
    ←/→ mudam um dia (Shift: uma semana), Del tira-a."""

    def __init__(self, app, sport: str = "cycling", challenge: dict | None = None):
        super().__init__(app)
        self.sport = sport
        self.cid = challenge["id"] if challenge else None
        self.METRICS = sc.METRICS.get(sport, ("distance_m",))
        if challenge:
            self.metric = challenge["metric"]
            if self.metric not in self.METRICS:
                self.METRICS = (self.metric,) + tuple(self.METRICS)
            self.unit = challenge.get("display_unit") or self._units_for()[0]
            self.value_text = self._shown_number(challenge["target"])
            self.name_text = challenge["name"] or ""
            self.deadline = sc.deadline_of(challenge)
        else:
            self.metric = self.METRICS[0]
            self.unit = self._units_for()[0]
            self.value_text = ""
            self.name_text = ""
            self.deadline = None

    def state(self):
        return (self.metric, self.unit, self.value_text, self.name_text, self.deadline)

    def title(self) -> str:
        return (tr("Editar o desafio", "Edit the challenge") if self.cid else t("ch.new_title")) \
            + f" · {sp.name(self.sport)}"

    def subtitle(self) -> str:
        return t("ch.typing")

    def _units_for(self) -> tuple[str, ...]:
        imperial = self.app.units == "imperial"
        if self.metric == "distance_m":
            return ("mi", "ft") if imperial else ("km", "m")
        if self.metric == "ascent_m":
            return ("ft", "mi") if imperial else ("m", "km")
        if self.metric == "time_s":
            return ("h", "min")
        return ("×",)

    def _shown_number(self, target: float) -> str:
        if self.metric == "time_s":
            v = target / (3600.0 if self.unit == "h" else 60.0)
        elif self.metric == "sessions":
            v = target
        else:
            v = target / boards.CHALLENGE_UNITS.get(self.unit, 1.0)
        return f"{v:g}"

    def target(self) -> float | None:
        v = parse_number(self.value_text)
        if v is None or v <= 0:
            return None
        if self.metric == "time_s":
            return v * (3600.0 if self.unit == "h" else 60.0)
        if self.metric == "sessions":
            return float(round(v))
        return v * boards.CHALLENGE_UNITS[self.unit]

    def _shown(self, target: float) -> str:
        if self.metric in ("time_s", "sessions"):
            return boards.challenge_target_text(self.metric, target, None, self.app.units)
        return boards.challenge_target_text(self.metric, target, self.unit, self.app.units)

    def auto_name(self) -> str:
        target = self.target()
        if target is None:
            return ""
        if self.sport == "cycling" and self.metric in ("distance_m", "ascent_m"):
            return t(f"ch.auto.{self.metric}", v=self._shown(target))
        return sc.default_name(self.sport, self.metric, self._shown(target))

    def rows(self) -> list[Item]:
        target = self.target()
        reading = ""
        if self.value_text:
            reading = f"= {self._shown(target)}" if target is not None else t("ch.invalid")
        name_value = (self.name_text + "▏") if self.name_text else \
            f"({t('ch.name_auto')}: {self.auto_name() or '—'})"
        if self.deadline is None:
            dl_value = tr("sem data limite", "no deadline")
        else:
            dl_value = self.deadline.strftime("%d/%m/%Y") + "  ·  " + sc.remaining_text(
                {"deadline": self.deadline.isoformat()})
        return [
            Item(t("ch.type"), value=sc.metric_name(self.metric),
                 detail=tr("←/→ muda", "←/→ changes") if len(self.METRICS) > 1 else "",
                 data="cyc:metric"),
            Item(t("ch.value"), value=(self.value_text or "") + "▏",
                 detail=reading or t("ch.typing"), data="text:value"),
            Item(t("ch.unit"), value=self.unit, detail=tr("←/→ muda", "←/→ changes"),
                 data="cyc:unit"),
            Item(tr("Data limite", "Deadline"), value=dl_value,
                 detail=tr("opcional · Enter abre o calendário · ←/→ um dia · Del tira",
                           "optional · Enter opens the calendar · ←/→ one day · Del removes"),
                 data="deadline"),
            Item(t("ch.name"), value=name_value, detail=t("ch.typing"), data="text:name"),
        ]

    def cycle(self, field: str, step: int) -> None:
        if field == "metric":
            i = self.METRICS.index(self.metric)
            self.metric = self.METRICS[(i + step) % len(self.METRICS)]
            self.unit = self._units_for()[0]
        elif field == "unit":
            opts = self._units_for()
            i = opts.index(self.unit) if self.unit in opts else -1
            self.unit = opts[(i + step) % len(opts)]

    def _shift_deadline(self, days: int) -> None:
        base = self.deadline or date.today()
        self.deadline = max(date.today(), base + timedelta(days=days))
        self.enter()

    def on_key(self, symbol: int, modifiers: int) -> bool:
        item = self.list.selected
        if item is not None and item.data == "deadline":
            if symbol in (key.LEFT, key.RIGHT):
                step = (7 if modifiers & key.MOD_SHIFT else 1) * (1 if symbol == key.RIGHT
                                                                   else -1)
                if self.deadline is None and step < 0:
                    return True
                self._shift_deadline(step if self.deadline is not None else max(step, 1))
                return True
            if symbol in (key.DELETE, key.BACKSPACE):
                self.deadline = None
                self.enter()
                return True
        return super().on_key(symbol, modifiers)

    def row_activate(self, item) -> bool:
        """Enter ou clique na data limite: o calendário (em vez de andar dia a dia às setas)."""
        if item is not None and item.data == "deadline":
            from perennia.ui.pickers import pick_date

            def put(iso: str) -> None:
                self.deadline = date.fromisoformat(iso)
                self.enter()
            pick_date(self.app, tr("Data limite", "Deadline"),
                      (self.deadline or date.today()).isoformat(), put, min_day=date.today())
            return True
        return super().row_activate(item)

    def text_input(self, field: str, text: str) -> None:
        if field == "value":
            allowed = "".join(c for c in text if c in "0123456789.,")
            self.value_text = (self.value_text + allowed)[:16]
        elif field == "name":
            self.name_text = (self.name_text + text)[:48]
        self.enter()

    def text_backspace(self, field: str) -> None:
        if field == "value":
            self.value_text = self.value_text[:-1]
        elif field == "name":
            self.name_text = self.name_text[:-1]
        self.enter()

    def saved_message(self) -> str:
        return t("ch.created", name=self.name_text.strip() or self.auto_name())

    def commit(self) -> bool:
        a = self.app
        target = self.target()
        if target is None:
            a.message(t("ch.invalid"))
            return False
        name = self.name_text.strip() or self.auto_name()
        unit = self.unit if self.metric in ("distance_m", "ascent_m") else None
        dl = self.deadline.isoformat() if self.deadline else None
        if self.cid is None:
            self.cid = a.db.create_challenge(name, self.metric, target, display_unit=unit,
                                             sport=self.sport, deadline=dl)
        else:
            a.db.update_challenge(self.cid, name=name, metric=self.metric, target=target,
                                  display_unit=unit, deadline=dl)
        return True
