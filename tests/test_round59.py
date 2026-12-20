"""Ronda 59: o tradutor de treinos — texto corrido ou por pontos (séries, repetições, carga,
descanso, supersets, circuitos, vários dias) → a estrutura do construtor por blocos do
ginásio, com os exercícios da Perennia (e os novos criados ao gravar)."""
from __future__ import annotations

import importlib
import shutil
import sys
import tempfile
import time
import unittest
from pathlib import Path

from perennia.core import backup, gym, options
from perennia.core import strength as st
from perennia.core import strength_builder as sb
from perennia.core import workout_translator as wt
from perennia.core.db import Database
from tests import pyglet_stub  # noqa: F401

tg = sys.modules.get("test_gui") or importlib.import_module("tests.test_gui")


class ParseTest(unittest.TestCase):
    """O leitor de uma linha (sem base)."""

    def p(self, text):
        return wt.parse_item(text)

    def test_sets_reps_load_rest(self):
        e = self.p("Supino com barra 4x8 60 kg rpe 7, descanso 2 min")
        self.assertEqual((e.name, e.sets, e.reps, e.load, e.rpe, e.rest),
                         ("Supino com barra", 4, [8], [60.0], 7.0, 120))
        e = self.p("Agachamento 5 × 5 @ 100")
        self.assertEqual((e.sets, e.reps, e.load), (5, [5], [100.0]))
        e = self.p("Remada 3x10 RIR 2")                      # não é «10 RIR»
        self.assertEqual((e.name, e.reps, e.rir), ("Remada", [10], 2))
        e = self.p("Press 3x5 @8")                            # @ até 10 = RPE
        self.assertEqual((e.rpe, e.load), (8.0, None))

    def test_prose(self):
        e = self.p("Faz 3 séries de 10 repetições de agachamento com 60 kg")
        self.assertEqual((e.name, e.sets, e.reps, e.load), ("Agachamento", 3, [10], [60.0]))
        e = wt.parse_item(wt._prep("três séries de doze flexões"))
        self.assertEqual((e.name, e.sets, e.reps), ("Flexões", 3, [12]))
        e = self.p("3 sets of 12 reps of lat pulldown")
        self.assertEqual((e.name, e.sets, e.reps), ("Lat pulldown", 3, [12]))
        # «a uma perna» não vira «a 1 perna» (só antes de uma unidade)
        self.assertEqual(wt._prep("Peso morto a uma perna 3x8"), "Peso morto a uma perna 3x8")

    def test_ranges_lists_and_failure(self):
        e = self.p("Supino 4x8-10")
        self.assertEqual((e.sets, e.reps, e.rng), (4, None, (8, 10)))
        e = self.p("Supino 12/10/8 40/45/50 kg")
        self.assertEqual((e.reps, e.load), ([12, 10, 8], [40.0, 45.0, 50.0]))
        e = self.p("Afundos 3x10/10")
        self.assertEqual(e.reps, [10])
        self.assertIn("por lado", e.notes)
        for text in ("Elevações 3 x até à falha", "Flexões 3xmax", "Dips 3 sets to failure"):
            e = self.p(text)
            self.assertTrue(e.amrap, text)
            self.assertEqual(e.sets, 3, text)

    def test_time_and_distance(self):
        self.assertEqual(self.p("Prancha 3 x 45 s").time, [45])
        self.assertEqual(self.p("Corda 3 x 1:00").time, [60])
        self.assertEqual(self.p("Prancha 3x30''").time, [30])
        e = self.p("Farmer walk 4x20 m 2x24 kg")
        self.assertEqual((e.sets, e.dist, e.load), (4, [20], [24.0]))
        self.assertIn("2 × 24 kg", e.notes)
        e = self.p("1 minuto de prancha")
        self.assertEqual((e.name, e.time), ("Prancha", [60]))

    def test_durations(self):
        for text, s in (("1:30", 90), ("2 min", 120), ("2 min 30 s", 150), ("45''", 45),
                        ("2'", 120), ("1,5 min", 90), ("90 s", 90), ("1'30", 90)):
            self.assertEqual(wt.dur_s(text), s, text)
        self.assertIsNone(wt.dur_s("abc"))

    def test_rest_scopes_and_units(self):
        e = self.p("descanso 2 min entre voltas")
        self.assertEqual((e.name, e.rest_round, e.rest), ("", 120, None))
        e = self.p("15 s entre exercícios")
        self.assertEqual(e.rest_ex, 15)
        self.assertEqual(self.p("descanso 90").rest, 90)          # sem unidade: segundos
        self.assertEqual(self.p("descanso 2").rest, 120)          # até 5: minutos
        self.assertEqual(self.p("Squat 5x5 225 lbs").load, [102.0])
        self.assertEqual(self.p("Supino 4x8 70% 1RM").pct, [70.0])

    def test_lead_and_tail_reps(self):
        self.assertEqual((self.p("10 burpees").name, self.p("10 burpees").reps),
                         ("Burpees", [10]))
        self.assertEqual(self.p("Burpees 10").reps, [10])
        e = self.p("Hip thrust (pausa no topo) 3x12")
        self.assertEqual(e.name, "Hip thrust")
        self.assertIn("pausa no topo", e.notes)

    def test_bare_name(self):
        e = self.p("Foco na técnica")
        self.assertTrue(e.bare)
        self.assertEqual(self.p("descanso 2 min").name, "")


class TranslateTest(unittest.TestCase):
    """O texto inteiro, a procura dos exercícios e a estrutura do construtor."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.db = Database(Path(self.tmp) / "x.db")
        self.addCleanup(self.db.conn.close)
        self.addCleanup(shutil.rmtree, self.tmp, True)
        gym.ensure(self.db)

    def run_(self, text, **kw):
        cfg = wt.Cfg(**kw)
        res, structs = wt.preview(self.db, text, "strength", cfg)
        return res, structs

    def names(self, struct):
        return [e["name"] for b in struct["blocks"] for e in b["exercises"]]

    def test_bullets_title_and_singles(self):
        res, (s,) = self.run_("Treino A\n- Supino 4x8 60 kg\n- Agachamento 5x5\nFoco na técnica")
        self.assertEqual(wt.default_name(res, 0), "Treino A")
        self.assertEqual(self.names(s), ["Supino com barra", "Agachamento com barra"])
        self.assertEqual([b["kind"] for b in s["blocks"]], ["single", "single"])
        ex = s["blocks"][0]["exercises"][0]
        self.assertEqual(len(ex["sets"]), 4)
        self.assertEqual({(x["reps"], x["load"], x["rest"]) for x in ex["sets"]}, {(8, 60.0, 90)})
        # a linha sem séries fica nas por perceber e nas instruções
        self.assertEqual([u[1] for u in res.unknown], ["Foco na técnica"])
        self.assertIn("Foco na técnica", s["instructions"])

    def test_title_that_is_an_exercise(self):
        res, (s,) = self.run_("Prancha\nSupino 3x10")
        self.assertEqual(self.names(s), ["Prancha", "Supino com barra"])
        self.assertEqual(res.title, "")

    def test_prose_with_connectors(self):
        _res, (s,) = self.run_("Faz 3 séries de 10 repetições de agachamento com 60 kg, "
                               "descanso 2 min. Depois prancha 3 x 45 s e a seguir 4x8 supino "
                               "70% 1RM")
        self.assertEqual(self.names(s), ["Agachamento com barra", "Prancha", "Supino com barra"])
        sq, pl, be = (b["exercises"][0] for b in s["blocks"])
        self.assertEqual((sq["sets"][0]["reps"], sq["sets"][0]["load"], sq["sets"][0]["rest"]),
                         (10, 60.0, 120))
        self.assertEqual((pl["params"][0], pl["sets"][0]["time"]), ("time", 45))
        self.assertIn("pct1rm", be["params"])
        self.assertEqual(be["sets"][0]["pct1rm"], 70.0)

    def test_superset_by_labels_and_plus(self):
        _r, (s,) = self.run_("A1. Peso morto romeno 3x8-10 60 kg\nA2. Elevações 3 x até à falha\n"
                             "Supino com halteres 3x12 + remada com halter 3x12, descanso 75 s")
        k = [b["kind"] for b in s["blocks"]]
        self.assertEqual(k, ["superset", "superset"])
        a1, a2 = s["blocks"][0]["exercises"]
        self.assertEqual(a1["sets"][0]["reps"], 8)                 # o mínimo do intervalo
        self.assertIn("8–10 reps", a1["notes"])
        self.assertIn("AMRAP", a2["notes"])
        self.assertEqual(s["blocks"][1]["rest_s"], 75)
        self.assertEqual(s["blocks"][1]["exercises"][0]["sets"][0]["rest"], 0)

    def test_range_option(self):
        _r, (s,) = self.run_("Supino 4x8-10", range_pick="high")
        self.assertEqual(s["blocks"][0]["exercises"][0]["sets"][0]["reps"], 10)
        _r, (s,) = self.run_("Supino 4x8-10", range_pick="mid")
        self.assertEqual(s["blocks"][0]["exercises"][0]["sets"][0]["reps"], 9)

    def test_superset_header_with_bullets(self):
        _r, (s,) = self.run_("Superset 3x12:\n- Curl\n- Tríceps no cabo\n\n"
                             "Bi-série (4 séries), descanso 75 s\n- Elevações laterais 15\n"
                             "- Face pull 15")
        b1, b2 = s["blocks"]
        self.assertEqual((b1["kind"], b2["kind"]), ("superset", "superset"))
        self.assertEqual([len(e["sets"]) for e in b1["exercises"]], [3, 3])
        self.assertEqual(b1["exercises"][0]["sets"][0]["reps"], 12)
        self.assertEqual([len(e["sets"]) for e in b2["exercises"]], [4, 4])
        self.assertEqual(b2["rest_s"], 75)

    def test_circuit_bullets_rest_and_close(self):
        _r, (s,) = self.run_("Circuito 3 voltas (descanso 2 min entre voltas):\n- 10 burpees\n"
                             "- 15 kettlebell swings 16 kg\n- Prancha 45 s\n"
                             "Depois faz 3 séries de 1 minuto de prancha lateral")
        c, single = s["blocks"]
        self.assertEqual((c["kind"], c["rounds"], c["rest_s"]), ("circuit", 3, 120))
        self.assertEqual(self.names({"blocks": [c]}),
                         ["Burpees", "Kettlebell swing", "Prancha"])
        self.assertTrue(all(len(e["sets"]) == 1 for e in c["exercises"]))
        self.assertEqual(c["exercises"][1]["sets"][0]["load"], 16.0)
        self.assertEqual(single["kind"], "single")
        self.assertEqual(single["exercises"][0]["sets"][0]["time"], 60)

    def test_circuit_in_prose_and_emom(self):
        _r, (s,) = self.run_("5 voltas: 10 burpees, 15 agachamentos e 20 abdominais. "
                             "Descanso 1 minuto entre voltas")
        (c,) = s["blocks"]
        self.assertEqual((c["kind"], c["rounds"], c["rest_s"]), ("circuit", 5, 60))
        self.assertEqual([e["sets"][0]["reps"] for e in c["exercises"]], [10, 15, 20])
        _r, (s,) = self.run_("EMOM 10 min: 5 elevações + 10 flexões")
        (c,) = s["blocks"]
        self.assertEqual((c["kind"], c["rounds"], c["rest_s"]), ("circuit", 10, 0))
        self.assertEqual(len(c["exercises"]), 2)
        self.assertIn("EMOM", c["notes"])
        _r, (s,) = self.run_("AMRAP 12 min: 5 elevações, 10 flexões, 15 agachamentos")
        (c,) = s["blocks"]
        self.assertEqual((c["kind"], c["rounds"], len(c["exercises"])), ("circuit", 1, 3))
        self.assertIn("AMRAP 12 min", c["notes"])
        _r, (s,) = self.run_("3 séries de:\n- Flexões 12\n- Remada invertida 10")
        (b,) = s["blocks"]
        self.assertEqual((b["kind"], [len(e["sets"]) for e in b["exercises"]]),
                         ("superset", [3, 3]))

    def test_circuit_without_header_rounds_takes_sets(self):
        _r, (s,) = self.run_("Circuito:\n- Burpees 4x10\n- Flexões 4x12")
        (c,) = s["blocks"]
        self.assertEqual((c["kind"], c["rounds"]), ("circuit", 4))
        self.assertEqual([e["sets"][0]["reps"] for e in c["exercises"]], [10, 12])

    def test_warmup_and_cooldown(self):
        _r, (s,) = self.run_("Aquecimento: 5 min de bicicleta, 10 agachamentos\n"
                             "Supino 3x8\nRetorno à calma: alongamentos 5 min")
        self.assertEqual([b["kind"] for b in s["blocks"]], ["warmup", "single", "cooldown"])
        w = s["blocks"][0]["exercises"]
        self.assertEqual([len(e["sets"]) for e in w], [1, 1])        # 1 série por omissão
        self.assertEqual(w[0]["sets"][0]["time"], 300)

    def test_days_split(self):
        res, structs = self.run_("Programa\nDia 1\nAgachamento 5x5\nDia 2\nSupino 5x5")
        self.assertEqual(len(structs), 2)
        self.assertEqual([wt.default_name(res, i) for i in range(2)],
                         ["Programa · Dia 1", "Programa · Dia 2"])
        res, structs = self.run_("Dia 1\nAgachamento 5x5\nDia 2\nSupino 5x5", split_days=False)
        self.assertEqual(len(structs), 1)
        self.assertEqual(len(structs[0]["blocks"]), 2)

    def test_english_and_aliases(self):
        _r, (s,) = self.run_("Day 1 - Upper\n1. Bench press 4x6-8 @ 80kg\n2. OHP 3x10\n"
                             "3. Pull-ups 3x8\n4. RDL 3x10")
        self.assertEqual(self.names(s), ["Supino com barra", "Press militar",
                                         "Elevações (pull-ups)", "Peso morto romeno"])
        _r, (s,) = self.run_("bulgaro 3x10", aliases="bulgaro=Agachamento búlgaro")
        self.assertEqual(self.names(s), ["Agachamento búlgaro"])

    def test_kit_in_name_does_not_match_other_kit(self):
        res, (s,) = self.run_("Hip thrust com sandbag 4x12 30 kg")
        self.assertEqual(res.new_exercises(), ["Hip thrust com sandbag"])
        self.assertLess(s["blocks"][0]["exercises"][0]["exercise_id"], 0)  # novo: id < 0

    def test_create_missing_off(self):
        res, (s,) = self.run_("Zottman curl 3x12\nSupino 3x8", create_missing=False)
        self.assertEqual(self.names(s), ["Supino com barra"])
        self.assertEqual([u[1] for u in res.unknown], ["Zottman curl"])

    def test_unknown_to_notes_off(self):
        _r, (s,) = self.run_("Supino 3x8\nFoco na técnica", unknown_to_notes=False)
        self.assertEqual(s["instructions"], "")

    def test_truncated(self):
        res, _ = self.run_("Supino 3x8\n" * 200, max_chars=500)
        self.assertTrue(res.truncated)
        self.assertLessEqual(res.n_exercises(), 500 // len("Supino 3x8\n") + 1)

    def test_preview_does_not_write(self):
        n = len(gym.exercises(self.db, include_archived=True))
        nw = len(st.workouts(self.db))
        self.run_("Zottman curl 3x12\nSupino 3x8")
        self.assertEqual(len(gym.exercises(self.db, include_archived=True)), n)
        self.assertEqual(len(st.workouts(self.db)), nw)

    def test_save_creates_exercises_once_and_structures(self):
        n = len(gym.exercises(self.db, include_archived=True))
        res, _ = self.run_("Programa\nDia 1\nZottman curl 3x10\nHip thrust com sandbag 4x12\n"
                           "Dia 2\nZottman curl 3x12")
        ids = wt.save(self.db, res, "kettlebell", cfg=wt.Cfg())
        self.assertEqual(len(ids), 2)
        self.assertEqual(len(gym.exercises(self.db, include_archived=True)), n + 2)
        s1 = sb.load(self.db, ids[0])
        s2 = sb.load(self.db, ids[1])
        z1 = s1["blocks"][0]["exercises"][0]["exercise_id"]
        self.assertEqual(s2["blocks"][0]["exercises"][0]["exercise_id"], z1)
        w = st.workout(self.db, ids[0])
        self.assertEqual((w["name"], w["modality"]), ("Programa · Dia 1", "kettlebell"))
        ex = next(e for e in gym.exercises(self.db, include_archived=True) if e["id"] == z1)
        self.assertIn("kettlebell", ex["modalities"])
        hip = next(e for e in gym.exercises(self.db, include_archived=True)
                   if e["name"] == "Hip thrust com sandbag")
        self.assertIn("sandbag", hip["equipment"])

    def test_structures_survive_normalize(self):
        _r, structs = self.run_(wt.EXAMPLE_PT)
        s = structs[0]
        norm = sb.normalize(s)
        self.assertEqual(len(norm["blocks"]), len(s["blocks"]))
        self.assertGreaterEqual(len(norm["blocks"]), 5)
        for b in norm["blocks"]:
            for e in b["exercises"]:
                for st_ in e["sets"]:
                    self.assertEqual(set(st_), set(e["params"]))

    def test_large_text_is_fast(self):
        text = (wt.EXAMPLE_PT + "\n\n") * 15
        t0 = time.perf_counter()
        res, _ = self.run_(text)
        self.assertGreater(res.n_exercises(), 100)
        self.assertLess(time.perf_counter() - t0, 3.0)

    def test_pathological_text_stays_fast(self):
        """Números enormes e listas sem fim não fazem as expressões regulares explodir."""
        cfg = wt.Cfg(max_chars=40000)
        for text in ("1" * 40000, "1/" * 20000, "1-" * 20000, "12345 " * 6000, "1'" * 20000):
            t0 = time.perf_counter()
            wt.translate(text, cfg)
            self.assertLess(time.perf_counter() - t0, 5.0, text[:10])

    def test_garbage_does_not_crash(self):
        for text in ("", "   \n\n", "x" * 3000, "3x", "@@@ ::: ---", "descanso", "1:30",
                     "Superset:", "Circuito 99 voltas:", "Dia 1\nDia 2", "(((", "A1)",
                     "5x5x5x5 kg kg kg %%%", "\x00\x01 tab\tthere"):
            _res, structs = self.run_(text)
            self.assertIsInstance(structs, list)


class OptionsBackupTest(unittest.TestCase):
    def test_options_exist_with_group(self):
        keys = ("translator_sets", "translator_reps", "translator_rest_s",
                "translator_superset_rest_s", "translator_round_rest_s", "translator_range",
                "translator_create_missing", "translator_unknown_to_notes",
                "translator_split_days", "translator_max_chars", "translator_aliases")
        for k in keys:
            self.assertIn(k, options.BY_KEY)
            self.assertEqual(options.BY_KEY[k].group, "translator")
        self.assertIn("translator", options.GROUPS)
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        db = Database(Path(tmp) / "x.db")
        self.addCleanup(db.conn.close)
        cfg = wt.cfg_from(db)
        self.assertEqual((cfg.sets, cfg.reps, cfg.rest_s, cfg.range_pick), (3, 10, 90, "low"))
        db.set("translator_sets", 999)                # fora dos limites: fica no máximo
        self.assertEqual(wt.cfg_from(db).sets, 20)

    def test_options_go_to_the_settings_backup(self):
        self.assertTrue(backup._is_definicao("translator_aliases"))
        comp = next(c for c in backup.COMPONENTS if c.key == "definicoes")
        self.assertIn("tradutor", comp.desc_pt)
        gin = next(c for c in backup.COMPONENTS if c.key == "ginasio")
        self.assertIn("tradutor", gin.desc_pt)


class TranslatorGuiTest(tg.GuiCase):
    def open(self, text=""):
        from perennia.ui.workout_translator_screens import WorkoutTranslator
        scr = WorkoutTranslator(self.app, "strength", text=text)
        self.app.push(scr)
        self.app._on_draw()
        return scr

    def test_entries(self):
        from pyglet.window import key

        from perennia.ui.workout_translator_screens import WorkoutTranslator
        self.press(key.ESCAPE)
        self.pick("Ginásio")
        self.pick("Lista de treinos")
        self.pick("Tradutor de treinos")
        self.assertIsInstance(self.screen(), WorkoutTranslator)

    def test_type_preview_and_save(self):
        scr = self.open()
        self.assertTrue(self.find("Ver um exemplo"))
        self.pick("Texto do treino")
        from perennia.ui.workout_translator_screens import TranslatorText
        ed = self.screen()
        self.assertIsInstance(ed, TranslatorText)
        ed.on_text("Treino X\n")
        ed.on_text("Supino 4x8 60 kg\nZottman curl 3x12")
        self.save()
        self.assertIs(self.screen(), scr)
        labels = [i.label for i in scr.list.items]
        self.assertTrue(any("Supino com barra" in x for x in labels), labels)
        self.assertTrue(any("Zottman curl" in x for x in labels), labels)
        zot = next(i for i in scr.list.items if "Zottman" in i.label)
        self.assertIn("novo", zot.detail)
        self.assertEqual(scr.name_of(0), "Treino X")
        before = len(st.workouts(self.app.db))
        self.pick("Guardar na lista")
        self.assertNotIn(scr, self.app.stack)
        ws = st.workouts(self.app.db)
        self.assertEqual(len(ws), before + 1)
        self.assertIn("Treino X", [w["name"] for w in ws])

    def test_swap_exercise_and_modality(self):
        scr = self.open("Agachamento 3x10")
        row = next(i for i in scr.list.items if i.data and i.data[0] == "ex")
        self.assertIn("Agachamento com barra", row.label)
        exs = scr._exercises()
        k = next(i for i, e in enumerate(exs) if e["name"] == "Agachamento goblet")
        row.dropdown.on_pick(k)
        row = next(i for i in scr.list.items if i.data and i.data[0] == "ex")
        self.assertIn("Agachamento goblet", row.label)
        mods = [m.key for m in scr.mods]
        scr._pick_modality(mods.index("kettlebell"))
        self.assertEqual(scr.modality, "kettlebell")
        row = next(i for i in scr.list.items if i.data and i.data[0] == "ex")
        self.assertIn("Agachamento goblet", row.label)       # a troca fica

    def test_open_builder(self):
        from perennia.ui.strength_builder_screens import StrengthBuilder
        scr = self.open("Treino Y\nSupino 4x8\nZottman curl 3x12")
        n = len(gym.exercises(self.app.db, include_archived=True))
        scr.open_builder(0)
        b = self.screen()
        self.assertIsInstance(b, StrengthBuilder)
        self.assertEqual(b.name, "Treino Y")
        self.assertTrue(b.dirty)
        self.assertEqual([e["name"] for bl in b.struct["blocks"] for e in bl["exercises"]],
                         ["Supino com barra", "Zottman curl"])
        self.assertEqual(len(gym.exercises(self.app.db, include_archived=True)), n + 1)
        self.app._on_draw()

    def test_many_workouts_and_unknown(self):
        scr = self.open("Dia 1\nSupino 5x5\nFoco na técnica\nDia 2\nAgachamento 5x5")
        labels = [i.label for i in scr.list.items]
        self.assertIn("Guardar os 2 treinos", labels)
        self.assertTrue(any(x.startswith("Linha 3") for x in labels), labels)
        self.app._on_draw()

    def test_small_window_and_paste(self):
        scr = self.open()
        self.app.window.set_size(1024, 640)
        self.app._on_resize(1024, 640)
        from perennia.ui import connect_screens
        old = connect_screens.clipboard_text
        connect_screens.clipboard_text = lambda w: "Supino 3x8\r\nRemada 3x8"
        try:
            scr.paste()
        finally:
            connect_screens.clipboard_text = old
        self.assertEqual(scr.res.n_exercises(), 2)
        self.app._on_draw()

    def test_ctrl_v_pastes_in_the_editor(self):
        from pyglet.window import key

        from perennia.ui import connect_screens
        from perennia.ui.workout_translator_screens import TranslatorText
        got = []
        ed = TranslatorText(self.app, "Treino\n", 8000, got.append)
        self.app.push(ed)
        old = connect_screens.clipboard_text
        connect_screens.clipboard_text = lambda w: "Supino 3x8"
        try:
            self.app._on_key_press(key.V, key.MOD_CTRL)
        finally:
            connect_screens.clipboard_text = old
        self.assertEqual(ed.text, "Treino\nSupino 3x8")
        self.save()
        self.assertEqual(got, ["Treino\nSupino 3x8"])

    def test_text_editor_shows_the_end(self):
        from perennia.ui.workout_translator_screens import TranslatorText
        ed = TranslatorText(self.app, "\n".join(f"Linha {i} 3x10" for i in range(200)), 8000,
                            lambda s: None)
        self.app.push(ed)
        vis = ed._visible()
        self.assertTrue(vis.startswith("…"))
        self.assertIn("Linha 199", vis)
        self.assertNotIn("Linha 0 ", vis)


if __name__ == "__main__":
    unittest.main()
