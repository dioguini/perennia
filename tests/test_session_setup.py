"""A janela «preparar a sessão» (ciclismo, corrida, remo), a ficha do treino
com «Configurar sessão de treino», o Challenge e os Testes em janela, o
aviso do Strava sem internet e os níveis do rolo nas Definições."""
from __future__ import annotations

import importlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tests import pyglet_stub  # noqa: E402

pyglet_stub.install()

from pyglet.window import key  # noqa: E402

from perennia.core import fitness_tests as ft  # noqa: E402
from perennia.core import rowing as rw  # noqa: E402
from perennia.core import workout_meta as wm  # noqa: E402
from perennia.io import rower as rio  # noqa: E402

tg = sys.modules.get("test_gui") or importlib.import_module("tests.test_gui")
from perennia.ui import app as app_mod  # noqa: E402
from perennia.ui import brief as br  # noqa: E402
from perennia.ui import endurance_screens as es  # noqa: E402
from perennia.ui import session_setup as ss  # noqa: E402


class FakeStrava:
    """Um Strava «ligado» cujo pedido falha (sem internet) ou responde."""

    def __init__(self, fail: bool):
        self.fail = fail
        self.connected = True

    def explore(self, box):
        if self.fail:
            raise OSError("Network is unreachable")
        return []

    def segment(self, sid):
        return {}


class TestStartChoice(tg.GuiCase):
    def test_session_asks_free_or_load_workout(self):
        self.pick("Sessão de treino")
        pop = self.screen()
        self.assertIsInstance(pop, ss.SessionModePopup)
        labels = [i.label for i in pop.list.items]
        self.assertEqual(labels, ["Livre", "Carregar treino", "Do computador", "Challenge",
                                  "Pista", "Testes", "Cancelar"])      # Pista: ronda 43
        self.assertGreaterEqual(pop.popup.w, 900)               # a janela é maior
        self.pick("Carregar treino")                            # a lista abre na mesma janela
        self.assertIs(self.screen(), pop)
        self.assertEqual(pop.level, "workouts")
        self.assertGreater(len(pop.list.items), 3)
        self.press(key.ESCAPE)                                  # Esc volta aos modos
        self.assertIs(self.screen(), pop)
        self.assertIsNone(pop.level)
        self.pick("Livre")
        self.assertIsInstance(self.screen(), ss.SessionSetup)

    def test_free_cycling_needs_a_route(self):
        self.app.db.delete_route(self.route_id)
        self.pick("Sessão de treino")
        self.pick("Livre")
        setup = self.screen()
        self.assertIsInstance(setup, ss.SessionSetup)
        self.assertIsNone(setup.route_id)
        start = next(i for i in setup.list.items if i.label == "Começar")
        self.assertFalse(start.enabled)
        # os .gpx carregam-se só no menu Rotas: aqui escolhe-se uma das que há
        self.assertNotIn("Carregar um .gpx novo", [i.label for i in setup.list.items])
        rid = self.app.db.insert_route("Outra", self.points, [])
        self.pick("Rota (.gpx)")
        picker = self.screen()
        self.assertIsInstance(picker, ss.RoutePickerPopup)
        self.assertNotIn("+ Carregar um .gpx novo", [i.label for i in picker.list.items])
        self.pick("Outra")
        self.assertIs(self.screen(), setup)
        self.assertEqual(setup.route_id, rid)
        start = next(i for i in setup.list.items if i.label == "Começar")
        self.assertTrue(start.enabled)

    def test_free_cycling_starts_on_the_route(self):
        self.pick("Sessão de treino")
        self.pick("Livre")
        setup = self.screen()
        self.assertEqual(setup.route_id, self.route_id)        # a primeira rota
        self.select("Rota (.gpx)")
        self.press(key.ENTER)                                  # abre a lista das rotas
        self.assertIsInstance(self.screen(), ss.RoutePickerPopup)
        self.press(key.ESCAPE)                                 # e não muda nada
        self.assertIs(self.screen(), setup)
        self.assertEqual(setup.route_id, self.route_id)
        self.pick("Começar")
        ride = self.screen()
        self.assertIsInstance(ride, app_mod.RideScreen)
        self.assertEqual(ride.route_id, self.route_id)

    def test_devices_row_opens_pairing(self):
        self.pick("Sessão de treino")
        self.pick("Livre")
        self.pick("Aparelhos")
        self.assertIsInstance(self.screen(), app_mod.DeviceScreen)


class TestStravaOffline(tg.GuiCase):
    def _setup(self, fail: bool) -> ss.SessionSetup:
        self.pick("Sessão de treino")
        self.pick("Livre")
        setup = self.screen()
        setup.strava_client = lambda: FakeStrava(fail)
        setup.enter()
        return setup

    def _fetch(self, setup) -> None:
        self.pick("Segmentos do Strava")
        self.assertIsNotNone(setup.job)
        setup.job.thread.join(5)
        setup.update(0.1)

    def test_offline_warns_and_lets_you_go_on(self):
        setup = self._setup(fail=True)
        self._fetch(setup)
        warn = self.screen()
        self.assertIsInstance(warn, app_mod.ConfirmScreen)
        self.assertIn("Strava", warn.title_text)
        self.assertEqual([i.label for i in warn.list.items],
                         ["Cancelar a sessão", "Prosseguir sem Strava"])
        self.pick("Prosseguir sem Strava")
        self.assertIs(self.screen(), setup)
        self.assertTrue(setup.strava_skipped)
        self.pick("Começar")                                   # e a sessão começa na mesma
        self.assertIsInstance(self.screen(), app_mod.RideScreen)

    def test_offline_cancel_closes_the_setup(self):
        setup = self._setup(fail=True)
        self._fetch(setup)
        self.pick("Cancelar a sessão")
        self.assertIsInstance(self.screen(), app_mod.MainMenu)
        self.assertNotIn(setup, self.app.stack)

    def test_online_fetch_has_no_warning(self):
        setup = self._setup(fail=False)
        self._fetch(setup)
        self.assertIs(self.screen(), setup)
        self.assertFalse(setup.strava_skipped)


class TestWorkoutBriefAndSetup(tg.GuiCase):
    def test_brief_has_bottom_right_actions_and_enter_sets_up(self):
        self.pick("Lista de treinos")
        self.pick("VO2máx 5×4")
        brief = self.screen()
        self.assertIsInstance(brief, br.CyclingBrief)
        buttons = [i for i in brief.list.items if i.button]
        self.assertEqual(len(buttons), len(brief.list.items))   # só botões, em baixo
        self.assertEqual(buttons[-1].label, "Configurar sessão de treino")
        self.assertTrue(buttons[-1].primary)
        self.press(key.ENTER)                                   # a principal já está escolhida
        setup = self.screen()
        self.assertIsInstance(setup, ss.SessionSetup)
        self.assertEqual(setup.kind, "workout")
        self.assertIsNone(setup.route_id)                       # rota opcional

    def test_manual_workout_has_no_erg_row(self):
        wid = self.app.db.workouts()[0]["id"]
        wm.save(self.app.db, "cycling", wid, "manual", "level", [])
        setup = ss.SessionSetup(self.app, "cycling", kind="workout", workout_id=wid)
        self.app.push(setup)
        labels = [i.label for i in setup.list.items]
        self.assertNotIn("Modo ERG", labels)
        self.assertIn("Tipo do treino", labels)
        self.assertFalse(setup.erg)


class TestChallengeAndTestsPopups(tg.GuiCase):
    def test_game_popup_has_how_to_play_and_no_erg(self):
        self.pick_mode("Challenge")
        self.pick("Desafio adaptativo")
        setup = self.screen()
        self.assertIsInstance(setup, ss.GameSetup)
        self.assertTrue(setup.MODAL)
        self.assertTrue(setup.chrome.subtitle.text.startswith("Como se joga"))
        labels = [i.label for i in setup.list.items]
        self.assertNotIn("Modo ERG", labels)
        for want in ("Duração", "Rota (.gpx)", "Segmentos do Strava",
                     "Auto lap"):
            self.assertIn(want, labels)

    def test_cycling_test_has_configure_button_and_no_log_result(self):
        self.pick_mode("Testes")
        self.pick("5 minutos")
        det = self.screen()
        labels = [i.label for i in det.list.items]
        self.assertNotIn("Registar um resultado", labels)
        buttons = [i.label for i in det.list.items if i.button]
        self.assertEqual(buttons, ["Editar o teste", "Configurar sessão"])
        # Enter numa linha sem ação configura a sessão
        det._configure()
        self.assertIsInstance(self.screen(), ss.SessionSetup)
        self.assertEqual(self.screen().kind, "ftp_test")

    def test_adding_a_test_is_a_bottom_right_button(self):
        self.pick_mode("Testes")
        menu = self.screen()
        add = [i for i in menu.list.items if i.button and "Adicionar teste" in i.label]
        self.assertTrue(add)


class TestRunningAndRowing(tg.GuiCase):
    def test_running_with_a_gpx_shows_the_incline(self):
        self.press(key.ESCAPE)
        self.pick("Corrida")
        self.pick("Sessão de treino")
        self.pick("Livre")
        setup = self.screen()
        self.select("Rota (.gpx)")
        self.press(key.RIGHT)
        self.assertEqual(setup.route_id, self.route_id)
        self.pick("Começar")
        ses = self.screen()
        self.assertIsInstance(ses, es.EnduranceSession)
        self.press(key.SPACE)
        for _ in range(20):
            self.app._tick(0.5)
        self.assertIn("Serra de Teste", ses.route_line())
        self.assertIn("põe", ses.route_line())
        self.assertIn("Rota", ses.plan.text)

    def test_manual_rowing_workout_only_shows_the_resistance(self):
        rower = rio.SimulatedRower()
        self.app.set_rower(rower)
        wid = rw.workouts(self.app.db)[0]["id"]
        wm.save(self.app.db, "rowing", wid, "manual", "power", [])
        eng = rw.RowEngine(self.app.db, self.app.db.athlete(), rower, workout_id=wid,
                           out_dir=Path(self.tmp) / "row")
        self.assertFalse(eng.erg)
        rower.commands.clear()
        eng._apply_step()
        self.assertFalse([c for c in rower.commands if c[0] == "resistance"])


class TestTrainerLevelsSetting(tg.GuiCase):
    def _non_erg(self, sport_i: int = 0):
        self.pick("Definições")
        scr = self.screen()
        scr.tab_named("Desportos")
        scr.set_sport(sport_i)
        scr.set_section(2)
        return scr

    def test_levels_are_set_in_sessions_tab(self):
        scr = self._non_erg()
        self.select("Níveis de resistência do rolo")
        self.press(key.RIGHT)
        self.assertTrue(scr.dirty)
        self.save()
        self.assertEqual(wm.levels(self.app.db)["n"], 11)
        self.assertEqual(wm.device_limits(self.app.db)["trainer_levels"], 11)

    def test_treadmill_and_rower_limits(self):
        scr = self._non_erg(2)                                  # corrida
        self.select("Velocidade máxima da passadeira")
        self.press(key.LEFT, key.LEFT)                          # 20 → 19 km/h
        scr.set_sport(1)                                        # remo
        self.select("Níveis de resistência do remo")
        self.press(key.LEFT, key.LEFT, key.LEFT, key.LEFT, key.LEFT)   # 10 → 5
        self.save()
        lim = wm.device_limits(self.app.db)
        self.assertEqual((lim["treadmill_max_kmh"], lim["rower_levels"]), (19.0, 5))

    def test_back_to_the_same_value_is_not_a_change(self):
        scr = self._non_erg()
        self.select("Níveis de resistência do rolo")
        self.press(key.RIGHT, key.LEFT)
        self.assertFalse(scr.dirty)


class TestRoutePickerPopup(tg.GuiCase):
    def test_route_row_opens_the_route_list(self):
        self.pick("Lista de treinos")
        self.pick("VO2máx 5×4")
        self.pick("Configurar sessão")
        setup = self.screen()
        self.assertIsNone(setup.route_id)
        self.pick("Rota (.gpx)")                       # Enter abre a lista
        picker = self.screen()
        self.assertIsInstance(picker, ss.RoutePickerPopup)
        self.assertTrue(picker.MODAL)
        labels = [i.label for i in picker.list.items]
        self.assertIn("Sem rota", labels)              # num treino a rota é opcional
        self.assertIn("Serra de Teste", labels)
        self.assertNotIn("+ Carregar um .gpx novo", labels)   # só no menu Rotas
        self.pick("Serra de Teste")
        self.assertIs(self.screen(), setup)
        self.assertEqual(setup.route_id, self.route_id)

    def test_free_session_list_has_no_no_route(self):
        self.pick("Sessão de treino")
        self.pick("Livre")
        self.pick("Rota (.gpx)")
        labels = [i.label for i in self.screen().list.items]
        self.assertNotIn("Sem rota", labels)

    def test_running_uses_the_same_list(self):
        self.press(key.ESCAPE)
        self.pick("Corrida")
        self.pick("Sessão de treino")
        self.pick("Livre")
        self.pick("Rota (.gpx)")
        self.assertIsInstance(self.screen(), ss.RoutePickerPopup)


class TestStructuredLaps(tg.GuiCase):
    def test_workout_has_no_autolap_option(self):
        self.pick("Lista de treinos")
        self.pick("VO2máx 5×4")
        self.pick("Configurar sessão")
        setup = self.screen()
        labels = [i.label for i in setup.list.items]
        self.assertNotIn("Auto lap", labels)
        laps = next(i for i in setup.list.items if i.label == "Voltas")
        self.assertFalse(laps.enabled)
        self.assertEqual(setup.autolap_cfg()["mode"], "off")

    def test_free_session_keeps_autolap(self):
        self.pick("Sessão de treino")
        self.pick("Livre")
        self.assertIn("Auto lap", [i.label for i in self.screen().list.items])

    def test_cycling_workout_laps_at_each_block(self):
        self.pick("Lista de treinos")
        self.pick("VO2máx 5×4")
        self.pick("Configurar sessão")
        self.pick("Começar")
        ride = self.screen()
        ride.preparing = False
        first = ride.engine.workout.workout.steps[0].duration_s
        for _ in range(int((first + 30) / 0.5)):
            self.app.hub.tick(0.5)
            ride.update(0.5)
        triggers = [lp.trigger for lp in ride.engine.laps]
        self.assertIn("workout_step", triggers)


class TestStartCountdown(tg.GuiCase):
    def setUp(self):
        super().setUp()
        self.app.db.set("session_countdown_s", 15)

    def _free_run(self):
        self.press(key.ESCAPE)
        self.pick("Corrida")
        self.pick("Sessão de treino")
        self.pick("Livre")
        self.pick("Começar")
        return self.screen()

    def test_running_waits_15_s_then_starts_by_itself(self):
        ses = self._free_run()
        self.assertTrue(ses.counting)
        for _ in range(28):                            # 14 s
            self.app._tick(0.5)
        self.assertFalse(ses.engine.started)
        self.app._on_draw()
        self.assertEqual(ses.start_cd.text(), "1")
        for _ in range(4):
            self.app._tick(0.5)
        self.assertFalse(ses.counting)
        self.assertTrue(ses.engine.started)

    def test_space_starts_at_once_without_the_countdown(self):
        ses = self._free_run()
        self.assertTrue(ses.counting)
        self.app._tick(1.0)
        self.press(key.SPACE)                          # «Começar sem contagem»
        self.assertFalse(ses.counting)
        self.app._tick(0.5)
        self.assertTrue(ses.engine.started)

    def test_start_now_shortcut_can_be_changed(self):
        self.app.db.set("keymap", {"start_now": ["B", []]})
        ses = self._free_run()
        self.app._tick(1.0)
        self.press(key.SPACE)                          # a antiga já não faz nada
        self.assertTrue(ses.counting)
        self.press(key.B)
        self.assertFalse(ses.counting)

    def test_escape_during_the_countdown_cancels(self):
        ses = self._free_run()
        self.app._tick(1.0)
        self.press(key.ESCAPE)
        self.assertNotIn(ses, self.app.stack)

    def test_cycling_counts_after_the_route_is_ready(self):
        self.open_routes()
        self.pick("Serra de Teste")
        self.pick("Começar")
        self.pick("Começar")
        ride = self.screen()
        self.assertTrue(ride.preparing)
        self.assertFalse(ride.counting)                # primeiro prepara a rota
        ride.world.build_all()
        ride.preparing = False
        self.assertTrue(ride.counting)
        t0 = ride.engine._t
        for _ in range(20):
            self.app._tick(0.5)
        self.assertEqual(ride.engine._t, t0)           # a sessão ainda não andou
        for _ in range(12):
            self.app._tick(0.5)
        self.assertFalse(ride.counting)

    def test_rowing_and_gym_count_too(self):
        self.app.set_rower(rio.SimulatedRower())
        self.press(key.ESCAPE)
        self.pick("Remo")
        self.pick("Sessão de treino")
        self.pick("Livre")
        self.pick("Começar")
        self.assertTrue(self.screen().counting)


if __name__ == "__main__":
    import unittest
    unittest.main()
