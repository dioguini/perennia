"""Ronda 60: revisão dos dados derivados do Strava — nada do Strava (nem o que se calcula a partir
dele) segue para a IA.

* Dados da API do Strava (segmentos, biblioteca, PR/KOM, esforços): sempre de fora — também o
  painel do segmento ao vivo e a classificação dos jogos Segment Pace/KOM num segmento do
  Strava.
* Atividades do ficheiro de exportação do Strava: de fora por omissão (e os totais que as
  contam: calendário, dia, sugestões de limiares, índice de longevidade…), a menos que se ligue
  a opção `agent_strava_export`.
* Uma varredura de todos os ecrãs procura marcas do Strava no que seguiria para a IA (F1/F2,
  pedidos ao Claude, Treinador e Assistente de saúde).
"""
from __future__ import annotations

import importlib
import inspect
import json
import pkgutil
import sys
import unittest
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tests import pyglet_stub  # noqa: E402

pyglet_stub.install()

from tests import test_gui as tg  # noqa: E402
from perennia.core import agent, ai_guard, advisor, claude_requests as cr  # noqa: E402
from perennia.core import options as opt_mod  # noqa: E402
from perennia.core.db import RideSummary, now_iso  # noqa: E402

API_MARKS = ("ZQAPISEG", "ZQKOM", "ZQLIBSEG", "1:12:01", "58:37")
EXPORT_MARKS = ("ZQEXPORTACT", "87,7", "87.7", "87654")
EXPORT_ID = "strava:00112233445566ab"
DAY = date.today() - timedelta(days=2)


def seed(case) -> str:
    """Dados do Strava marcados: da API (segmento na rota, biblioteca, esforços, um tempo
    numa sessão da Perennia) e do ficheiro de exportação (uma atividade)."""
    db = case.app.db
    from perennia.core import garmin_sync as gs
    from perennia.core import segments as seg_mod
    gs.ensure(db)
    seg_mod.ensure(db)
    db.conn.execute("INSERT INTO strava_segments(route_id, segment_id, name, start_m, end_m, pr_s,"
                    " pr_date, effort_count, kom, fetched_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
                    (case.route_id, 777, "ZQAPISEG", 1500.0, 3500.0, 4321, "2026-05-01", 9,
                     "ZQKOM", now_iso()))
    db.conn.execute("INSERT INTO strava_library(segment_id, name, distance_m) VALUES (?,?,?)",
                    (888, "ZQLIBSEG", 2345.0))
    db.conn.execute("INSERT INTO strava_library_efforts(effort_id, segment_id, start_date,"
                    " elapsed_s) VALUES (1, 888, '2026-11-01', 4321)")
    rid = db.begin_ride(route_id=case.route_id, workout_id=None, kind="route", mode="sim",
                        erg=False, athlete=db.athlete(), difficulty=1.0, extra=0.0, preset="")
    db.finish_ride(rid, RideSummary(elapsed_s=3000, moving_s=2990, distance_m=20000,
                                    tss=55.0, avg_power_w=200), None)
    db.conn.execute("INSERT INTO segment_efforts(source, segment_id, session_kind, session_id,"
                    " sport, elapsed_s, created_at) VALUES ('strava', 777, 'ride', ?, 'cycling',"
                    " 3517, ?)", (rid, now_iso()))
    db.conn.execute("INSERT INTO strava_efforts(ride_id, segment_id, elapsed_s, created_at)"
                    " VALUES (?, 777, 3517, ?)", (rid, now_iso()))
    db.conn.execute("INSERT INTO synced_activities(id, source, sport, source_sport, name,"
                    " started_at, elapsed_s, moving_s, distance_m, ascent_m, avg_hr, max_hr,"
                    " training_load, imported_at) VALUES (?,'strava','cycling','Ride',"
                    " 'ZQEXPORTACT', ?, 5000, 4900, 87654, 1234, 150, 199, 177, ?)",
                    (EXPORT_ID, DAY.isoformat() + "T08:00:00", now_iso()))
    db.conn.commit()
    return rid


def payload_text(screen, db) -> str:
    out = []
    for kind in ("page", "context"):
        out.append(json.dumps(agent.build_request(kind, screen, db)["content"],
                              ensure_ascii=False, default=str))
    if not cr.shows_strava(screen):
        out.append(json.dumps(cr.screen_context(screen), ensure_ascii=False, default=str))
    return "\n".join(out)


class GuardTest(unittest.TestCase):
    """O guarda em si (sem janela)."""

    def test_outside_the_scope_nothing_changes(self):
        row = {"source": "strava"}
        self.assertFalse(ai_guard.active())
        self.assertTrue(ai_guard.keep_synced(row))
        self.assertEqual(ai_guard.synced_where(), ("", ()))
        self.assertFalse(ai_guard.export_ok())

    def test_export_ids(self):
        self.assertTrue(ai_guard.is_export_id("strava:0123456789abcdef"))
        for v in ("strava:777", "strava", "garmin:0123456789abcdef", None, 5):
            self.assertFalse(ai_guard.is_export_id(v), v)

    def test_is_strava_data_and_the_option(self):
        self.assertTrue(agent.is_strava_data(EXPORT_ID))          # fora do âmbito: prudência
        self.assertTrue(agent.is_strava_data("strava:777"))       # um segmento da API

        class E:
            kind, id = "imported", EXPORT_ID
        self.assertTrue(agent.is_strava_data(("done", E())))
        token = ai_guard._SCOPE.set({"export_ok": True})
        try:
            self.assertFalse(agent.is_strava_data(EXPORT_ID))     # a opção deixa o ficheiro
            self.assertFalse(agent.is_strava_data(("done", E())))
            self.assertTrue(agent.is_strava_data("strava:777"))   # a API nunca
            self.assertTrue(agent.is_strava_data(("lib", 5)))
        finally:
            ai_guard._SCOPE.reset(token)

    def test_option(self):
        o = opt_mod.BY_KEY["agent_strava_export"]
        self.assertIs(o.default, False)
        self.assertEqual(o.kind, opt_mod.BOOL)
        from perennia.core import backup
        self.assertTrue(backup._is_definicao("agent_strava_export"))   # vai com as Definições


class BoardsTest(tg.GuiCase):
    """O painel do segmento ao vivo e a classificação dos jogos de segmento."""

    def test_live_strava_segment_board_stays_out(self):
        seed(self)
        from perennia.core import segments as seg_mod
        from perennia.ui.app import BOARD_W, BoardPanel, ComingSoonScreen
        tracker = seg_mod.SegmentTracker(seg_mod.load(self.app.db, self.route_id))
        tracker.observe(1500.0, 10.0)
        board = tracker.board(2000.0, 100.0)
        self.assertEqual(board.title, "ZQAPISEG")
        self.assertTrue(board.strava)
        scr = ComingSoonScreen(self.app, "cycling")
        self.app.push(scr)
        scr.enter()
        scr.board_panel = scr.board_panel or BoardPanel(900, 600, BOARD_W)
        scr.board_panel.board = board
        ctx = scr.agent_context()
        self.assertNotIn("classificacao", ctx)
        self.assertNotIn("ZQ", json.dumps(ctx, ensure_ascii=False))
        self.assertTrue(cr.shows_strava(scr))          # nem a imagem do ecrã
        # um segmento da Perennia continua a ir
        seg_mod.save_perennia(self.app.db, None, self.route_id, "Rampa nossa", 100, 900)
        segs = [s for s in seg_mod.load(self.app.db, self.route_id) if s.source == "perennia"]
        t2 = seg_mod.SegmentTracker(segs)
        t2.observe(100.0, 1.0)
        b2 = t2.board(300.0, 30.0)
        self.assertFalse(b2.strava)
        scr.board_panel.board = b2
        self.assertEqual(scr.agent_context()["classificacao"]["titulo"], "Rampa nossa")

    def test_segment_game_leaderboard_rows(self):
        from perennia.core import games
        from perennia.core.segment_pace import KOM
        db = self.app.db
        games.ensure_table(db)
        for name, src in (("ZQAPISEG", "strava"), ("Rampa nossa", "perennia")):
            db.conn.execute("INSERT INTO game_results(ride_id, game, score, rank, total, won,"
                            " seconds, details, created_at) VALUES (NULL, ?, 300, NULL, NULL, 1,"
                            " 300, ?, ?)", (KOM, json.dumps({"segment": {"name": name,
                                                                          "source": src}}),
                                           now_iso()))
        lb = games.leaderboard(db, KOM)
        flags = {r.label.split(" · ")[-1]: r.strava for r in lb.rows}
        self.assertEqual(flags, {"ZQAPISEG": True, "Rampa nossa": False})
        from perennia.ui.app import BOARD_W, BoardPanel, ComingSoonScreen
        scr = ComingSoonScreen(self.app, "cycling")
        self.app.push(scr)
        scr.enter()
        scr.board_panel = scr.board_panel or BoardPanel(900, 600, BOARD_W)
        scr.board_panel.board = lb
        text = json.dumps(scr.agent_context(), ensure_ascii=False)
        self.assertNotIn("ZQAPISEG", text)
        self.assertIn("Rampa nossa", text)
        self.assertTrue(cr.shows_strava(scr))


class ExportTest(tg.GuiCase):
    """As atividades do ficheiro de exportação do Strava e o que se calcula com elas."""

    def setUp(self):
        super().setUp()
        self.rid = seed(self)
        self.db = self.app.db

    def open_day(self):
        from perennia.ui.calendar_screens import DayScreen
        scr = DayScreen(self.app, DAY)
        self.app.push(scr)
        scr.enter()
        return scr

    def test_day_screen_goes_clean_and_the_screen_stays(self):
        scr = self.open_day()
        shown = " ".join(i.label for i in scr.list.items)
        self.assertIn("ZQEXPORTACT", shown)
        text = payload_text(scr, self.db)
        for m in EXPORT_MARKS + API_MARKS:
            self.assertNotIn(m, text, m)
        # depois de lido para a IA, o ecrã volta a mostrar tudo
        self.assertIn("ZQEXPORTACT", " ".join(i.label for i in scr.list.items))
        self.assertTrue(cr.shows_strava(scr))           # a imagem tem a atividade

    def test_option_lets_the_export_file_through_but_never_the_api(self):
        self.db.set("agent_strava_export", True)
        scr = self.open_day()
        text = payload_text(scr, self.db)
        self.assertIn("ZQEXPORTACT", text)
        for m in API_MARKS:
            self.assertNotIn(m, text, m)
        self.assertFalse(cr.shows_strava(scr))

    def test_imported_activity_screens(self):
        from perennia.ui.imported_screens import ImportedActivityScreen
        from perennia.ui.session_analysis import SessionAnalysis
        for scr in (ImportedActivityScreen(self.app, EXPORT_ID),
                    SessionAnalysis(self.app, "imported", EXPORT_ID)):
            self.app.push(scr)
            scr.enter()
            self.assertTrue(agent.strava_screen(scr))
            self.assertNotIn("ZQEXPORTACT", payload_text(scr, self.db))
            self.assertTrue(cr.shows_strava(scr))
            self.app.pop()
        self.db.set("agent_strava_export", True)
        scr = ImportedActivityScreen(self.app, EXPORT_ID)
        self.app.push(scr)
        scr.enter()
        self.assertIn("ZQEXPORTACT", payload_text(scr, self.db))

    def test_thresholds_for_the_ai_are_recomputed_and_not_saved(self):
        from perennia.core import thresholds as th
        th.refresh(self.db)
        saved = json.dumps(th.candidates(self.db), sort_keys=True)
        self.assertIn("ZQEXPORTACT", saved)              # no ecrã conta
        with ai_guard.scope(self.db):
            clean = json.dumps(th.candidates(self.db), sort_keys=True)
            self.assertNotIn("ZQEXPORTACT", json.dumps(th.summary(self.db)))
        self.assertNotIn("ZQEXPORTACT", clean)
        self.assertEqual(json.dumps(th.candidates(self.db), sort_keys=True), saved)

    def test_longevity_for_the_ai_is_recomputed(self):
        from perennia.core import longevity as lg
        lg.recalc(self.db)
        snap = json.dumps(lg.stored(self.db), sort_keys=True)
        with ai_guard.scope(self.db):
            clean = lg.current(self.db)
        self.assertIsInstance(clean, dict)
        self.assertEqual(json.dumps(lg.stored(self.db), sort_keys=True), snap)   # não guarda
        # as atividades do ficheiro entram nas doses do ecrã, mas não nas da IA
        own: list = []
        self.assertTrue(any(d.day == DAY for d in lg.imported_doses(self.db, own)))
        with ai_guard.scope(self.db):
            self.assertFalse(any(d.day == DAY for d in lg.imported_doses(self.db, own)))

    def test_calendar_and_lists_in_the_scope(self):
        from perennia.core import calendar_view as cv
        from perennia.core import garmin_sync as gs
        ids = {e.id for e in cv.sessions_between(self.db, DAY, DAY)}
        self.assertIn(EXPORT_ID, ids)
        self.assertIn(EXPORT_ID, {a["id"] for a in gs.activities(self.db)})
        with ai_guard.scope(self.db):
            self.assertNotIn(EXPORT_ID, {e.id for e in cv.sessions_between(self.db, DAY, DAY)})
            self.assertNotIn(EXPORT_ID, {a["id"] for a in gs.activities(self.db)})
        self.db.set("agent_strava_export", True)
        with ai_guard.scope(self.db):
            self.assertIn(EXPORT_ID, {a["id"] for a in gs.activities(self.db)})

    def test_advisor_facts_are_rebuilt_clean(self):
        from perennia.core.advice import Advice
        calls = []

        def make():
            calls.append(ai_guard.active())
            a = Advice("Teste")
            names = [e.title for e in __import__("perennia.core.calendar_view",
                                                 fromlist=["x"]).sessions_between(
                self.db, DAY, DAY)]
            a.data = {"atividades": names}
            return a
        adv = make()
        adv.remake = make
        self.assertIn("ZQEXPORTACT", json.dumps(adv.data, ensure_ascii=False))
        req = advisor.build_request(self.db, "coach", adv)
        self.assertNotIn("ZQEXPORTACT", json.dumps(req["content"], ensure_ascii=False))
        self.assertEqual(calls, [False, True])

    def test_screens_in_a_session_are_not_rebuilt(self):
        class S:
            IN_SESSION = True
            entered = 0

            def enter(self):
                S.entered += 1
        with ai_guard.scope(self.db):
            self.assertFalse(ai_guard.refresh_for_ai(S(), self.db))
        self.assertEqual(S.entered, 0)


class SweepTest(tg.GuiCase):
    """Todos os ecrãs (os que se abrem só com a aplicação e os que mostram dados do Strava):
    nenhuma marca do Strava no que seguiria para a IA."""

    SKIP = ("Session", "Popup", "Editor", "Picker", "Setup", "Run", "Live", "Summary")

    def test_no_strava_mark_reaches_the_ai(self):
        rid = seed(self)
        app, db = self.app, self.app.db
        import perennia.ui as ui
        from perennia.ui.app import Screen
        leaks: list[str] = []
        checked = [0]

        def check(where, scr):
            checked[0] += 1
            text = payload_text(scr, db)
            for m in API_MARKS + EXPORT_MARKS:
                if m in text:
                    leaks.append(f"{where}: {m}")

        def visit(name, make):
            base = list(app.stack)
            try:
                scr = make()
                app.push(scr)
                scr = app.current
                scr.enter()
            except Exception:
                app.stack[:] = base
                return
            try:
                n = len(scr.tab_labels()) if getattr(scr, "tabs", None) is not None else 1
            except Exception:
                n = 1
            for t in range(n):
                try:
                    if n > 1:
                        scr.set_tab(t)
                    check(f"{name}[{t}]", scr)
                except Exception:
                    pass
            app.stack[:] = base

        for m in pkgutil.iter_modules(ui.__path__):
            mod = importlib.import_module(f"perennia.ui.{m.name}")
            for n, c in vars(mod).items():
                if not (inspect.isclass(c) and issubclass(c, Screen)
                        and c.__module__ == mod.__name__) or any(k in n for k in self.SKIP):
                    continue
                try:
                    ps = list(inspect.signature(c.__init__).parameters.values())[1:]
                except (TypeError, ValueError):
                    continue
                req = [p.name for p in ps if p.default is p.empty
                       and p.kind == p.POSITIONAL_OR_KEYWORD]
                if req == ["app"]:
                    visit(n, lambda c=c: c(app))
        from perennia.ui import calendar_screens as cs
        from perennia.ui import day_popups as dp
        from perennia.ui import endurance_screens as es
        from perennia.ui import imported_screens as im
        from perennia.ui import ride_report_screens as rr
        from perennia.ui import route_screens as rs
        from perennia.ui import segment_screens as ss
        from perennia.ui import session_analysis as sa
        from perennia.ui import stats_screens as st
        for sp in ("running", "rowing", "swimming"):
            visit(f"SportStats:{sp}", lambda sp=sp: st.SportStatsScreen(app, sp))
            visit(f"EnduranceHub:{sp}", lambda sp=sp: es.EnduranceHub(app, sp))
        visit("DayScreen", lambda: cs.DayScreen(app, DAY))
        visit("DayPopup", lambda: dp.DayPopup(app, DAY))
        visit("LoadDayPopup", lambda: dp.LoadDayPopup(app, DAY))
        visit("Imported", lambda: im.ImportedActivityScreen(app, EXPORT_ID))
        visit("RouteOverview", lambda: rs.RouteOverview(app, self.route_id))
        visit("SessionAnalysis", lambda: sa.SessionAnalysis(app, "ride", rid))
        visit("RideInfographics", lambda: rr.RideInfographics(app, rid))
        visit("SegmentDetail", lambda: ss.SegmentDetail(app, "strava", 777))
        visit("LibrarySegment", lambda: ss.LibrarySegmentDetail(app, 888))
        # o Treinador e o Assistente de saúde (o pedido ao agente online)
        from perennia.core import coach
        from perennia.core import health_assistant as ha
        makers = {"hoje": lambda: coach.suggest_today(db),
                  "longevidade": lambda: coach.longevity_path(db),
                  "recuperacao": lambda: ha.recovery(db)}
        for nm in ("overview", "training", "habits", "body"):
            makers[nm] = lambda nm=nm: ha.component(db, nm)
        for nm, mk in makers.items():
            adv = mk()
            adv.remake = mk
            text = json.dumps(advisor.build_request(db, "coach", adv)["content"],
                              ensure_ascii=False, default=str)
            for m in API_MARKS + EXPORT_MARKS:
                if m in text:
                    leaks.append(f"advisor {nm}: {m}")
        self.assertGreater(checked[0], 150)               # percorreu mesmo a aplicação
        self.assertEqual(leaks, [])


if __name__ == "__main__":
    unittest.main()
