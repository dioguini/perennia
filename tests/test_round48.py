"""Ronda 48: o sono e a HRV do GarminDB 4 (sleep.db, hrv.db) e o gráfico do dia (as séries com
hora: fases do sono, stress, FC, HRV)."""
import shutil
import sqlite3
import tempfile
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path

from tests import test_gui as tg  # noqa: F401  (instala o pyglet de mentira)
from pyglet.window import key

from perennia.core import garmin_sync as gs
from perennia.core import health, importers, intraday as ida, options
from perennia.core.db import Database


def _garmin4(folder: Path, day: str) -> Path:
    """Umas bases como as do GarminDB 4: garmin.db sem sono nem HRV, sleep.db e hrv.db à parte,
    e as séries com hora (stress, FC, fases do sono, HRV)."""
    folder.mkdir(parents=True, exist_ok=True)
    prev = (date.fromisoformat(day) - timedelta(days=1)).isoformat()
    g = sqlite3.connect(folder / "garmin.db")
    g.executescript(f"""
    CREATE TABLE daily_summary (day DATETIME PRIMARY KEY, steps INT, stress_avg INT,
      bb_charged INT, bb_max INT, bb_min INT, moderate_activity_time TIME,
      vigorous_activity_time TIME);
    CREATE TABLE stress (timestamp DATETIME PRIMARY KEY, stress INT NOT NULL);
    INSERT INTO daily_summary VALUES ('{day} 00:00:00.000000', 9000, 30, 55, 90, 15,
      '00:00:00.000000', '00:00:00.000000');
    INSERT INTO stress VALUES ('{day} 10:00:00.000000', 40);
    INSERT INTO stress VALUES ('{day} 10:03:00.000000', -1);
    INSERT INTO stress VALUES ('{day} 14:00:00.000000', 80);
    INSERT INTO stress VALUES ('{day} 03:00:00.000000', 10);
    """)
    g.commit()
    g.close()
    s = sqlite3.connect(folder / "sleep.db")
    s.executescript(f"""
    CREATE TABLE sleep (day DATETIME PRIMARY KEY, start DATETIME, end DATETIME,
      total_sleep TIME, deep_sleep TIME, light_sleep TIME, rem_sleep TIME, awake TIME,
      avg_spo2 FLOAT, avg_rr FLOAT, avg_stress FLOAT, score INT, qualifier TEXT);
    CREATE TABLE sleep_events (timestamp DATETIME PRIMARY KEY, event TEXT,
      duration TIME NOT NULL);
    INSERT INTO sleep VALUES ('{day} 00:00:00.000000', '{prev} 23:00:00', '{day} 07:00:00',
      '07:30:00.000000', '01:15:00.000000', '04:00:00.000000', '01:45:00.000000',
      '00:30:00.000000', 95, 14, 12, 84, 'good');
    INSERT INTO sleep_events VALUES ('{prev} 23:00:00.000000', 'light_sleep', '02:00:00.000000');
    INSERT INTO sleep_events VALUES ('{day} 01:00:00.000000', 'deep_sleep', '01:30:00.000000');
    INSERT INTO sleep_events VALUES ('{day} 02:30:00.000000', 'rem_sleep', '00:45:00.000000');
    INSERT INTO sleep_events VALUES ('{day} 03:15:00.000000', 'awake', '00:10:00.000000');
    INSERT INTO sleep_events VALUES ('{day} 03:25:00.000000', 'unmeasurable',
      '00:05:00.000000');
    """)
    s.commit()
    s.close()
    h = sqlite3.connect(folder / "hrv.db")
    h.executescript(f"""
    CREATE TABLE hrv_status_summary (day DATETIME PRIMARY KEY, weekly_average FLOAT,
      last_night FLOAT, last_night_average FLOAT, baseline_high FLOAT, baseline_low FLOAT,
      baseline_balanced_high FLOAT, baseline_balanced_low FLOAT, hrv_status TEXT,
      reading_count INT);
    CREATE TABLE hrv_value (timestamp DATETIME PRIMARY KEY, hrv_value INT);
    INSERT INTO hrv_status_summary VALUES ('{day} 00:00:00.000000', 58, 61, 60, 70, 50, 66, 52,
      'balanced', 80);
    INSERT INTO hrv_value VALUES ('{day} 02:00:00.000000', 62);
    INSERT INTO hrv_value VALUES ('{day} 02:05:00.000000', 58);
    """)
    h.commit()
    h.close()
    m = sqlite3.connect(folder / "garmin_monitoring.db")
    m.executescript(f"""
    CREATE TABLE monitoring_hr (timestamp DATETIME PRIMARY KEY, heart_rate INT NOT NULL);
    INSERT INTO monitoring_hr VALUES ('{day} 04:00:00.000000', 48);
    INSERT INTO monitoring_hr VALUES ('{day} 12:00:00.000000', 95);
    INSERT INTO monitoring_hr VALUES ('{day} 12:01:00.000000', 0);
    """)
    m.commit()
    m.close()
    return folder


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.db = Database(self.tmp / "v.db")
        self.day = (date.today() - timedelta(days=2)).isoformat()
        self.folder = _garmin4(self.tmp / "DBs", self.day)

    def tearDown(self):
        self.db.close()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def val(self, day, key_):
        m = health.metric_by_key(self.db, key_)
        return health.values_for(self.db, day).get(m["id"], {}).get("value") if m else None


class TestGarminDB4Daily(Base):
    def test_sleep_and_hrv_come_from_their_own_databases(self):
        rep = importers.import_garmindb(self.db, self.folder)
        self.assertIn("sleep", rep["tables"])
        self.assertIn("hrv", rep["tables"])
        self.assertEqual(self.val(self.day, "sleep_hours"), 7.5)
        self.assertEqual(self.val(self.day, "g_sleep_deep"), 1.25)
        self.assertEqual(self.val(self.day, "g_sleep_score"), 84)
        self.assertEqual(self.val(self.day, "g_hrv"), 60)
        self.assertEqual(self.val(self.day, "g_hrv_week"), 58)
        self.assertEqual(self.val(self.day, "g_hrv_status"), "balanced")
        self.assertEqual(self.val(self.day, "g_bb_max"), 90)

    def test_only_the_chosen_data(self):
        rep = importers.import_garmindb(self.db, self.folder, tables=("daily_summary",))
        self.assertEqual(rep["tables"], ["daily_summary"])
        self.assertIsNone(self.val(self.day, "sleep_hours"))


class TestIntraday(Base):
    def test_import_series_skips_bad_values_and_does_not_duplicate(self):
        rep = ida.import_garmindb(self.db, self.folder)
        self.assertEqual(rep, {"sleep": 4, "stress": 3, "hr": 2, "hrv": 2})
        again = ida.import_garmindb(self.db, self.folder)
        self.assertEqual(again, rep)
        n = self.db.conn.execute("SELECT COUNT(*) FROM intraday").fetchone()[0]
        self.assertEqual(n, 11)
        # só os dados escolhidos
        self.db.conn.execute("DELETE FROM intraday")
        rep = ida.import_garmindb(self.db, self.folder, stats=["sleep"])
        self.assertEqual(list(rep), ["sleep"])

    def test_keep_only_the_last_days(self):
        self.db.set("garmin_intraday_days", 30)
        ida.ensure(self.db)
        self.db.conn.execute("INSERT INTO intraday(kind, ts, value) VALUES ('hr', "
                             "'2000-01-01 10:00:00', 60)")
        ida.import_garmindb(self.db, self.folder)
        old = self.db.conn.execute("SELECT COUNT(*) FROM intraday WHERE ts < '2001'").fetchone()
        self.assertEqual(old[0], 0)

    def test_window_and_day_data(self):
        ida.import_garmindb(self.db, self.folder)
        d = date.fromisoformat(self.day)
        start, end = ida.window(self.db, d)
        self.assertEqual(start, datetime(d.year, d.month, d.day))
        data = ida.day_data(self.db, d)
        # a fase leve começou às 23 h da véspera: entra cortada à meia-noite
        self.assertEqual(data["sleep"][0], (0.0, 60.0, "light"))
        stages = [s for _a, _b, s in data["sleep"]]
        self.assertEqual(stages, ["light", "deep", "rem", "awake"])
        tot = ida.sleep_totals(data["sleep"])
        self.assertEqual(tot["deep"], 90)
        self.assertEqual([v for _m, v in data["stress"]], [10, 40, 80])
        # das 18 h da véspera às 18 h: a noite inteira
        self.db.set("day_chart_start_h", 18)
        start, end = ida.window(self.db, d)
        self.assertEqual(start, datetime(d.year, d.month, d.day) - timedelta(hours=6))
        data = ida.day_data(self.db, d)
        self.assertEqual(data["sleep"][0], (300.0, 420.0, "light"))
        self.assertEqual([v for _m, v in data["stress"]], [10, 40, 80])
        self.db.set("day_chart_start_h", 6)
        start, _ = ida.window(self.db, d)
        self.assertEqual(start.hour, 6)
        self.assertEqual(start.date(), d)

    def test_buckets_and_stage_names(self):
        self.assertEqual(ida.buckets([(0, 10), (1, 20), (1439, 5)], 2), [15.0, 5.0])
        self.assertEqual(ida.stage_of("SleepActivityLevel.deep_sleep"), "deep")
        self.assertIsNone(ida.stage_of("unmeasurable"))

    def test_sync_brings_the_series_unless_turned_off(self):
        o = gs.Options(period="all")
        rep = gs.sync_into_perennia(self.db, o, self.folder)
        self.assertEqual(rep["intraday"]["hr"], 2)
        self.assertEqual(self.val(self.day, "sleep_hours"), 7.5)
        self.db.conn.execute("DELETE FROM intraday")
        self.db.set("garmin_intraday", False)
        rep = gs.sync_into_perennia(self.db, o, self.folder)
        self.assertNotIn("intraday", rep)
        self.assertFalse(ida.has_any(self.db))

    def test_options_are_enumerated(self):
        for k in ("garmin_intraday", "garmin_intraday_days", "day_chart_start_h",
                  "day_stress_low", "day_stress_mid", "day_stress_high"):
            self.assertEqual(options.BY_KEY[k].group, "daychart")

    def test_backup_component_holds_the_series(self):
        from perennia.core import backup
        comp = next(c for c in backup.COMPONENTS if c.key == "saude")
        self.assertIn("intraday", comp.tables)
        self.assertIn("intraday", backup.ENSURE_MODULES)


class TestDayChartScreen(tg.GuiCase):
    def setUp(self):
        super().setUp()
        self.day = date.today() - timedelta(days=1)
        self.folder = _garmin4(Path(tempfile.mkdtemp()) / "DBs", self.day.isoformat())
        importers.import_garmindb(self.app.db, self.folder)
        ida.import_garmindb(self.app.db, self.folder)

    def tearDown(self):
        shutil.rmtree(self.folder.parent, ignore_errors=True)
        super().tearDown()

    def test_from_the_calendar_day(self):
        from perennia.ui.day_chart import DayChartScreen
        from perennia.ui.day_popups import DayPopup
        self.app.push(DayPopup(self.app, self.day))
        self.screen().list.select_data("day_chart")
        self.app._on_key_press(key.ENTER, 0)
        scr = self.screen()
        self.assertIsInstance(scr, DayChartScreen)
        self.app._on_draw()
        labels = {i.label: i for i in scr.list.items}
        self.assertIn("máx 90 · mín 15", labels["Body Battery"].value)
        self.assertIn("profundo 1 h 30", labels["Sono"].detail)
        self.assertEqual(labels["FC"].value, "48–95 bpm")
        self.assertEqual(labels["HRV"].value, "60 ms")
        self.assertEqual(labels["Stress"].value, "43")
        visible = [r for r in scr.chart.segs if r.opacity]
        self.assertEqual(len(visible), 4)
        self.assertEqual(scr.chart.empty.text, "")
        # ←/→ mudam de dia; amanhã não
        self.app._on_key_press(key.RIGHT, 0)
        self.assertEqual(scr.day, date.today())
        nxt = next(i for i in scr.list.items if "seguinte" in i.label)
        self.assertFalse(nxt.enabled)
        self.app._on_key_press(key.RIGHT, 0)
        self.assertEqual(scr.day, date.today())
        self.app._on_draw()
        self.assertIn("Sem séries", scr.chart.empty.text)
        self.app._on_key_press(key.LEFT, 0)
        self.assertEqual(scr.day, self.day)

    def test_from_the_health_log(self):
        from perennia.ui.day_chart import DayChartScreen
        from perennia.ui.health_screens import DailyLogScreen
        self.app.push(DailyLogScreen(self.app, self.day))
        self.pick("Gráfico do dia")
        self.assertIsInstance(self.screen(), DayChartScreen)
        self.assertEqual(self.screen().day, self.day)
        self.app._on_draw()

    def test_future_day_has_no_chart_row(self):
        from perennia.ui.day_popups import DayPopup
        self.app.push(DayPopup(self.app, date.today() + timedelta(days=3)))
        self.assertNotIn("day_chart", [i.data for i in self.screen().list.items])


if __name__ == "__main__":
    unittest.main()
