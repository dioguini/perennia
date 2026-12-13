"""Ronda 52: Saúde → Medições corporais (pregas, perímetros e a composição corporal)."""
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
from perennia.core import body as bd
from perennia.core import health_assistant as ha
from perennia.core.db import Athlete, Database
from perennia.core.i18n import PT, set_language

tg = sys.modules.get("test_gui") or importlib.import_module("tests.test_gui")

TODAY = date.today()
BIRTH = (TODAY - timedelta(days=round(33.5 * 365.25))).isoformat()        # 33 anos hoje
# um homem com 7 pregas e os perímetros da Marinha
SEVEN = {"chest": [10, 10.5], "midaxillary": [10, 10], "triceps": [9, 9.5],
         "subscapular": [12, 12], "abdominal": [20, 21, 20], "suprailiac": [12, 12.5],
         "thigh": [14, 14], "biceps": [5, 5]}
TAPE = {"neck": [38], "abdomen": [86], "waist": [82], "hips": [98]}

class Base(unittest.TestCase):
    def setUp(self):
        set_language(PT)
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.db = Database(self.tmp / "perennia.db")
        self.addCleanup(self.db.close)
        self.db.save_athlete(Athlete(name="D", birth_year=int(BIRTH[:4]), birth_date=BIRTH,
                                     weight_kg=78.0))
        bd.set_height(self.db, 180)

    def save(self, day=TODAY, values=None, **kw):
        kw.setdefault("weight_kg", 78.0)
        return bd.save_session(self.db, None, day=day, values=values or dict(SEVEN, **TAPE),
                               protocol=kw.pop("protocol", "jp7"), **kw)

# ====================================================================== fórmulas

class TestFormulas(unittest.TestCase):
    def test_density_equations_match_hand_calculations(self):
        # JP3 homem, soma 40 mm, 33 anos
        d = bd.density_jp3(40, 33, "male")
        self.assertAlmostEqual(d, 1.10938 - 0.0008267 * 40 + 0.0000016 * 1600
                               - 0.0002574 * 33, places=9)
        self.assertAlmostEqual(bd.siri(d), 495 / d - 450)
        self.assertAlmostEqual(bd.brozek(d), 457 / d - 414.2)
        self.assertAlmostEqual(bd.siri(d), 12.45, places=1)
        self.assertGreater(bd.density_jp7(80, 40, "male"), bd.density_jp7(120, 40, "male"))
        self.assertNotEqual(bd.density_jp3(40, 33, "female"), d)

    def test_durnin_womersley_uses_the_age_band(self):
        self.assertAlmostEqual(bd.density_dw4(40, 25, "male"), 1.1631 - 0.0632 * 1.6020599913,
                               places=6)
        self.assertAlmostEqual(bd.density_dw4(40, 35, "male"), 1.1422 - 0.0544 * 1.6020599913,
                               places=6)
        self.assertAlmostEqual(bd.density_dw4(40, 55, "female"),
                               1.1339 - 0.0645 * 1.6020599913, places=6)

    def test_navy_needs_height_and_the_right_girths(self):
        man = bd.navy({"neck": 38, "abdomen": 86}, 180, "male")
        self.assertAlmostEqual(man, 495 / (1.0324 - 0.19077 * 1.6812412374
                                           + 0.15456 * 2.2552725051) - 450, places=4)
        self.assertIsNone(bd.navy({"neck": 38, "abdomen": 86}, None, "male"))
        self.assertIsNone(bd.navy({"neck": 34, "waist": 70}, 165, "female"))     # sem anca
        self.assertIsNotNone(bd.navy({"neck": 34, "waist": 70, "hips": 96}, 165, "female"))

    def test_readings(self):
        self.assertEqual(bd.parse_readings("12 12,5; 13/14 15 16"), [12, 12.5, 13, 14, 15])
        self.assertEqual(bd.site_value([12, 13, 20], "median"), 13)
        self.assertAlmostEqual(bd.site_value([12, 13, 20], "mean"), 15)
        self.assertEqual(bd.site_value([12, 13], "median"), 12.5)
        self.assertIsNone(bd.site_value([]))
        self.assertEqual(bd.fmt_num(12.0), "12")
        self.assertEqual(bd.fmt_num(12.25, 2), "12,25")
        self.assertEqual(bd.protocol_sites("jp3", "female"), ("triceps", "suprailiac", "thigh"))
        self.assertEqual(bd.protocol_sites("tape", "male"), ())

# ====================================================================== guardar e calcular

class TestSessions(Base):
    def test_result_with_every_formula_and_the_composition(self):
        sid = self.save()
        s = bd.session(self.db, sid)
        self.assertEqual(s["values"]["abdominal"]["readings"], [20, 21, 20])
        self.assertEqual(s["values"]["abdominal"]["value"], 20)          # a mediana
        res = bd.result(self.db, s)
        self.assertEqual([e["method"] for e in res["estimates"]], ["jp7", "jp3", "dw4", "navy"])
        self.assertEqual(res["main"]["method"], "jp7")
        self.assertAlmostEqual(res["fat_kg"] + res["lean_kg"], 78.0)
        self.assertAlmostEqual(res["bmi"], 78 / 1.8 ** 2)
        self.assertAlmostEqual(res["whtr"], 82 / 180)
        self.assertAlmostEqual(res["whr"], 82 / 98)
        self.assertAlmostEqual(res["ffmi"], res["lean_kg"] / 1.8 ** 2)
        self.assertEqual(res["category"], "athlete")
        lo, hi = res["range"]
        self.assertLess(lo, hi)

    def test_options_choose_the_formula_and_the_categories(self):
        s = bd.session(self.db, self.save())
        self.db.set("body_fat_method", "navy")
        self.assertEqual(bd.result(self.db, s)["main"]["method"], "navy")
        self.db.set("body_density_eq", "brozek")
        self.db.set("body_fat_method", "jp3")
        r = bd.result(self.db, s)
        self.assertAlmostEqual(r["bf"], bd.brozek(r["main"]["density"]))
        self.db.set("body_cat_male", "5/8/10/12")
        self.assertEqual(bd.result(self.db, s)["category"], "high")
        self.db.set("body_cat_male", "coisa estragada")
        self.assertEqual(bd.categories(self.db, "male"), [6, 14, 18, 25])
        # uma fórmula que as medidas não permitem: usa a melhor e diz o que falta
        sid = self.save(values=TAPE, protocol="tape")
        self.db.set("body_fat_method", "jp7")
        r = bd.result(self.db, bd.session(self.db, sid))
        self.assertEqual(r["main"]["method"], "navy")
        self.assertIn("Peitoral", r["wanted_missing"])

    def test_without_height_or_age_some_things_wait(self):
        bd.set_height(self.db, 0)
        r = bd.result(self.db, bd.session(self.db, self.save()))
        self.assertNotIn("navy", [e["method"] for e in r["estimates"]])
        self.assertIsNone(r["bmi"])
        self.assertIsNone(r["whtr"])
        self.assertIn("altura", bd.missing_for({"neck": 38, "abdomen": 86},
                                               bd.profile(self.db), "navy"))
        ath = self.db.athlete()
        ath.birth_date, ath.birth_year = None, None
        self.db.save_athlete(ath)
        r = bd.result(self.db, bd.session(self.db, self.save()))
        self.assertIsNone(r["main"])

    def test_age_is_the_age_on_the_measurement_day(self):
        b = date.fromisoformat(BIRTH)
        before = b.replace(year=b.year + 30) - timedelta(days=1)
        self.assertEqual(bd.age_on(self.db, before), 29)
        self.assertEqual(bd.age_on(self.db, b.replace(year=b.year + 30)), 30)

    def test_validation(self):
        with self.assertRaisesRegex(ValueError, "Abdominal: 200"):
            self.save(values={"abdominal": [200]})
        with self.assertRaisesRegex(ValueError, "pelo menos"):
            bd.save_session(self.db, None, day=TODAY, values={}, weight_kg=78)
        with self.assertRaisesRegex(ValueError, "futuro"):
            self.save(day=TODAY + timedelta(days=1))
        with self.assertRaisesRegex(ValueError, "peso"):
            self.save(weight_kg=500)
        self.assertEqual(bd.sessions(self.db), [])

    def test_changes_and_caliper_warning(self):
        self.save(day=TODAY - timedelta(days=28), caliper="Harpenden")
        later = dict(SEVEN, **TAPE)
        later["abdominal"], later["waist"] = [16, 16], [80]
        sid = self.save(values=later, caliper="Accu-Measure", weight_kg=77.0)
        ch = bd.changes(self.db, bd.session(self.db, sid))
        self.assertEqual(ch["days"], 28)
        self.assertLess(ch["bf"], 0)
        self.assertEqual(ch["sites"]["waist"], -2)
        self.assertTrue(ch["caliper_changed"])
        self.assertEqual(ch["weight_kg"], -1)
        self.assertEqual(bd.changes(self.db, bd.sessions(self.db)[-1]), {})

    def test_series_oldest_first(self):
        self.save(day=TODAY - timedelta(days=10))
        self.save(values=dict(SEVEN, abdominal=[15, 15]))
        bf = bd.series(self.db, "bf")
        self.assertEqual([d for d, _v in bf], [TODAY - timedelta(days=10), TODAY])
        self.assertGreater(bf[0][1], bf[1][1])
        self.assertEqual([v for _d, v in bd.series(self.db, "site:abdominal")], [20, 15])
        self.assertEqual(len(bd.series(self.db, "bf", days=5)), 1)
        self.assertEqual(len(bd.series(self.db, "site:waist")), 1)

    def test_instruments(self):
        self.assertEqual(bd.set_instruments(self.db, "caliper",
                                            [" Harpenden ", "harpenden", "", "Slim Guide"]),
                         ["Harpenden", "Slim Guide"])
        self.assertEqual(bd.instruments(self.db, "caliper"), ["Harpenden", "Slim Guide"])
        with self.assertRaises(ValueError):
            bd.set_instruments(self.db, "tape", [f"fita {i}" for i in range(20)])

class TestDiaryAndAssistant(Base):
    def daily(self, key_):
        m = health.metric_by_key(self.db, key_)
        r = self.db.conn.execute("SELECT num, source FROM daily_values WHERE metric_id = ? AND"
                                 " day = ?", (m["id"], TODAY.isoformat())).fetchone()
        return tuple(r) if r else None

    def test_measurement_goes_to_the_diary_without_replacing_yours(self):
        health.seed(self.db)
        health.set_value(self.db, TODAY, health.metric_by_key(self.db, "weight")["id"], 77.4)
        sid = self.save()
        res = bd.result(self.db, bd.session(self.db, sid))
        self.assertEqual(self.daily("body_fat"), (round(res["bf"], 1), "body"))
        self.assertEqual(self.daily("waist"), (82.0, "body"))
        self.assertEqual(self.daily("weight"), (77.4, "manual"))     # o teu fica
        self.assertEqual(bd.diary_weight(self.db, TODAY), 77.4)
        bd.delete_session(self.db, sid)
        self.assertIsNone(self.daily("body_fat"))
        self.assertIsNone(self.daily("waist"))
        self.assertEqual(self.daily("weight"), (77.4, "manual"))

    def test_sync_can_be_off_and_a_deleted_metric_stays_deleted(self):
        self.db.set("body_sync_diary", False)
        self.save()
        self.assertIsNone(health.metric_by_key(self.db, "body_fat"))
        self.db.set("body_sync_diary", True)
        bd.resync_all(self.db)
        m = health.metric_by_key(self.db, "body_fat")
        self.assertIsNotNone(self.daily("body_fat"))
        self.db.conn.execute("DELETE FROM metric_defs WHERE id = ?", (m["id"],))
        self.db.conn.commit()
        self.save()
        self.assertIsNone(health.metric_by_key(self.db, "body_fat"))

    def test_default_weight_comes_from_the_diary(self):
        self.assertEqual(bd.default_weight(self.db, TODAY), 78.0)      # o do atleta
        health.seed(self.db)
        health.set_value(self.db, TODAY - timedelta(days=3),
                         health.metric_by_key(self.db, "weight")["id"], 76.2)
        self.assertEqual(bd.default_weight(self.db, TODAY), 76.2)
        self.db.set("body_weight_days", 1)
        self.assertEqual(bd.default_weight(self.db, TODAY), 78.0)

    def test_health_assistant_reads_the_measurement(self):
        self.save(day=TODAY - timedelta(days=30))
        self.save(values=dict(SEVEN, abdominal=[16, 16], **TAPE))
        a = ha.component(self.db, "body", TODAY)
        text = a.as_text()
        self.assertIn("Massa gorda:", text)
        self.assertIn("pontos em 30 dias", text)
        self.assertIn("massa_gorda_pct", a.data["corpo"]["medicao_corporal"])
        self.db.set("body_whtr_warn", 0.4)
        a = ha.component(self.db, "body", TODAY)
        self.assertEqual(a.tone, "warn")
        self.assertIn("cintura/altura está em 0.46, acima de 0.40", a.verdict)

    def test_backup_knows_the_tables_and_settings(self):
        saude = backup.BY_KEY["saude"]
        self.assertIn("body_sessions", saude.tables)
        self.assertIn("body_values", saude.tables)
        for k in ("body_calipers", "body_tapes", "body_metric_seeded"):
            self.assertTrue(backup._is_saude(k), k)
        self.assertIn("body", backup.ENSURE_MODULES)
        for k in ("athlete_height_cm", "body_fat_method", "body_cat_male"):
            self.assertIn(k, options.BY_KEY)

# ====================================================================== ecrãs

class TestBodyUI(tg.GuiCase):
    def setUp(self):
        super().setUp()
        db = self.app.db
        ath = db.athlete()
        ath.birth_date, ath.birth_year = BIRTH, int(BIRTH[:4])
        db.save_athlete(ath)

    def open_tab(self):
        from perennia.ui import health_screens as hs
        self.app.push(hs.HealthMenu(self.app))
        m = self.screen()
        self.assertTrue(m.tab_named("Medições corporais"))
        return m

    def labels(self):
        return [i.label for i in self.screen().list.items]

    def type_into(self, data: str, text: str) -> None:
        scr = self.screen()
        scr.list.select_data(data)
        scr.on_text(text)

    def test_new_measurement_shows_the_result_live_and_saves(self):
        from perennia.ui import body_screens as bs
        m = self.open_tab()
        self.assertIn("Ainda sem medições", self.labels())
        prof = next(i for i in m.list.items if i.label == "O teu perfil")
        self.assertIn("falta a altura", prof.detail)
        self.pick("+ Medição")
        ed = self.screen()
        self.assertIsInstance(ed, bs.BodySessionEditor)
        self.assertFalse(ed.has_unsaved())                  # o robô não fica preso
        self.assertIn("Escreve as leituras para ver a % de massa gorda", self.labels())
        for site, text in (("chest", "10 10,5"), ("midaxillary", "10 10"),
                           ("triceps", "9 9,5"), ("subscapular", "12 12"),
                           ("abdominal", "20 23"), ("suprailiac", "12 12,5"),
                           ("thigh", "14 14")):
            self.type_into(f"text:site:{site}", text)
        self.assertTrue(ed.has_unsaved())
        labels = self.labels()
        self.assertIn("★ Jackson-Pollock 7 pregas", labels)
        self.assertIn("Jackson-Pollock 3 pregas", labels)
        row = next(i for i in ed.list.items if i.data == "text:site:abdominal")
        self.assertIn("leituras afastadas", row.detail)     # 3 mm > 2 mm
        self.assertIn("2 cm à direita do umbigo", row.tip)
        navy = next(i for i in ed.list.items if i.label == "Marinha dos EUA (fita)")
        self.assertIn("altura", navy.detail)
        self.assertTrue(ed.on_save())
        self.assertFalse(ed.has_unsaved())
        self.assertEqual(len(bd.sessions(self.app.db)), 1)
        self.app.pop()
        self.assertTrue(any(lb.startswith("Última medição") for lb in self.labels()))

    def test_protocol_dropdown_changes_the_sites_and_keeps_typed_ones(self):
        from perennia.ui import body_screens as bs
        self.open_tab()
        self.pick("+ Medição")
        ed = self.screen()
        self.type_into("text:site:chest", "10")
        ed.choice_pick("protocol", bs.bd.PROTOCOLS.index("dw4"))
        ed.enter()
        data = [i.data for i in ed.list.items]
        self.assertIn("text:site:biceps", data)
        self.assertIn("text:site:chest", data)              # tem leituras: fica
        self.assertNotIn("text:site:thigh", data)
        self.type_into("text:site:chest", "\x08")            # um carácter que não é número
        self.assertEqual(ed.v["sites"]["chest"], "10")
        ed.list.select_data("text:site:chest")
        ed.text_backspace("site:chest")
        ed.text_backspace("site:chest")
        self.assertNotIn("chest", ed.v["sites"])

    def test_bad_value_is_refused_with_the_site_name(self):
        self.open_tab()
        self.pick("+ Medição")
        ed = self.screen()
        self.type_into("text:site:abdominal", "250")
        self.assertFalse(ed.on_save())
        self.assertEqual(bd.sessions(self.app.db), [])

    def test_profile_and_instruments(self):
        from perennia.ui import body_screens as bs
        self.open_tab()
        self.pick("O teu perfil")
        pop = self.screen()
        self.assertIsInstance(pop, bs.BodyProfilePopup)
        pop.v.update(sex="female", height=168.0)
        self.assertTrue(pop.commit())
        self.assertEqual(bd.sex(self.app.db), "female")
        self.assertEqual(bd.height_cm(self.app.db), 168)
        self.app.pop()
        self.pick("Os teus instrumentos")
        ins = self.screen()
        self.assertIsInstance(ins, bs.BodyInstrumentsPopup)
        ins.v["caliper"] = ["Harpenden"]
        ins.v["tape"] = ["Myotape"]
        self.assertTrue(ins.commit())
        self.app.pop()
        self.pick("+ Medição")
        ed = self.screen()
        cal = next(i for i in ed.list.items if i.data == "cyc:caliper")
        self.assertEqual(cal.value, "Harpenden")             # o primeiro, por omissão
        self.assertEqual(ed.choice_options("caliper")[0], ["— nenhum —", "Harpenden"])
        # mulher: o JP7 continua; o JP3 pede tricipital, suprailíaca e coxa
        self.assertEqual(bd.method_sites("jp3", "female"), ("triceps", "suprailiac", "thigh"))

    def test_open_edit_delete_trend_and_guide(self):
        from perennia.ui import body_screens as bs
        db = self.app.db
        bd.set_height(db, 180)
        bd.save_session(db, None, day=TODAY - timedelta(days=14), weight_kg=79,
                        values=dict(SEVEN, **TAPE), protocol="jp7")
        bd.save_session(db, None, day=TODAY, weight_kg=78,
                        values=dict(SEVEN, abdominal=[17, 17], **TAPE), protocol="jp7")
        m = self.open_tab()
        self.assertTrue(any(lb.startswith("Desde a anterior (14 dias)") for lb in self.labels()))
        sessions = [i for i in m.list.items if isinstance(i.data, tuple)
                    and i.data[0] == "session"]
        self.assertEqual(len(sessions), 2)
        self.pick("Evolução")
        tr_ = self.screen()
        self.assertIsInstance(tr_, bs.BodyTrendScreen)
        self.assertEqual(len(tr_._series), 2)
        self.assertIn("variação", tr_.summary.text)
        names, cur = tr_.choice_options("metric")
        tr_.choice_pick("metric", names.index("Abdominal (prega)"))
        tr_.enter()
        self.assertEqual([v for _d, v in tr_._series], [20, 17])
        tr_.on_resize(1024, 700)
        self.app.pop()
        self.pick("Como medir")
        self.assertIsInstance(self.screen(), bs.BodyGuideScreen)
        self.assertIn("Antes de começar", self.labels())
        self.app.pop()
        m.list.select_data(("session", sessions[0].data[1]))
        m.list.activate()
        ed = self.screen()
        self.assertIsInstance(ed, bs.BodySessionEditor)
        self.assertEqual(ed.v["sites"]["abdominal"], "17 17")
        self.assertTrue(any(i.label.startswith("Desde a anterior") for i in ed.list.items))
        self.pick("Apagar")
        dict(self.screen().options)["Apagar"]() if hasattr(self.screen(), "options") else None
        self.assertEqual(len(bd.sessions(db)), 1)

    def test_assistant_button_opens_the_body_component(self):
        from perennia.ui.advice_screens import AdviceScreen
        self.open_tab()
        self.pick("Assistente de saúde")
        scr = self.screen()
        self.assertIsInstance(scr, AdviceScreen)
        self.assertIn("Corpo", scr.advice.title)

if __name__ == "__main__":
    unittest.main()
