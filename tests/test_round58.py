"""Ronda 58: ver um segmento (ou uma rota) como no VeloViewer — o perfil colorido pela
inclinação, o mapa, o 3D e cortar um troço (arrastar no perfil ou as listas Início/Fim), com
os números do troço; os dados do Strava não vão para a IA."""
from __future__ import annotations

import importlib
import sys
import unittest

from tests import pyglet_stub  # noqa: F401

from perennia.core import claude_requests as cr
from perennia.core import options
from perennia.core import segment_view as sv
from perennia.core import segments as seg_mod
from perennia.core.db import now_iso

tg = sys.modules.get("test_gui") or importlib.import_module("tests.test_gui")


def ramp(total=3000, step=20, start=1000, grade=8.0, ele0=100.0):
    """Plano até `start` e depois a subir a `grade` % (em linha reta para leste)."""
    out = []
    for d in range(0, total + 1, step):
        e = ele0 + (grade / 100 * (d - start) if d > start else 0.0)
        out.append(sv.Pt(float(d), float(d), 0.0, e))
    return out


def encode(path):
    """O inverso de `segments.decode_polyline` (Google encoded polyline, 5 casas)."""
    out, plat, plon = [], 0, 0
    for lat, lon in path:
        ilat, ilon = int(round(lat * 1e5)), int(round(lon * 1e5))
        for v in (ilat - plat, ilon - plon):
            v = ~(v << 1) if v < 0 else v << 1
            while v >= 0x20:
                out.append(chr((0x20 | (v & 0x1F)) + 63))
                v >>= 5
            out.append(chr(v + 63))
        plat, plon = ilat, ilon
    return "".join(out)


class CoreTest(unittest.TestCase):
    def test_resample_keeps_the_ends_and_the_step(self):
        s = sv.resample(ramp(), 250, 1250, 10.0)
        self.assertAlmostEqual(s[0].d, 250)
        self.assertAlmostEqual(s[-1].d, 1250)
        self.assertEqual(len(s), 101)
        self.assertAlmostEqual(s[-1].e, 100 + 0.08 * 250, places=6)
        # as pontas fora do percurso ficam presas a ele
        s = sv.resample(ramp(), -500, 99999, 10.0)
        self.assertEqual((s[0].d, s[-1].d), (0.0, 3000.0))
        self.assertEqual(sv.resample(ramp(), 500, 500), [])
        self.assertEqual(sv.resample([], 0, 100), [])

    def test_huge_views_use_a_bigger_step(self):
        self.assertEqual(sv.step_for(1000, 10), 10)
        self.assertGreater(sv.step_for(200_000, 10), 10)
        s = sv.resample(ramp(total=200_000, step=500), 0, 200_000, 10.0)
        self.assertLessEqual(len(s), sv.MAX_SAMPLES + 2)

    def test_smoothing_keeps_a_straight_ramp(self):
        a = sv.resample(ramp(), 1500, 2500, 10.0, smooth_m=0)
        b = sv.resample(ramp(), 1500, 2500, 10.0, smooth_m=100)
        self.assertAlmostEqual(a[50].e, b[50].e, places=6)

    def test_range_stats(self):
        s = sv.resample(ramp(), 0, 3000, 10.0)
        st = sv.range_stats(s, [100, 500, 1000, 5000])
        self.assertAlmostEqual(st.dist_m, 3000)
        self.assertAlmostEqual(st.gain_m, 160, places=4)
        self.assertAlmostEqual(st.loss_m, 0, places=4)
        self.assertAlmostEqual(st.avg_grade, 160 / 3000 * 100, places=4)
        self.assertAlmostEqual(st.max_grade, 8.0, places=4)
        self.assertAlmostEqual(st.windows[100], 8.0, places=4)
        self.assertAlmostEqual(st.windows[1000], 8.0, places=4)
        self.assertIsNone(st.windows[5000])                 # mais comprido do que o troço
        self.assertEqual((st.ele_min, st.ele_max), (100.0, 260.0))
        self.assertAlmostEqual(st.fiets, 160 ** 2 / 30000, places=6)
        self.assertEqual(st.category, "3")                  # 3000 m × 5,3 % = 16 000

    def test_window_max_finds_the_hardest_part(self):
        pts = [sv.Pt(float(d), float(d), 0.0,
                     100 + (0.15 * (d - 1000) if 1000 < d <= 1100 else 15.0 if d > 1100 else 0.0))
               for d in range(0, 2001, 10)]
        s = sv.resample(pts, 0, 2000, 10.0)
        self.assertAlmostEqual(sv.window_max(s, 100), 15.0, places=4)
        self.assertAlmostEqual(sv.window_max(s, 500), 3.0, places=4)
        self.assertIsNone(sv.window_max(s[:3], 100))

    def test_fiets_and_downhills(self):
        self.assertEqual(sv.fiets(-50, 1000, 500), 0.0)
        self.assertEqual(sv.fiets(100, 0, 500), 0.0)
        self.assertAlmostEqual(sv.fiets(1000, 20000, 1500), 5.0 + 0.5)
        down = [sv.Pt(float(d), float(d), 0.0, 500 - d * 0.05) for d in range(0, 2001, 20)]
        st = sv.range_stats(sv.resample(down, 0, 2000))
        self.assertAlmostEqual(st.loss_m, 100, places=4)
        self.assertEqual(st.category, "")
        self.assertEqual(st.fiets, 0.0)

    def test_grade_hist_adds_up_to_the_distance(self):
        s = sv.resample(ramp(), 0, 3000, 10.0)
        hist = sv.grade_hist(s, [-4, 0, 3, 6, 9, 12])
        self.assertEqual(len(hist), 7)
        self.assertAlmostEqual(sum(m for _a, _b, m in hist), 3000, places=4)
        by = {(a, b): m for a, b, m in hist}
        self.assertAlmostEqual(by[(0, 3)], 1000, places=4)
        self.assertAlmostEqual(by[(6, 9)], 2000, places=4)
        self.assertEqual(sv.band_index(-10, [-4, 0, 3]), 0)
        self.assertEqual(sv.band_index(5, [-4, 0, 3]), 3)

    def test_chunks_and_labels(self):
        s = sv.resample(ramp(), 0, 3000, 10.0)
        ch = sv.chunk_grades(s, 1000)
        self.assertEqual([round(g, 3) for _a, _b, g in ch], [0.0, 8.0, 8.0])
        # um resto pequeno junta-se ao último pedaço
        ch = sv.chunk_grades(sv.resample(ramp(), 0, 2100, 10.0), 1000)
        self.assertEqual(len(ch), 2)
        self.assertAlmostEqual(ch[-1][1], 2100)
        self.assertEqual(sv.auto_every(3000, 600, 46), 250)
        self.assertEqual(sv.auto_every(200_000, 600, 46), 20000)
        self.assertEqual(sv.auto_every(0, 600), sv.EVERY_STEPS[-1])

    def test_km_choices(self):
        ch = sv.km_choices(250, 1300, 100)
        self.assertEqual(ch[0], 250)
        self.assertEqual(ch[-1], 1300)
        self.assertIn(300, ch)
        self.assertLessEqual(len(sv.km_choices(0, 1e7, 10, limit=400)), 402)

    def test_option_lists_are_parsed_safely(self):
        from perennia.core.db import Database
        db = Database(":memory:")
        self.addCleanup(db.conn.close)
        self.assertEqual(sv.bands(db), [-4.0, 0.0, 3.0, 6.0, 9.0, 12.0])
        db.set("segview_bands", "12; 3, nada, 3, 999, -1e400")
        self.assertEqual(sv.bands(db), [3.0, 12.0])
        db.set("segview_bands", "lixo")
        self.assertEqual(sv.bands(db), [-4.0, 0.0, 3.0, 6.0, 9.0, 12.0])
        db.set("segview_windows", "1000, 50, 5, x, 200")
        self.assertEqual(sv.windows(db), [50, 200, 1000])
        db.set("segview_windows", "")
        self.assertEqual(sv.windows(db), [100, 500, 1000])

    def test_polyline_in_metres(self):
        path = [(40.0, -7.0), (40.0 + 0.009, -7.0), (40.009, -7.0 + 0.0117)]
        pts = sv.from_polyline(path)
        self.assertEqual(len(pts), 3)
        self.assertAlmostEqual(pts[1].dist_m, 995, delta=10)
        self.assertGreater(pts[2].x_m, 900)
        self.assertIsNone(pts[0].ele_m)
        self.assertEqual(sv.from_polyline([(1.0, 1.0)]), [])

    def test_options_exist(self):
        for k in ("segview_step_m", "segview_smooth_m", "segview_bands", "segview_windows",
                  "segview_exag", "segview_yaw", "segview_pitch", "segview_top",
                  "segview_frame", "segview_pick_m", "segview_label_px", "segview_list_pct",
                  "segview_map_marks"):
            self.assertIn(k, options.BY_KEY)
            self.assertEqual(options.BY_KEY[k].group, "segview")
        # (ronda 58) o grupo dos pedidos ao Claude diz a tecla certa
        self.assertIn("F6", options.GROUPS["claude"][0])


class ViewerGuiTest(tg.GuiCase):
    def setUp(self):
        super().setUp()
        self.total = self.app.db.route(self.route_id)["distance_m"]

    def viewer(self, kind="route", ref=None):
        from perennia.ui.segment_view_screens import SegmentViewer, open_viewer
        open_viewer(self.app, kind, ref if ref is not None else self.route_id)
        scr = self.screen()
        self.assertIsInstance(scr, SegmentViewer)
        self.app._on_draw()
        return scr

    def rows(self, scr):
        return {it.data: it for it in scr.list.items if isinstance(it.data, (str, tuple))}

    def test_opens_from_the_route_and_draws_everything(self):
        from perennia.ui.route_screens import RouteOverview
        self.app.push(RouteOverview(self.app, self.route_id))
        self.screen().enter()
        item = next(i for i in self.screen().list.items if i.data == "viewer")
        item.action()
        scr = self.screen()
        self.app._on_draw()
        self.assertEqual(scr.view.kind, "route")
        self.assertTrue(scr.profile.bars)
        self.assertTrue(scr.map.lines)
        self.assertTrue(scr.relief.cols)
        rows = self.rows(scr)
        for k in ("start", "end", "dist", "gain", "grade", "ele", "fiets", "top", "yaw",
                  "pitch", "exag", "mapfit", "save"):
            self.assertIn(k, rows)
        self.assertAlmostEqual(scr.stats.dist_m, self.total, delta=1)
        self.assertTrue(scr.AGENT)
        self.assertFalse(cr.shows_strava(scr))

    def test_dragging_on_the_profile_cuts_a_section(self):
        scr = self.viewer()
        px, py, pw, ph = scr.profile.plot
        x0, x1 = px + pw * 0.25, px + pw * 0.75
        self.app._on_mouse_press(int(x0), int(py + ph / 2), 1, 0)
        self.app._on_mouse_drag(int(x1), int(py + ph / 2), int(x1 - x0), 0)
        self.app._on_mouse_release(int(x1), int(py + ph / 2))
        self.app._on_draw()
        a, b = scr.sel
        self.assertAlmostEqual(a, self.total * 0.25, delta=self.total * 0.01)
        self.assertAlmostEqual(b, self.total * 0.75, delta=self.total * 0.01)
        self.assertAlmostEqual(scr.stats.dist_m, b - a, delta=1)
        # o troço fica marcado no perfil, no mapa e no 3D; o resto esbatido
        inside = [ln for ln, _h, d0, d1, _c in scr.map.lines if d1 > a and d0 < b]
        outside = [ln for ln, _h, d0, d1, _c in scr.map.lines if d1 <= a or d0 >= b]
        self.assertTrue(inside and outside)
        self.assertTrue(all(ln.opacity == 255 for ln in inside))
        self.assertTrue(all(ln.opacity < 255 for ln in outside))
        dim = [c for c, _t, d0, d1, _col in scr.relief.cols if d1 <= a or d0 >= b]
        self.assertTrue(dim and all(c.opacity < 200 for c in dim))
        self.assertNotEqual(scr.profile.edge[0].x, -99)
        self.assertIn("troço", scr.chrome.subtitle.text)
        # um clique sem arrastar não estraga o troço
        self.app._on_mouse_press(int(px + 5), int(py + 5), 1, 0)
        self.app._on_mouse_release(int(px + 5), int(py + 5))
        self.assertEqual(scr.sel, (a, b))

    def test_start_and_end_lists_zoom_and_show_all(self):
        scr = self.viewer()
        rows = self.rows(scr)
        dd = rows["start"].dropdown
        labels = dd.labels()
        i = labels.index("1.00 km")
        dd.on_pick(i)
        rows = self.rows(scr)
        rows["end"].dropdown.on_pick(rows["end"].dropdown.labels().index("3.00 km"))
        self.assertEqual(scr.sel, (1000.0, 3000.0))
        rows = self.rows(scr)
        rows["zoom"].action()
        self.assertEqual(scr.frame, (1000.0, 3000.0))
        self.app._on_draw()
        self.assertAlmostEqual(scr.profile.fa, 1000.0)
        rows = self.rows(scr)
        self.assertNotIn("zoom", rows)
        rows["all"].action()
        self.assertEqual(scr.frame, (0.0, self.total))
        self.assertEqual(scr.sel, (1000.0, 3000.0))
        rows = self.rows(scr)
        rows["reset"].action()
        self.assertEqual(scr.sel, scr.frame)
        # o fim antes do início: o troço nunca fica ao contrário nem vazio
        rows = self.rows(scr)
        rows["start"].dropdown.on_pick(rows["start"].dropdown.labels().index("4.00 km"))
        rows = self.rows(scr)
        rows["end"].dropdown.on_pick(rows["end"].dropdown.labels().index("2.00 km"))
        a, b = scr.sel
        self.assertLess(a, b)
        self.assertGreaterEqual(b - a, 20)

    def test_3d_rotates_with_the_list_and_the_mouse(self):
        scr = self.viewer()
        before = [(c.x, c.y) for c, *_r in scr.relief.cols[:5]]
        rows = self.rows(scr)
        rows["yaw"].dropdown.on_pick(6)                # 90°
        self.app._on_draw()
        self.assertEqual(scr.yaw, 90.0)
        after = [(c.x, c.y) for c, *_r in scr.relief.cols[:5]]
        self.assertNotEqual(before, after)
        rx, ry, rw, rh = scr.relief.rect
        cx, cy = int(rx + rw / 2), int(ry + rh / 2)
        self.app._on_mouse_press(cx, cy, 1, 0)
        self.app._on_mouse_drag(cx + 50, cy - 20, 50, -20)
        self.app._on_mouse_release(cx + 50, cy - 20)
        self.assertNotEqual(scr.yaw, 90.0)
        self.assertNotEqual(scr.pitch, float(options.get(self.app.db, "segview_pitch")))
        self.assertTrue(10 <= scr.pitch <= 80)
        rows = self.rows(scr)
        rows["exag"].dropdown.on_pick(rows["exag"].dropdown.labels().index("10×"))
        self.app._on_draw()
        self.assertEqual(scr.relief.exag_used, 10.0)
        rows = self.rows(scr)
        rows["top"].dropdown.on_pick(1)                # só o mapa
        self.app._on_draw()
        self.assertFalse(scr.relief.visible)
        self.assertTrue(scr.map.visible)
        self.assertGreater(scr.map.rect[2], scr.profile.rect[2] * 0.9)

    def test_hover_shows_the_point_everywhere(self):
        scr = self.viewer()
        px, py, pw, ph = scr.profile.plot
        self.app._on_mouse_motion(int(px + pw / 2), int(py + ph / 2))
        self.app._on_draw()
        self.assertAlmostEqual(scr._hover_d, self.total / 2, delta=self.total * 0.01)
        self.assertNotEqual(scr.map.dot.x, -99)
        self.assertNotEqual(scr.relief.dot.x, -99)
        self.assertIn("km", scr.tooltip_at(px + pw / 2, py + ph / 2))
        self.app._on_mouse_motion(5, 5)
        self.app._on_draw()
        self.assertEqual(scr.map.dot.x, -99)

    def test_save_the_cut_as_a_perennia_segment(self):
        from perennia.ui.segment_screens import SegmentEditor
        scr = self.viewer()
        scr.set_selection(1200, 2700)
        self.rows(scr)["save"].action()
        ed = self.screen()
        self.assertIsInstance(ed, SegmentEditor)
        self.assertAlmostEqual(ed.v["start_km"], 1.2)
        self.assertAlmostEqual(ed.v["end_km"], 2.7)
        ed.v["name"] = "A rampa"
        self.save()
        segs = seg_mod.perennia_segments(self.app.db, self.route_id)
        self.assertEqual([(s.name, s.start_m, s.end_m) for s in segs],
                         [("A rampa", 1200.0, 2700.0)])

    def test_perennia_segment_and_the_whole_route(self):
        sid = seg_mod.save_perennia(self.app.db, None, self.route_id, "Rampa", 1000, 2500)
        from perennia.ui.segment_screens import SegmentDetail
        self.app.push(SegmentDetail(self.app, "perennia", sid))
        self.screen().enter()
        next(i for i in self.screen().list.items if i.data == "viewer").action()
        scr = self.screen()
        self.app._on_draw()
        self.assertEqual((scr.frame, scr.sel), ((1000.0, 2500.0), (1000.0, 2500.0)))
        rows = self.rows(scr)
        rows["frame"].dropdown.on_pick(1)               # a rota inteira, o segmento marcado
        self.app._on_draw()
        self.assertEqual(scr.frame, (0.0, self.total))
        self.assertEqual(scr.sel, (1000.0, 2500.0))
        self.assertTrue(any(type(s).__name__ == "Rectangle" and s.height == 4
                            for s in scr.profile.shapes))
        rows = self.rows(scr)
        self.assertIn("route", rows)                    # «Abrir a rota»

    def strava_rows(self):
        db = self.app.db
        seg_mod.ensure(db)
        db.conn.execute("INSERT INTO strava_segments(route_id, segment_id, name, start_m, end_m,"
                        " fetched_at) VALUES (?,?,?,?,?,?)",
                        (self.route_id, 777, "KOM da Serra", 1500.0, 3500.0, now_iso()))
        path = [(38.72 + k * 0.0005, -9.139) for k in range(30)]
        db.conn.execute("INSERT INTO strava_library(segment_id, name, polyline) VALUES (?,?,?)",
                        (888, "Só no Strava", encode(path)))
        db.conn.commit()

    def test_strava_views_stay_away_from_the_ai(self):
        self.strava_rows()
        scr = self.viewer("strava", f"{self.route_id}:777")
        self.assertTrue(scr.view.strava)
        self.assertTrue(scr.SHOWS_STRAVA)
        self.assertFalse(scr.AGENT)
        self.assertTrue(cr.shows_strava(scr))
        ctx = scr.agent_context()
        self.assertNotIn("troco", ctx)
        self.assertNotIn("linhas", ctx)
        self.assertEqual(scr.sel, (1500.0, 3500.0))
        self.assertTrue(scr.profile.bars)
        # só o número também chega (procura a ligação a uma rota)
        self.app.pop()
        scr = self.viewer("strava", 777)
        self.assertEqual(scr.view.route_id, self.route_id)

    def test_strava_rows_never_reach_the_agent(self):
        """(Ronda 58) Os segmentos do Strava nas listas («strava:ID»), a biblioteca («lib») e as
        fichas de um segmento do Strava ficam fora do F1/F2 e dos pedidos ao Claude."""
        from perennia.core.agent import is_strava_data
        for d in ("strava", ("strava", "list"), ("lib", 5), ("segment", "strava:777", "r"),
                  "strava:1"):
            self.assertTrue(is_strava_data(d), d)
        for d in (None, "start", ("segment", "perennia:3", "r"), ("climb", 1), 7, ()):
            self.assertFalse(is_strava_data(d), d)
        self.strava_rows()
        seg_mod.save_perennia(self.app.db, None, self.route_id, "Rampa nossa", 100, 900)
        from perennia.ui.route_screens import RouteOverview
        self.app.push(RouteOverview(self.app, self.route_id))
        self.screen().enter()
        text = str(self.screen().agent_context())
        self.assertIn("Rampa nossa", text)
        self.assertNotIn("KOM da Serra", text)
        self.assertTrue(cr.shows_strava(self.screen()))
        from perennia.ui.segment_screens import LibrarySegmentDetail, SegmentDetail
        self.app.push(SegmentDetail(self.app, "strava", 777))
        scr = self.screen()
        scr.enter()
        self.assertFalse(scr.AGENT)
        self.assertTrue(cr.shows_strava(scr))
        self.assertNotIn("KOM da Serra", str(scr.agent_context()))
        self.app.pop()
        self.app.push(SegmentDetail(self.app, "perennia", 1))
        self.assertTrue(self.screen().AGENT)
        self.app.pop()
        self.app.push(LibrarySegmentDetail(self.app, 888))
        self.screen().enter()
        self.assertNotIn("Só no Strava", str(self.screen().agent_context()))
        # um ecrã do Strava com o agente ligado: F1 avisa em vez de abrir o agente
        scr = self.viewer("route")
        scr.SHOWS_STRAVA = True
        msgs = []
        self.app.message = lambda text, *a, **k: msgs.append(text)
        from pyglet.window import key
        n = len(self.app.stack)
        scr.on_key(key.F1, 0)
        self.assertEqual(len(self.app.stack), n)
        self.assertTrue(msgs and "Strava" in msgs[-1])

    def test_library_segment_without_route_shows_the_map(self):
        self.strava_rows()
        from perennia.ui.segment_screens import LibrarySegmentDetail
        self.app.push(LibrarySegmentDetail(self.app, 888))
        self.screen().enter()
        next(i for i in self.screen().list.items if i.data == "viewer").action()
        scr = self.screen()
        self.app._on_draw()
        self.assertEqual(scr.view.note, "no_route")
        self.assertFalse(scr.profile.visible)
        self.assertFalse(scr.relief.visible)
        self.assertTrue(scr.map.lines)
        rows = self.rows(scr)
        self.assertIn("noele", rows)
        self.assertNotIn("yaw", rows)
        self.assertFalse(rows["save"].enabled)          # sem rota não há segmento a criar
        self.assertTrue(cr.shows_strava(scr))
        # clicar onde estaria o perfil não faz nada de mal
        x, y, w, h = scr.area()
        self.app._on_mouse_press(int(x + w / 2), int(y + 10), 1, 0)
        self.app._on_mouse_release(int(x + w / 2), int(y + 10))

    def test_gone_or_empty_segment(self):
        self.assertIsNone(sv.load_view(self.app.db, "perennia", 12345))
        self.assertIsNone(sv.load_view(self.app.db, "library", "x"))
        self.assertIsNone(sv.load_view(self.app.db, "nada", 1))
        from perennia.ui.segment_view_screens import open_viewer
        before = self.screen()
        open_viewer(self.app, "route", "não-existe")
        self.assertIs(self.screen(), before)

    def test_gpx_actions_offer_the_viewer(self):
        from perennia.ui.gpx_screens import GpxActions
        self.app.push(GpxActions(self.app, self.route_id))
        self.screen().enter()
        item = next(i for i in self.screen().list.items if i.data == "viewer")
        item.action()
        self.assertEqual(type(self.screen()).__name__, "SegmentViewer")

    def test_small_window_keeps_the_panels_apart(self):
        self.app.window.set_size(1024, 640)
        self.app._on_resize(1024, 640)
        scr = self.viewer()
        m, r, p = scr.map.rect, scr.relief.rect, scr.profile.rect
        self.assertLessEqual(m[0] + m[2], r[0])                 # lado a lado
        self.assertLessEqual(p[1] + p[3], min(m[1], r[1]))      # o perfil por baixo
        lx = scr.list.x + scr.list.width
        self.assertLess(lx, p[0])                               # a lista à esquerda
        self.assertGreater(p[1], 50)                            # acima dos botões


if __name__ == "__main__":
    unittest.main()
