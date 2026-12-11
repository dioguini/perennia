"""Ronda 46: o separador **Eventos** (Perennia Games e Iron Challenges, com o estado «Pronto»),
a rota fixa nas etapas dos eventos e o separador **GPX** do ciclismo e da corrida (os .gpx:
completado, objetivos, eventos, segmentos, modo manual, desativar)."""
from __future__ import annotations

import importlib
import sys
import unittest
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tests import pyglet_stub  # noqa: E402

pyglet_stub.install()

from pyglet.window import key  # noqa: E402

from perennia.core import backup  # noqa: E402
from perennia.core import iron  # noqa: E402
from perennia.core import options  # noqa: E402
from perennia.core import pgames as pg  # noqa: E402
from perennia.core import route_goals as rg  # noqa: E402
from perennia.core import stages as stg  # noqa: E402
from perennia.core.db import new_id  # noqa: E402

tg = sys.modules.get("test_gui") or importlib.import_module("tests.test_gui")


def _ride(db, route_id, seconds, dist, when="2026-11-01T10:00:00", completed=1):
    db.conn.execute("INSERT INTO rides(id, route_id, status, started_at, moving_s, elapsed_s,"
                    " distance_m, completed_route, ftp_at_ride_w, weight_at_ride_kg)"
                    " VALUES (?,?,?,?,?,?,?,?,?,?)",
                    (new_id(), route_id, "completed", when, seconds, seconds, dist,
                     completed, 250, 70))
    db.conn.commit()


# ================================================================ o menu do desporto


class TestHubTabs(tg.GuiCase):
    def test_events_in_every_sport_and_no_gpx_tab(self):
        from perennia.ui.app import MainMenu
        from perennia.ui.endurance_screens import EnduranceHub
        from perennia.ui.gym_screens import GymHub
        from perennia.ui.rowing_screens import RowingMenu
        hubs = {"cycling": MainMenu(self.app), "running": EnduranceHub(self.app, "running"),
                "swimming": EnduranceHub(self.app, "swimming"), "rowing": RowingMenu(self.app),
                "gym": GymHub(self.app)}
        for sport, hub in hubs.items():
            labels = hub.tab_labels()
            self.assertIn("Eventos", labels, sport)
            self.assertNotIn("GPX", labels, sport)         # os .gpx estão no menu Rotas
            self.assertEqual(len(labels), len(hub.TAB_KEYS), sport)

    def test_cycling_hub_opens_events_with_the_hub_tabs(self):
        from perennia.ui.events_screens import EventsScreen
        hub = self.screen()
        self.assertIn("Eventos", hub.tab_labels())
        hub.tab_named("Eventos")
        ev = self.screen()
        self.assertIsInstance(ev, EventsScreen)
        self.assertIsNotNone(ev.hub_tabs)
        self.assertEqual(ev.tab_labels(), ["Únicos", "Perennia Games", "Iron Challenges"])
        self.app._on_draw()
        # Tab: Únicos → Perennia Games → Iron Challenges → (o separador seguinte) Perfil
        self.app._on_key_press(key.TAB, 0)
        self.assertEqual(self.screen().view, "pgames")
        self.app._on_key_press(key.TAB, 0)
        self.assertEqual(self.screen().view, "iron")
        self.app._on_key_press(key.TAB, 0)
        self.assertIs(self.screen(), hub)
        self.assertEqual(hub.TAB_KEYS[hub.tab], "profile")

    def test_swimming_events_have_only_the_games(self):
        from perennia.ui.events_screens import EventsScreen
        scr = EventsScreen(self.app, "swimming")
        self.assertEqual(scr.tab_labels(), ["Únicos", "Perennia Games"])


# ================================================================ o estado «Pronto»


class TestReadyState(tg.GuiCase):
    def test_games_event_config_then_ready(self):
        db = self.app.db
        eid = pg.create_event(db, "Inverno", "cycling")
        self.assertFalse(pg.is_ready(pg.event(db, eid)))
        self.assertIsNotNone(pg.can_ready(db, eid))            # sem desafios
        self.assertFalse(pg.set_ready(db, eid))
        cid = pg.add_challenge(db, eid, "Sem treino", pg.WORKOUT, None)
        self.assertIsNotNone(pg.can_ready(db, eid))            # um desafio sem treino
        pg.remove_challenge(db, cid)
        pg.add_challenge(db, eid, "Serra", pg.ROUTE, self.route_id, 1000.0)
        self.assertIsNone(pg.can_ready(db, eid))
        self.assertTrue(pg.set_ready(db, eid))
        # Pronto: já não se junta nem se tira nada
        self.assertIsNone(pg.add_challenge(db, eid, "Outro", pg.ROUTE, self.route_id, 1.0))
        c = pg.challenges(db, eid)[0]
        pg.remove_challenge(db, c["id"])
        self.assertEqual(len(pg.challenges(db, eid)), 1)
        # sem tentativas ainda dá para voltar a configurar; com uma, já não
        self.assertTrue(pg.can_reopen(db, eid))
        self.assertTrue(pg.reopen(db, eid))
        self.assertTrue(pg.set_ready(db, eid))
        _ride(db, self.route_id, 900, 1_000_000)
        self.assertFalse(pg.can_reopen(db, eid))
        self.assertFalse(pg.reopen(db, eid))

    def test_iron_stages_fixed_when_ready(self):
        db = self.app.db
        total = float(db.route(self.route_id)["distance_m"])
        cid = iron.create(db, "Serra", "cycling", self.route_id)
        self.assertIsNotNone(iron.can_ready(db, cid))          # sem etapas
        iron.set_stages(db, cid, stg.even_cuts(total, 2))
        self.assertTrue(iron.set_ready(db, cid))
        self.assertEqual(iron.set_stages(db, cid, stg.even_cuts(total, 3)), [])
        self.assertEqual(len(iron.stages(db, cid)), 2)
        self.assertFalse(iron.set_route(db, cid, self.route_id))
        self.assertTrue(iron.reopen(db, cid))
        self.assertEqual(len(iron.set_stages(db, cid, stg.even_cuts(total, 3))), 3)

    def test_event_screen_buttons_follow_the_state(self):
        from perennia.ui import pgames_screens as ps
        db = self.app.db
        eid = pg.create_event(db, "Inverno", "cycling")
        cid = pg.add_challenge(db, eid, "Serra", pg.ROUTE, self.route_id, 1000.0)
        scr = ps.PGEventScreen(self.app, eid)
        self.app.push(scr)
        data = [i.data for i in scr.list.items if i.top]
        self.assertIn("ready", data)
        self.assertIn("add", data)
        self.app._on_draw()
        # em configuração o desafio não se começa
        self.app.push(ps.PGChallengePopup(self.app, cid))
        start = next(i for i in self.screen().list.items if i.data == "start")
        self.assertFalse(start.enabled)
        self.app.pop()
        scr._ready()                                  # pergunta antes (Pronto é o estado final)
        self.assertIsNot(self.screen(), scr)
        self.app.pop()
        self.assertTrue(pg.set_ready(db, eid))
        scr.enter()
        data = [i.data for i in scr.list.items if i.top]
        self.assertNotIn("add", data)
        self.assertNotIn("ready", data)
        self.assertIn("reopen", data)
        self.app.push(ps.PGChallengePopup(self.app, cid))
        pop = self.screen()
        start = next(i for i in pop.list.items if i.data == "start")
        self.assertTrue(start.enabled)
        self.assertNotIn("remove", [i.data for i in pop.list.items])

    def test_iron_detail_in_config_does_not_start(self):
        from perennia.ui.iron_screens import IronDetailScreen
        from perennia.ui.session_setup import SessionSetup
        db = self.app.db
        total = float(db.route(self.route_id)["distance_m"])
        cid = iron.create(db, "Serra", "cycling", self.route_id)
        iron.set_stages(db, cid, stg.even_cuts(total, 2))
        det = IronDetailScreen(self.app, cid)
        self.app.push(det)
        self.assertIn("ready", [i.data for i in det.list.items if i.top])
        stage = next(i for i in det.list.items if isinstance(i.data, tuple))
        stage.action()
        self.assertIs(self.screen(), det)              # só um aviso
        iron.set_ready(db, cid)
        det.enter()
        self.assertIn("reopen", [i.data for i in det.list.items if i.top])
        stage = next(i for i in det.list.items if isinstance(i.data, tuple))
        stage.action()
        self.assertIsInstance(self.screen(), SessionSetup)


# ================================================================ a rota fixa


class TestLockedRoute(tg.GuiCase):
    def test_games_route_challenge_locks_the_gpx(self):
        from perennia.ui import pgames_screens as ps
        from perennia.ui.session_setup import SessionSetup
        db = self.app.db
        eid = pg.create_event(db, "Inverno", "cycling")
        cid = pg.add_challenge(db, eid, "Serra", pg.ROUTE, self.route_id, 1000.0)
        pg.set_ready(db, eid)
        ps.start_challenge(self.app, "cycling", pg.challenge(db, cid))
        s = self.screen()
        self.assertIsInstance(s, SessionSetup)
        self.assertTrue(s.locked_route)
        rows = [i.data for i in s.list.items]
        self.assertIn("route_locked", rows)
        self.assertNotIn("route", rows)
        n = len(self.app.stack)
        s._pick_route()                                 # não abre a lista das rotas
        self.assertEqual(len(self.app.stack), n)
        self.assertEqual(s.route_id, self.route_id)
        self.app._on_draw()

    def test_free_session_still_picks_the_route(self):
        from perennia.ui.session_setup import SessionSetup
        s = SessionSetup(self.app, "cycling", kind="free", route_id=self.route_id)
        self.assertFalse(s.locked_route)


# ================================================================ rotas: tipo e ativo


class TestRoutesKindAndActive(tg.GuiCase):
    def test_stage_routes_and_disabled_gpx_are_not_offered(self):
        db = self.app.db
        total = float(db.route(self.route_id)["distance_m"])
        cid = iron.create(db, "Serra", "cycling", self.route_id)
        made = iron.set_stages(db, cid, stg.even_cuts(total, 2))
        offered = [r["id"] for r in db.routes()]
        self.assertIn(self.route_id, offered)
        for st in made:
            self.assertNotIn(st["route_id"], offered)
            self.assertNotIn(st["route_id"], [r["id"] for r in db.routes(everything=True)])
            self.assertEqual(db.route(st["route_id"])["kind"], "stage")
        db.set_route_active(self.route_id, False)
        self.assertNotIn(self.route_id, [r["id"] for r in db.routes()])
        self.assertIn(self.route_id, [r["id"] for r in db.routes(everything=True)])
        db.set_route_active(self.route_id, True)
        self.assertIn(self.route_id, [r["id"] for r in db.routes()])

    def test_rename_and_map_points(self):
        db = self.app.db
        db.rename_route(self.route_id, "  Serra Nova  ")
        self.assertEqual(db.route(self.route_id)["name"], "Serra Nova")
        pts = db.route_xy(self.route_id, 20)
        self.assertGreaterEqual(len(pts), 2)
        self.assertLessEqual(len(pts), 22)
        all_n = len(db.route_points(self.route_id))
        last = db.route_points(self.route_id)[-1]
        self.assertAlmostEqual(pts[-1][0], last.x_m, places=3)       # acaba no fim
        self.assertLessEqual(len(pts), all_n)


# ================================================================ objetivos e contagens


class TestRouteGoals(tg.GuiCase):
    def test_completions_summary_and_goal_status(self):
        db = self.app.db
        total = float(db.route(self.route_id)["distance_m"])
        self.assertEqual(rg.summary(db, self.route_id)["count"], 0)
        _ride(db, self.route_id, 1200, total, when="2026-10-01T09:00:00")
        _ride(db, self.route_id, 1000, total, when="2026-10-20T09:00:00")
        _ride(db, self.route_id, 300, 10.0, when="2026-10-25T09:00:00", completed=0)
        s = rg.summary(db, self.route_id)
        self.assertEqual(s["count"], 2)
        self.assertEqual(s["last"], "2026-10-20")
        self.assertEqual(s["best"]["cycling"], 1000)
        rg.set_goal(db, self.route_id, "cycling", "2026-10-10", 1100)
        g = rg.goal(db, self.route_id, "cycling")
        self.assertEqual(rg.status(db, g, date(2026, 10, 30)), "failed")
        rg.set_goal(db, self.route_id, "cycling", None, 1100)
        self.assertEqual(rg.status(db, rg.goal(db, self.route_id, "cycling")), "done")
        future = (date.today() + timedelta(days=30)).isoformat()
        rg.set_goal(db, self.route_id, "running", future, None)
        self.assertEqual(rg.status(db, rg.goal(db, self.route_id, "running")), "open")
        rg.set_goal(db, self.route_id, "running", None, None)          # tira
        self.assertIsNone(rg.goal(db, self.route_id, "running"))
        with self.assertRaises(ValueError):
            rg.set_goal(db, self.route_id, "cycling", "31-12-2026", None)

    def test_goals_go_with_the_route(self):
        db = self.app.db
        rg.set_goal(db, self.route_id, "cycling", None, 3600)
        db.delete_route(self.route_id)
        self.assertEqual(rg.goals(db, self.route_id), [])


# ================================================================ o separador GPX


class TestRoutesMenu(tg.GuiCase):
    """(Ronda 46) O menu Rotas do ecrã inicial: os .gpx e os segmentos num só sítio."""

    def open(self):
        from perennia.ui.gpx_screens import RoutesScreen
        self.press(key.ESCAPE)
        self.pick("Rotas")
        scr = self.screen()
        self.assertIsInstance(scr, RoutesScreen)
        return scr

    def test_home_has_one_routes_tile_with_the_segment_tabs(self):
        self.press(key.ESCAPE)
        titles = [tile.title_text for tile in self.screen().tiles]
        self.assertIn("Rotas", titles)
        self.assertNotIn("Segmentos", titles)
        scr = self.open()
        self.assertEqual(scr.tab_labels(), ["Rotas (.gpx)", "Segmentos", "Perennia", "Strava",
                                            "Biblioteca"])
        self.assertEqual(scr.chrome.title.text, "Rotas")
        for k in range(1, 5):                          # os separadores dos segmentos
            scr.set_tab(k)
            self.app._on_draw()
            self.assertEqual(scr.chrome.title.text, "Rotas")
            self.assertEqual(scr.map_lines, [])        # sem o mapa da rota
        scr.set_tab(0)
        self.assertIn(self.route_id, [i.data for i in scr.list.items])

    def test_list_side_panel_and_disabled(self):
        db = self.app.db
        scr = self.open()
        scr.list.select_data(self.route_id)
        self.app._on_draw()
        self.assertEqual(scr.head.text, "Serra de Teste")
        self.assertGreater(len(scr.map_lines), 2)
        self.assertIn("Ainda não completada", scr.info[0].text)
        db.set_route_active(self.route_id, False)
        scr.enter()
        row = next(i for i in scr.list.items if i.data == self.route_id)
        self.assertIn("desativado", row.detail)
        total = float(db.route(self.route_id)["distance_m"])
        _ride(db, self.route_id, 1000, total)
        rg.set_goal(db, self.route_id, "running", None, 3600)
        scr.enter()
        scr.list.select_data(self.route_id)
        self.app._on_draw()
        self.assertIn("Completada 1×", scr.info[0].text)
        texts = " | ".join(lab.text for lab in scr.info)
        self.assertIn("Objetivo (Corrida)", texts)

    def test_actions_start_both_sports_rename_toggle_goal(self):
        from perennia.ui import gpx_screens as gs
        from perennia.ui.session_setup import SessionSetup
        db = self.app.db
        scr = self.open()
        scr.list.select_data(self.route_id)
        self.app._on_key_press(key.ENTER, 0)
        acts = self.screen()
        self.assertIsInstance(acts, gs.GpxActions)
        self.app._on_draw()
        self.pick("Começar na corrida")
        self.assertIsInstance(self.screen(), SessionSetup)
        self.assertEqual((self.screen().sport, self.screen().route_id),
                         ("running", self.route_id))
        self.app.pop()
        # mudar o nome
        self.app.push(gs.GpxActions(self.app, self.route_id))
        self.pick("Mudar o nome")
        ren = self.screen()
        self.assertIsInstance(ren, gs.GpxRename)
        for _ in range(len("Serra de Teste")):
            ren.text_backspace("name")
        self.type("N2")
        ren.save_exit()
        self.assertEqual(db.route(self.route_id)["name"], "N2")
        # desativar e ativar
        self.app.push(gs.GpxActions(self.app, self.route_id))
        self.pick("Desativar")
        self.assertFalse(db.route(self.route_id)["active"])
        for d in ("start_cycling", "start_running"):
            self.assertFalse(next(i for i in self.screen().list.items if i.data == d).enabled)
        self.pick("Ativar")
        self.assertTrue(db.route(self.route_id)["active"])
        # o objetivo: uma data e um tempo (listas pendentes)
        self.pick("Objetivo")
        ed = self.screen()
        self.assertIsInstance(ed, gs.GpxGoalEditor)
        target = next(i for i in ed.list.items if i.data == "cyc:target")
        self.assertIsNotNone(target.dropdown)
        ed.cycle("target", 3)
        ed.deadline = (date.today() + timedelta(days=10)).isoformat()
        ed.save_exit()
        g = rg.goal(db, self.route_id, "cycling")
        self.assertEqual(g["target_s"], 3 * 60 * float(options.get(db, "gpx_goal_step_min")))
        self.assertEqual(rg.status(db, g), "open")

    def test_associate_to_events_of_both_sports(self):
        from perennia.ui import gpx_screens as gs
        db = self.app.db
        e1 = pg.create_event(db, "Em configuração", "running")
        e2 = pg.create_event(db, "Já pronto", "cycling")
        pg.add_challenge(db, e2, "x", pg.ROUTE, self.route_id, 1.0)
        pg.set_ready(db, e2)
        acts = gs.GpxActions(self.app, self.route_id)
        self.app.push(acts)
        labels = [c[0] for c in acts.event_choices()]
        self.assertIn("Perennia Games · Em configuração (corrida)", labels)
        self.assertFalse(any("Já pronto" in x for x in labels))
        dict(acts.event_choices())["Perennia Games · Em configuração (corrida)"]()
        cs = pg.challenges(db, e1)
        self.assertEqual([(c["kind"], c["ref_id"]) for c in cs], [(pg.ROUTE, self.route_id)])
        # um Iron Challenge em configuração passa a usar esta rota
        other = db.insert_route("Outra", self.points, [])
        cid = iron.create(db, "Volta", "cycling", other)
        acts = gs.GpxActions(self.app, self.route_id)
        self.app.push(acts)
        dict(acts.event_choices())["Iron Challenge · Volta (ciclismo)"]()
        self.assertEqual(iron.get(db, cid)["route_id"], self.route_id)
        self.assertIn("Iron · Volta", gs.events_of(db, self.route_id))
        # e um novo, já com a rota, no desporto escolhido
        self.app.push(gs.GpxActions(self.app, self.route_id))
        self.screen()._new_iron("running")
        from perennia.ui.iron_screens import IronEditor
        ed = self.screen()
        self.assertIsInstance(ed, IronEditor)
        self.assertEqual((ed.sport, ed.route_id), ("running", self.route_id))

    def test_convert_to_manual_and_new_segment(self):
        from perennia.ui import gpx_screens as gs
        from perennia.ui.builder_screens import BlockBuilder
        from perennia.ui.gpx_convert_screens import GpxConverter
        from perennia.ui.pickers import ChoicePopup
        from perennia.ui.segment_screens import SegmentEditor
        self.app.push(gs.GpxActions(self.app, self.route_id))
        self.pick("Converter para modo manual")
        self.assertIsInstance(self.screen(), ChoicePopup)      # ciclismo ou corrida
        self.screen()._pick(1)                                 # corrida
        conv = self.screen()
        self.assertIsInstance(conv, GpxConverter)
        self.assertEqual((conv.sport, conv.route_id), ("running", self.route_id))
        self.assertIsNone(conv.builder)                # (ronda 50) sai uma rota, não um treino
        n0 = len(self.app.db.routes())
        conv.apply()
        self.assertNotIsInstance(self.screen(), BlockBuilder)
        self.assertEqual(len(self.app.db.routes()), n0 + 1)
        self.app.reset_to_menu()
        scr = self.open()
        scr.list.select_data(self.route_id)
        self.app._on_draw()                           # a rota escolhida fica lembrada
        self.pick("+ Segmento")
        self.assertIsInstance(self.screen(), SegmentEditor)


class TestLoadGpxAnywhere(tg.GuiCase):
    """(Ronda 46) Um .gpx carregado na preparação da sessão (ou arrastado para a janela) entra
    na lista do menu Rotas."""

    def test_session_setup_offers_the_list_and_the_computer(self):
        from perennia.ui import app as app_mod
        from perennia.ui.session_setup import SessionSetup
        s = SessionSetup(self.app, "cycling", kind="free", route_id=self.route_id)
        self.app.push(s)
        data = [i.data for i in s.list.items]
        self.assertIn("route", data)
        self.assertIn("route_pc", data)
        self.pick("Carregar .gpx do computador")
        picker = self.screen()
        self.assertIsInstance(picker, app_mod.GpxPicker)
        before = {r["id"] for r in self.app.db.routes()}
        picker._import(tg.GPX)
        new = {r["id"] for r in self.app.db.routes()} - before
        self.assertEqual(len(new), 1)                         # ficou na lista das rotas
        self.assertIs(self.screen(), s)
        self.assertEqual(s.route_id, new.pop())               # e é a rota da sessão

    def test_dropping_a_gpx_on_the_setup_and_on_the_routes_menu(self):
        from perennia.ui.gpx_screens import RoutesScreen
        from perennia.ui.session_setup import SessionSetup
        s = SessionSetup(self.app, "running", kind="free")
        self.app.push(s)
        self.app._on_file_drop(0, 0, [str(tg.GPX)])
        self.assertIsNotNone(s.route_id)
        self.assertNotEqual(s.route_id, self.route_id)
        self.assertIsNotNone(self.app.db.route(s.route_id))
        self.app.pop()
        scr = RoutesScreen(self.app, tab="library")
        self.app.push(scr)
        self.app._on_file_drop(0, 0, [str(tg.GPX)])
        self.assertEqual(scr.view, "routes")                  # volta às rotas, já escolhida
        self.assertIsNotNone(self.app.db.route(scr.list.selected.data))
        self.assertEqual(len(self.app.db.routes()), 3)

    def test_a_locked_stage_ignores_a_dropped_gpx(self):
        from perennia.ui.session_setup import SessionSetup
        s = SessionSetup(self.app, "cycling", kind="free", route_id=self.route_id,
                         locked_route=True)
        self.app.push(s)
        self.assertNotIn("route_pc", [i.data for i in s.list.items])
        self.app._on_file_drop(0, 0, [str(tg.GPX)])
        self.assertEqual(s.route_id, self.route_id)


# ================================================================ dados e opções


class TestDataAndOptions(unittest.TestCase):
    def test_backup_knows_the_goals(self):
        self.assertIn("route_goals", backup.ENSURE_MODULES)
        comp = next(c for c in backup.COMPONENTS if c.key == "rotas")
        self.assertIn("route_goals", comp.tables)

    def test_new_options(self):
        for k in ("gpx_map_points", "gpx_list_pct", "gpx_goal_step_min", "gpx_goal_max_h"):
            self.assertIn(k, options.BY_KEY)
            self.assertEqual(options.BY_KEY[k].group, "gpx")


if __name__ == "__main__":
    unittest.main()
