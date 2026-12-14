"""Ronda 54: Saúde → Pirâmide alimentar (as vezes do diário ao lado da pirâmide de 2026)."""
from __future__ import annotations

import importlib
import shutil
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from tests import pyglet_stub  # noqa: F401

from perennia.core import backup, health, options
from perennia.core import food_pyramid as fp
from perennia.core import health_assistant as ha
from perennia.core import health_catalog as hc
from perennia.core.db import Database
from perennia.core.i18n import PT, set_language

tg = sys.modules.get("test_gui") or importlib.import_module("tests.test_gui")

T = date.today()


class Base(unittest.TestCase):
    def setUp(self):
        set_language(PT)
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.db = Database(self.tmp / "perennia.db")
        self.addCleanup(self.db.close)
        health.seed(self.db)
        hc.seed(self.db)

    def mid(self, key: str) -> int:
        return health.metric_by_key(self.db, key)["id"]

    def put(self, key: str, value, days_ago: int = 0) -> None:
        health.set_value(self.db, T - timedelta(days=days_ago), self.mid(key), value)


class TestReference(Base):
    def test_ranges_and_options(self):
        self.assertEqual(fp.parse_range("3-4"), (3, 4))
        self.assertEqual(fp.parse_range("2,5 – 3"), (2.5, 3))
        self.assertEqual(fp.parse_range("4-2"), (2, 4))
        self.assertIsNone(fp.parse_range(""))
        self.assertIsNone(fp.parse_range("1 2 3"))
        g = fp.BY_KEY
        self.assertEqual(fp.target(self.db, g["protein"]), (3, 4))
        self.assertEqual(fp.target(self.db, g["dairy"]), (3, 3))
        self.assertEqual(fp.target(self.db, g["grains"]), (2, 4))
        self.assertIsNone(fp.target(self.db, g["fats"]))
        self.assertIsNone(fp.target(self.db, g["sugar"]))            # «o menos possível»
        self.assertEqual(fp.target_short(self.db, g["sugar"]), "o menos possível")
        self.db.set("food_target_dairy", "lixo")
        self.assertEqual(fp.target(self.db, g["dairy"]), (3, 3))      # a de origem
        self.db.set("food_red_meat_week_max", 3)
        self.assertEqual(fp.target(self.db, g["red_meat"]), (0, 3))
        self.assertEqual(fp.target_short(self.db, g["red_meat"]), "máx. 3")
        for k in ("food_window_days", "food_min_days", "food_target_protein",
                  "food_limit_alcohol_week"):
            self.assertEqual(options.BY_KEY[k].group, "food")

    def test_the_pyramid_is_inverted(self):
        self.assertEqual([g.key for g in fp.PYRAMID],
                         ["protein", "dairy", "vegetables", "fruit", "fats", "grains"])


class TestWhatCounts(Base):
    def test_defaults_from_the_log_and_your_names(self):
        self.assertEqual(fp.entries(self.db, fp.BY_KEY["red_meat"]),
                         ["red_meat_lunch", "red_meat_dinner"])
        self.assertEqual(fp.entries(self.db, fp.BY_KEY["ultra"]),
                         ["lunch_type=fast food", "dinner_type=fast food"])
        self.assertEqual(fp.entries(self.db, fp.BY_KEY["dairy"]), [])
        lat = fp.new_count_metric(self.db, "Laticínios")
        ref = fp.new_count_metric(self.db, "Cereais refinados")
        integ = fp.new_count_metric(self.db, "Pão integral")
        leg = fp.new_count_metric(self.db, "Leguminosas")
        self.assertEqual(health.metric_by_key(self.db, lat)["grp"], "food")
        self.assertEqual(fp.new_count_metric(self.db, "laticinios"), lat)   # não duplica
        self.assertIn(lat, fp.entries(self.db, fp.BY_KEY["dairy"]))
        self.assertIn(ref, fp.entries(self.db, fp.BY_KEY["refined"]))
        self.assertNotIn(ref, fp.entries(self.db, fp.BY_KEY["grains"]))      # empate: refinados
        self.assertIn(integ, fp.entries(self.db, fp.BY_KEY["grains"]))
        self.assertIn(leg, fp.entries(self.db, fp.BY_KEY["legumes"]))
        # «Comi legumes ao almoço?» é dos legumes, não das leguminosas
        self.assertNotIn("veg_lunch", fp.entries(self.db, fp.BY_KEY["legumes"]))
        with self.assertRaises(ValueError):
            fp.new_count_metric(self.db, "  ")

    def test_choose_what_counts_and_go_back_to_automatic(self):
        fp.set_entries(self.db, "dairy", ["coffee", "nao_existe", "lunch_type=caseiro"])
        self.assertEqual(fp.entries(self.db, fp.BY_KEY["dairy"]),
                         ["coffee", "lunch_type=caseiro"])
        fp.set_entries(self.db, "dairy", [])
        self.assertEqual(fp.entries(self.db, fp.BY_KEY["dairy"]), [])
        fp.set_entries(self.db, "dairy", None)
        self.assertEqual(fp.entries(self.db, fp.BY_KEY["dairy"]), [])
        with self.assertRaises(ValueError):
            fp.set_entries(self.db, "nada", [])
        keys = [k for k, _l in fp.choices_for(self.db)]
        self.assertIn("lunch_type=fast food", keys)
        self.assertNotIn("lunch", keys)                               # texto não conta
        self.assertIn("food_pyramid_map", backup.HEALTH_SETTINGS)


class TestTally(Base):
    def test_counts_per_logged_day_and_the_same_thing_twice(self):
        lat = fp.new_count_metric(self.db, "Laticínios")
        for i in range(10):
            self.put("red_meat_lunch", i % 2 == 0, i)
            self.put("veg_lunch", True, i)
            self.put("veg_dinner", i < 5, i)
            self.put(lat, 3, i)
        self.put("alcohol", 2)
        self.put("alcohol_lunch", True)
        self.put("lunch_type", "fast food")
        self.put("lunch_type", "caseiro", 1)
        t = fp.tally(self.db, 30)
        self.assertEqual(t["logged"], 10)
        g = t["groups"]
        self.assertEqual(g["vegetables"]["total"], 15)
        self.assertAlmostEqual(g["vegetables"]["per_day"], 1.5)
        self.assertEqual(g["vegetables"]["status"], "below")
        self.assertEqual(g["dairy"]["status"], "in")
        self.assertEqual(g["red_meat"]["total"], 5)
        self.assertAlmostEqual(g["red_meat"]["per_week"], 3.5)
        self.assertEqual(g["protein"]["total"], 5)                   # a soma das fontes
        self.assertEqual(g["alcohol"]["total"], 2)                   # 2 bebidas, não 3
        self.assertEqual(g["ultra"]["total"], 1)
        self.assertEqual(g["ultra"]["status"], "limit")
        self.assertEqual(g["sugar"]["status"], "empty")              # nunca respondido
        self.assertEqual(g["eggs"]["status"], "none")                # nada conta
        self.db.set("food_red_meat_week_max", 3)
        self.assertEqual(fp.tally(self.db, 30)["groups"]["red_meat"]["status"], "above")
        self.assertEqual([x.key for x in fp.above_limit(fp.tally(self.db, 30))], ["red_meat"])
        self.assertIn("vegetables", [x.key for x in fp.below_reference(t)])
        # o período conta
        self.assertEqual(fp.tally(self.db, 7)["logged"], 7)
        self.assertGreater(fp.share(g["dairy"]), 0.99)

    def test_few_days_do_not_judge(self):
        self.put("veg_lunch", True)
        t = fp.tally(self.db, 30)
        self.assertFalse(t["enough"])
        self.assertEqual(t["groups"]["vegetables"]["status"], "few")
        self.db.set("food_min_days", 1)
        self.assertEqual(fp.tally(self.db, 30)["groups"]["vegetables"]["status"], "below")

    def test_assistant_reads_it(self):
        for i in range(7):
            self.put("veg_lunch", True, i)
            self.put("sweets_snack", True, i)
        a = ha.component(self.db, "habits", T)
        self.assertIn("Abaixo da pirâmide de 2026: legumes 1/dia", a.as_text())
        self.assertIn("piramide_2026", a.data["habitos"])
        self.assertEqual(a.tone, "warn")
        s = fp.summary(self.db, 30)
        self.assertEqual(s["dias_com_registo"], 7)
        self.assertEqual(s["grupos"]["sugar"]["por_semana"], 7)


class TestFoodUI(tg.GuiCase):
    def setUp(self):
        super().setUp()
        db = self.app.db
        health.seed(db)
        hc.seed(db)
        self.lat = fp.new_count_metric(db, "Laticínios")
        for i in range(8):
            d = T - timedelta(days=i)
            health.set_value(db, d, health.metric_by_key(db, "veg_lunch")["id"], True)
            health.set_value(db, d, health.metric_by_key(db, self.lat)["id"], 2)

    def open_tab(self):
        from perennia.ui import health_screens as hs
        self.app.push(hs.HealthMenu(self.app))
        m = self.screen()
        self.assertTrue(m.tab_named("Pirâmide alimentar"))
        return m

    def test_tab_period_and_rows(self):
        m = self.open_tab()
        rows = {i.label: i for i in m.list.items}
        self.assertIn("8 dias com registo", rows["Período"].value)
        self.assertEqual(rows["Laticínios"].value, "2/dia · ref. 3")
        self.assertIn("abaixo", rows["Laticínios"].detail)
        self.assertIn("nada conta ainda", rows["Fruta"].detail)
        rows["Período"].dropdown.on_pick(fp.WINDOWS.index(7))
        rows = {i.label: i for i in m.list.items}
        self.assertIn("7 dias com registo", rows["Período"].value)

    def test_what_counts_popup_and_new_question(self):
        from perennia.ui.pickers import MultiChoicePopup
        m = self.open_tab()
        m.list.select_data(("group", "fruit"))
        m.list.activate()
        pop = self.screen()
        self.assertIsInstance(pop, MultiChoicePopup)
        new = pop.on_add("Fruta")
        self.assertIn("fruta", [k for k, _l in new])
        pop.selected = ["fruta", "veg_lunch"]
        pop._ok() if hasattr(pop, "_ok") else None
        self.assertEqual(fp.entries(self.app.db, fp.BY_KEY["fruit"]), ["fruta", "veg_lunch"])
        rows = {i.label: i for i in self.screen().list.items}
        self.assertIn("conta: Fruta", rows["Fruta"].detail)

    def test_pyramid_screen_and_guide(self):
        from perennia.ui.food_screens import FoodGuideScreen, FoodPyramidScreen
        self.open_tab()
        self.pick("Ver a pirâmide")
        scr = self.screen()
        self.assertIsInstance(scr, FoodPyramidScreen)
        self.assertEqual(scr.t["logged"], 8)
        texts = [getattr(x, "text", "") for x in scr._keep]
        self.assertIn("Laticínios", texts)
        self.assertTrue(any("2/dia · ref. 3 · abaixo" in t for t in texts))
        names, cur = scr.choice_options("range")
        scr.choice_pick("range", names.index("7 dias"))
        scr.enter()
        self.assertEqual(scr.t["logged"], 7)
        scr.on_resize(1024, 640)
        scr.draw()
        self.assertIn("grupos", scr.agent_data())
        self.app.pop()
        self.pick("Como se conta")
        self.assertIsInstance(self.screen(), FoodGuideScreen)


if __name__ == "__main__":
    unittest.main()
