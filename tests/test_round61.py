"""Ronda 61: o tradutor de treinos de resistência (texto → blocos do construtor)."""
from __future__ import annotations

import importlib
import shutil
import sys
import tempfile
import time
import unittest
from pathlib import Path

from perennia.core import backup, options
from perennia.core import endurance as en
from perennia.core import endurance_translator as et
from perennia.core import intensity as it
from perennia.core import rowing as rw
from perennia.core import workout_meta as wm
from perennia.core.db import Database
from tests import pyglet_stub  # noqa: F401

tg = sys.modules.get("test_gui") or importlib.import_module("tests.test_gui")


def tr_(text, sport="cycling", **cfg):
    ctx = it.Context(sport, ftp_w=250, lthr=165, run_pace_s=300, swim_css_s=120, row_ftp_w=200)
    return et.translate(text, sport, ctx, et.Cfg(**cfg))


def flat(res, i=0, **cfg):
    return et.to_blocks(res.workouts[i], et.Cfg(**cfg))


class DurationsAndRepeatsTest(unittest.TestCase):
    def test_intervals_with_recovery(self):
        r = tr_("5x4 min a 105% FTP, rec 3 min")
        rep = r.workouts[0].items[0]
        self.assertIsInstance(rep, et.Repeat)
        self.assertEqual(rep.n, 5)
        self.assertEqual((rep.items[0].dur, rep.items[0].lo), (240, 105))
        self.assertEqual((rep.rest.kind, rep.rest.dur, rep.rest.lo), ("rest", 180, 50))
        b = flat(r)
        self.assertEqual(len(b), 9)                       # 5 esforços e 4 recuperações
        self.assertEqual(len(flat(r, last_rest=True)), 10)

    def test_recovery_forms(self):
        for text in ("2x20 min a 250 W com 5 min de recuperação", "2x20' 250 W / 5'",
                     "2x20 min @ 250 W rec 5 min", "2x20 min 250 W, 5 min rec",
                     "2x20 min 250w r 5 min"):
            with self.subTest(text=text):
                rep = tr_(text).workouts[0].items[0]
                self.assertEqual((rep.n, rep.items[0].dur), (2, 1200))
                self.assertAlmostEqual(rep.items[0].lo, 100.0)
                self.assertEqual(rep.rest.dur, 300)

    def test_duration_forms(self):
        for text, secs in (("10 min Z2", 600), ("1:30 Z2", 90), ("45'' Z2", 45),
                           ("2' Z2", 120), ("1h30 Z2", 5400), ("1 h Z2", 3600),
                           ("90 s Z2", 90), ("1,5 min Z2", 90)):
            with self.subTest(text=text):
                self.assertEqual(tr_(text).workouts[0].items[0].dur, secs)

    def test_on_off_and_suffix_repeats(self):
        r = tr_("8x30/30 a 130%")
        rep = r.workouts[0].items[0]
        self.assertEqual((rep.n, rep.items[0].dur, rep.items[0].lo, rep.rest.dur),
                         (8, 30, 130, 30))
        rep = tr_("Tabata 8x20/10 a 150%").workouts[0].items[0]
        self.assertEqual((rep.items[0].dur, rep.rest.dur), (20, 10))
        rep = tr_("sprint 6 s x 3 rec 3 min").workouts[0].items[0]
        self.assertEqual((rep.n, rep.items[0].dur, rep.rest.dur), (3, 6, 180))
        self.assertIsNone(rep.items[0].lo)                # um sprint é livre
        self.assertIn("Sprint", rep.items[0].cue)
        rep = tr_("1 min forte 5 vezes").workouts[0].items[0]
        self.assertEqual(rep.n, 5)

    def test_nested_groups_and_between_sets(self):
        for text in ("3 séries de 5x1 min Z5 rec 1 min, 5 min entre séries",
                     "3x (5x1 min Z5 rec 1 min), 5 min entre séries",
                     "3x(5x1' Z5 / 1') 5 min entre séries"):
            with self.subTest(text=text):
                outer = tr_(text).workouts[0].items[0]
                self.assertEqual(outer.n, 3)
                inner = outer.items[0]
                self.assertEqual((inner.n, inner.items[0].dur, inner.rest.dur), (5, 60, 60))
                self.assertEqual(outer.rest.dur, 300)
                # 3 × (5 esforços + 4 rec) + 2 pausas entre séries
                self.assertEqual(len(flat(tr_(text))), 29)

    def test_group_header_lines_and_repeat_tail(self):
        r = tr_("3x:\n- 5 min Z4\n- 2 min Z1\nRetorno à calma 10 min")
        rep, cool = r.workouts[0].items
        self.assertEqual((rep.n, rep.items[0].dur, rep.rest.dur), (3, 300, 120))
        self.assertEqual(cool.kind, "cooldown")
        r = tr_("10 min Z2\n5x3 min Z5\nrec 2 min\nRepetir 2x")
        items = r.workouts[0].items
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].n, 2)
        self.assertEqual(items[0].items[1].rest.dur, 120)   # «rec 2 min» da linha seguinte

    def test_pair_with_comma_takes_the_easy_part_as_recovery(self):
        rep = tr_("5x 1 min forte, 1 min fácil").workouts[0].items[0]
        self.assertEqual(rep.rest.dur, 60)
        items = tr_("5x4 min Z4, 10 min Z2").workouts[0].items
        self.assertEqual(len(items), 2)                     # aqui o Z2 é um bloco à parte

    def test_limits(self):
        r = tr_("150x1 min")
        self.assertFalse(r.workouts)
        self.assertIn("150", r.unknown[0][2])
        r = tr_("99x(99x1 min Z5 rec 1 min)", max_blocks=300)
        self.assertTrue(r.too_many)
        self.assertEqual(len(flat(r, max_blocks=300)), 300)
        r = tr_("30 h Z2")
        self.assertFalse(r.workouts)
        r = tr_("4x(4x(4x(4x(4x 1 min Z5))))")
        self.assertTrue(r.unknown)


class TargetsTest(unittest.TestCase):
    def test_power_targets(self):
        cases = (("10 min a 90%", 90), ("10 min 90 % FTP", 90), ("10 min 225 W", 90),
                 ("10 min Z3", 83), ("10 min zona 4", 98), ("10 min sweet spot", 90),
                 ("10 min limiar", 100), ("10 min fácil", 68), ("10 min VO2", 112),
                 ("10 min muito forte", 130))
        for text, pct in cases:
            with self.subTest(text=text):
                self.assertAlmostEqual(tr_(text).workouts[0].items[0].lo, pct, places=1)

    def test_ranges_and_ramps(self):
        st = tr_("10 min 90-95%").workouts[0].items[0]
        self.assertEqual((st.lo, st.hi, st.extra["tol"]), (92.5, None, 2.5))
        st = tr_("10 min 90-95%", range_pick="high").workouts[0].items[0]
        self.assertEqual(st.lo, 95)
        for text in ("10 min de 50% a 80%", "10 min 50→80%", "10 min 50->80%",
                     "rampa 10 min 50-80%"):
            with self.subTest(text=text):
                st = tr_(text).workouts[0].items[0]
                self.assertTrue(st.ramp)
                self.assertEqual((st.lo, st.hi), (50, 80))
        st = tr_("Aquecimento 10 min 50-75%").workouts[0].items[0]
        self.assertEqual((st.kind, st.lo, st.hi), ("warmup", 50, 75))
        st = tr_("Retorno à calma 10 min 50-75%").workouts[0].items[0]
        self.assertEqual((st.kind, st.lo, st.hi), ("cooldown", 75, 50))   # desce
        st = tr_("Aquecimento 10 min 50-75%", warm_ramp=False).workouts[0].items[0]
        self.assertFalse(st.ramp)
        lo, hi, mid = et.ZONES[3]
        st = tr_("10 min Z3-Z4").workouts[0].items[0]
        self.assertEqual(st.lo, (lo + et.ZONES[4][1]) / 2)
        self.assertEqual(tr_("10 min Z3", zone_point="low").workouts[0].items[0].lo, lo)

    def test_hr_and_rpe(self):
        ctx = it.Context("cycling", lthr=165)
        st = tr_("30 min 150 bpm").workouts[0].items[0]
        self.assertAlmostEqual(st.lo, ctx.pct_from("hr", 150), places=3)
        self.assertEqual(st.target, "hr")
        st = tr_("30 min FC 140-150").workouts[0].items[0]
        self.assertAlmostEqual(st.lo, (ctx.pct_from("hr", 140) + ctx.pct_from("hr", 150)) / 2,
                               places=3)
        st = tr_("30 min 90% FC").workouts[0].items[0]
        self.assertAlmostEqual(st.lo, ctx.pct_from("hr", 165 * 0.9), places=3)
        st = tr_("20 min RPE 6").workouts[0].items[0]
        self.assertEqual((st.target, round(st.lo, 3)), ("rpe", round(ctx.pct_from("rpe", 6), 3)))

    def test_free_and_default(self):
        st = tr_("free ride 15 min").workouts[0].items[0]
        self.assertIsNone(st.lo)
        self.assertEqual(tr_("fartlek 30 min").workouts[0].items[0].lo, 75)
        self.assertEqual(tr_("fartlek 30 min", work_pct=80).workouts[0].items[0].lo, 80)
        self.assertEqual(tr_("Aquecimento 10 min").workouts[0].items[0].lo, 60)

    def test_user_words(self):
        st = tr_("fartlek 30 min", words="fartlek=85; passeio=livre").workouts[0].items[0]
        self.assertEqual(st.lo, 85)
        st = tr_("passeio 30 min", words="fartlek=85; passeio=livre").workouts[0].items[0]
        self.assertIsNone(st.lo)

    def test_cadence_is_not_intensity(self):
        rep = tr_("5x4 min a 105%, rec 3 min, 95 rpm").workouts[0].items[0]
        self.assertEqual(rep.items[0].extra["cadence_lo"], 95)
        self.assertEqual(rep.items[0].lo, 105)
        b = flat(tr_("20 min Z2 85-95 rpm"))[0]
        self.assertEqual((b.extra["cadence_lo"], b.extra["cadence_hi"]), (85, 95))

    def test_cycling_distance_becomes_time(self):
        r = tr_("20 km Z2")
        st = r.workouts[0].items[0]
        self.assertEqual(st.dur_type, "time")
        self.assertGreater(st.dur, 1800)
        self.assertTrue(r.notes)


class OtherSportsTest(unittest.TestCase):
    def test_running(self):
        r = tr_("Aquecimento 2 km fácil\n10x400 m em 1:30 rec 200 m trote\n"
                "5x1000 m a 4:00-4:10/km rec 2 min\n30 min a 12 km/h, 2 % inclinação",
                "running")
        warm, reps, k1, treadmill = r.workouts[0].items
        self.assertEqual((warm.kind, warm.dur_type, warm.dur), ("warmup", "distance", 2000))
        self.assertEqual((reps.n, reps.items[0].dur), (10, 400))
        self.assertAlmostEqual(reps.items[0].lo, 300 / 225 * 100, places=1)   # 3:45/km
        self.assertEqual((reps.rest.dur_type, reps.rest.dur), ("distance", 200))
        self.assertEqual(k1.rest.dur, 120)
        self.assertEqual(treadmill.extra["speed_kmh"], 12)
        self.assertEqual(treadmill.extra["incline_pct"], 2)
        self.assertAlmostEqual(treadmill.lo, 100.0)              # 5:00/km = o limiar
        self.assertEqual(et.guess_mode(r.workouts[0], "running"), "pace")

    def test_running_race_paces_and_bare_pace(self):
        st = tr_("6 x 800 m ritmo de 10k, recuperação 400 m", "running").workouts[0].items[0]
        self.assertEqual(st.items[0].lo, 102)
        rep = tr_("8x200m @ 3:30 r 60s", "running").workouts[0].items[0]
        self.assertEqual(rep.rest.dur, 60)
        self.assertAlmostEqual(rep.items[0].lo, 300 / 210 * 100, places=1)
        rep = tr_("10x400 rec 90 s", "running").workouts[0].items[0]
        self.assertEqual((rep.items[0].dur_type, rep.items[0].dur), ("distance", 400))

    def test_swimming_send_off(self):
        rep = tr_("10x100 m @ 1:50", "swimming").workouts[0].items[0]
        self.assertEqual(rep.n, 10)
        self.assertEqual(rep.rest.dur, 11)                  # nada-se ~90 % da saída
        self.assertIn("1:50", rep.rest.cue)
        rep = tr_("4x100 m a 1:40/100 m saída a cada 2:00", "swimming").workouts[0].items[0]
        self.assertEqual(rep.rest.dur, 20)
        self.assertAlmostEqual(rep.items[0].lo, 120, places=1)
        st = tr_("Aquecimento 400 m livre", "swimming").workouts[0].items[0]
        self.assertEqual(st.lo, 60)                         # «livre» é o estilo
        self.assertEqual(st.cue, "Livre")
        rep = tr_("10x100 @1:40", "swimming").workouts[0].items[0]
        self.assertEqual(rep.items[0].dur, 100)

    def test_rowing(self):
        r = tr_("4x2000 m a 2:00/500 m rec 5 min, 24 spm\n3x10 min Z3 r20 / 3 min\n"
                "20 min 22 spm resistência 6", "rowing")
        a, b, c = r.workouts[0].items
        self.assertEqual((a.n, a.items[0].dur, a.rest.dur, a.items[0].extra["rate"]),
                         (4, 2000, 300, 24))
        self.assertEqual(a.items[0].target, "pace")
        self.assertEqual((b.items[0].extra["rate"], b.rest.dur), (20, 180))
        self.assertEqual((c.extra["rate"], c.extra["resistance"]), (22, 6))

    def test_guess_sport(self):
        self.assertEqual(et.guess_sport("5x4 min a 105% FTP 95 rpm"), "cycling")
        self.assertEqual(et.guess_sport("6x400 m a 4:00/km"), "running")
        self.assertEqual(et.guess_sport("10x100 m crawl a 1:45/100 m"), "swimming")
        self.assertEqual(et.guess_sport("4x2000 m a 2:00/500 m 24 spm"), "rowing")
        self.assertIsNone(et.guess_sport("10 min Z2"))


class StructureTest(unittest.TestCase):
    def test_sections_title_description_unknown(self):
        r = tr_("VO2 e sweet spot\nAquecimento:\n10 min Z1\n3x1 min rápido rec 1 min\n"
                "Principal:\n4x8 min limiar rec 4 min\nfaz alongamentos\nRetorno à calma:\n"
                "10 min fácil\nObjetivo: aguentar")
        w = r.workouts[0]
        self.assertEqual(w.name, "VO2 e sweet spot")
        kinds = [x.kind if isinstance(x, et.Step) else x.items[0].kind for x in w.items]
        self.assertEqual(kinds, ["warmup", "warmup", "active", "cooldown"])
        self.assertIn("Objetivo: aguentar", et.description(w))
        self.assertIn("faz alongamentos", et.description(w))
        self.assertEqual(r.unknown[0][0], 7)
        r = tr_("faz alongamentos\n5 min Z2", unknown_to_desc=False)
        self.assertEqual(et.description(r.workouts[0]), "")

    def test_days_split(self):
        text = "Dia 1\n1h Z2\nDia 2\n5x5 min Z4 rec 5 min\nDia 3: 45 min recuperação ativa"
        r = tr_(text)
        self.assertEqual([w.name for w in r.workouts], ["Dia 1", "Dia 2", "Dia 3"])
        self.assertEqual(r.workouts[2].items[0].kind, "active")    # é o treino todo
        self.assertEqual(len(tr_(text, split_days=False).workouts), 1)

    def test_text_length_and_speed(self):
        r = tr_("5 min Z2\n" * 3000, max_chars=8000)
        self.assertTrue(r.truncated)
        for bad in ("1" * 8000, "1x" * 4000, "(" * 4000, "5x(" * 2000, "1/" * 4000,
                    "de 1 % a " * 800, "x 5" * 2600, "1:" * 4000):
            t0 = time.time()
            for sport in et.SPORTS:
                et.translate(bad, sport)
            self.assertLess(time.time() - t0, 4.0, bad[:12])

    def test_pathological_lines_are_linear_and_safe(self):
        cfg = et.Cfg(max_chars=40000)
        for bad in ("1, " * 13000, "1 min Z2 x 2 x 2 x 2 " * 1800, "(" * 20000 + "1 min",
                    "1 min x 2 rec 1 min x 2 " * 1500, "5 min Z2 " * 4400):
            t0 = time.time()
            r = et.translate(bad, "cycling", cfg=cfg)
            for w in r.workouts:
                self.assertLessEqual(len(et.to_blocks(w, cfg)), cfg.max_blocks)
            self.assertLess(time.time() - t0, 4.0, bad[:12])

    def test_pieces_without_separator(self):
        st = tr_("5 min Z2 2 min Z3 3 min Z4").workouts[0].items
        self.assertEqual([(s.dur, s.lo) for s in st], [(300, 68), (120, 83), (180, 98)])
        st = tr_("aquecimento 10 min 3x1 min forte rec 1 min").workouts[0].items
        self.assertEqual(st[0].kind, "warmup")
        self.assertEqual(st[0].dur, 600)
        self.assertIsInstance(st[1], et.Repeat)
        self.assertEqual(st[1].n, 3)
        for text, sport in (("1 min 30 s forte", "cycling"), ("400 m em 1:30", "running"),
                            ("8 km a 5:00/km", "running"),
                            ("10x100 m saída a cada 1:50", "swimming")):
            r = tr_(text, sport)
            self.assertEqual(len(r.workouts[0].items), 1, text)

    def test_examples_translate_cleanly(self):
        for sport in et.SPORTS:
            with self.subTest(sport=sport):
                r = tr_(et.example(sport), sport)
                self.assertEqual(r.unknown, [])
                self.assertEqual(len(r.workouts), 1)
                self.assertTrue(r.workouts[0].name)
                self.assertGreater(len(flat(r)), 5)
                self.assertEqual(r.guessed, sport)


class SaveTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.db = Database(Path(self.tmp) / "x.db")
        self.addCleanup(self.db.conn.close)

    def test_save_each_sport(self):
        for sport in et.SPORTS:
            with self.subTest(sport=sport):
                res = et.preview(self.db, et.example(sport), sport)
                ids = et.save(self.db, res)
                self.assertEqual(len(ids), 1)
                meta = wm.get(self.db, sport, ids[0])
                self.assertIn(meta["mode"], wm.modes(sport, meta["control"]))
                if sport == "cycling":
                    w = self.db.workout(ids[0])
                    self.assertEqual(w["name"], "VO2 e sweet spot")
                    steps = self.db.workout_steps(ids[0])
                    self.assertEqual(len(steps), len(flat(res)))
                    self.assertTrue(any(s["cadence_lo"] == 95 for s in steps))
                    self.assertEqual(meta["control"], "erg")
                elif sport == "rowing":
                    w = rw.workout(self.db, ids[0])
                    self.assertEqual(len(w["steps"]), len(flat(res)))
                    self.assertIn(24, [b.get("rate") for b in meta["blocks"]])
                else:
                    w = en.workout(self.db, ids[0])
                    self.assertEqual(len(w["steps"]), len(flat(res)))
                    self.assertTrue(w["description"].startswith("Objetivo"))

    def test_save_names_modes_and_empty(self):
        res = et.preview(self.db, "Dia 1\n1h Z2\nDia 2\n30 min 150 bpm", "cycling")
        ids = et.save(self.db, res, ["A", ""], None, None)
        self.assertEqual([self.db.workout(i)["name"] for i in ids], ["A", "Dia 2"])
        self.assertEqual(wm.get(self.db, "cycling", ids[1])["control"], "manual")
        self.assertEqual(wm.get(self.db, "cycling", ids[1])["mode"], "hr")
        with self.assertRaises(ValueError):
            et.save(self.db, et.preview(self.db, "nada aqui", "cycling"))


class OptionsBackupTest(unittest.TestCase):
    KEYS = ("translator_end_warmup_pct", "translator_end_cooldown_pct",
            "translator_end_rest_pct", "translator_end_work_pct", "translator_end_zone_point",
            "translator_end_range", "translator_end_warm_ramp", "translator_end_last_rest",
            "translator_end_guess_sport", "translator_end_max_blocks", "translator_end_words")

    def test_options(self):
        for k in self.KEYS:
            self.assertIn(k, options.BY_KEY)
            self.assertEqual(options.BY_KEY[k].group, "translator_end")
            self.assertTrue(backup._is_definicao(k))
        self.assertIn("translator_end", options.GROUPS)
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        db = Database(Path(tmp) / "x.db")
        self.addCleanup(db.conn.close)
        cfg = et.cfg_from(db)
        self.assertEqual((cfg.rest_pct, cfg.work_pct, cfg.max_blocks), (50, 75, 300))
        db.set("translator_end_max_blocks", 10 ** 9)          # fora dos limites
        self.assertEqual(et.cfg_from(db).max_blocks, 2000)

    def test_backup_descriptions(self):
        comp = next(c for c in backup.COMPONENTS if c.key == "definicoes")
        self.assertIn("resistência", comp.desc_pt)


class EnduranceTranslatorGuiTest(tg.GuiCase):
    def open(self, sport="cycling", text=""):
        from perennia.ui.endurance_translator_screens import EnduranceTranslator
        scr = EnduranceTranslator(self.app, sport, text=text)
        self.app.push(scr)
        self.app._on_draw()
        return scr

    def test_entries_in_every_sport(self):
        from perennia.ui.endurance_translator_screens import EnduranceTranslator
        self.pick("Tradutor de treinos")                      # do menu do ciclismo
        self.assertIsInstance(self.screen(), EnduranceTranslator)
        self.assertEqual(self.screen().sport, "cycling")

    def test_entries_running_swimming_rowing(self):
        from perennia.ui.endurance_screens import EnduranceHub
        from perennia.ui.endurance_translator_screens import EnduranceTranslator
        from perennia.ui.rowing_screens import RowingMenu
        for make, sport in ((lambda: EnduranceHub(self.app, "running"), "running"),
                            (lambda: EnduranceHub(self.app, "swimming"), "swimming"),
                            (lambda: RowingMenu(self.app), "rowing")):
            with self.subTest(sport=sport):
                menu = make()
                row = next(i for i in menu.items_library() if i.data == "translator")
                row.action()
                self.assertIsInstance(self.screen(), EnduranceTranslator)
                self.assertEqual(self.screen().sport, sport)
                self.app.pop()

    def test_type_preview_and_save(self):
        scr = self.open()
        self.assertTrue(self.find("Ver um exemplo"))
        self.pick("Texto do treino")
        from perennia.ui.workout_translator_screens import TranslatorText
        ed = self.screen()
        self.assertIsInstance(ed, TranslatorText)
        ed.on_text("Treino Z\nAquecimento 10 min\n5x4 min a 105% rec 3 min\n10 min Z1")
        self.save()
        self.assertIs(self.screen(), scr)
        labels = [i.label for i in scr.list.items]
        self.assertIn("5 ×", [x.strip() for x in labels])
        self.assertTrue(any("Aquecimento" in x for x in labels), labels)
        self.assertEqual(scr.name_of(0), "Treino Z")
        before = len(self.app.db.workouts())
        self.pick("Guardar na lista")
        self.assertNotIn(scr, self.app.stack)
        self.assertEqual(len(self.app.db.workouts()), before + 1)
        self.assertIn("Treino Z", [w["name"] for w in self.app.db.workouts()])

    def test_sport_guess_type_and_view(self):
        scr = self.open("cycling", "6x400 m a 4:00/km rec 90 s")
        guess = next(i for i in scr.list.items if i.data == "guess")
        guess.action()
        self.assertEqual(scr.sport, "running")
        self.assertFalse(any(i.data == "guess" for i in scr.list.items))
        mode = next(i for i in scr.list.items if i.data == "mode")
        modes = list(wm.modes("running", scr.control_of(0)))
        mode.dropdown.on_pick(modes.index("hr") + 1)
        self.assertEqual(scr.mode_of(0), "hr")
        row = next(i for i in scr.list.items if i.data and i.data[0] == "block")
        self.assertIn("bpm", row.detail)
        scr._pick_sport(list(et.SPORTS).index("cycling"))
        ctrl = next(i for i in scr.list.items if i.data == "control")
        ctrl.dropdown.on_pick(scr.controls().index("manual") + 1)
        self.assertEqual(scr.control_of(0), "manual")
        self.assertIn(scr.mode_of(0), wm.modes("cycling", "manual"))
        self.app._on_draw()

    def test_open_builder(self):
        from perennia.ui.builder_screens import BlockBuilder
        scr = self.open("running", "Séries\n6x400 m a 4:00/km rec 90 s\nObjetivo: ritmo")
        scr.open_builder(0)
        b = self.screen()
        self.assertIsInstance(b, BlockBuilder)
        self.assertEqual((b.sport, b.name, b.mode), ("running", "Séries", "pace"))
        self.assertEqual(len(b.blocks), 11)
        self.assertEqual(b.desc, "Objetivo: ritmo")
        self.assertTrue(b.dirty)
        self.app._on_draw()
        b._save()
        self.assertIn("Séries", [w["name"] for w in en.workouts(self.app.db, "running")])

    def test_many_workouts_unknown_and_small_window(self):
        scr = self.open("cycling", "Dia 1\n1h Z2\nlinha estranha\nDia 2\n5x5 min Z4 rec 5 min")
        labels = [i.label for i in scr.list.items]
        self.assertIn("Guardar os 2 treinos", labels)
        self.assertTrue(any(x.startswith("Linha 3") for x in labels), labels)
        self.app.window.set_size(1024, 640)
        self.app._on_resize(1024, 640)
        self.app._on_draw()
        from perennia.ui import connect_screens
        old = connect_screens.clipboard_text
        connect_screens.clipboard_text = lambda w: "10x100 m @ 1:50\r\n200 m solto"
        try:
            scr.paste()
        finally:
            connect_screens.clipboard_text = old
        self.assertEqual(scr.res.guessed, None)
        self.assertEqual(len(scr.blocks[0]), 11)          # no ciclismo, «@ 1:50» não é a saída
        scr._pick_sport(list(et.SPORTS).index("swimming"))
        self.assertEqual(len(scr.blocks[0]), 20)          # na natação, é
        self.app._on_draw()


if __name__ == "__main__":
    unittest.main()
