"""Ginásio: separadores do desporto, as modalidades e os seus treinos.

Cada modalidade tem: Treino livre (montas o plano primeiro e só depois
começa o relógio; podes guardá-lo), Treino surpresa, os seus treinos, criar
treino, os exercícios e o histórico. O Conditioning (voltas de máquina e
de força) monta um plano de voltas.
"""
from __future__ import annotations

import time

from pyglet.window import key

from perennia.core import gym, inventory
from perennia.core import laps_session as ls
from perennia.core import strength as st
from perennia.core.i18n import t, tr
from perennia.core.units import hms
from perennia.ui.app import FontOptions, PopupMixin, Screen, SportHub, StartOptions
from perennia.ui.sport_screens import (EditScreen, LapSessionScreen, StrengthPreview,
                                   StrengthSessionDetail, StrengthSessionScreen,
                                   StrengthWorkoutEditor)
from perennia.ui.widgets import Item


def _kind(k: str) -> str:
    return t(f"laps.kind.{k}")


class GymHub(SportHub):
    SPORT = "gym"

    def items_train(self) -> list[Item]:
        from perennia.ui.challenge_screens import train_items
        from perennia.ui.session_setup import ask_start
        a = self.app
        # os Exercícios e o Inventário de artigos estão no menu principal
        items = train_items(a, "gym", Item(
            tr("Sessão de treino", "Training session"),
            detail=", ".join(m.name for m in gym.modalities()),
            action=lambda: ask_start(a, "gym", self)))
        from perennia.ui.program_screens import next_item
        nxt = next_item(a)                    # a próxima sessão do plano de X semanas em curso
        return ([nxt] if nxt is not None else []) + items

    modality_filter: str | None = None       # a Lista de treinos só de uma modalidade

    def library_groups(self) -> list[tuple]:
        """[(modalidade, [treinos], [planos de voltas])] — uma consulta só (ronda 39)."""
        a = self.app
        all_w = gym.workouts(a.db)
        by_mod: dict[str, list] = {}
        for w in all_w:
            by_mod.setdefault(w.get("modality") or "strength", []).append(w)
        out = []
        for m in gym.modalities():
            ws = [] if m.laps else by_mod.get(m.key, [])
            ps = ls.plans(a.db, "conditioning") if m.laps else []
            if ws or ps:
                out.append((m, ws, ps))
        return out

    def pick_modality(self) -> None:
        """«Modalidade ▾»: a lista só com os treinos de uma modalidade (Força, HIIT…)."""
        from perennia.ui.pickers import ChoicePopup
        groups = self.library_groups()
        keys = [None] + [m.key for m, _w, _p in groups]
        labels = [tr("Todas as modalidades", "All modalities")] + [
            f"{m.name} ({len(ws) + len(ps)})" for m, ws, ps in groups]

        def pick(k: int) -> None:
            self.modality_filter = keys[k]
            self.list.index = self.list.scroll = 0
            self.enter()
        cur = keys.index(self.modality_filter) if self.modality_filter in keys else 0
        self.app.push(ChoicePopup(self.app, tr("Modalidade", "Modality"), labels, cur, pick))

    def items_library(self) -> list[Item]:
        """Os treinos criados, separados por modalidade (Força, HIIT, Isométrico, Mobilidade,
        Kettlebell…), cada uma com o seu título e quantos tem; a lista passa de página com
        ◀ ▶ em baixo. «Modalidade ▾» mostra só uma."""
        a = self.app
        from perennia.ui.workout_import import import_item
        # «+ Carregar do computador»: um treino de força criado noutro sítio (TrainingPeaks…)
        from perennia.ui.program_screens import plans_item
        groups = self.library_groups()
        if self.modality_filter and not any(m.key == self.modality_filter
                                            for m, _w, _p in groups):
            self.modality_filter = None
        name = next((m.name for m, _w, _p in groups if m.key == self.modality_filter),
                    tr("todas", "all"))
        # (ronda 59) «Tradutor de treinos»: o treino escrito (séries e repetições) → treino
        from perennia.ui.workout_translator_screens import translator_item
        items = [plans_item(a), import_item(a, "gym", on_done=lambda wid: self.enter()),
                 translator_item(a, self.modality_filter, on_done=lambda ids: self.enter(),
                                 top=False),
                 Item(tr("Modalidade: {m}", "Modality: {m}", m=name) + " ▾", top=True,
                      action=self.pick_modality, data="modality")]
        secs = st.plan_seconds_all(a.db)
        for m, ws, ps in groups:
            if self.modality_filter and m.key != self.modality_filter:
                continue
            n = len(ws) + len(ps)
            items.append(Item(m.name, header=True,
                              value=tr("{n} treinos", "{n} workouts", n=n) if n != 1 else
                              tr("1 treino", "1 workout")))
            for w in ws:
                items.append(Item(w["name"], value=st.duration_text(secs.get(w['id'], 0)),
                                  detail=tr("{n} exercícios", "{n} exercises",
                                            n=w.get("n_items") or 0),
                                  action=lambda wid=w["id"]: a.push(StrengthPreview(a, wid)),
                                  data=("gym_workout", w["id"])))
            for p in ps:
                # ronda 40: abre o treino (ver, editar, começar), em vez de começar logo
                items.append(Item(p["name"], value=f"≈ {hms(ls.plan_seconds(p['items']))}",
                                  detail=tr("{n} blocos · Enter abre (editar ou começar)",
                                            "{n} blocks · Enter opens (edit or start)",
                                            n=len(p["items"])),
                                  action=lambda pid=p["id"]: open_conditioning(a, pid),
                                  data=("lap_plan", p["id"])))
        return items

    def items_history(self) -> list[Item]:
        a = self.app
        out = []
        by_parts = ls.all_parts(a.db)
        for s in gym.sessions(a.db):
            mod = s.get("modality") or ("conditioning" if s.get("mode") in
                                        ("free", "conditioning") else "strength")
            out.append(Item(f"{str(s['started_at'])[:16].replace('T', ' ')}  {_pretty(s['name'])}",
                            value=hms(s["elapsed_s"] or 0),
                            detail=gym.modality(mod).name
                            + parts_text(by_parts.get(s["id"]))
                            + (f" · {s['total_sets']} " + tr("séries", "sets")
                               if s.get("total_sets") else "")
                            + (f" · {s['avg_hr']:.0f} bpm" if s.get("avg_hr") else ""),
                            action=lambda sid=s["id"]: a.push(_analysis(a, sid))))
        from perennia.ui.sync_screens import history_items
        return out + history_items(a, "gym")

    def items_stats(self) -> list[Item]:
        ss = gym.sessions(self.app.db, None, 1000)
        hours = sum(s["elapsed_s"] or 0 for s in ss) / 3600
        vol = sum(s.get("volume_kg") or 0 for s in ss)
        a = self.app
        return super().items_stats() + [
            Item(tr("Estatísticas por exercício", "Exercise statistics"),
                 detail=tr("Evolução da carga, 1RM, volume, RPE e tempo de cada exercício",
                           "Progress of load, 1RM, volume, RPE and time per exercise"),
                 action=lambda: a.push(_exercise_stats(a))),
            Item(tr("Sessões", "Sessions"), value=str(len(ss)), enabled=False),
            Item(tr("Horas", "Hours"), value=f"{hours:.1f}", enabled=False),
            Item(tr("Volume total", "Total volume"), value=f"{vol:,.0f} kg".replace(",", " "),
                 enabled=False)]

    def update(self, dt: float) -> None:
        self.app.hub.tick(dt)


class ModalityPicker(Screen):
    def __init__(self, app, plan_day=None):
        super().__init__(app)
        self.plan_day = plan_day               # se vier do calendário, o treino fica planeado

    def _open(self, k: str) -> None:
        a = self.app
        if gym.modality(k).laps:
            a.replace(LapPlanEditor(a, None))
            return
        b = _builder(a, k)
        b.plan_day = self.plan_day
        a.replace(b)

    def enter(self) -> None:
        self.chrome.set(tr("Novo treino de ginásio", "New gym workout"),
                        tr("Escolhe a modalidade", "Pick the modality"), self.footer())
        self.list.set_items([Item(m.name, detail=m.desc, action=lambda k=m.key: self._open(k))
                             for m in gym.modalities()])


class GymSessionSetup(PopupMixin, FontOptions, Screen):
    """«Configurar sessão de treino» do ginásio: só os aparelhos (a FC, por exemplo) — o
    auto lap está lá, mas bloqueado: faz-se sozinho a cada bloco do treino."""

    W, H = 760, 460
    SEARCH = False
    AGENT = False

    def __init__(self, app, wid: str):
        super().__init__(app)
        self.wid = wid
        self.back_button = None
        self._init_popup()

    def enter(self) -> None:
        a = self.app
        wk = st.workout(a.db, self.wid) or {}
        items = [Item(tr("Aparelhos", "Devices"), value=a.device_summary(),
                      detail=tr("Enter abre o emparelhamento (banda de FC, relógio…)",
                                "Enter opens pairing (HR strap, watch…)"),
                      action=a.open_devices, data="devices"),
                 Item(tr("Auto lap", "Auto lap"), value=tr("a cada bloco", "every block"),
                      detail=tr("o auto lap é feito a cada bloco do treino e não se pode mudar",
                                "auto lap is made at every block of the workout and cannot be "
                                "changed"), enabled=False)]
        items += [Item(tr("Cancelar", "Cancel"), button=True, action=a.pop),
                  Item(tr("Começar", "Start"), button=True, primary=True, action=self._start)]
        self.chrome.set(tr("Configurar sessão de treino", "Set up the training session"),
                        wk.get("name") or "", "")
        self.list.set_items(items, keep_index=True)

    def _start(self) -> None:
        a = self.app
        try:
            scr = StrengthSessionScreen(a, self.wid)
        except ValueError as e:
            a.message(f"{t('common.error')}: {e}")
            return
        a.pop()
        from perennia.ui.brief import BriefScreen
        (a.replace if isinstance(a.current, BriefScreen) else a.push)(scr)


class ConditioningSessionSetup(PopupMixin, Screen):
    """(Ronda 42) «Configurar sessão de treino» de um treino de Conditioning — o mesmo popup das
    outras modalidades: os aparelhos e o auto lap, bloqueado (uma volta por bloco do treino).
    Começar abre o ecrã da sessão de Conditioning."""

    W, H = 760, 460
    SEARCH = False
    AGENT = False

    def __init__(self, app, items: list[dict], plan_id: str | None, name: str = ""):
        super().__init__(app)
        self.items, self.plan_id, self.name = list(items or []), plan_id, name
        self.back_button = None
        self._init_popup()

    def enter(self) -> None:
        a = self.app
        rows = [Item(tr("Aparelhos", "Devices"), value=a.device_summary(),
                     detail=tr("Enter abre o emparelhamento (banda de FC, rolo, remo…)",
                               "Enter opens pairing (HR strap, trainer, rower…)"),
                     action=a.open_devices, data="devices"),
                Item(tr("Auto lap", "Auto lap"), value=tr("a cada bloco", "every block"),
                     detail=tr("o auto lap é feito a cada bloco do treino e não se pode mudar",
                               "auto lap is made at every block of the workout and cannot be "
                               "changed"), enabled=False),
                Item(tr("Cancelar", "Cancel"), button=True, action=a.pop),
                Item(tr("Começar", "Start"), button=True, primary=True, action=self._start)]
        self.chrome.set(tr("Configurar sessão de treino", "Set up the training session"),
                        self.name or tr("Treino de Conditioning", "Conditioning workout"), "")
        self.list.set_items(rows, keep_index=True)

    def _start(self) -> None:
        from perennia.ui.conditioning_session import ConditioningSessionScreen
        a = self.app
        if not self.items:
            a.message(tr("O treino não tem blocos.", "The workout has no blocks."))
            return
        scr = ConditioningSessionScreen(a, "conditioning", plan=self.items,
                                        plan_id=self.plan_id)
        a.pop()                                  # o popup
        a.replace(scr)                           # a ficha (ou o construtor) dá lugar à sessão


class ModalityScreen(Screen):
    """Uma modalidade: treino livre, surpresa, os seus treinos, exercícios."""

    def __init__(self, app, mod: str):
        super().__init__(app)
        self.mod = mod

    def enter(self) -> None:
        a = self.app
        m = gym.modality(self.mod)
        from perennia.ui.hub_screens import ExerciseInventory
        if m.laps:
            items = [Item(tr("Sessão livre", "Free session"),
                          detail=tr("Sem plano: vais abrindo blocos à medida que treinas",
                                    "No plan: you open blocks as you train"),
                          action=lambda: start_laps(a, "conditioning", None)),
                     Item(tr("Montar um treino e começar", "Build a workout and start"),
                          detail=tr("Blocos de ciclismo, passadeira, remo e ginásio; guardar é "
                                    "opcional", "Cycling, treadmill, rowing and gym blocks; "
                                    "saving is optional"),
                          action=lambda: a.push(LapPlanEditor(a, None, draft=True))),
                     Item(tr("Treino surpresa", "Surprise workout"),
                          detail=tr("Voltas de máquina e de força à sorte",
                                    "Random machine and strength laps"),
                          action=lambda: a.push(LapPlanEditor(
                              a, None, draft=True, items=ls.surprise_plan(
                                  a.db, int(time.time()) % 100000)))),
                     Item(tr("+ Criar treino de Conditioning", "+ Create Conditioning workout"),
                          action=lambda: a.push(LapPlanEditor(a, None)))]
            for p in ls.plans(a.db, "conditioning"):
                items.append(Item(p["name"], value=f"≈ {hms(ls.plan_seconds(p['items']))}",
                                  detail=tr("{n} blocos · Enter abre (editar ou começar)",
                                            "{n} blocks · Enter opens (edit or start)",
                                            n=len(p["items"])),
                                  action=lambda pid=p["id"]: open_conditioning(a, pid),
                                  data=("plan", p["id"])))
        else:
            items = [Item(tr("Treino livre", "Free workout"),
                          detail=tr("Monta o plano e depois começa (podes guardá-lo)",
                                    "Build the plan, then start (you can save it)"),
                          action=lambda: a.push(FreeWorkoutEditor(a, self.mod))),
                     Item(tr("Treino surpresa", "Surprise workout"),
                          detail=tr("Exercícios à sorte, só com o material que tens",
                                    "Random exercises, only with the equipment you have"),
                          action=lambda: a.push(SurpriseScreen(a, self.mod))),
                     Item(tr("+ Criar treino (construtor por blocos)",
                             "+ Create workout (block builder)"),
                          detail=tr("Exercício único, superset, circuito, aquecimento, retorno à "
                                    "calma · séries, carga, RPE/RIR, % 1RM, tempo",
                                    "Single, superset, circuit, warm up, cool down · sets, "
                                    "load, RPE/RIR, % 1RM, time"),
                          action=lambda: a.push(_builder(a, self.mod))),
                     Item(tr("Treino livre por blocos", "Free workout in the block builder"),
                          detail=tr("Monta no construtor e começa; guardar é opcional",
                                    "Build it in the builder and start; saving is optional"),
                          action=lambda: a.push(_builder(a, self.mod, draft=True)))]
            # (ronda 26) o «editor simples» saiu daqui: não tem tags; cria-se no construtor
            secs = st.plan_seconds_all(a.db)        # uma consulta para todos (ronda 40)
            for w in gym.workouts(a.db, self.mod):
                last = f" · {t('str.last')} {w['last_done'][:10]}" if w.get("last_done") else ""
                items.append(Item(w["name"], value=st.duration_text(secs.get(w["id"], 0)),
                                  detail=tr("{n} exercícios", "{n} exercises",
                                            n=w.get("n_items") or 0)
                                  + last + tr(" · E editar", " · E edit"),
                                  action=lambda wid=w["id"]: a.push(StrengthPreview(a, wid)),
                                  data=("workout", w["id"])))
        items.append(Item(tr("Exercícios de {m}", "{m} exercises", m=m.name),
                          value=str(len(gym.exercises(a.db, self.mod))),
                          action=lambda: a.push(ExerciseInventory(a, self.mod))))
        n_hist = len(gym.sessions(a.db, self.mod))
        items.append(Item(tr("Histórico", "History"), value=str(n_hist),
                          action=lambda: a.push(ModalityHistory(a, self.mod))))
        self.chrome.set(m.name, m.desc, self.footer())
        self.list.set_items(items, keep_index=True)

    def on_key(self, symbol: int, modifiers: int) -> bool:
        item = self.list.selected
        if symbol == key.E and item is not None and isinstance(item.data, tuple):
            if item.data[0] == "workout":
                self.app.push(_builder(self.app, self.mod, item.data[1]))
                return True
            if item.data[0] == "plan":
                self.app.push(LapPlanEditor(self.app, item.data[1]))
                return True
        return super().on_key(symbol, modifiers)


class ModalityHistory(Screen):
    def __init__(self, app, mod: str):
        super().__init__(app)
        self.mod = mod

    def enter(self) -> None:
        a = self.app
        items = [Item(f"{str(s['started_at'])[:16].replace('T', ' ')}  {_pretty(s['name'])}",
                      value=hms(s["elapsed_s"] or 0),
                      action=lambda sid=s["id"]: a.push(_analysis(a, sid)))
                 for s in gym.sessions(a.db, self.mod)]
        if not items:
            items = [Item(tr("Ainda sem sessões", "No sessions yet"), enabled=False)]
        self.chrome.set(tr("Histórico", "History"), gym.modality(self.mod).name, self.footer())
        self.list.set_items(items, keep_index=True)


# ============================================================ planos


class GymPlanEditor(StrengthWorkoutEditor):
    """O plano de uma modalidade. No treino livre (`draft`): monta-se, começa-se
    (o relógio só arranca na primeira série) e pode guardar-se como treino."""

    def __init__(self, app, mod: str, wid: str | None, draft: bool = False,
                 items: list[dict] | None = None):
        super().__init__(app, wid)
        self.mod = mod
        self.draft = draft
        m = gym.modality(mod)
        if wid is None:
            self.name = (tr("Treino livre", "Free workout") if draft else
                         tr("Treino de {m}", "{m} workout", m=m.name)) + \
                time.strftime(" · %d/%m")
        if items:
            for it in items:
                ex = st.exercise(app.db, it["exercise_id"]) or {}
                d = dict(it)
                d.update(name=ex.get("name", "?"), measure=ex.get("measure") or "reps",
                         bodyweight=ex.get("bodyweight") or 0.0, notes=it.get("notes"))
                self.items.append(d)

    def enter(self) -> None:
        super().enter()
        m = gym.modality(self.mod)
        rows = list(self.list.items)
        # o seletor de exercícios é o da modalidade
        for r in rows:
            if r.label == t("str.add_exercise"):
                r.action = self._pick
        if self.draft:
            rows = [r for r in rows if r.label not in (t("str.save"), t("str.save_train"))]
            rows += [Item(tr("Guardar como treino da modalidade", "Save as a modality workout"),
                          action=self._keep, enabled=bool(self.items), button=True),
                     Item(tr("Começar treino", "Start workout"), action=self._start,
                          enabled=bool(self.items), button=True, primary=True)]
        self.chrome.title.text = (tr("Treino livre", "Free workout") if self.draft else
                                  t("menu.builder")) + f" · {m.name}" + (" *" if self.dirty
                                                                         else "")
        self.list.set_items(rows, keep_index=True)

    def _pick(self) -> None:
        from perennia.ui.hub_screens import ExerciseInventory
        self.app.push(ExerciseInventory(self.app, self.mod, pick=self._add_exercise))

    def has_unsaved(self) -> bool:
        # o treino livre é de usar e deitar fora: só pergunta num plano a sério
        return self.dirty and not self.draft

    def on_save(self) -> bool:
        if self.draft:
            if self.items:
                self._keep()
            return True
        self._save()
        return True

    def _save(self, popup: bool = True) -> str | None:
        if not self.items:
            self.app.message(t("str.empty_plan"))
            return None
        self.workout_id = gym.save_plan(self.app.db, self.workout_id, self.name,
                                        self.description or None, self.items, self.mod,
                                        hidden=self.draft)
        self.dirty = False
        self._esc_armed = False
        self.enter()
        if not self.draft:
            if popup:
                self.app.workout_saved(self.name, self)
            else:
                self.app.message(t("str.saved", name=self.name))
        return self.workout_id

    def _keep(self) -> None:
        self.draft = False
        wid = self._save()
        if wid:
            gym.keep_plan(self.app.db, wid, self.name)
            self.app.message(tr("Guardado em {m}: {n}", "Saved in {m}: {n}",
                                m=gym.modality(self.mod).name, n=self.name))
            self.draft = True                 # continua a poder começar daqui
            self._kept = True
            self.enter()

    def _start(self) -> None:
        kept = getattr(self, "_kept", False)
        if kept:
            self.draft = False
        wid = self._save()
        if wid:
            self.app.replace(StrengthSessionScreen(self.app, wid))


class FreeWorkoutEditor(Screen):
    """O treino livre: «quero começar já com estes exercícios». Escolhem-se os exercícios e mais
    nada — **sem séries, repetições, carga nem RPE**. Na sessão és tu que marcas as voltas: Lap
    fecha o exercício (guarda-se o tempo que levou e abre-se a janela das repetições) e passa ao
    descanso; outro Lap passa ao exercício seguinte."""

    def __init__(self, app, mod: str):
        super().__init__(app)
        self.mod = mod
        self.items: list[dict] = []
        self.name = tr("Treino livre", "Free workout") + time.strftime(" · %d/%m")

    def enter(self) -> None:
        m = gym.modality(self.mod)
        rows = [Item(f"{i + 1}. {it['name']}", detail=tr("Del tira · ←/→ muda a ordem",
                                                        "Del removes · ←/→ reorders"),
                     data=("fx", i)) for i, it in enumerate(self.items)]
        if not rows:
            rows = [Item(tr("Ainda sem exercícios", "No exercises yet"),
                         detail=tr("junta os que vais fazer: o resto marcas tu na sessão",
                                   "add the ones you will do: you mark the rest in the session"),
                         enabled=False)]
        rows += [Item(tr("+ Adicionar exercício", "+ Add exercise"), button=True,
                      action=self._pick),
                 Item(tr("Guardar como treino da modalidade", "Save as a modality workout"),
                      button=True, enabled=bool(self.items), action=self._keep),
                 Item(tr("Começar treino", "Start workout"), button=True, primary=True,
                      enabled=bool(self.items), action=self._start)]
        self.chrome.set(tr("Treino livre", "Free workout") + f" · {m.name}",
                        tr("Só os exercícios: sem séries, repetições nem RPE. Na sessão, Lap "
                           "fecha o exercício e abre as repetições.",
                           "Just the exercises: no sets, reps or RPE. In the session, Lap closes "
                           "the exercise and opens the reps."), self.footer())
        self.list.set_items(rows, keep_index=True)

    def _pick(self) -> None:
        from perennia.ui.hub_screens import ExerciseInventory
        self.app.push(ExerciseInventory(self.app, self.mod, pick=self._add))

    def _add(self, ex: dict) -> None:
        self.items.append({"exercise_id": ex["id"], "name": ex["name"],
                           "measure": ex.get("measure") or "reps"})
        self.enter()
        self.list.select_data(("fx", len(self.items) - 1))

    def on_key(self, symbol: int, modifiers: int) -> bool:
        item = self.list.selected
        d = item.data if item is not None else None
        if isinstance(d, tuple) and d[0] == "fx":
            i = d[1]
            if symbol in (key.DELETE, key.BACKSPACE):
                self.items.pop(i)
                self.enter()
                return True
            if symbol in (key.LEFT, key.RIGHT):
                j = i + (1 if symbol == key.RIGHT else -1)
                if 0 <= j < len(self.items):
                    self.items[i], self.items[j] = self.items[j], self.items[i]
                    self.enter()
                    self.list.select_data(("fx", j))
                return True
        return super().on_key(symbol, modifiers)

    def _plan(self, free: bool) -> list[dict]:
        # livre: nada marcado de antemão (1 volta, 0 repetições, sem descanso); guardado como
        # treino da modalidade fica com o habitual (3 × 10, 90 s) para se poder repetir
        return [{"exercise_id": it["exercise_id"], "sets": 1 if free else 3,
                 "reps": 0 if free else (30 if it["measure"] == "time" else 10),
                 "load_kg": None, "rpe": None, "rest_s": 0 if free else 90, "notes": None}
                for it in self.items]

    def _keep(self) -> None:
        wid = gym.save_plan(self.app.db, None, self.name, None, self._plan(False), self.mod)
        self.app.message(tr("Guardado em {m}: {n}", "Saved in {m}: {n}",
                            m=gym.modality(self.mod).name, n=self.name))
        return wid

    def _start(self) -> None:
        wid = gym.save_plan(self.app.db, None, self.name, None, self._plan(True), self.mod,
                            hidden=True)
        self.app.replace(StrengthSessionScreen(self.app, wid, free=True))


class SurpriseScreen(Screen):
    """O treino surpresa da modalidade: vês, trocas por outro, começas ou guardas."""

    def __init__(self, app, mod: str, seed: int | None = None):
        super().__init__(app)
        self.mod = mod
        self.seed = seed if seed is not None else int(time.time()) % 100000
        self.items = gym.surprise(app.db, mod, self.seed)

    def enter(self) -> None:
        a = self.app
        m = gym.modality(self.mod)
        rows = [Item(tr("↻ Outra surpresa", "↻ Another surprise"), action=self._again),
                Item(tr("Ajustar antes de começar", "Adjust before starting"),
                     action=self._adjust)]
        plan = []
        for i, it in enumerate(self.items):
            ex = st.exercise(a.db, it["exercise_id"]) or {}
            unit = " s" if ex.get("measure") == "time" else ""
            rows.append(Item(f"{i + 1}. {ex.get('name', '?')}",
                             value=f"{it['sets']} × {it['reps']}{unit}",
                             detail=tr("descanso {r}", "rest {r}", r=hms(it["rest_s"])),
                             enabled=False))
            plan.append(st.PlanItem(it["exercise_id"], ex.get("name", ""), it["sets"],
                                    it["reps"], rest_s=it["rest_s"],
                                    measure=ex.get("measure") or "reps"))
        have = inventory.items(a.db)
        note = tr("com o teu material", "with your equipment") if have else \
            tr("inventário vazio: conta com tudo", "empty inventory: assumes everything")
        rows.append(Item(tr("Começar treino", "Start workout"), button=True, primary=True,
                         action=self._start, enabled=bool(self.items)))
        self.chrome.set(tr("Treino surpresa", "Surprise workout") + f" · {m.name}",
                        " · ".join(x for x in (st.duration_text(st.plan_seconds(plan)), note)
                                   if x), self.footer())
        self.list.set_items(rows, keep_index=True)

    def _adjust(self) -> None:
        self.app.replace(builder_from_items(self.app, self.mod, self.items))

    def _again(self) -> None:
        self.seed += 1
        self.items = gym.surprise(self.app.db, self.mod, self.seed)
        self.enter()

    def _start(self) -> None:
        if not self.items:
            self.app.message(tr("Sem exercícios para esta modalidade.",
                                "No exercises for this modality."))
            return
        wid = gym.save_plan(self.app.db, None, tr("Surpresa", "Surprise") + " · " +
                            gym.modality(self.mod).name + time.strftime(" · %d/%m"), None,
                            self.items, self.mod, hidden=True)
        self.app.replace(StrengthSessionScreen(self.app, wid, challenge="surprise"))


# =============================================================== conditioning


def start_laps(app, mode: str, items: list[dict] | None, replace: bool = False,
               plan_id: str | None = None, challenge: str | None = None) -> None:
    """Abre a preparação de uma sessão por voltas. `plan_id`: o plano guardado (as suas tags);
    `challenge`: o formato do menu Challenge (emom20, tabata…) — etiqueta `Challenge` + nome."""
    title = t(f"laps.mode.{mode}")

    def go(autolap: dict, _o: dict) -> None:
        from perennia.ui import conditioning_session as cs_
        app.replace(cs_.make(app, mode, plan=items, autolap=autolap, plan_id=plan_id,
                                     challenge=challenge))
    lines = [tr("{n} voltas no plano", "{n} laps in the plan", n=len(items or []))] if items \
        else []
    scr = StartOptions(app, "gym", title, go, lines=lines, structured=bool(items))
    app.replace(scr) if replace else app.push(scr)


def open_conditioning(app, pid: str) -> None:
    """(Ronda 41) Escolher um treino de Conditioning abre a ficha dele (Editar, Duplicar,
    Apagar, Planear, Exportar, Configurar sessão de treino), como nos outros treinos."""
    from perennia.ui.brief import ConditioningBrief
    app.push(ConditioningBrief(app, pid))


def LapPlanEditor(app, pid: str | None, draft: bool = False, items: list[dict] | None = None):
    """(ronda 26) O construtor de treinos de Conditioning — blocos de vários desportos
    (ver perennia.ui.conditioning_builder). O nome antigo fica para quem o chama."""
    from perennia.ui.conditioning_builder import ConditioningBuilder
    return ConditioningBuilder(app, pid, draft=draft, items=items)


def _pretty(name) -> str:
    from perennia.core.naming import pretty
    return pretty(name)


def builder_from_items(app, mod: str, items: list[dict]):
    """O construtor por blocos (com tags), já com uma lista simples de exercícios — a
    Surpresa «Ajustar antes de começar» (ronda 26: antes era o editor simples)."""
    from perennia.core import strength as st
    from perennia.core import strength_builder as sb
    named = []
    for it in items:
        it = dict(it)
        if not it.get("name"):
            it["name"] = (st.exercise(app.db, it.get("exercise_id")) or {}).get("name") or ""
        named.append(it)
    b = _builder(app, mod, draft=True)
    b.struct = sb.normalize(sb.from_items(named))
    b.dirty = True
    b.refresh()
    return b


def _builder(app, mod: str, wid: str | None = None, draft: bool = False):
    from perennia.ui.strength_builder_screens import StrengthBuilder
    return StrengthBuilder(app, mod, wid, draft=draft)


def parts_text(parts: list[dict] | None) -> str:
    """« · Remo 5:00 · Corrida 19:00 · Ginásio 25:00» — as partes de um Conditioning."""
    from perennia.core import sports as sp_mod
    if not parts:
        return ""
    return "".join(f" · {sp_mod.name(p['sport'])} {hms(p['timer_s'] or 0)}" for p in parts)


def conditioning_history_items(app, sport: str) -> list[Item]:
    """No histórico da corrida e do remo: as sessões de Conditioning que tiveram esse desporto
    (a passadeira ou o remo lá dentro), para nunca se perder a conta. Enter abre a sessão."""
    rows = ls.sessions_with_part(app.db, sport)
    if not rows:
        return []
    out = [Item(tr("Dentro de um Conditioning", "Inside a Conditioning"), header=True)]
    for s in rows:
        p = s["parts"][0]
        bits = [tr("{n} blocos", "{n} blocks", n=p["blocks"]) if p["blocks"] != 1
                else tr("1 bloco", "1 block")]
        if p.get("distance_km"):
            bits.append(f"{p['distance_km']:.2f} km")
        if p.get("avg_hr"):
            bits.append(f"{p['avg_hr']:.0f} bpm")
        bits.append(tr("sessão de {t}", "session of {t}", t=hms(s.get("elapsed_s") or 0)))
        out.append(Item(f"{str(s['started_at'])[:16].replace('T', ' ')}  {_pretty(s['name'])}",
                        value=hms(p["timer_s"] or 0), detail=" · ".join(bits),
                        action=lambda sid=s["id"]: app.push(_analysis(app, sid))))
    return out


def _analysis(app, sid: str):
    """Uma sessão do histórico: a análise em separadores (Geral, Feedback,
    Análise do treino, Infográficos)."""
    from perennia.ui.session_analysis import SessionAnalysis
    return SessionAnalysis(app, "strength", sid)


def _exercise_stats(app, eid: int | None = None):
    from perennia.ui.exercise_stats_screens import ExerciseStatsScreen
    return ExerciseStatsScreen(app, eid)
