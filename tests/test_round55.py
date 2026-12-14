"""Ronda 55: sugestões de limiares (FTP, LTHR, FC máxima, FTP do remo, ritmo de limiar, CSS)
a partir dos testes de aptidão e das atividades do último mês, com aviso para mudar."""
from __future__ import annotations

import importlib
import shutil
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from tests import pyglet_stub  # noqa: F401

from perennia.core import backup, endurance, options, rowing
from perennia.core import fitness_tests as ft
from perennia.core import thresholds as th
from perennia.core.db import Database
from perennia.core.i18n import PT, set_language

tg = sys.modules.get("test_gui") or importlib.import_module("tests.test_gui")


def _day(n: int) -> str:
    return (date.today() - timedelta(days=n)).isoformat()


def add_ride(db, rid: str, days_ago: int, power: int, hr: int, secs: int = 1500,
             max_hr: int | None = None) -> None:
    db.conn.execute("INSERT INTO rides(id, status, started_at, name, ftp_at_ride_w,"
                    " weight_at_ride_kg, max_hr) VALUES (?,'completed',?,?,250,72,?)",
                    (rid, _day(days_ago) + "T10:00:00", f"Volta {rid}", max_hr))
    db.conn.executemany("INSERT INTO ride_samples(ride_id, t_s, dist_m, power_w, hr_bpm)"
                        " VALUES (?,?,?,?,?)",
                        [(rid, t, t * 8.0, power, hr) for t in range(secs)])
    db.conn.commit()


def result(db, sport: str, name: str, value: float, days_ago: int = 3, **kw) -> int:
    t_ = next(t for t in ft.tests(db, sport) if t["name"] == name)
    return ft.add_result(db, t_["id"], value, done_on=_day(days_ago), **kw)


class Base(unittest.TestCase):
    def setUp(self):
        set_language(PT)
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.db = Database(self.tmp / "perennia.db")
        self.addCleanup(self.db.close)
        ft.seed(self.db)
        endurance.ensure(self.db)
        rowing.ensure(self.db)
        rowing.link_tests(self.db)
        a = self.db.athlete()
        a.ftp_w, a.lthr, a.max_hr = 250, 165, 185
        self.db.save_athlete(a)

    def sugg(self) -> dict:
        th.refresh(self.db)
        return {s["key"]: s for s in th.suggestions(self.db)}


class TestFormulas(unittest.TestCase):
    def test_riegel_and_css(self):
        # 5 km em 20 min → ritmo de 1 hora mais lento do que os 4:00/km do teste
        p = th.riegel_pace(5000, 1200, 1.06)
        self.assertTrue(240 < p < 270, p)
        self.assertAlmostEqual(th.riegel_pace(10000, 3600, 1.06), 360.0, places=3)
        self.assertIsNone(th.riegel_pace(0, 100, 1.06))
        self.assertEqual(th.css(360, 170), 95.0)
        self.assertIsNone(th.css(170, 360))

    def test_format(self):
        self.assertEqual(th.fmt("ftp", 262.4), "262 W")
        self.assertEqual(th.fmt("run_pace", 255), "4:15 /km")
        self.assertEqual(th.fmt("lthr", None), "—")


class TestActivities(Base):
    def test_ftp_lthr_from_last_month(self):
        add_ride(self.db, "r1", 5, 300, 180, max_hr=192)
        s = self.sugg()
        self.assertEqual(s["ftp"]["value"], 285.0)            # 300 W × 95 %
        self.assertEqual(s["ftp"]["source"], "activities")
        self.assertIn("300 W em 20 min", s["ftp"]["basis_pt"])
        self.assertEqual(s["lthr"]["value"], 171.0)           # 180 × 95 %
        self.assertEqual(s["max_hr"]["value"], 192.0)

    def test_activities_only_raise_and_window(self):
        add_ride(self.db, "r1", 5, 200, 150)                  # 190 W < 250 W: não baixa
        add_ride(self.db, "old", 60, 400, 150)                # fora dos 30 dias
        self.assertNotIn("ftp", self.sugg())
        self.db.set("thr_activity_days", 90)
        self.assertEqual(self.sugg()["ftp"]["value"], 380.0)

    def test_min_change_and_maxhr_cap(self):
        add_ride(self.db, "r1", 5, 266, 150, max_hr=230)      # 252,7 W: < 2 %; 230 bpm: pico
        s = self.sugg()
        self.assertNotIn("ftp", s)
        self.assertNotIn("max_hr", s)
        self.db.set("thr_min_change_pct", 0.5)
        self.assertIn("ftp", self.sugg())

    def test_running_and_rowing_sessions(self):
        self.db.conn.execute(
            "INSERT INTO endurance_sessions(id, sport, status, started_at, moving_s, distance_m)"
            " VALUES ('e1','running','completed',?,2400,10000)", (_day(4) + "T08:00:00",))
        self.db.conn.execute(
            "INSERT INTO row_sessions(id, kind, status, started_at, moving_s, avg_power_w)"
            " VALUES ('w1','free','completed',?,3600,260)", (_day(4) + "T08:00:00",))
        self.db.conn.commit()
        s = self.sugg()
        self.assertLess(s["run_pace"]["value"], 300)          # mais rápido do que os 5:00
        self.assertEqual(s["row_ftp"]["value"], 260.0)        # 1 hora → 100 %


class TestTests(Base):
    def test_ftp_test_can_lower_but_activity_wins(self):
        result(self.db, "cycling", "FTP — 20 minutos", 230)
        s = self.sugg()
        self.assertEqual((s["ftp"]["value"], s["ftp"]["source"]), (230.0, "test"))
        add_ride(self.db, "r1", 2, 280, 150)                  # prova ≥ 266 W
        s = self.sugg()
        self.assertEqual((s["ftp"]["value"], s["ftp"]["source"]), (266.0, "activities"))

    def test_run_swim_row_tests(self):
        result(self.db, "running", "5 km", 1200)
        result(self.db, "swimming", "400 m", 360)
        result(self.db, "swimming", "200 m", 170)
        result(self.db, "rowing", "2000 m", 420)              # 1:45/500 m
        s = self.sugg()
        self.assertEqual(s["run_pace"]["source"], "test")
        self.assertEqual(s["swim_css"]["value"], 95.0)
        watts = rowing.watts_from_pace(105.0)
        self.assertEqual(s["row_ftp"]["value"], float(round(watts * 0.85)))

    def test_old_tests_dont_count(self):
        result(self.db, "running", "5 km", 1200, days_ago=90)
        self.assertNotIn("run_pace", self.sugg())

    def test_rowing_test_is_a_suggestion(self):
        self.assertFalse(options.get(self.db, "thr_row_test_auto"))


class TestFlow(Base):
    def test_accept_dismiss_history_notify(self):
        add_ride(self.db, "r1", 5, 300, 180, max_hr=192)
        self.db.set(th.CAND_SETTING, None)
        items = th.to_notify(self.db, checked_this_run=False)
        self.assertEqual({s["key"] for s in items}, {"ftp", "lthr", "max_hr"})
        th.mark_notified(self.db, items)
        self.assertEqual(th.to_notify(self.db), [])           # avisa uma vez
        s = {x["key"]: x for x in th.suggestions(self.db)}
        th.accept(self.db, s["ftp"])
        self.assertEqual(self.db.athlete().ftp_w, 285)
        self.assertEqual(self.db.ftp_history()[-1]["ftp_w"], 285)
        h = th.history(self.db)
        self.assertEqual((h[0]["key"], h[0]["old_value"], h[0]["new_value"]),
                         ("ftp", 250.0, 285.0))
        th.dismiss(self.db, s["lthr"])
        self.assertEqual({x["key"] for x in th.suggestions(self.db)}, {"max_hr"})
        self.assertEqual(self.db.athlete().lthr, 165)          # ignorar não muda nada
        th.accept(self.db, s["max_hr"])
        self.assertEqual(self.db.athlete().max_hr, 192)

    def test_dirty_after_activity_and_test(self):
        self.db.set(th.DIRTY_SETTING, False)
        result(self.db, "running", "5 km", 1200)
        self.assertTrue(self.db.get(th.DIRTY_SETTING))
        th.refresh(self.db)
        self.assertFalse(self.db.get(th.DIRTY_SETTING))

    def test_notify_off(self):
        add_ride(self.db, "r1", 5, 300, 180)
        self.db.set("thr_notify", False)
        self.assertEqual(th.to_notify(self.db, checked_this_run=False), [])

    def test_backup(self):
        self.assertIn("thresholds", backup.ENSURE_MODULES)
        self.assertIn("threshold_changes", backup.BY_KEY["perfil"].tables)
        for k in ("thr_candidates", "thr_dirty", "thr_checked_at"):
            self.assertIn(k, backup.SKIP_SETTINGS)


class TestUI(tg.GuiCase):
    def test_notice_and_screen(self):
        from perennia.ui.app import ConfirmScreen
        from perennia.ui.threshold_screens import ThresholdScreen
        db = self.app.db
        ft.seed(db)
        add_ride(db, "r1", 5, 300, 180, max_hr=192)
        db.set("thr_notify", True)
        th.mark_dirty(db)
        self.app.push(ThresholdScreen(self.app))   # entra e sai: o aviso vem ao voltar
        self.app.notified = None
        self.app.pop()
        top = self.screen()
        self.assertIsInstance(top, ConfirmScreen)
        self.assertIn("limiares", top.title_text)
        self.pick("Ver e alterar")
        scr = self.screen()
        self.assertIsInstance(scr, ThresholdScreen)
        labels = [i.label for i in scr.list.items]
        self.assertIn("FTP (ciclismo)", labels)
        ftp_row = next(i for i in scr.list.items if i.label == "FTP (ciclismo)" and i.action)
        self.assertEqual(ftp_row.value, "250 W → 285 W")
        ftp_row.action()                                  # aceitar ou ignorar
        self.screen()._pick(0)
        self.assertEqual(db.athlete().ftp_w, 285)
        self.assertIn("Alterações aceites", [i.label for i in self.screen().list.items])
        self.pick("Aceitar todas")
        self.assertEqual(db.athlete().lthr, 171)
        self.assertEqual(th.suggestions(db), [])
        self.app.pop()
        self.assertNotIsInstance(self.screen(), ConfirmScreen)   # já avisado: não repete

    def test_settings_row(self):
        from perennia.ui.app import SettingsScreen
        from perennia.ui.threshold_screens import ThresholdScreen
        db = self.app.db
        add_ride(db, "r1", 5, 300, 180)
        th.refresh(db)
        s = SettingsScreen(self.app)
        self.app.push(s)
        row = next(i for i in s.list.items if i.data == "thr_suggest")
        self.assertIn("por ver", row.value)
        row.action()
        self.assertIsInstance(self.screen(), ThresholdScreen)
        self.pick("Aceitar todas")
        self.app.pop()
        self.assertIs(self.screen(), s)
        self.assertEqual(s.ath.ftp_w, 285)                    # as Definições já o sabem
        self.assertFalse(s.dirty)


if __name__ == "__main__":
    unittest.main()
