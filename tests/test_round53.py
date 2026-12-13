"""Ronda 53: importar um treino de ginásio com circuitos («5 voltas»), e o treino de sandbag."""
from __future__ import annotations

import importlib
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

from tests import pyglet_stub  # noqa: F401

from perennia.core import folders, gym, options
from perennia.core import strength_builder as sb
from perennia.core import strength_import as si
from perennia.core.db import Database
from perennia.core.i18n import PT, set_language

tg = sys.modules.get("test_gui") or importlib.import_module("tests.test_gui")

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = ROOT / "modelos" / "in" / "treinos" / "sandbag-forca-circuitos.txt"

# como o treino apareceu (em inglês, com os traços colados aos números)
ORIGINAL = """5 rounds
-8 sandbag bear hug squats
-2 sandbag ground to shoulder

3 rounds
-8 sandbag incline presses
-10 sandbag Bulgarian split squats
-12 sandbag hip thrusts
"""


def _get(item, key):
    return item[key] if isinstance(item, dict) else getattr(item, key)


class Base(unittest.TestCase):
    def setUp(self):
        set_language(PT)
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.db = Database(self.tmp / "perennia.db")
        self.addCleanup(self.db.close)
        gym.ensure(self.db)

    def write(self, text: str, name: str = "treino.txt") -> Path:
        p = self.tmp / name
        p.write_text(text, encoding="utf-8")
        return p

    def ex(self, eid: int) -> dict:
        return gym.exercise(self.db, eid)


class TestParse(Base):
    def test_round_headers(self):
        self.assertEqual(si.round_header("5 rounds"), (5, None))
        self.assertEqual(si.round_header("3 voltas · descanso 60"), (3, 60))
        self.assertEqual(si.round_header("Circuito: 4 rondas"), (4, None))
        self.assertEqual(si.round_header("- 2 x rounds rest 45 s"), (2, 45))
        self.assertIsNone(si.round_header("8 Bear hug squat"))
        self.assertIsNone(si.round_header("0 voltas"))
        self.assertIsNone(si.round_header("99 voltas"))

    def test_circuit_rows(self):
        r = si.circuit_row("-8 sandbag bear hug squats")
        self.assertEqual((r.name, r.reps, r.time), ("sandbag bear hug squats", 8, False))
        r = si.circuit_row("- 30 s Prancha")
        self.assertEqual((r.name, r.reps, r.time), ("Prancha", 30, True))
        r = si.circuit_row("Hip thrust com sandbag x12 40 kg rpe 7 (costas no banco)")
        self.assertEqual((r.name, r.reps, r.load_kg, r.rpe, r.notes),
                         ("Hip thrust com sandbag", 12, 40, 7, "costas no banco"))
        r = si.circuit_row("2. 10 Agachamento búlgaro (por perna)")
        self.assertEqual((r.name, r.reps, r.notes), ("Agachamento búlgaro", 10, "por perna"))
        self.assertIsNone(si.circuit_row("- sem números"))
        self.assertIsNone(si.circuit_row("- 12"))

    def test_the_original_text_keeps_its_rounds(self):
        loaded = si.read(self.write(ORIGINAL), round_rest=75)
        self.assertTrue(loaded.has_circuits())
        self.assertEqual(loaded.name, "treino")               # sem título: o nome do ficheiro
        self.assertEqual([(b["kind"], b["rounds"], b["rest_s"], len(b["rows"]))
                          for b in loaded.blocks],
                         [("circuit", 5, 75, 2), ("circuit", 3, 75, 3)])
        self.assertEqual([(r.sets, r.reps) for r in loaded.rows],
                         [(5, 8), (5, 2), (3, 8), (3, 10), (3, 12)])

    def test_title_single_exercises_and_old_files(self):
        loaded = si.read(self.write("Pernas e core\nAgachamento 4x8 60kg\n2 voltas · descanso 30\n"
                                    "- 20 Afundos\n- 40 s Prancha\nPeso morto 3x5 100kg\n"))
        self.assertEqual(loaded.name, "Pernas e core")
        self.assertEqual([(b["kind"], [r.name for r in b["rows"]]) for b in loaded.blocks],
                         [("single", ["Agachamento"]), ("circuit", ["Afundos", "Prancha"]),
                          ("single", ["Peso morto"])])
        self.assertEqual(loaded.blocks[1]["rest_s"], 30)
        plain = si.read(self.write("Supino 4x8 40kg\nRemada 3x10\n"))
        self.assertFalse(plain.has_circuits())                # como antes: a lista simples
        self.assertEqual(plain.blocks, [])
        self.assertEqual([r.name for r in plain.rows], ["Supino", "Remada"])
        with self.assertRaises(si.ImportError_):
            si.read(self.write("Só um título\n5 voltas\n"))


class TestExercises(Base):
    def test_equipment_in_the_name(self):
        self.assertEqual(si.kit_in_name("Hip thrust com sandbag"), ["sandbag"])
        self.assertEqual(si.kit_in_name("Swing com kettlebells"), ["kettlebell"])
        self.assertEqual(si.kit_in_name("Agachamento"), [])

    def test_a_sandbag_exercise_is_not_the_barbell_one(self):
        hip = si.resolve_exercise(self.db, "Hip thrust com sandbag", "sandbag", "reps")
        e = self.ex(hip)
        self.assertEqual(e["name"], "Hip thrust com sandbag")
        self.assertEqual(e["equipment"], ["sandbag"])
        self.assertEqual(e["category"], "hips")                # o grupo do «Hip thrust»
        self.assertEqual(e["modalities"], ["sandbag"])
        press = self.ex(si.resolve_exercise(self.db, "Supino inclinado com sandbag", "sandbag",
                                            "reps"))
        self.assertEqual(press["category"], "chest")
        # o que já havia continua a ser achado
        self.assertEqual(self.ex(si.resolve_exercise(self.db, "Hip thrust", "strength",
                                                     "reps"))["name"], "Hip thrust")
        self.assertIn("Supino", self.ex(si.resolve_exercise(self.db, "Supino", "strength",
                                                            "reps"))["name"])
        self.assertEqual(self.ex(si.resolve_exercise(self.db, "sandbag bear hug squats",
                                                     "sandbag", "reps"))["name"],
                         "Bear hug squat")
        self.assertEqual(si.resolve_exercise(self.db, "hip thrust com SANDBAG", "sandbag",
                                             "reps"), hip)

    def test_saved_as_circuits_in_the_block_builder(self):
        loaded = si.read(TEMPLATE)
        wid = si.save(self.db, loaded, "sandbag", keep=True)
        self.assertIn(wid, [w["id"] for w in gym.workouts(self.db, "sandbag")])
        st = sb.load(self.db, wid)
        self.assertEqual([(b["kind"], b["rounds"], b["rest_s"]) for b in st["blocks"]],
                         [("circuit", 5, 120), ("circuit", 3, 90)])
        names = [[e["name"] for e in b["exercises"]] for b in st["blocks"]]
        self.assertEqual(names, [["Bear hug squat", "Sandbag ao ombro"],
                                 ["Supino inclinado com sandbag",
                                  "Agachamento búlgaro com sandbag",
                                  "Hip thrust com sandbag"]])
        for b in st["blocks"]:
            for e in b["exercises"]:
                self.assertEqual(len(e["sets"]), 1)            # uma série por volta
                self.assertEqual(e["sets"][0]["rest"], 0)      # descansa-se no fim da volta
                self.assertIn("sandbag", self.ex(e["exercise_id"])["equipment"])
        self.assertIn("por perna", st["blocks"][1]["exercises"][1]["notes"])
        # a sessão: a volta toda (A1, A2) 5 vezes, depois (B1, B2, B3) 3 vezes
        seq = sb.sequence(st)
        self.assertEqual(len(seq), 5 * 2 + 3 * 3)
        self.assertEqual([i for i, _s in seq[:4]], [0, 1, 0, 1])
        self.assertEqual([i for i, _s in seq[10:13]], [2, 3, 4])
        self.assertEqual(sb.set_rest(st, 0, 0), 0)
        self.assertEqual(sb.set_rest(st, 1, 0), 120)
        self.assertEqual(sb.set_rest(st, 4, 0), 90)
        from perennia.core import strength as st_mod          # a lista simples de sempre
        self.assertEqual(sorted(_get(i, "sets") for i in st_mod.workout_items(self.db, wid)),
                         [3, 3, 3, 5, 5])
        hidden = si.save(self.db, loaded, "sandbag", keep=False)
        self.assertNotIn(hidden, [w["id"] for w in gym.workouts(self.db, "sandbag")])

    def test_the_template_comes_with_the_app(self):
        self.assertTrue(TEMPLATE.is_file())
        copied = folders.ensure_tree(self.tmp / "data")
        self.assertIn("sandbag-forca-circuitos.txt", [p.name for p in copied])
        self.assertIn(TEMPLATE.name, [p.name for p in si.scan([str(self.tmp / "data" / "in" /
                                                                    "treinos")])])
        self.assertIn("strength_import_round_rest_s", options.BY_KEY)


class TestImportScreen(tg.GuiCase):
    def test_the_popup_uses_the_rest_option_and_saves_circuits(self):
        from perennia.ui.workout_import import WorkoutFilePopup
        folder = Path(self.tmp) / "treinos"
        folder.mkdir()
        (folder / "sandbag.txt").write_text(ORIGINAL, encoding="utf-8")
        self.app.db.set("strength_import_round_rest_s", 60)
        got = []
        pop = WorkoutFilePopup(self.app, "gym", mode="list", on_done=got.append,
                               folders=[str(folder)], modality="sandbag")
        self.app.push(pop)
        pop.pick(folder / "sandbag.txt")
        self.pick("Guardar na lista")
        self.assertEqual(len(got), 1)
        st = sb.load(self.app.db, got[0])
        self.assertEqual([(b["kind"], b["rounds"], b["rest_s"]) for b in st["blocks"]],
                         [("circuit", 5, 60), ("circuit", 3, 60)])


if __name__ == "__main__":
    unittest.main()
