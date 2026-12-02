"""Ronda 40: a Conditioning abre para editar (o treino e cada bloco), o ginásio só mostra
duração quando há exercícios medidos em tempo, o tempo de cada série fica guardado (e
corrige-se) para se ver a evolução, e os complexos de kettlebell têm as repetições de cada
exercício."""
from __future__ import annotations

import importlib
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tests import pyglet_stub  # noqa: E402

pyglet_stub.install()

from pyglet.window import key  # noqa: E402

from perennia.core import complexes, gym  # noqa: E402
from perennia.core import strength as st  # noqa: E402
from perennia.core import strength_analysis as sa  # noqa: E402
from perennia.core import strength_builder as sb  # noqa: E402
from tests.test_round19 import Tmp, run  # noqa: E402
from tests.test_strength import FakeHR  # noqa: E402

tg = sys.modules.get("test_gui") or importlib.import_module("tests.test_gui")


def ex_ids(db) -> dict[str, int]:
    return {r["name"]: r["id"] for r in db.conn.execute("SELECT id, name FROM exercises")}


def a_complex(db) -> int:
    ex = ex_ids(db)
    a = ex[next(n for n in ex if "Swing" in n)]
    b = ex[next(n for n in ex if "Clean" in n)]
    return complexes.save_complex(db, None, "Complexo teste", [(a, 5), (b, 3)])


class TestGymDuration(unittest.TestCase):
    def test_reps_have_no_duration(self):
        reps = [st.PlanItem(1, "Flexões", sets=3, reps=10, rest_s=60)]
        timed = [st.PlanItem(2, "Prancha", sets=3, reps=45, rest_s=30, measure="time")]
        self.assertEqual(st.plan_seconds(reps), 0)
        self.assertEqual(st.duration_text(st.plan_seconds(reps)), "")
        self.assertEqual(st.plan_seconds(timed), 3 * (45 + 30))
        self.assertEqual(st.plan_seconds(reps + timed), 3 * (45 + 30))   # só o que é tempo
        self.assertGreater(st.plan_seconds(reps, reps_time=True), 0)      # para tamanhos

    def test_builder_estimate(self):
        s = sb.empty()
        e = {"exercise_id": 1, "name": "Flexões", "notes": "", "params": ["reps", "rest"],
             "sets": [{"reps": 10, "rest": 60} for _ in range(3)]}
        sb.add_block(s, "single", [e])
        self.assertEqual(sb.estimate_seconds(s), 0)
        self.assertGreater(sb.estimate_seconds(s, reps_time=True), 0)
        t_ = {"exercise_id": 2, "name": "Prancha", "notes": "", "params": ["time", "rest"],
              "sets": [{"time": 45, "rest": 30} for _ in range(2)]}
        sb.add_block(s, "single", [t_])
        self.assertEqual(sb.estimate_seconds(s), 45 * 2 + 30)   # 2 × 45 s e um descanso


class TestComplexParts(Tmp):
    def test_reps_per_exercise_in_the_workout(self):
        gym.ensure(self.db)
        cid = a_complex(self.db)
        e = sb.new_exercise({"id": cid, "name": "Complexo teste"})
        sb.with_parts(e, complexes.parts(self.db, cid))
        self.assertEqual(e["params"][:3], ["reps", "part:0", "part:1"])
        self.assertEqual(sb.param_label(e, "reps"), "Rondas")
        self.assertIn("Swing", sb.param_label(e, "part:0"))
        self.assertEqual([s["part:0"] for s in e["sets"]], [5, 5, 5])   # os do complexo
        s = sb.empty()
        sb.add_block(s, "single", [e])
        sb.set_value(s, 0, 0, 0, "part:1", 8)
        s = sb.normalize(s)                                           # sobrevive a gravar
        self.assertEqual(s["blocks"][0]["exercises"][0]["sets"][0]["part:1"], 8)
        self.assertEqual(sb.set_targets(s)[0][0]["parts"], [5, 8])
        self.assertIn("por ronda", sb.prescription(s["blocks"][0]["exercises"][0]))
        sb.remove_param(s, 0, 0, "part:0")                            # não se tira
        self.assertIn("part:0", s["blocks"][0]["exercises"][0]["params"])
        # numa sessão: o que se pede e o que fica registado em cada exercício
        for st_ in s["blocks"][0]["exercises"][0]["sets"]:
            st_["reps"], st_["part:0"], st_["part:1"] = 2, 4, 6
        wid = sb.save(self.db, None, "Complexo por exercício", s, "kettlebell")
        ses = st.StrengthSession(self.db, self.db.athlete(), str(wid), sensors=FakeHR(120),
                                 out_dir=self.tmp / "strength")
        self.assertIn("4", ses.complex_now(0))
        ses.action()
        run(ses, 10)
        ses.action()
        parts = complexes.set_parts(self.db, ses.sets[0].id)
        self.assertEqual([p["reps"] for p in parts], [8, 12])         # 2 rondas × (4, 6)
        ses.edit_done_set(ses.sets[0].id, reps=3, load_kg=None, rpe=None)
        self.assertEqual([p["reps"] for p in complexes.set_parts(self.db, ses.sets[0].id)],
                         [12, 18])                                     # as do plano mantêm-se


class TestSetTime(Tmp):
    def test_time_per_set_and_its_evolution(self):
        gym.ensure(self.db)
        ex = ex_ids(self.db)
        eid = ex[next(n for n in ex if "Flex" in n)]
        wid = gym.save_plan(self.db, None, "Flexões", "", [
            {"exercise_id": eid, "sets": 1, "reps": 10, "load_kg": None, "rpe": None,
             "rest_s": 30}])
        for secs in (20, 7):
            ses = st.StrengthSession(self.db, self.db.athlete(), str(wid),
                                     sensors=FakeHR(120), out_dir=self.tmp / "strength")
            ses.action()
            run(ses, secs)
            ses.action()
            ses.finish()
        h = sa.history(self.db, eid)
        self.assertEqual(len(h), 2)
        self.assertAlmostEqual(h[0]["best_set_s"], 20, delta=1.5)
        self.assertAlmostEqual(h[1]["best_set_s"], 7, delta=1.5)
        self.assertAlmostEqual(h[1]["s_per_rep"], 0.7, delta=0.15)
        self.assertIn("best_set_s", sa.METRICS)
        self.assertIn("best_set_s", sa.LOWER_IS_BETTER)
        # corrigir à mão o tempo de uma série
        sid = self.db.conn.execute("SELECT id FROM strength_sets ORDER BY id DESC").fetchone()[0]
        self.assertTrue(st.set_duration(self.db, sid, 6.5))
        self.assertEqual(st.set_original(self.db, sid)["set_s"], 6.5)
        self.assertEqual(sa.history(self.db, eid)[1]["best_set_s"], 6.5)
        st.set_duration(self.db, sid, None)                            # volta ao do relógio
        self.assertAlmostEqual(st.set_original(self.db, sid)["set_s"], 7, delta=1.5)


class TestConditioningEdit(tg.GuiCase):
    def plan(self):
        from perennia.core import laps_session as ls
        from perennia.ui.conditioning_builder import ConditioningBuilder
        b = ConditioningBuilder(self.app, None)
        self.app.push(b)
        b._add()
        self.pick("Ciclismo")
        self.pick("Manual")
        self.pick("Adicionar bloco a treino de Conditioning")
        b.name = "Cond teste"
        b._save()
        self.app.pop()
        return [p for p in ls.plans(self.app.db, "conditioning") if p["name"] == "Cond teste"][0]

    def test_selecting_a_workout_opens_it_for_editing(self):
        from perennia.ui.builder_screens import BlockBuilder
        from perennia.ui.conditioning_builder import ConditioningBuilder
        p = self.plan()
        self.press(key.ESCAPE)
        self.pick("Ginásio")
        self.screen().tab_named("Lista de treinos")
        self.pick("Cond teste")
        scr = self.screen()
        # ronda 41: abre a ficha (como os outros treinos); «Editar» abre o construtor
        from perennia.ui.brief import ConditioningBrief
        self.assertIsInstance(scr, ConditioningBrief)
        self.pick("Editar")
        scr = self.screen()
        self.assertIsInstance(scr, ConditioningBuilder)               # já não começa logo
        self.assertEqual(scr.pid, p["id"])
        labels = [i.label for i in scr.list.items]
        # ronda 42: a editar, sem «Começar» nem «Apagar» (estão na ficha)
        self.assertNotIn("▶ Começar", labels)
        self.assertNotIn("Apagar", labels)
        # editar um bloco: o botão em baixo à esquerda e a tecla E
        scr._select(0)
        self.assertIn("edit", [k for k, _t, _i, on in scr.actions._items if on])
        self.press(key.E)
        self.assertIsInstance(self.screen(), BlockBuilder)
        self.assertIn("Atualizar bloco no treino de Conditioning",
                      [i.label for i in self.screen().list.items])


class TestConditioningFromSessionSetup(unittest.TestCase):
    def test_loading_a_saved_plan_opens_it(self):
        """Em «Sessão de treino → Conditioning», um treino guardado abre para editar ou
        começar (antes começava logo)."""
        import inspect
        from perennia.ui import session_setup
        src = inspect.getsource(session_setup)
        self.assertIn("gs.open_conditioning(", src)
        self.assertNotIn("plan_id=pid))))", src)


class TestListsUseOneQuery(tg.GuiCase):
    def test_gym_lists_do_not_read_each_workout(self):
        """As listas de treinos do ginásio calculam a duração com uma consulta só."""
        from perennia.ui import gym_screens
        db = self.app.db
        gym.ensure(db)
        for i in range(5):
            gym.save_plan(db, None, f"Reps {i}", "", [], "strength")
        calls = []
        orig = st.workout_items
        st.workout_items = lambda *a, **k: calls.append(1) or orig(*a, **k)
        try:
            scr = gym_screens.ModalityScreen(self.app, "strength")
            self.app.push(scr)
            scr.enter()
        finally:
            st.workout_items = orig
        self.assertEqual(calls, [])
        row = next(i for i in scr.list.items if i.label == "Reps 0")
        self.assertEqual(row.value, "")                 # só repetições: sem duração


class TestBuilderComplex(tg.GuiCase):
    def test_complex_gets_a_column_per_exercise(self):
        from perennia.ui.strength_builder_screens import StrengthBuilder
        db = self.app.db
        gym.ensure(db)
        cid = a_complex(db)
        b = StrengthBuilder(self.app, "kettlebell", None)
        self.app.push(b)
        e = b._complexify(sb.new_exercise({"id": cid, "name": "Complexo teste"}))
        sb.add_block(b.struct, "single", [e])
        b.refresh()
        self.assertEqual(sum(1 for p in e["params"] if sb.is_part(p)), 2)
        texts = self.labels()
        self.assertTrue(any(x.startswith("Rondas") for x in texts))
        # trocar por um exercício normal tira as colunas
        ex = ex_ids(db)
        plain = ex[next(n for n in ex if "Flex" in n)]
        e["exercise_id"] = plain
        b._complexify(e)
        self.assertFalse(any(sb.is_part(p) for p in e["params"]))


class TestSetEditorTime(tg.GuiCase):
    def test_set_editor_has_the_time(self):
        from perennia.ui.strength_analysis_screens import FreeSetEditor
        db = self.app.db
        gym.ensure(db)
        ex = ex_ids(db)
        eid = ex[next(n for n in ex if "Flex" in n)]
        wid = gym.save_plan(db, None, "Flexões", "", [
            {"exercise_id": eid, "sets": 1, "reps": 10, "load_kg": None, "rpe": None,
             "rest_s": 30}])
        ses = st.StrengthSession(db, db.athlete(), str(wid), sensors=FakeHR(120),
                                 out_dir=Path(self.tmp) / "strength")
        ses.action()
        run(ses, 12)
        ses.action()
        sid = ses.sets[0].id
        ed = FreeSetEditor(self.app, sid)
        self.app.push(ed)
        ed.enter()
        self.assertTrue(any(i.data == "num:secs" for i in ed.list.items))
        ed.num_set("secs", 9)
        self.assertTrue(ed.commit())
        self.assertEqual(st.set_original(db, sid)["set_s"], 9)


if __name__ == "__main__":
    unittest.main()
