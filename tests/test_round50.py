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


class TestEventsAndCalendars(tg.GuiCase):
    def _cond_session(self, day: date) -> str:
        from perennia.core import laps_session as ls
        db = self.app.db
        ls.ensure(db)
        sid = "cond-1"
        db.conn.execute("INSERT INTO strength_sessions(id, name, status, started_at, elapsed_s)"
                        " VALUES (?,?,?,?,?)", (sid, "Conditioning", "completed",
                                                f"{day.isoformat()}T10:00:00Z", 3600))
        ls.save_parts(db, sid, [
            {"sport": "running", "seq": 0, "blocks": 3, "laps": 3, "timer_s": 1500.0,
             "span_s": 1800.0, "start_t_s": 0.0, "distance_km": 5.0, "avg_hr": 150.0,
             "max_hr": 170, "sets": None, "reps": None, "load": 30.0},
            {"sport": "gym", "seq": 1, "blocks": 2, "laps": 4, "timer_s": 900.0,
             "span_s": 900.0, "start_t_s": 1800.0, "distance_km": 0.0, "avg_hr": None,
             "max_hr": None, "sets": 4, "reps": 40, "load": 10.0}])
        return sid

    def test_conditioning_blocks_add_up_in_the_sport_calendar(self):
        day = date.today().replace(day=1)
        sid = self._cond_session(day)
        run = cv.month_data(self.app.db, day.year, day.month, "running")
        e = [x for x in run["by_day"].get(day, []) if x.kind == "cond_part"]
        self.assertEqual(len(e), 1)                       # 3 blocos → uma entrada
        self.assertAlmostEqual(e[0].seconds, 1500.0)
        self.assertAlmostEqual(e[0].distance_m, 5000.0)
        gym = cv.month_data(self.app.db, day.year, day.month, "gym")
        self.assertEqual([x.id for x in gym["by_day"].get(day, [])], [sid])   # uma vez
        allm = cv.month_data(self.app.db, day.year, day.month)
        self.assertFalse(any(x.kind == "cond_part" for x in allm["by_day"].get(day, [])))

    def test_single_event_everywhere(self):
        from perennia.core import coach
        from perennia.core import event_days
        from perennia.ui import app as app_mod
        db = self.app.db
        day = date.today().replace(day=15)
        eid = coach.save_event(db, None, kind="single", name="Meia maratona", day=day,
                               sport="running", answers={"target": "1:45"})
        self.assertEqual(coach.event(db, eid)["sport"], "running")
        adv = coach.plan_event(db, coach.event(db, eid))
        self.assertEqual(adv.sections[0][1], "1:45")
        self.assertIn(day, event_days.between(db, day, day))
        self.assertEqual(event_days.between(db, day, day, "cycling"), {})
        self.press(key.ESCAPE)
        home = self.screen()
        self.assertIsInstance(home, app_mod.HomeScreen)
        home.cal.go(day)
        home.cal.load(db)
        k = next(i for i, r in enumerate(home.cal._rects) if r[4] == day)
        self.assertGreater(home.cal.evt_marks[k][0].width, 0)     # destacado
        # o separador Eventos da corrida e o do Treinador mostram-no
        from perennia.ui.events_screens import single_items
        self.assertTrue(any("Meia maratona" in i.label for i in single_items(self.app,
                                                                               "running")))

    def test_iron_and_games_dates(self):
        from perennia.core import event_days
        from perennia.core import iron
        from perennia.core import pgames as pg
        from perennia.ui.coach_screens import other_event_rows
        db = self.app.db
        cid = iron.create(db, "Serra", "cycling", self.route_id)
        eid = pg.create_event(db, "Inverno", "gym")
        day = date.today()
        event_days.set_date(db, "iron", cid, day)
        event_days.set_date(db, "pgames", eid, day)
        evs = event_days.on(db, day)
        self.assertEqual({e["kind"] for e in evs}, {"iron", "pgames"})
        self.assertEqual([e["kind"] for e in event_days.on(db, day, "gym")], ["pgames"])
        self.assertTrue(any(i.data == ("iron", cid) for i in other_event_rows(self.app)))
        iron.delete(db, cid)
        self.assertIsNone(event_days.get_date(db, "iron", cid))

    def test_the_coach_knows_events_of_every_sport(self):
        from datetime import timedelta
        from perennia.core import agent, coach, event_days
        from perennia.core import pgames as pg
        db = self.app.db
        today = date.today()
        coach.save_event(db, None, kind="single", name="Travessia", day=today + timedelta(5),
                         sport="swimming")
        eid = pg.create_event(db, "Jogos de inverno", "gym")
        event_days.set_date(db, "pgames", eid, today + timedelta(40))
        evs = coach.upcoming_events(db, today)
        self.assertEqual([e["nome"] for e in evs], ["Travessia", "Jogos de inverno"])
        self.assertEqual(evs[0]["dias_ate"], 5)
        adv = coach.suggest_today(db, today)
        self.assertTrue(any(t == "Próximo evento" and "Travessia" in x
                            for t, x in adv.sections))
        ctx = agent.athlete_context(db, today=today)
        self.assertIn("Travessia", str(ctx))

    def test_iron_editor_has_an_optional_date(self):
        from perennia.core import event_days
        from perennia.core import iron
        from perennia.ui.iron_screens import IronEditor
        db = self.app.db
        cid = iron.create(db, "Serra", "cycling", self.route_id)
        ed = IronEditor(self.app, "cycling", iron.get(db, cid))
        self.app.push(ed)
        row = next(i for i in ed.list.items if i.data == "cyc:event_day")
        self.assertEqual(row.value, "sem data")
        ed.date_set("event_day", date.today().isoformat())
        ed.save_day(cid)
        self.assertEqual(event_days.get_date(db, "iron", cid), date.today().isoformat())

    def test_sport_history_uses_the_home_calendar_and_a_popup(self):
        from perennia.ui.calendar_screens import HistoryScreen, MiniCalendar
        from perennia.ui.day_popups import DayPopup
        day = date.today()
        self._cond_session(day)
        hist = HistoryScreen(self.app, "running", lambda: [], "calendar")
        self.app.push(hist)
        self.assertIsInstance(hist.cal, MiniCalendar)
        self.assertEqual(hist.cal.sport, "running")
        self.press(key.ENTER)
        pop = self.screen()
        self.assertIsInstance(pop, DayPopup)                 # uma janela por cima
        self.assertEqual(pop.sport, "running")
        self.assertTrue(any("Conditioning" in i.label for i in pop.list.items))
        self.press(key.ESCAPE)
        self.assertIs(self.screen(), hist)
        self.press(key.PAGEDOWN)
        self.assertNotEqual((hist.cal.year, hist.cal.month), (day.year, day.month))


t49 = sys.modules.get("test_round49") or importlib.import_module("tests.test_round49")


class TestImportedDone(t49.VirtualRide):
    """O «Prescrito e realizado» mostra sempre o realizado de uma atividade importada."""

    def test_samples_come_from_the_fit(self):
        from perennia.core import feedback as fbm
        from perennia.core import garmin_sync as gs
        self.setup_ride()
        gs.import_activities(self.app.db, self.dbs)
        sess = fbm.load_session(self.app.db, "imported", "garmin:555555")
        self.assertTrue(sess.samples)
        self.assertTrue(any(p for _t, p, _r, _h in sess.samples))       # % do FTP
        self.assertTrue(any(h for *_x, h in sess.samples))

    def test_without_a_fit_the_totals_are_written(self):
        from perennia.core import garmin_sync as gs
        from perennia.ui.feedback_screens import FeedbackScreen
        self.setup_ride()
        gs.import_activities(self.app.db, self.dbs)
        self.app.db.conn.execute("UPDATE synced_activities SET fit_file = NULL")
        scr = FeedbackScreen(self.app, "imported", "garmin:555555")
        self.app.push(scr)
        self.assertFalse(scr.sess.samples)
        self.assertTrue(scr.empty.text.startswith("Realizado:"))
        self.assertIn("km", scr.empty.text)


class TestHealthDiaryFilters(tg.GuiCase):
    def test_source_and_group_filters_top_right(self):
        from perennia.core import health
        from perennia.ui import health_screens as hs
        from perennia.ui.pickers import ChoicePopup
        db = self.app.db
        health.seed(db)
        d = hs.DailyLogScreen(self.app, date.today())
        self.app.push(d)
        total = len(d.list.items)
        self.assertFalse(any(i.label == "Mostrar" for i in d.list.items))   # já não é linha
        # os dois botões ficam em cima, à direita, sem passar a margem
        rects = d.filters._rects
        self.assertEqual([r[3] for r in rects], ["source", "group"])
        w, h = self.app.window.width, self.app.window.height
        self.assertLessEqual(rects[-1][0] + rects[-1][2], w - 48 + 1)
        self.assertGreater(rects[0][1], h / 2)
        srcs = d._sources()
        self.assertIn("garmin", srcs)
        self.press(key.F3)
        pop = self.screen()
        self.assertIsInstance(pop, ChoicePopup)
        self.app.pop()
        d._pick_source(srcs.index("garmin") + 1)
        d.enter()
        self.assertLess(len(d.list.items), total)
        self.assertTrue(d.filter_labels()[0].startswith("Fonte: GarminDB"))
        d.on_mouse(rects[1][0] + 5, rects[1][1] + 5)       # um clique no «Grupo ▾»
        self.assertIsInstance(self.screen(), ChoicePopup)


class TestLongevityRecalc(tg.GuiCase):
    def test_stored_index_and_the_button(self):
        from perennia.core import longevity as lg
        from perennia.ui.longevity_screens import LongevityMenu
        db = self.app.db
        db.set(lg.SNAPSHOT_KEY, None)
        self.assertFalse(hasattr(self.app, "_longevity_at_start"))   # abrir a app não recalcula
        menu = LongevityMenu(self.app)
        self.app.push(menu)                              # sem nenhum cálculo: o 1.º, uma vez
        snap = lg.stored(db)
        self.assertIsNotNone(snap)
        btn = next(i for i in menu.list.items if i.data == "recalc")
        self.assertTrue(btn.button)
        self.assertIn("calculado a", menu.chrome.subtitle.text)
        db.set(lg.SNAPSHOT_KEY, dict(snap, at="2000-01-01T09:15:00"))
        btn.action()
        self.assertNotEqual(lg.stored(db)["at"], "2000-01-01T09:15:00")

    def test_a_new_activity_and_an_import_recalculate_once(self):
        from perennia.core import fitness_tests as ft
        from perennia.core import longevity as lg
        db = self.app.db
        lg.recalc(db)
        calls = []
        real = lg.recalc
        lg.recalc = lambda d, *a, **k: calls.append(1) or real(d, *a, **k)
        try:
            t_ = db.conn.execute("SELECT id FROM fitness_tests LIMIT 1").fetchone()
            ft.add_result(db, t_["id"], 42.0)            # uma atividade: recalcula logo
            self.assertEqual(len(calls), 1)
            calls.clear()
            with lg.batch(db, always=False):             # uma importação: só no fim
                ft.add_result(db, t_["id"], 43.0)
                ft.add_result(db, t_["id"], 44.0)
                self.assertEqual(calls, [])
            self.assertEqual(len(calls), 1)
        finally:
            lg.recalc = real
        self.assertTrue(lg.is_current(db))

    def test_viewing_never_recalculates_but_warns(self):
        from perennia.core import longevity as lg
        db = self.app.db
        lg.recalc(db)
        at = lg.stored(db)["at"]
        db.set(lg.SNAPSHOT_KEY, dict(lg.stored(db), at="2000-01-01T09:15:00"))
        db.conn.execute("INSERT INTO test_results(test_id, done_on, value, created_at)"
                        " SELECT id, '2026-12-01', 1, '' FROM fitness_tests LIMIT 1")
        self.assertTrue(lg.has_new_data(db))             # por outro caminho: só avisa
        lg.current(db)
        self.assertEqual(lg.stored(db)["at"], "2000-01-01T09:15:00")   # não recalculou
        self.assertTrue(at)

    def test_settings_recalculate_ad_hoc(self):
        from perennia.core import longevity as lg
        from perennia.ui.app import SettingsScreen
        db = self.app.db
        lg.recalc(db)
        db.set(lg.SNAPSHOT_KEY, dict(lg.stored(db), at="2000-01-01T09:15:00"))
        scr = SettingsScreen(self.app)
        self.app.push(scr)
        scr.set_tab(1)                                    # Geral
        row = next(i for i in scr.list.items if i.data == "longevity_recalc")
        self.assertIn("01/01 09:15", row.value)
        row.action()
        self.assertNotEqual(lg.stored(db)["at"], "2000-01-01T09:15:00")

    def test_a_sync_recalculates_once_at_the_end(self):
        from perennia.core import longevity as lg
        from perennia.core import garmin_sync as gs
        db = self.app.db
        calls = []
        real = lg.recalc
        lg.recalc = lambda d, *a, **k: calls.append(1) or real(d, *a, **k)
        try:
            gs.import_activities(db, self.tmp)           # sem dados novos: não recalcula
            self.assertEqual(calls, [])
        finally:
            lg.recalc = real


class TestGarminConfigAndDiagnostics(tg.GuiCase):
    def test_config_editor_fields_and_save(self):
        import json as _json
        from perennia.core import garmin_config as gcf
        from perennia.core import garmin_sync as gs
        from perennia.ui.garmin_config_screens import GarminConfigScreen
        path = gs.config_path(self.app.db)
        if path.exists():
            path.unlink()
        scr = GarminConfigScreen(self.app)
        self.app.push(scr)
        f = gcf.BY_KEY["data.download_all_activities"]
        self.assertEqual(gcf.get(scr.cfg, f), 1000)              # o limite de origem
        row = next(i for i in scr.list.items if i.data == "num:" + f.key)
        self.assertIn("1000", row.detail)                         # a descrição explica-o
        self.assertFalse(any("password" in str(i.data) for i in scr.list.items))
        self.list_select(scr, "num:" + f.key)
        self.press(key.RIGHT)
        self.assertEqual(gcf.get(scr.cfg, f), 1100)
        scr.num_set(f.key, 999999)
        self.assertEqual(gcf.get(scr.cfg, f), f.hi)               # nos limites
        self.assertTrue(scr.has_unsaved())
        scr.cfg["credentials"]["password"] = "x"                  # nunca se grava
        scr.on_save()
        saved = _json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(saved["data"]["download_all_activities"], f.hi)
        self.assertEqual(saved["credentials"]["password"], "")
        self.assertFalse(scr.has_unsaved())
        d = gcf.BY_KEY["data.sleep_start_date"]
        scr.date_set(d.key, "2024-02-03")
        self.assertEqual(scr.cfg["data"]["sleep_start_date"], "02/03/2024")

    def list_select(self, scr, data):
        scr.list.index = next(k for k, i in enumerate(scr.list.items) if i.data == data)

    def test_day_chart_diagnostics(self):
        import sqlite3
        from perennia.core import garmin_sync as gs
        from perennia.core import intraday as ida
        from perennia.ui.day_chart import DayChartScreen, DayDiagnosticScreen
        db = self.app.db
        folder = gs.db_dir(db)
        folder.mkdir(parents=True, exist_ok=True)
        # um GarminDB 3: o sono na garmin.db (sem sleep.db)
        con = sqlite3.connect(folder / "garmin.db")
        con.execute("CREATE TABLE sleep_events (timestamp TEXT, event TEXT, duration TEXT)")
        con.execute("CREATE TABLE stress (timestamp TEXT, stress INTEGER)")
        day = date.today()
        con.execute("INSERT INTO sleep_events VALUES (?, 'deep_sleep', '01:00:00')",
                    (f"{day.isoformat()} 02:00:00.000000",))
        con.commit()
        con.close()
        rep = ida.import_garmindb(db, folder, stats=["sleep", "monitoring"])
        self.assertEqual(rep.get(ida.SLEEP), 1)                   # lido da garmin.db
        log = db.get(ida.LOG_KEY)
        self.assertEqual(log["kinds"]["sleep"]["file"], "garmin.db")
        self.assertIn("não tem linhas", log["kinds"]["stress"]["why"])
        self.assertIn("não estava escolhido", log["kinds"]["hrv"]["why"])
        diag = ida.diagnose(db, day)
        self.assertEqual(diag[0]["kind"], "general")
        self.assertTrue(next(x for x in diag if x["kind"] == "sleep")["ok"])
        chart = DayChartScreen(self.app, day)
        self.app.push(chart)
        btn = next(i for i in chart.list.items if i.data == "diagnose")
        btn.action()
        scr = self.screen()
        self.assertIsInstance(scr, DayDiagnosticScreen)
        self.assertTrue(any("Sono" in i.label for i in scr.list.items))
        scr.save()
        from perennia.core import folders
        self.assertTrue((folders.out_dir("sync") / f"diagnostico_dia_{day.isoformat()}.txt")
                        .exists())


class TestHoverValues(t49.VirtualRide):
    """Os valores do instante debaixo do rato, nos gráficos da sessão."""

    def _open(self):
        from perennia.core import garmin_sync as gs
        self.setup_ride()
        gs.import_activities(self.app.db, self.dbs)

    def test_infographics_chart(self):
        from perennia.ui.session_analysis import SessionAnalysis
        self._open()
        scr = SessionAnalysis(self.app, "imported", "garmin:555555",
                              tab=SessionAnalysis.VIEWS.index("infographics"))
        self.app.push(scr)
        scr.sub = 0
        scr.enter()
        c = scr.chart
        self.assertTrue(c.points)
        self.app._on_mouse_motion(c.x + c.width / 2, c.y + c.height / 2)
        self.assertIsNotNone(c.selected)
        tip = c._tip.text
        self.assertIn("W", tip)
        self.assertIn("bpm", tip)
        self.assertLessEqual(c._tip_bg.width, c.width + 1)       # dentro do gráfico
        self.app._on_mouse_motion(1, 1)                           # fora: desaparece
        self.assertIsNone(c.selected)

    def test_prescribed_and_done_chart(self):
        from perennia.ui.feedback_screens import FeedbackScreen
        self._open()
        scr = FeedbackScreen(self.app, "imported", "garmin:555555")
        self.app.push(scr)
        x, y, w, h = scr.chart_rect
        self.app._on_mouse_motion(x + w * 0.4, y + h / 2)
        self.assertIn("W", scr.hv_lab.text)
        self.assertIn("FC", scr.hv_lab.text)
        self.assertGreater(scr.hv_bg.opacity, 0)
        self.assertLessEqual(scr.hv_bg.x + scr.hv_bg.width, x + w + 1)
        self.app._on_mouse_motion(x - 50, y - 50)
        self.assertEqual(scr.hv_lab.text, "")


if __name__ == "__main__":
    unittest.main()
