"""Ronda 45: o ERG Adaptativo do remo (um remo só com níveis — o Domyos 500B — a fazer de ERG,
com tolerância), os Iron Challenges (uma rota .gpx enorme feita por etapas) e os Perennia Games
(eventos com vários desafios de um desporto, repetíveis, com o melhor resultado)."""
from __future__ import annotations

import importlib
import shutil
import sys
import tempfile
import unittest
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tests import pyglet_stub  # noqa: E402

pyglet_stub.install()

from perennia.core import adaptive_erg as ae  # noqa: E402
from perennia.core import iron  # noqa: E402
from perennia.core import options  # noqa: E402
from perennia.core import pgames as pg  # noqa: E402
from perennia.core import rowing as rw  # noqa: E402
from perennia.core import stages as stg  # noqa: E402
from perennia.core import workout_meta as wm  # noqa: E402
from perennia.core.db import Database, new_id, now_iso  # noqa: E402
from perennia.io import rower as rio  # noqa: E402

tg = sys.modules.get("test_gui") or importlib.import_module("tests.test_gui")


def _row(sec: int, power: float, spm: float = 24.0):
    return [(1.0, power, spm)] * sec


# ===================================================================== ERG Adaptativo

class TestAdaptiveErgCore(unittest.TestCase):
    def make(self, **kw):
        base = dict(tolerance_pct=10, window_s=5, hold_s=4, settle_s=10, step=1)
        base.update(kw)
        return ae.AdaptiveErg(100, 1, 10, **base)

    def feed(self, erg, samples):
        out = []
        for dt, w, spm in samples:
            lvl = erg.tick(dt, w, spm)
            if lvl is not None:
                out.append(lvl)
        return out

    def test_inside_the_tolerance_nothing_changes(self):
        e = self.make()
        self.assertEqual(self.feed(e, _row(60, 92) + _row(60, 108)), [])
        self.assertEqual(e.level, 1)
        self.assertEqual(e.state(), "ok")

    def test_below_the_target_goes_up_one_level_after_the_hold(self):
        e = self.make()
        # a média enche ao 5.º segundo; depois, 4 s seguidos fora da tolerância
        changes = self.feed(e, _row(7, 70))
        self.assertEqual(changes, [])
        changes = self.feed(e, _row(1, 70))
        self.assertEqual(changes, [2])
        self.assertEqual(e.level, 2)

    def test_after_a_change_it_waits_the_settle_time(self):
        e = self.make(settle_s=30)
        self.feed(e, _row(8, 70))                   # sobe para 2
        self.assertEqual(e.level, 2)
        # continua abaixo, mas só volta a mudar depois dos 30 s
        changes = self.feed(e, _row(29, 70))
        self.assertEqual(changes, [])
        changes = self.feed(e, _row(5, 70))
        self.assertEqual(changes, [3])

    def test_above_the_target_goes_down(self):
        e = ae.AdaptiveErg(100, 5, 10, tolerance_pct=10, window_s=5, hold_s=4, settle_s=10)
        self.feed(e, _row(9, 140))
        self.assertEqual(e.level, 4)

    def test_wider_tolerance_keeps_the_level(self):
        e = self.make(tolerance_pct=25)
        self.feed(e, _row(60, 80))
        self.assertEqual(e.level, 1)

    def test_stopping_resets_the_average(self):
        e = self.make()
        self.feed(e, _row(7, 70))
        e.tick(1.0, 0, 0)                           # parou de remar
        self.assertIsNone(e.avg_w)
        self.assertEqual(self.feed(e, _row(4, 70)), [])     # a média ainda não encheu

    def test_never_goes_past_the_machine_levels(self):
        e = ae.AdaptiveErg(300, 10, 10, window_s=3, hold_s=1, settle_s=1)
        self.feed(e, _row(30, 50))
        self.assertEqual(e.level, 10)
        e = ae.AdaptiveErg(50, 1, 10, window_s=3, hold_s=1, settle_s=1)
        self.feed(e, _row(30, 300))
        self.assertEqual(e.level, 1)

    def test_a_new_target_restarts_the_hold(self):
        e = self.make()
        self.feed(e, _row(8, 70))
        e.set_target(70)
        self.assertEqual(self.feed(e, _row(5, 70)), [])
        self.assertEqual(e.state(), "ok")

    def test_memory_of_the_level_for_each_target(self):
        db = Database(Path(tempfile.mkdtemp()) / "p.db")
        self.assertEqual(ae.learned_level(db, 100, 3), 3)
        ae.remember(db, 104, 6)
        self.assertEqual(ae.learned_level(db, 100, 1), 6)
        self.assertEqual(ae.learned_level(db, 115, 1), 6)          # o alvo mais perto
        self.assertEqual(ae.learned_level(db, 300, 1), 1)          # longe demais


class TestAdaptiveErgEngine(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.db = Database(self.tmp / "p.db")
        from perennia.core.db import Athlete
        self.db.save_athlete(Athlete(name="A", birth_year=1990, weight_kg=70.0, ftp_w=250))
        self.old = (ae.WINDOW_S, ae.HOLD_S, ae.SETTLE_S)
        ae.WINDOW_S, ae.HOLD_S, ae.SETTLE_S = 4, 3, 6

    def tearDown(self):
        ae.WINDOW_S, ae.HOLD_S, ae.SETTLE_S = self.old
        shutil.rmtree(self.tmp, ignore_errors=True)

    def engine(self, watts: float, **kw):
        r = rio.ScriptedRower(rio.RowerData(strokes=0, spm=24, power_w=int(watts),
                                            resistance=1, source="domyos"))
        e = rw.RowEngine(self.db, self.db.athlete(), r, out_dir=self.tmp, **kw)
        return r, e

    def row(self, r, e, seconds: int) -> None:
        for i in range(seconds * 2):
            r.current = rio.RowerData(strokes=(r.current.strokes or 0) + (1 if i % 5 == 0 else 0),
                                      spm=24, power_w=r.current.power_w,
                                      resistance=r.current.resistance, source="domyos")
            e.update(0.5)

    def test_free_adaptive_session_raises_the_level(self):
        r, e = self.engine(70, adaptive={"target_w": 100, "tolerance_pct": 10})
        self.assertIsNotNone(e.adaptive)
        self.assertIn("ERG Adaptativo", e.title)
        self.row(r, e, 30)
        self.assertGreaterEqual(e.adaptive.level, 2)
        self.assertIn(("resistance", 2), r.commands)
        self.assertTrue(any(k == "adaptive_level" for k, _ in e.events))
        self.assertEqual(ae.learned_level(self.db, 100, 1), e.adaptive.level)

    def test_on_target_the_level_stays(self):
        r, e = self.engine(100, adaptive={"target_w": 100, "tolerance_pct": 10})
        self.row(r, e, 40)
        self.assertEqual(e.adaptive.changes, 0)

    def test_the_next_session_starts_at_the_learned_level(self):
        ae.remember(self.db, 100, 4)
        r, e = self.engine(100, adaptive={"target_w": 100})
        self.row(r, e, 5)                           # começa à segunda remada
        self.assertEqual(e.adaptive.level, 4)
        self.assertIn(("resistance", 4), r.commands)

    def test_workout_with_adaptive_control(self):
        wid = rw.save_workout(self.db, None, "Adaptativo", "", [
            rw.Step("active", "time", 120, "power", 70, 80)])
        wm.save(self.db, "rowing", wid, "erg_adaptive", "power", [{}])
        r, e = self.engine(60, workout_id=wid)
        self.assertIsNotNone(e.adaptive)
        self.row(r, e, 30)
        self.assertGreaterEqual(e.adaptive.level, 2)


class TestAdaptiveErgMeta(unittest.TestCase):
    def test_control_is_known(self):
        self.assertIn("erg_adaptive", wm.CONTROLS)
        self.assertEqual(wm.control_name("erg_adaptive"), "ERG Adaptativo")
        self.assertTrue(wm.control_help("rowing", "erg_adaptive"))

    def test_options_exist_and_bind(self):
        keys = {o.key for o in options.OPTIONS}
        for k in ("row_adaptive_target_w", "row_adaptive_tolerance_pct", "row_adaptive_window_s",
                  "row_adaptive_hold_s", "row_adaptive_settle_s", "row_adaptive_step",
                  "row_adaptive_learn", "iron_default_stages", "iron_default_stage_km",
                  "stage_done_pct", "stage_min_km", "stage_max"):
            self.assertIn(k, keys)
        db = Database(Path(tempfile.mkdtemp()) / "p.db")
        old = ae.TOLERANCE_PCT
        try:
            db.set("row_adaptive_tolerance_pct", 15.0)
            options.apply(db)
            self.assertEqual(ae.TOLERANCE_PCT, 15.0)
        finally:
            ae.TOLERANCE_PCT = old


# ======================================================================== etapas

def _ride(db, route_id, seconds, dist, completed=1):
    db.conn.execute("INSERT INTO rides(id, route_id, status, started_at, moving_s, elapsed_s,"
                    " distance_m, completed_route, ftp_at_ride_w, weight_at_ride_kg)"
                    " VALUES (?,?,?,?,?,?,?,?,?,?)",
                    (new_id(), route_id, "completed", now_iso(), seconds, seconds, dist,
                     completed, 250, 70))
    db.conn.commit()


class TestStages(unittest.TestCase):
    def test_cuts(self):
        self.assertEqual(stg.even_cuts(100_000, 4), [25_000, 50_000, 75_000])
        self.assertEqual(stg.km_cuts(250_000, 100), [100_000, 200_000])
        self.assertEqual(stg.km_cuts(200_500, 100), [100_000])      # o resto curto junta-se
        self.assertEqual(stg.parse_cuts("110, 30;30 900 abc 0", 500_000), [30_000, 110_000])
        self.assertEqual(stg.spans(10_000, [4_000]), [(0.0, 4_000), (4_000, 10_000)])


class TestIronCore(tg.GuiCase):
    def total(self):
        return float(self.app.db.route(self.route_id)["distance_m"])

    def test_create_cut_and_progress(self):
        db = self.app.db
        cid = iron.create(db, "Volta à Serra", "cycling", self.route_id)
        made = iron.set_stages(db, cid, stg.even_cuts(self.total(), 3))
        self.assertEqual(len(made), 3)
        for st in made:
            r = db.route(st["route_id"])
            self.assertIsNotNone(r)
            self.assertAlmostEqual(r["distance_m"], st["end_m"] - st["start_m"],
                                   delta=self.total() * 0.05)
            self.assertIn("Volta à Serra · Etapa", r["name"])
        p = iron.progress(db, cid)
        self.assertEqual((p["stages"], p["done"], p["complete"]), (3, 0, False))
        # duas tentativas na etapa 1: conta a melhor; a etapa 2 incompleta não conta
        _ride(db, made[0]["route_id"], 900, 1000)
        _ride(db, made[0]["route_id"], 800, 1000)
        _ride(db, made[1]["route_id"], 500, 10, completed=0)
        p = iron.progress(db, cid)
        self.assertEqual(p["done"], 1)
        self.assertEqual(p["seconds"], 800)
        _ride(db, made[1]["route_id"], 700, 1000)
        _ride(db, made[2]["route_id"], 600, 1000)
        p = iron.progress(db, cid)
        self.assertTrue(p["complete"])
        self.assertEqual(p["seconds"], 800 + 700 + 600)

    def test_retracing_keeps_unchanged_stages(self):
        db = self.app.db
        cid = iron.create(db, "Serra", "cycling", self.route_id)
        tot = self.total()
        made = iron.set_stages(db, cid, [tot / 2])
        _ride(db, made[0]["route_id"], 600, 1000)
        again = iron.set_stages(db, cid, [tot / 2, tot * 0.75])
        self.assertEqual(again[0]["route_id"], made[0]["route_id"])     # a etapa 1 ficou
        self.assertIsNone(db.route(made[1]["route_id"]))                # a 2 mudou: rota nova
        self.assertEqual(iron.progress(db, cid)["done"], 1)

    def test_delete_drops_the_stage_routes_but_not_the_original(self):
        db = self.app.db
        cid = iron.create(db, "Serra", "cycling", self.route_id)
        made = iron.set_stages(db, cid, [self.total() / 2])
        iron.delete(db, cid)
        self.assertIsNone(iron.get(db, cid))
        self.assertIsNotNone(db.route(self.route_id))
        self.assertTrue(all(db.route(s["route_id"]) is None for s in made))

    def test_rename_renames_the_stage_routes(self):
        db = self.app.db
        cid = iron.create(db, "Serra", "cycling", self.route_id)
        made = iron.set_stages(db, cid, [self.total() / 2])
        iron.rename(db, cid, "N2")
        self.assertEqual(db.route(made[1]["route_id"])["name"], "N2 · Etapa 2")


class TestIronScreens(tg.GuiCase):
    def test_menu_editor_detail_and_start(self):
        from perennia.ui.events_screens import EventsScreen
        from perennia.ui.iron_screens import IronDetailScreen, IronEditor
        self.screen().tab_named("Eventos")              # (ronda 46) no separador Eventos
        self.assertIsInstance(self.screen(), EventsScreen)
        self.screen().tab_named("Iron")
        self.pick("+ Novo")
        ed = self.screen()
        self.assertIsInstance(ed, IronEditor)
        self.select("Nome")
        self.type("Serra")
        ed.route_id = self.route_id
        ed.mode, ed.n = "even", 2
        ed.enter()
        self.assertIn("2 etapas", ed.preview())
        ed.save_exit()
        det = self.screen()
        self.assertIsInstance(det, IronDetailScreen)
        stages = [i for i in det.list.items if isinstance(i.data, tuple)]
        self.assertEqual(len(stages), 2)
        self.app._on_draw()
        self.assertTrue(iron.set_ready(self.app.db, det.cid))   # (ronda 46) Pronto primeiro
        det.enter()
        stages = [i for i in det.list.items if isinstance(i.data, tuple)]
        stages[0].action()                         # prepara a sessão na etapa 1
        from perennia.ui.session_setup import SessionSetup
        self.assertIsInstance(self.screen(), SessionSetup)
        self.assertEqual(self.screen().route_id, iron.stages(self.app.db, det.cid)[0]["route_id"])

    def test_editor_modes_use_dropdowns(self):
        from perennia.ui.iron_screens import IronEditor
        ed = IronEditor(self.app, "running")
        ed.route_id = self.route_id
        self.app.push(ed)
        for mode in ("even", "km", "manual"):
            ed.mode = mode
            ed.enter()
            rows = {i.data: i for i in ed.list.items}
            self.assertIsNotNone(rows["cyc:mode"].dropdown)
            if mode == "even":
                self.assertIsNotNone(rows["cyc:n"].dropdown)
            elif mode == "km":
                self.assertIsNotNone(rows["cyc:km"].dropdown)
            else:
                self.assertIn("text:cuts", rows)
            self.app._on_draw()


# ================================================================== Perennia Games

class TestGamesCore(tg.GuiCase):
    def test_route_tour_and_standings(self):
        db = self.app.db
        eid = pg.create_event(db, "Tour da Serra", "cycling")
        tot = float(db.route(self.route_id)["distance_m"])
        cids = pg.add_route_stages(db, eid, self.route_id, [tot / 3, 2 * tot / 3], "Tour")
        self.assertEqual(len(cids), 3)
        cs = pg.challenges(db, eid)
        self.assertEqual([c["no"] for c in cs], [1, 2, 3])
        for k, c in enumerate(cs):
            _ride(db, c["ref_id"], 300 + k, c["length_m"])
        _ride(db, cs[0]["ref_id"], 250, cs[0]["length_m"])       # repetido: melhor
        st = pg.standings(db, eid)
        self.assertTrue(st["complete"])
        self.assertEqual(st["seconds"], 250 + 301 + 302)
        self.assertEqual(st["rows"][0][2], 2)                    # duas tentativas
        # tirar um desafio renumera e apaga a rota da etapa
        pg.remove_challenge(db, cs[1]["id"])
        self.assertIsNone(db.route(cs[1]["ref_id"]))
        self.assertEqual([c["no"] for c in pg.challenges(db, eid)], [1, 2])
        pg.delete_event(db, eid)
        self.assertIsNone(pg.event(db, eid))
        self.assertIsNotNone(db.route(self.route_id))            # o .gpx original fica

    def test_whole_gpx_is_not_deleted_with_the_challenge(self):
        db = self.app.db
        eid = pg.create_event(db, "Uma etapa", "running")
        cid = pg.add_route_stages(db, eid, self.route_id, [], "")[0]
        pg.remove_challenge(db, cid)
        self.assertIsNotNone(db.route(self.route_id))

    def test_gym_conditioning_results_come_from_the_plan(self):
        from perennia.core import laps_session as ls
        db = self.app.db
        ls.ensure(db)
        pid = ls.save_plan(db, None, "Murph", "conditioning",
                           [{"kind": "cardio", "seconds": 60}], hidden=True)
        self.assertNotIn(pid, [p["id"] for p in ls.plans(db, "conditioning")])
        eid = pg.create_event(db, "Games", "gym")
        pg.add_challenge(db, eid, "Murph", pg.CONDITIONING, pid)
        for secs in (700, 650):
            db.conn.execute("INSERT INTO strength_sessions(id, status, started_at, elapsed_s,"
                            " plan_id) VALUES (?,?,?,?,?)",
                            (str(uuid.uuid4()), "completed", now_iso(), secs, pid))
        st = pg.standings(db, eid)
        self.assertTrue(st["complete"])
        self.assertEqual(st["seconds"], 650)

    def test_lap_session_records_the_plan(self):
        from perennia.core import laps_session as ls
        db = self.app.db
        s = ls.LapSession(db, db.athlete(), "conditioning", plan=[
            {"kind": "cardio", "seconds": 2}], plan_id="plano-x",
            out_dir=Path(self.tmp) / "gym")
        s.start_planned() if s.next_planned is not None else s.start()
        for _ in range(5):
            s.update(1.0)
        s.finish()
        r = db.conn.execute("SELECT plan_id FROM strength_sessions WHERE id = ?",
                            (s.session_id,)).fetchone()
        self.assertEqual(r["plan_id"], "plano-x")


class TestGamesScreens(tg.GuiCase):
    def test_the_events_left_the_challenge_menus(self):
        # (ronda 46) os eventos passaram para o separador Eventos de cada desporto
        from perennia.ui.challenge_screens import challenge_menu
        for sport in ("cycling", "running", "swimming", "rowing", "gym"):
            self.app.push(challenge_menu(self.app, sport))
            self.screen().enter()
            labels = [i.label for i in self.screen().list.items]
            self.assertNotIn("Perennia Games", labels, sport)
            self.assertNotIn("Iron Challenges", labels, sport)
            self.app._on_draw()
            self.app.pop()

    def test_create_event_add_challenges_and_start(self):
        from perennia.ui import pgames_screens as ps
        self.app.push(ps.PGamesListScreen(self.app, "cycling"))
        self.pick("+ Novo evento")
        ed = self.screen()
        self.assertIsInstance(ed, ps.PGEventEditor)
        self.type("Games de Inverno")
        ed.save_exit()
        ev = self.screen()
        self.assertIsInstance(ev, ps.PGEventScreen)
        self.assertEqual(pg.event(self.app.db, ev.eid)["name"], "Games de Inverno")
        # copiar um treino (fica escondido) e um .gpx inteiro
        self.pick("+ Desafio")
        add = self.screen()
        self.assertIsInstance(add, ps.PGAddPopup)
        self.pick("Copiar um dos teus treinos")
        self.screen()._pick(0)
        self.pick("+ Desafio")
        self.pick("Uma etapa: um .gpx")
        self.screen()._choose(self.route_id)
        cs = pg.challenges(self.app.db, ev.eid)
        self.assertEqual([c["kind"] for c in cs], [pg.WORKOUT, pg.ROUTE])
        from perennia.core import session_workouts as sw
        self.assertEqual(sw.status(self.app.db, "cycling", cs[0]["ref_id"]), sw.SESSION)
        self.assertNotIn(cs[0]["ref_id"], [r["id"] for r in self.app.db.workouts()])
        self.assertTrue(pg.set_ready(self.app.db, ev.eid))     # (ronda 46) Pronto primeiro
        self.screen().enter()
        self.app._on_draw()
        # abrir o desafio e começar
        self.pick("1.")
        pop = self.screen()
        self.assertIsInstance(pop, ps.PGChallengePopup)
        self.app._on_draw()
        self.pick("Começar")
        from perennia.ui.session_setup import SessionSetup
        self.assertIsInstance(self.screen(), SessionSetup)
        self.assertEqual(self.screen().workout_id, cs[0]["ref_id"])

    def test_building_a_workout_links_the_challenge(self):
        from perennia.ui import pgames_screens as ps
        db = self.app.db
        eid = pg.create_event(db, "Remo", "rowing")
        self.app.push(ps.PGEventScreen(self.app, eid))
        self.app.push(ps.PGAddPopup(self.app, eid))
        self.pick("Construir um treino")
        # a pergunta do tipo (ERG, Manual, ERG Adaptativo)
        conf = self.screen()
        labels = [i.label for i in conf.list.items]
        self.assertIn("ERG Adaptativo", labels)
        self.pick("ERG Adaptativo")
        b = self.screen()
        self.assertEqual(b.control, "erg_adaptive")
        self.assertTrue(b.blocks)                 # o construtor começa com blocos
        b._save()
        cs = pg.challenges(db, eid)
        self.assertEqual(len(cs), 1)
        self.assertEqual(cs[0]["kind"], pg.WORKOUT)
        from perennia.core import session_workouts as sw
        self.assertEqual(sw.status(db, "rowing", cs[0]["ref_id"]), sw.SESSION)
        b._save()                                 # guardar outra vez não duplica o desafio
        self.assertEqual(len(pg.challenges(db, eid)), 1)

    def test_gym_tour_editor_and_conditioning_builder(self):
        from perennia.ui import pgames_screens as ps
        db = self.app.db
        eid = pg.create_event(db, "Games", "gym")
        self.app.push(ps.PGEventScreen(self.app, eid))
        self.app.push(ps.PGAddPopup(self.app, eid))
        labels = [i.label for i in self.screen().list.items]
        self.assertNotIn("Uma etapa: um .gpx", labels)
        self.pick("Construir no Conditioning")
        b = self.screen()
        self.assertTrue(b.hidden)
        b._add_sport("rest")
        b._save()
        cs = pg.challenges(db, eid)
        self.assertEqual(len(cs), 1)
        self.assertEqual(cs[0]["kind"], pg.CONDITIONING)
        from perennia.core import laps_session as ls
        self.assertNotIn(cs[0]["ref_id"], [p["id"] for p in ls.plans(db, "conditioning")])
        self.app._on_draw()

    def test_tour_editor_adds_one_challenge_per_stage(self):
        from perennia.ui import pgames_screens as ps
        db = self.app.db
        eid = pg.create_event(db, "Tour", "running")
        ed = ps.PGTourEditor(self.app, "running", eid)
        self.app.push(ed)
        ed.route_id = self.route_id
        ed.mode, ed.n = "even", 3
        ed.enter()
        self.app._on_draw()
        ed.save_exit()
        self.assertEqual(len(pg.challenges(db, eid)), 3)


class TestAdaptiveSetupScreen(tg.GuiCase):
    def test_rowing_mode_and_dropdowns(self):
        from perennia.ui.session_setup import SessionSetup
        scr = SessionSetup(self.app, "rowing", kind="adaptive")
        self.app.push(scr)
        scr.enter()
        rows = {i.data: i for i in scr.list.items if isinstance(i.data, str)}
        self.assertIsNotNone(rows["target_w"].dropdown)
        self.assertIsNotNone(rows["tolerance"].dropdown)
        self.assertEqual(scr.adaptive_cfg()["target_w"], scr.target_w)
        self.app._on_draw()


if __name__ == "__main__":
    unittest.main()
