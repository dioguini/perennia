"""Ronda 50: ordem dos cartões, data de nascimento, cores dos desportos, testes como sessão,
rotas fixas, percursos «GPX - MANUAL CONVERTED», calendários, eventos Únicos, longevidade,
GarminDB (configuração e diagnóstico) e valores ao passar o rato."""
from __future__ import annotations

import importlib
import sys
import unittest
from datetime import date

from tests import pyglet_stub  # noqa: F401

from perennia.core import calendar_view as cv
from perennia.core import gpx_convert as gc
from perennia.core import manual_routes as mr
from perennia.core.db import Athlete

tg = sys.modules.get("test_gui") or importlib.import_module("tests.test_gui")
key = tg.key


class TestHomeOrder(tg.GuiCase):
    def test_default_order_and_reorder_with_dropdowns(self):
        from perennia.ui import app as app_mod
        from perennia.ui.home_settings import TileOrderScreen
        self.press(key.ESCAPE)
        home = self.screen()
        self.assertEqual(home.order[:6], ("gym", "rowing", "swimming", "running", "cycling",
                                          "routes"))
        self.assertEqual(home.BIG, 6)
        scr = TileOrderScreen(self.app)
        self.app.push(scr)
        places = [i for i in scr.list.items if isinstance(i.data, tuple)]
        self.assertEqual(len(places), 12)
        self.assertTrue(all(i.dropdown is not None for i in places))
        scr.put(0, "stats")                       # as Estatísticas para o primeiro lugar
        order = app_mod.HomeScreen.tile_order(self.app.db)
        self.assertEqual(order[0], "stats")
        self.assertEqual(order[11], "gym")        # trocou com o que lá estava
        self.app.pop()
        home.enter()
        self.assertEqual(home.tiles[0].title_text, "Estatísticas gerais")
        scr.reset()
        self.assertEqual(app_mod.HomeScreen.tile_order(self.app.db),
                         app_mod.HomeScreen.DEFAULT_ORDER)

    def test_tiles_per_row_option(self):
        self.press(key.ESCAPE)
        home = self.screen()
        self.app.db.set("home_tiles_per_row", 4)
        home.enter()
        self.assertEqual(home.BIG, 4)
        self.assertEqual(home.tile_rows(), 3)
        self.assertEqual(home.tiles[0].bg.y, home.tiles[3].bg.y)
        self.assertGreater(home.tiles[3].bg.y, home.tiles[4].bg.y)
        for tl in home.tiles:                      # os cartões ficam por cima do calendário
            self.assertGreater(tl.bg.y, home.streak_title.y)

    def test_garbage_order_falls_back(self):
        from perennia.ui import app as app_mod
        self.app.db.set("home_tile_order", ["nada", "coach", "coach"])
        order = app_mod.HomeScreen.tile_order(self.app.db)
        self.assertEqual(order[0], "coach")
        self.assertEqual(len(order), 12)
        self.assertEqual(len(set(order)), 12)


class TestBirthDate(unittest.TestCase):
    def test_age_from_the_date(self):
        today = date.today()
        a = Athlete(birth_date=f"{today.year - 40:04d}-{today.month:02d}-{today.day:02d}")
        self.assertEqual(a.age, 40)
        later = date(today.year - 40, 12, 31) if (today.month, today.day) != (12, 31) else None
        if later is not None:
            self.assertEqual(Athlete(birth_date=later.isoformat()).age, 39)
        self.assertEqual(Athlete(birth_year=today.year - 30).age, 30)


class TestBirthDateGui(tg.GuiCase):
    def test_settings_row_opens_the_date_picker_and_saves(self):
        from perennia.ui import app as app_mod
        from perennia.ui.pickers import DatePickerPopup
        self.app.reset_to_menu()
        self.pick("Definições")
        st = self.screen()
        self.assertIsInstance(st, app_mod.SettingsScreen)
        st.list.select_data("age")
        self.assertIn("Data de nascimento", st.list.selected.label)
        self.press(key.ENTER)
        dp = self.screen()
        self.assertIsInstance(dp, DatePickerPopup)
        dp.go(date(1985, 3, 15))
        dp._choose()
        self.assertIs(self.screen(), st)
        self.assertIn("15/03/1985", st.list.selected.value)
        st.save()
        ath = self.app.db.athlete()
        self.assertEqual((ath.birth_date, ath.birth_year), ("1985-03-15", 1985))


class TestSportColours(tg.GuiCase):
    def test_colours_screen_changes_calendar_and_chart(self):
        from perennia.ui.home_settings import SportColorsScreen
        from perennia.ui.sport_screens import GeneralStatsScreen
        scr = SportColorsScreen(self.app)
        self.app.push(scr)
        rows = [i for i in scr.list.items if isinstance(i.data, tuple)]
        self.assertEqual(len(rows), len(cv.COLOR_SPORTS))
        scr.put("running", "orange")
        self.assertEqual(cv.sport_color("running"), cv.PALETTE["orange"][0])
        self.assertEqual(GeneralStatsScreen.sport_rgb("running"), cv.PALETTE["orange"][0])
        self.assertEqual(GeneralStatsScreen.sport_rgb("strength"), cv.sport_color("gym"))
        scr.reset()
        self.assertEqual(cv.sport_color("running"), cv.PALETTE["red"][0])


class TestManualRoute(tg.GuiCase):
    def test_convert_makes_a_route_not_a_workout(self):
        db = self.app.db
        n_wk = len(db.workouts())
        p = gc.Params(sport="cycling", formula="linear", ftp_w=250)
        rid = mr.create(db, self.route_id, p)
        self.assertIsNotNone(rid)
        self.assertEqual(len(db.workouts()), n_wk)
        row = db.route(rid)
        self.assertEqual(row["kind"], mr.KIND)
        self.assertIn(mr.LABEL, row["name"])
        self.assertIn(rid, [r["id"] for r in db.routes()])     # escolhe-se numa sessão
        conv = mr.get(db, rid)
        self.assertEqual(conv["sport"], "cycling")
        self.assertTrue(conv["sections"])
        cur, nxt, left = mr.at(conv, 0.0)
        self.assertIs(cur, conv["sections"][0])
        self.assertIn("nível", mr.setting_text("cycling", cur))
        self.assertIn(mr.LABEL, mr.line(db, conv, 10.0))
        db.delete_route(rid)                                   # o registo vai com a rota
        self.assertIsNone(mr.get(db, rid))

    def test_running_session_shows_the_setting(self):
        from perennia.ui.endurance_screens import EnduranceSession
        p = gc.Params(sport="running", formula="direct", speed_mode="free")
        rid = mr.create(self.app.db, self.route_id, p)
        s = EnduranceSession(self.app, "running", route_id=rid)
        self.assertIsNotNone(s.manual)
        self.assertIn(mr.LABEL, s.route_line())
        # uma conversão para o rolo não serve à corrida (aí é o declive)
        rid2 = mr.create(self.app.db, self.route_id, gc.Params(sport="cycling"))
        self.assertIsNone(EnduranceSession(self.app, "running", route_id=rid2).manual)


class TestLockedRoutes(tg.GuiCase):
    def test_start_from_a_route_locks_it(self):
        from perennia.ui import gpx_screens as gs
        from perennia.ui.session_setup import SessionSetup
        gs.start_free(self.app, "cycling", self.route_id)
        s = self.screen()
        self.assertIsInstance(s, SessionSetup)
        self.assertTrue(s.locked_route)
        data = [i.data for i in s.list.items]
        self.assertIn("route_locked", data)
        self.assertNotIn("route_pc", data)

    def test_segment_route_is_fixed_once_created(self):
        from perennia.ui.segment_screens import SegmentEditor
        ed = SegmentEditor(self.app, None, route_id=self.route_id)
        self.app.push(ed)
        self.assertIn("route_locked", [i.data for i in ed.list.items])
        ed.cycle("route", 1)
        self.assertEqual(ed.v["route"], self.route_id)
        free = SegmentEditor(self.app, None)
        self.assertFalse(free.route_locked)


class TestFitnessTestSession(tg.GuiCase):
    def test_start_button_bottom_right_and_session_layout(self):
        from perennia.core import fitness_tests as ft
        from perennia.ui import health_screens as hs
        ft.seed(self.app.db)
        tid = next(x["id"] for x in ft.tests(self.app.db, "running")
                   if not x["protocol"])
        self.app.push(hs.TestDetail(self.app, tid))
        det = self.screen()
        btns = [i for i in det.list.items if i.button]
        self.assertEqual(btns[-1].label, "Começar o teste")
        self.assertTrue(btns[-1].primary)
        self.press(key.ENTER)                              # Enter: começa
        run = self.screen()
        self.assertIsInstance(run, hs.TestRunScreen)
        self.assertTrue(run.running)
        self.assertEqual([i.label for i in run.list.items][-1], "Terminar")
        self.app._tick(1.0)
        self.assertTrue(run.big.text)
        self.assertTrue(run.name.text)
        self.press(key.SPACE)                              # pausa
        self.assertFalse(run.running)
        self.pick("Terminar")
        self.assertTrue(run.finished)
        self.assertIn("Resultado", [i.label for i in run.list.items])


if __name__ == "__main__":
    unittest.main()
