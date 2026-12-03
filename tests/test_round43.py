"""Ronda 43: a suplementação na Saúde (uma escolha múltipla cuja lista cresce), a Pista e os
Crits do ciclismo (treinos, jogos, desafios, o Crit Indoor com a sua rota), as notas do bloco
na sessão de ginásio, a velocidade e a inclinação dos blocos de corrida (treino manual e
Conditioning) e o ecrã da sessão de Conditioning (tamanhos, cores e os quadrados pelos layouts
das Definições)."""
from __future__ import annotations

import importlib
import sys
import types
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tests import pyglet_stub  # noqa: E402

pyglet_stub.install()

from perennia.core import conditioning as cnd  # noqa: E402
from perennia.core import endurance as en  # noqa: E402
from perennia.core import games  # noqa: E402
from perennia.core import gym  # noqa: E402
from perennia.core import health  # noqa: E402
from perennia.core import layouts  # noqa: E402
from perennia.core import physics  # noqa: E402
from perennia.core import strength_builder as sb  # noqa: E402
from perennia.core import track_games as trk  # noqa: E402
from perennia.core.i18n import t  # noqa: E402

tg = sys.modules.get("test_gui") or importlib.import_module("tests.test_gui")
t41 = sys.modules.get("test_round41") or importlib.import_module("tests.test_round41")
t42 = sys.modules.get("test_round42") or importlib.import_module("tests.test_round42")


# ================================================================ suplementação

class TestSupplements(tg.GuiCase):
    def test_seeded_once_with_a_conditional_multi_choice(self):
        db = self.app.db
        health.seed(db)
        taken = health.metric_by_key(db, "supplements_taken")
        which = health.metric_by_key(db, "supplements")
        self.assertEqual(taken["kind"], "bool")
        self.assertEqual(which["kind"], "multi")
        self.assertEqual(which["parent_key"], "supplements_taken")
        self.assertIn("Creatina", which["choices"])
        self.assertEqual(health.ensure_supplements(db), 0)              # uma vez só
        # só pergunta quais quando disseste que sim
        day = date.today()
        by_key = {m["key"]: m for m in health.metrics(db)}
        health.set_value(db, day, taken["id"], 0)
        self.assertFalse(health.applies(which, by_key, health.values_for(db, day)))
        health.set_value(db, day, taken["id"], 1)
        self.assertTrue(health.applies(which, by_key, health.values_for(db, day)))
        # guarda a lista e mostra-a
        health.set_value(db, day, which["id"], ["Creatina", "Magnésio"])
        v = health.values_for(db, day)[which["id"]]["value"]
        self.assertEqual(health.multi_values(v), ["Creatina", "Magnésio"])
        self.assertEqual(health.fmt(which, v), "Creatina, Magnésio")

    def test_the_list_grows(self):
        db = self.app.db
        health.seed(db)
        m = health.metric_by_key(db, "supplements")
        n = len(m["choices"])
        got = health.add_choice(db, m["id"], "  Beta-alanina ")
        self.assertEqual(got[-1], "Beta-alanina")
        self.assertEqual(len(health.add_choice(db, m["id"], "beta-ALANINA")), n + 1)  # sem repetir
        self.assertIn("Beta-alanina", health.metric(db, m["id"])["choices"])

    def test_daily_log_popup_adds_a_new_one_already_ticked(self):
        from perennia.ui.goal_popup import GoalPopup
        from perennia.ui.health_screens import DailyLogScreen
        from perennia.ui.pickers import MultiChoicePopup
        db = self.app.db
        health.seed(db)
        taken = health.metric_by_key(db, "supplements_taken")
        which = health.metric_by_key(db, "supplements")
        health.set_value(db, date.today(), taken["id"], 1)
        scr = DailyLogScreen(self.app, date.today())
        self.app.push(scr)
        row = next(i for i in scr.list.items if i.data == f"multi:m{which['id']}")
        row.action()
        pop = self.screen()
        self.assertIsInstance(pop, MultiChoicePopup)
        add = next(i for i in pop.list.items if i.data == "add")
        self.assertEqual(add.label, "+ Novo suplemento")
        add.action()
        ask = self.screen()
        self.assertIsInstance(ask, GoalPopup)
        ask.on_text_saved("Ashwagandha")
        if self.screen() is ask:
            self.app.pop()
        self.assertIs(self.screen(), pop)
        self.assertIn("Ashwagandha", pop.selected)                      # o novo vem marcado
        pop._ok()
        v = health.values_for(db, date.today())[which["id"]]["value"]
        self.assertEqual(health.multi_values(v), ["Ashwagandha"])
        self.assertIn("Ashwagandha", health.metric(db, which["id"])["choices"])


# ================================================================ pista e crits

def _simulate(key: str):
    ath = types.SimpleNamespace(ftp_w=260, weight_kg=72)
    g = games.create({"key": key, "bots": 5, "seed": 7}, ath, None, {})
    pos = v = 0.0
    for i in range(6000):
        if key == "crit_indoor":
            for _ in range(4):
                v = physics.step_velocity(80, 0.32, 0.004, v, 230, g.grade_at(pos), 0.25)
                pos += v * 0.25
            g.observe(pos % trk.CRIT_INDOOR_LAP_M, i, v)
        g.tick(1.0, 230)
        if g.finished:
            break
    return g


class TestTrackGames(unittest.TestCase):
    def test_registered_named_and_described(self):
        for k in trk.TRACK_GAMES + trk.CRIT_GAMES:
            self.assertIn(k, games.CLASSES)
            self.assertNotEqual(t(f"game.{k}"), f"game.{k}")
            self.assertNotEqual(t(f"game.{k}.desc"), f"game.{k}.desc")

    def test_every_game_finishes_with_a_rank(self):
        for k in trk.TRACK_GAMES + trk.CRIT_GAMES:
            g = _simulate(k)
            self.assertTrue(g.finished, k)
            self.assertIsNotNone(g.rank, k)
            self.assertTrue(g.summary_text(), k)

    def test_imports_in_any_order(self):
        import subprocess
        root = str(Path(__file__).resolve().parents[1])
        for first in ("perennia.core.track_games", "perennia.core.games"):
            code = (f"import sys; sys.path.insert(0, {root!r}); import {first}; "
                    "from perennia.core import games; "
                    "assert 'omnium' in games.CLASSES and 'crit_indoor' in games.CLASSES")
            r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True,
                               timeout=60)
            self.assertEqual(r.returncode, 0, first + ": " + r.stderr[-400:])

    def test_time_trials_are_lower_is_better(self):
        self.assertFalse(games.CLASSES["kilo"].higher_is_better)
        self.assertTrue(games._lower_better("pursuit"))
        self.assertFalse(games._lower_better("scratch"))

    def test_crit_indoor_route_is_short_and_abrupt(self):
        lap = int(trk.CRIT_INDOOR_LAP_M)
        ele = [trk.crit_indoor_ele(d) for d in range(0, lap, 5)]
        grades = [(b - a) / 5 * 100 for a, b in zip(ele, ele[1:])]
        self.assertGreater(max(grades), 5)                            # rampas curtas e duras
        self.assertAlmostEqual(ele[0], trk.crit_indoor_ele(trk.CRIT_INDOOR_LAP_M), delta=0.5)


class TestTrackOptions(tg.GuiCase):
    def tearDown(self):
        from perennia.core import options
        for k in ("track_scratch_laps", "track_crit_corner_kmh", "track_crit_indoor_laps"):
            self.app.db.set(k, options.BY_KEY[k].default)
        options.apply(self.app.db)
        super().tearDown()

    def test_laps_and_corner_speed_are_options(self):
        from perennia.core import options
        db = self.app.db
        for k in ("track_scratch_laps", "track_tempo_laps", "track_points_laps",
                  "track_crit_laps", "track_crit_corner_kmh", "track_crit_indoor_laps"):
            self.assertEqual(options.BY_KEY[k].group, "track")
        db.set("track_scratch_laps", 12)
        db.set("track_crit_corner_kmh", 28.0)
        db.set("track_crit_indoor_laps", 3)
        options.apply(db)
        ath = types.SimpleNamespace(ftp_w=260, weight_kg=72)
        self.assertEqual(games.create({"key": "scratch", "bots": 3}, ath).LAPS, 12)
        self.assertEqual(games.create({"key": "crit", "bots": 3}, ath).CORNER_KMH, 28.0)
        ci = games.create({"key": "crit_indoor", "bots": 3}, ath)
        self.assertAlmostEqual(ci.total_m(), 3 * trk.CRIT_INDOOR_LAP_M)
        om = games.create({"key": "omnium", "bots": 3}, ath)              # o Omnium: as suas
        self.assertEqual(om.current.LAPS, 10)


class TestRestoreSafe(tg.GuiCase):
    def test_generated_routes_and_track_workouts_do_not_duplicate(self):
        db = self.app.db
        rid = trk.ensure_route(db, "velodrome")
        self.assertEqual(trk.ensure_route(db, "velodrome"), rid)
        db.set("generated_routes", {})                   # um restauro das Rotas sem Definições
        self.assertEqual(trk.ensure_route(db, "velodrome"), rid)
        n = trk.ensure_track_workouts(db)
        self.assertEqual(n, len(trk.TRACK_WORKOUTS))
        db.set("track_workouts_seeded", False)
        self.assertEqual(trk.ensure_track_workouts(db), 0)
        self.assertEqual(len(trk.track_workouts(db)), n)

    def test_supplements_flag_travels_with_health(self):
        from perennia.core import backup
        self.assertTrue(backup.BY_KEY["saude"].settings("health_supplements_seeded"))
        self.assertFalse(backup.BY_KEY["definicoes"].settings("health_supplements_seeded"))


class TestTrackMenus(tg.GuiCase):
    def test_pista_level_lists_workouts_games_and_crits(self):
        from perennia.ui import session_setup as ss
        self.pick("Sessão de treino")
        pop = self.screen()
        self.assertIsInstance(pop, ss.SessionModePopup)
        self.pick("Pista")
        self.assertEqual(pop.level, "track")
        labels = [i.label for i in pop.list.items]
        for want in ("Rolar no velódromo", "Treinos de pista", "Jogos de pista", "Crits",
                     t("game.omnium"), t("game.sprint200"), t("game.crit_indoor")):
            self.assertIn(want, labels)
        self.assertTrue(trk.track_workouts(self.app.db))                # semeados ao abrir
        self.pick(t("game.crit_indoor"))
        gs = self.screen()
        self.assertIsInstance(gs, ss.GameSetup)
        self.assertTrue(gs.needs_route)
        self.assertEqual(gs.route_id, trk.ensure_route(self.app.db, "crit_indoor"))
        self.assertEqual(gs.bots, 5)

    def test_challenge_menu_has_track_and_crit_headers(self):
        from perennia.ui.sport_screens import ChallengeMenu
        scr = ChallengeMenu(self.app)
        self.app.push(scr)
        items = scr.list.all_items or scr.list.items
        heads = [i.label for i in items if i.header]
        self.assertIn("Pista", heads)
        self.assertIn("Crits", heads)
        labels = [i.label for i in items]
        self.assertLess(labels.index("Pista"), labels.index(t("game.omnium")))
        self.assertLess(labels.index("Crits"), labels.index(t("game.crit")))
        self.assertEqual(labels.count(t("game.scratch")), 1)            # não aparece duas vezes
        datas = [i.data for i in items]
        self.assertLess(datas.index("elimination"), labels.index("Pista"))   # a clássica
        self.assertGreater(datas.index("elimination_race"), labels.index("Pista"))
        self.assertIn("elimination_race", trk.TRACK_GAMES)
        self.assertNotIn("elimination", trk.TRACK_GAMES + trk.CRIT_GAMES)


# ================================================================ ginásio: notas do bloco

class TestGymBlockNotes(tg.GuiCase):
    def test_notes_from_the_builder_show_in_the_session(self):
        from perennia.ui.sport_screens import StrengthSessionScreen, block_notes
        db = self.app.db
        gym.ensure(db)
        ex = t41.ex_ids(db)
        s = sb.empty()
        for n in ("Flex", "Agach"):
            name = next(x for x in ex if n in x)
            sb.add_block(s, "single", [sb.new_exercise({"id": ex[name], "name": name})])
        s["blocks"][0]["notes"] = "Cotovelos  a 45°"
        wid = sb.save(db, None, "Notas R43", s)
        self.assertEqual(block_notes(db, wid), ["Cotovelos a 45°", ""])
        scr = StrengthSessionScreen(self.app, wid)
        self.app.push(scr)
        self.app._tick(0.5)
        self.app._on_draw()
        self.assertEqual(scr.block_note(0), "Cotovelos a 45°")
        self.assertIn("Notas do bloco: Cotovelos a 45°", scr.next_label.text)


# ================================================================ corrida: velocidade do bloco

class TestRunningBlockTargets(tg.GuiCase):
    def _workout(self) -> str:
        return en.save_workout(self.app.db, None, "running", "Passadeira R43", "", [
            en.Step("warmup", "time", 600, 60, 70), en.Step("active", "time", 300, 100, 105)])

    def test_speeds_come_from_the_blocks_pace(self):
        db = self.app.db
        wid = self._workout()
        e = en.EnduranceEngine(db, db.athlete(), "running", workout_id=wid, out_dir=self.tmp)
        self.assertEqual(len(e.block_speeds), 2)
        self.assertTrue(all(e.block_speeds))
        self.assertLess(e.block_speeds[0], e.block_speeds[1])            # 60–70 % < 100–105 %
        e.start()
        self.assertEqual(e.speed_kmh, e.block_speeds[0])

    def test_no_start_speed_row_for_a_workout(self):
        from perennia.ui.session_setup import SessionSetup
        wid = self._workout()
        with_w = SessionSetup(self.app, "running", kind="workout", workout_id=wid)
        free = SessionSetup(self.app, "running", kind="free")
        for scr in (with_w, free):
            self.app.push(scr)
        self.assertNotIn("speed", [i.data for i in with_w.option_items()])
        self.assertIn("speed", [i.data for i in free.option_items()])

    def test_conditioning_treadmill_step_targets(self):
        db = self.app.db
        db.set("session_countdown_s", 0)
        items = cnd.to_items(db, [t42.treadmill_block()])
        steps = items[0]["steps"]
        self.assertTrue(all(st.get("speed_kmh") for st in steps))
        from perennia.ui import conditioning_session as cs
        scr = cs.make(self.app, "conditioning", plan=items)
        self.app.push(scr)
        self.app._tick(0.5)
        self.assertAlmostEqual(scr.session.current.speed_kmh, steps[0]["speed_kmh"], places=1)
        scr.session.skip_part()                                          # o passo seguinte
        self.app._tick(0.5)
        self.assertAlmostEqual(scr.session.current.speed_kmh, steps[1]["speed_kmh"], places=1)


# ================================================================ ecrã da Conditioning

class TestConditioningScreenR43(tg.GuiCase):
    def start(self, blocks):
        from perennia.ui import conditioning_session as cs
        self.app.db.set("session_countdown_s", 0)
        scr = cs.make(self.app, "conditioning", plan=cnd.to_items(self.app.db, blocks))
        self.app.push(scr)
        self.app._tick(0.5)
        self.app._on_draw()
        return scr

    def test_sizes_colours_and_plurals(self):
        from perennia.gfx import theme
        from perennia.ui import conditioning_session as cs
        scr = self.start([t41.gym_block(self.app.db, ("Flex",), reps=1)])
        sizes = {scr.ex_set.font_size, scr.ex_reps.font_size, scr.ex_clock.font_size}
        self.assertEqual(len(sizes), 1)                                  # todos iguais
        self.assertLess(sizes.pop(), scr.ex_name.font_size)              # e menores que o nome
        self.assertEqual(len({lab.font_size for lab in scr.info}), 1)
        self.assertTrue(all(tuple(lab.color) == tuple(theme.rgba(theme.P.text))
                            for lab in scr.info))                        # a branco (cor do texto)
        self.assertIn("1 repetição", scr.ex_reps.text)
        self.assertNotIn("repetições", scr.ex_reps.text)
        self.assertEqual(cs.amount_text(1, "reps"), "1 repetição")
        self.assertEqual(cs.amount_text(8, "reps"), "8 repetições")
        self.assertEqual(cs.amount_text(3, "reps", rounds=True), "3 rondas")
        self.assertEqual(cs.amount_text(1, "reps", rounds=True), "1 ronda")
        self.assertEqual(cs.amount_text(30, "time"), "30 s")

    def test_narrow_window_keeps_the_buttons_on_top(self):
        from tests import test_round23 as t23
        t23.resize(self.app, 1024, 640)
        scr = self.start([t42.treadmill_block()])
        h = self.app.window.height
        self.assertEqual(scr.list.bar_y, h - 150)                        # em cima, sempre
        b = {i.data: i for i in scr.list.items if i.button and i.data}
        self.assertEqual((b["pause"].label, b["finish"].label), ("", ""))  # só o ícone
        self.assertTrue(b["pause"].icon and b["finish"].icon)
        rects = scr.list._button_rects
        self.assertGreaterEqual(min(r[1] for r in rects), 0)             # nada sai pela esquerda
        vals = [r for r in rects if scr.list.items[r[0]].data == "value"]
        for idx, _x, bw, _y, _h in vals:                                 # os valores, inteiros
            from perennia.ui.widgets import item_button_width
            self.assertAlmostEqual(bw, item_button_width(scr.list.items[idx]))
        # o corpo fica por baixo da linha dos botões
        self.assertLess(max(tl.bg.y + tl.bg.height for tl in scr.tiles if tl.bg.height),
                        h - 150)
        self.assertGreaterEqual(scr.box.y, 60)

    def test_block_notes_in_the_gym_block(self):
        b = t41.gym_block(self.app.db, ("Flex",))
        b["struct"]["blocks"][0]["notes"] = "Peito ao chão"
        scr = self.start([b])
        self.assertIn("Peito ao chão", scr.ex_note.text)

    def _caps(self, scr) -> list[str]:
        return [tl.cap.text for tl in scr.tiles if tl.cap.text]

    def test_gym_tiles_follow_the_gym_layout(self):
        db = self.app.db
        scr = self.start([t41.gym_block(db, ("Flex",))])
        want = [layouts.label("gym", k).upper() for k in layouts.keys(db, "gym") if k]
        self.assertEqual(self._caps(scr), want)
        layouts.save(db, "gym", layouts.split(["exercise", "sets"], "gym"))
        scr2 = self.start([t41.gym_block(db, ("Flex",))])
        self.assertEqual(self._caps(scr2), ["EXERCÍCIO", "SÉRIES FEITAS"])

    def test_running_tiles_follow_the_running_layout(self):
        db = self.app.db
        layouts.save(db, "running", layouts.split(["speed", "lap_time", "hr"], "running"))
        scr = self.start([t42.treadmill_block()])
        self.assertEqual(self._caps(scr), ["VELOCIDADE", "TEMPO DO BLOCO", "FC"])
        # a caixa do aparelho: o título, o valor e o «a seguir» não se tocam
        self.assertGreater(scr.box_title.y - 14, scr.box_main.y + 15)
        self.assertGreater(scr.box_main.y - 15, scr.box_note.y + 8)

    def test_rowing_tiles_follow_the_rowing_layout(self):
        db = self.app.db
        layouts.save(db, "rowing", layouts.split(["spm", "lap_time"], "rowing"))
        scr = self.start([cnd.new_block("rowing", seconds=300)])
        self.assertEqual(self._caps(scr), ["VOGA (SPM)", "TEMPO DO BLOCO"])


if __name__ == "__main__":
    unittest.main()
