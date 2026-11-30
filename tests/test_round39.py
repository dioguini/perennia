"""Ronda 39: listas com páginas fáceis, o «Só importar» que dizia nada, o calendário com cores
por desporto (com legenda), a coluna da semana e o filtro, os importados na mesma vista e com
a etiqueta da origem, o Histórico em Calendário/Lista, o ginásio por modalidade e o apagar de
treinos (um a um e em bulk)."""
from __future__ import annotations

import importlib
import sys
import unittest
from datetime import date, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tests import pyglet_stub  # noqa: E402

pyglet_stub.install()

from pyglet.window import key  # noqa: E402

from perennia.core import calendar_view as cv  # noqa: E402
from perennia.core import garmin_sync as gs  # noqa: E402
from perennia.core import options as opt_mod  # noqa: E402
from perennia.ui import widgets as wd  # noqa: E402

tg = sys.modules.get("test_gui") or importlib.import_module("tests.test_gui")
tc = sys.modules.get("test_connect") or importlib.import_module("tests.test_connect")


def add_imported(db, aid="garmin:1", sport="running", source="garmindb", secs=2700.0,
                 tss=None, when=None):
    gs.ensure(db)
    when = when or datetime.now().replace(hour=7, minute=0, second=0, microsecond=0)
    db.conn.execute(
        "INSERT INTO synced_activities(id, source, sport, name, started_at, elapsed_s,"
        " moving_s, distance_m, avg_hr, tss) VALUES (?,?,?,?,?,?,?,?,?,?)",
        (aid, source, sport, "Treino importado", when.isoformat(timespec="seconds"), secs,
         secs, 8000.0, 150.0, tss))
    db.conn.commit()
    return when.date()


class TestPager(unittest.TestCase):
    def test_page_buttons_always_in_the_same_place(self):
        view = wd.ListView(48, 600, 700, visible_rows=5)
        view.page_x = 180
        view.set_items([wd.Item(str(i)) for i in range(25)])      # 2 colunas de 5 → 3 páginas
        self.assertEqual(view.pages, 3)
        self.assertEqual(view.pg_text.text, "Página 1 de 3")
        rects = list(view._page_rects)
        self.assertEqual([s for s, _x, _w in rects], [-1, 1])
        self.assertEqual(rects[0][1], 180)                          # à direita do Voltar
        self.assertGreater(view.page_w, 0)
        # ▶ com o rato: a página seguinte, sem percorrer a lista
        step, x, w = rects[1]
        self.assertTrue(view.on_mouse_press(x + w / 2, view.bar_y + 10))
        self.assertEqual(view.pg_text.text, "Página 2 de 3")
        self.assertEqual(view.index, 10)
        self.assertEqual([r[:3] for r in view._page_rects], rects)  # não mudaram de sítio
        self.assertTrue(view.page(1))
        self.assertEqual(view.pg_text.text, "Página 3 de 3")
        self.assertFalse(view.page(1))                              # não há mais
        self.assertTrue(view.page(-1))
        self.assertEqual(view.index, 10)

    def test_no_pager_when_everything_fits(self):
        view = wd.ListView(48, 600, 700, visible_rows=5)
        view.set_items([wd.Item(str(i)) for i in range(4)])
        self.assertEqual(view.pg_text.text, "")
        self.assertEqual(view.page_w, 0)
        self.assertEqual(view._page_rects, [])


class TestPagerOnScreens(tg.GuiCase):
    def test_ctrl_down_changes_page_and_footer_moves(self):
        a = self.app
        for i in range(60):
            a.db.insert_workout(f"Treino {i:02d}", [], "zwo")
        self.screen().tab_named("Lista de treinos")
        scr = self.screen()
        self.assertGreater(scr.list.pages, 1)
        a._on_draw()
        x0 = scr.chrome.footer.x
        self.assertGreaterEqual(x0, scr.list.page_x + scr.list.PAGER_W)   # o rodapé desvia-se
        a._on_key_press(key.DOWN, key.MOD_CTRL)
        self.assertIn("Página 2 de", scr.list.pg_text.text)
        a._on_key_press(key.PAGEUP, key.MOD_CTRL)
        self.assertIn("Página 1 de", scr.list.pg_text.text)


class TestImportOnly(tg.GuiCase):
    def test_without_databases_it_says_why(self):
        scr = self.open_sync("GarminDB")
        item = next(i for i in scr.list.items if i.label == "Só importar")
        self.assertTrue(item.enabled)                         # já não fica morto
        o_cli = gs.importers.garmindb_cli
        gs.importers.garmindb_cli = lambda: "/x/garmindb_cli"
        try:
            item.action()
        finally:
            gs.importers.garmindb_cli = o_cli
        self.assertIn("Não há nada para importar", self.app._message)
        self.assertIn("Sincronizar agora", self.app._message)
        item.action()                                         # sem o GarminDB: diz isso também
        self.assertIn("Ainda não há bases para importar", self.app._message)

    def test_with_databases_it_imports(self):
        tc.make_garmindb(gs.db_dir(self.app.db))
        scr = self.open_sync("GarminDB")
        self.pick("Só importar")
        self.assertEqual(scr.sync.last_report["days"], 2)


class TestCalendarColours(tg.GuiCase):
    def test_colours_come_from_the_options(self):
        self.assertEqual(cv.color_name("cycling"), "black")
        self.assertEqual(cv.color_name("running"), "red")
        self.assertEqual(cv.SPORT_COLORS["running"], cv.PALETTE["red"][0])
        self.app.db.set("calendar_color_running", "orange")
        opt_mod.apply(self.app.db)
        try:
            self.assertEqual(cv.sport_color("running"), cv.PALETTE["orange"][0])
            leg = dict((s, n) for s, _c, n in cv.legend())
            self.assertEqual(leg["running"], "laranja")
            self.assertEqual(leg["cycling"], "preto")
        finally:
            self.app.db.set("calendar_color_running", "red")
            opt_mod.apply(self.app.db)

    def test_every_colour_choice_is_in_the_palette(self):
        for k in cv.COLOR_SPORTS:
            o = opt_mod.BY_KEY[f"calendar_color_{k}"]
            self.assertEqual({c[0] for c in o.choices}, set(cv.PALETTE))

    def test_week_column_and_sport_filter(self):
        from perennia.ui.calendar_screens import CalendarScreen
        db = self.app.db
        day = add_imported(db, "a:1", "running", secs=3600.0, tss=60.0)
        add_imported(db, "a:2", "cycling", secs=1800.0, tss=40.0)
        data = cv.month_data(db, day.year, day.month)
        wk = next(s for w, s in zip(data["weeks"], data["summaries"]) if day in w)
        self.assertEqual(dict(wk.split()), {"running": 3600.0, "cycling": 1800.0})
        only = cv.month_data(db, day.year, day.month, "cycling")
        self.assertEqual([e.sport for e in only["by_day"][day]], ["cycling"])
        scr = CalendarScreen(self.app, day)
        self.app.push(scr)
        lines = [t for t, _c, _s in scr.week_lines(wk)]
        self.assertTrue(any(x.startswith("Forma") and "CTL" in x and "ATL" in x
                            for x in lines), lines)
        self.assertTrue(any(x.startswith("Corrida") for x in lines), lines)
        self.assertEqual(scr.week_lines(wk)[0][0], "1:30:00")          # total da semana
        many = [("1:00", None, None)] + [(f"D{i}", None, "running") for i in range(5)]
        fitted = scr.fit_week_lines(many, 4)
        self.assertEqual(len(fitted), 4)
        self.assertTrue(fitted[-1][0].startswith("+3: "))          # os que sobram, juntos
        legend = [lab.text for _r, lab in scr.legend if lab.text]
        self.assertIn("Ciclismo", legend)
        # o filtro: uma lista pendente (D, ou o botão «Desporto ▾»)
        self.press(key.D)
        self.pick("Ciclismo")
        self.assertEqual(scr.sport, "cycling")
        self.assertEqual([e.sport for e in scr.data["by_day"][day]], ["cycling"])
        self.assertIn("Ciclismo", scr.chrome.title.text)


class TestImportedLikeOwnSessions(tg.GuiCase):
    def test_source_tag_and_same_view(self):
        from perennia.core import feedback as fbm
        from perennia.core import tags
        from perennia.ui.calendar_screens import DayScreen
        from perennia.ui.session_analysis import SessionAnalysis
        db = self.app.db
        day = add_imported(db, "garmin:7", "running", tss=50.0)
        add_imported(db, "tp:1", "cycling", source="trainingpeaks", tss=70.0)
        fbm.analyse_imported(db)                       # o que corre depois de cada importação
        self.assertIn("Garmin", tags.labels(tags.load(db, "running", "garmin:7")))
        self.assertIn("Imported", tags.labels(tags.load(db, "running", "garmin:7")))
        self.assertIn("TrainingPeaks", tags.labels(tags.load(db, "cycling", "tp:1")))
        self.assertEqual(tags.tag_imported(db), 0)     # só uma vez
        scr = DayScreen(self.app, day)
        self.app.push(scr)
        self.pick("Treino importado")
        an = self.screen()
        self.assertIsInstance(an, SessionAnalysis)
        self.assertEqual(an.tab_labels(), ["Geral", "Feedback", "Análise do treino",
                                           "Infográficos"])
        rows = {i.label: i.value for i in an.list.items}
        self.assertEqual(rows["Tipo de sessão"], "Importada")
        self.assertIn("Garmin", rows["Etiquetas"])
        self.assertEqual(rows["Origem"], "Garmin")
        for i in range(4):                             # todos os separadores abrem
            an.set_tab(i)
        self.assertIsNotNone(an.fb)                    # o feedback preenche-se como nas outras


class TestHistoryViews(tg.GuiCase):
    def test_calendar_by_default_and_list(self):
        from perennia.ui.calendar_screens import HistoryScreen
        db = self.app.db
        day = add_imported(db, "g:1", "cycling", tss=40.0)
        add_imported(db, "g:2", "running")
        self.pick("Histórico")
        scr = self.screen()
        self.assertIsInstance(scr, HistoryScreen)
        self.assertEqual(scr.view, "calendar")
        self.assertEqual(scr.sport, "cycling")
        self.assertEqual([e.sport for e in scr.data["by_day"][day]], ["cycling"])
        self.assertIn("Histórico · Ciclismo", scr.chrome.title.text)
        self.press(key.L)
        self.assertEqual(scr.view, "list")
        self.assertTrue(any("Treino importado" in i.label for i in scr.list.items))
        self.pick("Calendário")
        self.assertEqual(scr.view, "calendar")
        self.press(key.ESCAPE)
        self.assertNotIsInstance(self.screen(), HistoryScreen)

    def test_default_view_is_an_option(self):
        from perennia.ui.calendar_screens import HistoryScreen
        self.app.db.set("history_default_view", "list")
        self.pick("Histórico")
        self.assertIsInstance(self.screen(), HistoryScreen)
        self.assertEqual(self.screen().view, "list")


class TestGymLibrary(tg.GuiCase):
    def gym(self):
        self.press(key.ESCAPE)
        self.pick("Ginásio")
        self.screen().tab_named("Lista de treinos")
        return self.screen()

    def test_grouped_by_modality_with_filter(self):
        from perennia.core import gym
        db = self.app.db
        gym.save_plan(db, None, "HIIT curto", None, [], "hiit")
        gym.save_plan(db, None, "Mobilidade da manhã", None, [], "mobility")
        scr = self.gym()
        heads = [i.label for i in scr.list.items if i.header]
        self.assertIn("HIIT", heads)
        self.assertIn("Mobilidade", heads)
        self.pick("Modalidade")
        self.pick("HIIT (")                            # «HIIT (n)»: quantos tem
        names = [i.label for i in scr.list.items if not i.header and not i.button]
        self.assertIn("HIIT curto", names)
        self.assertNotIn("Mobilidade da manhã", names)

    def test_delete_one_and_bulk(self):
        from perennia.core import gym
        db = self.app.db
        for n in ("A", "B", "C"):
            gym.save_plan(db, None, f"Treino {n}", None, [], "strength")
        scr = self.gym()
        before = len(gym.workouts(db))
        # um a um: Del (ou «Apagar») pergunta antes
        self.select("Treino A")
        self.press(key.DELETE)
        self.pick("Apagar")
        self.assertEqual(len(gym.workouts(db)), before - 1)
        # em bulk: marcar vários e apagar de uma vez (o escolhido já vem marcado)
        self.select("Treino B")
        self.pick("Apagar em bulk")
        self.assertEqual(len(scr.bulk), 1)
        self.pick("☑ Treino B")                       # desmarca
        self.assertEqual(scr.bulk, set())
        self.pick("☐ Treino B")
        self.pick("☐ Treino C")
        self.assertEqual(len(scr.bulk), 2)
        go = next(i for i in scr.list.items if i.data == "bulk_go")
        self.assertEqual(go.label, "Apagar 2")
        go.action()
        self.pick("Apagar")
        self.assertIsNone(scr.bulk)
        self.assertEqual(len(gym.workouts(db)), before - 3)

    def test_bulk_on_cycling_and_cancel(self):
        db = self.app.db
        for i in range(3):
            db.insert_workout(f"ERG {i}", [], "zwo")
        self.screen().tab_named("Lista de treinos")
        scr = self.screen()
        self.pick("Apagar em bulk")
        self.pick("Marcar a página")
        self.assertGreaterEqual(len(scr.bulk), 3)
        self.press(key.ESCAPE)                         # Esc sai do modo bulk sem apagar
        self.assertIsNone(scr.bulk)
        self.assertEqual(len([w for w in db.workouts() if w["name"].startswith("ERG")]), 3)


if __name__ == "__main__":
    unittest.main()
