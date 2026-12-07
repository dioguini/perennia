"""Ronda 44: a corrida e o remo sem o aviso ao começar, o botão Volta na sessão livre sem volta
automática, o declive na corrida manual, o ecrã da Conditioning com a disposição de cada desporto
(quadrados, estado, voltas, gráfico ao vivo, zonas), as legendas dos gráficos que não se
encavalitam, e as rampas no .fit em degraus curtos e planos (e de volta a rampas ao importar)."""
from __future__ import annotations

import importlib
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tests import pyglet_stub  # noqa: E402

pyglet_stub.install()

from perennia.core import conditioning as cnd  # noqa: E402
from perennia.core import options  # noqa: E402
from perennia.core import screen_layout as sl  # noqa: E402
from perennia.core import workout_export as wx  # noqa: E402
from perennia.core import workout_files as wf  # noqa: E402
from perennia.core.workouts import Step, Workout  # noqa: E402

tg = sys.modules.get("test_gui") or importlib.import_module("tests.test_gui")
t42 = sys.modules.get("test_round42") or importlib.import_module("tests.test_round42")


def _labels(scr) -> list[str]:
    return [i.data for i in scr.list.items if i.button]


# ================================================================ corrida e remo

class TestRunningSession(tg.GuiCase):
    def start(self, **kw):
        from perennia.ui.endurance_screens import EnduranceSession
        self.app.db.set("session_countdown_s", 0)
        scr = EnduranceSession(self.app, "running", **kw)
        self.app.push(scr)
        self.app._tick(0.5)
        from pyglet.window import key
        if not scr.engine.started:
            scr.on_key(key.SPACE, 0)                      # Espaço começa
        for _ in range(4):
            self.app._tick(0.5)
        return scr

    def test_no_go_toast_when_starting(self):
        scr = self.start()
        self.assertTrue(scr.engine.started)
        self.assertNotIn("contar", scr.toast.lower())
        self.assertNotIn("go!", scr.toast.lower())

    def test_lap_button_in_a_free_session_without_autolap(self):
        scr = self.start()
        self.assertIn("lap", _labels(scr))
        btn = next(i for i in scr.list.items if i.data == "lap")
        n = len(scr.engine.laps)
        for _ in range(4):
            self.app._tick(0.5)
        btn.action()
        self.assertEqual(len(scr.engine.laps), n + 1)

    def test_no_lap_button_with_autolap(self):
        scr = self.start(autolap={"mode": "distance", "value": 1000})
        self.assertNotIn("lap", _labels(scr))

    def test_incline_metric_shows_the_chosen_value(self):
        scr = self.start()
        scr._incline_step(1)
        scr._incline_step(1)
        v = scr.metric_value("incline")
        self.assertNotEqual(v, "—")
        self.assertIn(f"{scr.engine.incline_pct:.1f}", v)

    def test_every_running_metric_is_known(self):
        from perennia.core import layouts
        scr = self.start()
        handled = [k for k in layouts.ENDURANCE_METRICS
                   if k not in ("lengths", "step_left", "target")]
        for k in handled:                       # nenhuma métrica fica sempre «—» por esquecimento
            self.assertIsInstance(scr.metric_value(k), str)
        self.assertNotEqual(scr.metric_value("incline"), "—")


class TestRowingSession(tg.GuiCase):
    def test_no_rowing_toast_and_a_lap_button(self):
        from perennia.ui import rowing_screens as rs
        self.app.db.set("session_countdown_s", 0)
        scr = rs.RowingSessionScreen(self.app)
        self.app.push(scr)
        for _ in range(4):
            self.app._tick(0.5)
        self.assertNotIn("remar", (scr.toast or "").lower())
        self.assertIn("lap", _labels(scr))


# ================================================================ Conditioning

class TestConditioningArrangement(tg.GuiCase):
    def start(self, blocks):
        from perennia.ui import conditioning_session as cs
        self.app.db.set("session_countdown_s", 0)
        scr = cs.make(self.app, "conditioning", plan=cnd.to_items(self.app.db, blocks))
        self.app.push(scr)
        for _ in range(6):
            self.app._tick(0.5)
        self.app._on_draw()
        return scr

    def with_chart(self, sport):
        pan = sl.load(self.app.db, sport)
        pan["laps"] = (17, 0, 7, 8)
        pan["chart"] = (17, 8, 7, 8)
        sl.save(self.app.db, sport, pan)

    def test_running_block_uses_the_running_arrangement_and_live_chart(self):
        self.with_chart("running")
        scr = self.start([t42.treadmill_block()])
        arr = scr._arr_cur
        self.assertIsNotNone(arr)
        self.assertEqual(arr.ARR_SPORT, "running")
        self.assertIsNotNone(arr.arr_rect("chart"))
        x, y, w, h = arr.arr_rect("chart")
        self.assertGreater(arr.live_chart.x, x)              # o gráfico no sítio da disposição
        self.assertLess(arr.live_chart.x + arr.live_chart.width, x + w + 1)
        self.assertGreater(arr.live.total, 0)                 # está a juntar amostras
        lx, ly, lw, lh = arr.arr_rect("laps")
        self.assertEqual(scr.laps_panel.geometry[0], lx)      # as voltas também

    def test_rowing_block_and_back_to_cycling(self):
        self.with_chart("rowing")
        scr = self.start([cnd.new_block("rowing", seconds=300),
                          cnd.new_block("cycling", seconds=300)])
        self.assertEqual(scr._arr_cur.ARR_SPORT, "rowing")
        scr.session.toggle()                                  # o ciclismo: sem disposição
        self.app._tick(0.5)
        self.assertIsNone(scr._arr_cur)

    def test_tiles_sit_inside_the_metrics_panel(self):
        scr = self.start([t42.treadmill_block()])
        mx, my, mw, mh = scr._arr_cur.arr_rect("metrics")
        for tl in scr.tiles:
            if tl.bg.height:
                self.assertGreaterEqual(tl.bg.x, mx - 1)
                self.assertLessEqual(tl.bg.x + tl.bg.width, mx + mw + 1)

    def test_rowing_tiles_follow_the_layout_with_pages(self):
        from perennia.core import layouts
        db = self.app.db
        keys = list(layouts.ROW_DEFAULT)
        layouts.save(db, "rowing", layouts.split(keys, "rowing"))
        scr = self.start([cnd.new_block("rowing", seconds=300)])
        sizes = layouts.page_sizes("rowing", len(keys))
        caps = [tl.cap.text for tl in scr.tiles if tl.cap.text]
        self.assertEqual(len(caps), sizes[0])
        from pyglet.window import key
        scr.on_key(key.V, 0)
        caps2 = [tl.cap.text for tl in scr.tiles if tl.cap.text]
        self.assertNotEqual(caps, caps2)                      # V: a página seguinte


# ================================================================ gráficos

class TestChartLabels(unittest.TestCase):
    def test_narrow_chart_thins_the_axis_labels(self):
        from perennia.ui.widgets import Chart, text_px
        c = Chart(0, 0, 260, 100)
        labels = [f"0:{i:02d}" for i in range(40)]
        step = c._label_step(40, labels)
        shown = -(-40 // step)
        self.assertLessEqual(shown * (text_px("0:00", 9) + 12), 260 + text_px("0:00", 9) + 12)
        wide = Chart(0, 0, 2000, 100)
        self.assertLess(wide._label_step(40, labels), step)


# ================================================================ .fit e rampas

class TestFitRamps(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.wk = Workout("Rampas", [
            Step("ramp", 600, "pct_ftp", 50, 75),
            Step("steady", 300, "pct_ftp", 90, 90),
            Step("steady", 30, "pct_ftp", 120, 120), Step("steady", 30, "pct_ftp", 50, 50),
            Step("steady", 30, "pct_ftp", 120, 120), Step("steady", 30, "pct_ftp", 50, 50),
            Step("ramp", 300, "pct_ftp", 90, 50)], "")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_ramps_go_as_short_flat_steps(self):
        steps = wx.fit_steps(self.wk, 250)
        ramp = [s for s in steps if s["name"].startswith("Rampa")]
        self.assertTrue(all(s["seconds"] <= 30 for s in ramp))
        mids = [(s["low"] + s["high"]) / 2 for s in ramp[:25]]
        self.assertEqual(mids, sorted(mids))                   # sobe sempre
        self.assertEqual(sum(s["seconds"] for s in steps), self.wk.total_seconds)

    def test_step_cap_makes_the_steps_longer(self):
        short = wx.ramp_step_s(self.wk, 250, 15, 250)
        capped = wx.ramp_step_s(self.wk, 250, 15, 30)
        self.assertEqual(short, 15)
        self.assertGreater(capped, short)
        self.assertLessEqual(len(wx.fit_steps(self.wk, 250, 15, 30)), 30)

    def test_round_trip_rebuilds_the_ramps(self):
        path = wx.export(self.wk, "fit", self.tmp, 250)
        loaded = wf.read(path, "cycling", 250)
        ramps = [s for s in loaded.steps if s.ramp]
        self.assertEqual(len(ramps), 2)
        self.assertAlmostEqual(ramps[0].lo, 50, delta=1.5)
        self.assertAlmostEqual(ramps[0].hi, 75, delta=1.5)
        self.assertAlmostEqual(ramps[1].lo, 90, delta=1.5)
        self.assertAlmostEqual(ramps[1].hi, 50, delta=1.5)
        # os intervalos 30/30 não viram rampa
        self.assertEqual(sum(1 for s in loaded.steps if s.dur == 30 and not s.ramp), 4)

    def test_send_to_device_folder(self):
        dev = self.tmp / "Garmin" / "NewFiles"
        with self.assertRaises(FileNotFoundError):
            wx.send_to_device(self.wk, dev, 250)
        dev.mkdir(parents=True)
        p = wx.send_to_device(self.wk, dev, 250)
        self.assertEqual(p.parent, dev)
        self.assertEqual(p.suffix, ".fit")

    def test_new_options_exist(self):
        keys = {o.key for o in options.OPTIONS}
        self.assertTrue({"fit_ramp_step_s", "fit_max_steps", "device_workouts_dir"} <= keys)


class TestExportScreenDevice(tg.GuiCase):
    def test_device_item_only_when_the_folder_is_set(self):
        from perennia.ui.sport_screens import ExportScreen
        db = self.app.db
        wid = next(iter(r["id"] for r in db.conn.execute("SELECT id FROM workouts LIMIT 1")),
                   None)
        if wid is None:
            self.skipTest("sem treinos")
        scr = ExportScreen(self.app, wid)
        self.app.push(scr)
        self.assertNotIn("device", [i.data for i in scr.list.items])
        tmp = Path(tempfile.mkdtemp())
        try:
            db.set("device_workouts_dir", str(tmp))
            scr.enter()
            item = next(i for i in scr.list.items if i.data == "device")
            item.action()
            self.assertEqual(len(list(tmp.glob("*.fit"))), 1)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
