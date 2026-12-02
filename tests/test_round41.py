"""Ronda 41: Backspace carregado, a letra na sessão (sem estar na configuração), a legenda do
calendário no ecrã inicial, Duplicar/Apagar na Lista de treinos e na ficha, o menu de iniciar
a sessão do ginásio, a ficha e os botões da Conditioning, o ecrã da sessão de Conditioning por
desporto, os atalhos Shift+tecla dos construtores e a sessão de ginásio («SÉRIE 1/3», sem
«Voltar»)."""
from __future__ import annotations

import importlib
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tests import pyglet_stub  # noqa: E402

pyglet_stub.install()

from pyglet.window import key  # noqa: E402

from perennia.core import conditioning as cnd  # noqa: E402
from perennia.core import gym  # noqa: E402
from perennia.core import laps_session as ls  # noqa: E402
from perennia.core import strength_builder as sb  # noqa: E402
from perennia.core import workout_copy  # noqa: E402

tg = sys.modules.get("test_gui") or importlib.import_module("tests.test_gui")


def ex_ids(db) -> dict[str, int]:
    return {r["name"]: r["id"] for r in db.conn.execute("SELECT id, name FROM exercises")}


def gym_block(db, names=("Flex",), reps=10) -> dict:
    gym.ensure(db)
    ex = ex_ids(db)
    s = sb.empty()
    for n in names:
        name = next(x for x in ex if n in x)
        e = sb.new_exercise({"id": ex[name], "name": name})
        for st_ in e["sets"]:
            st_["reps"] = reps
        sb.add_block(s, "single", [e])
    b = cnd.new_block("gym")
    b["struct"], b["modality"] = s, "strength"
    return b


class TestBackspaceHeld(tg.GuiCase):
    def test_holding_backspace_keeps_deleting_while_typing(self):
        from perennia.ui.goal_popup import GoalPopup
        p = GoalPopup(self.app, "Objetivo", "", "abcdefghij", 100, lambda _t: None)
        self.app.push(p)
        self.app._on_key_press(key.BACKSPACE, 0)
        self.assertEqual(p.text, "abcdefghi")              # um toque: um carácter
        self.app._tick(0.3)
        self.assertEqual(p.text, "abcdefghi")              # ainda não repete
        self.app._tick(0.3)                                # passou o atraso: repete
        self.assertLess(len(p.text), 9)
        n = len(p.text)
        self.app._on_key_release(key.BACKSPACE, 0)
        self.app._tick(1.0)
        self.assertEqual(len(p.text), n)                   # largou: pára

    def test_not_outside_text(self):
        """Fora de um campo de texto o Backspace apaga linhas: não repete."""
        self.app._on_key_press(key.BACKSPACE, 0)
        self.assertIsNone(self.app._bs_hold)


class TestFont(tg.GuiCase):
    def test_font_out_of_the_set_up_and_into_the_session(self):
        from perennia.gfx import compat
        from perennia.ui.session_setup import SessionSetup
        scr = SessionSetup(self.app, "cycling", kind="free")
        self.app.push(scr)
        self.assertNotIn("Tamanho da letra", [i.label for i in scr.list.items])
        self.assertIsNone(getattr(scr, "_font_preview", None))
        # «Aa» no topo e Ctrl +/−: em qualquer ecrã, já
        self.assertIn("font", self.app.topbar.buttons)
        lab = compat.label("x", font_size=20)
        try:
            self.app._on_key_press(key.PLUS, key.MOD_CTRL)           # um passo (5 %)
            self.assertEqual(compat.FONT_PCT, 105)
            self.assertEqual(lab.font_size, 20)                       # o pedido
            self.assertEqual(lab.__dict__.get("_fs_shown"), 21.0)     # o que se vê, já
            self.assertEqual(self.app.db.get("ui_font_pct"), 105)
            self.assertIn("105 %", self.app.topbar.buttons["font"][1].text)
        finally:
            self.app.set_font_pct(100)
        self.assertEqual(compat.FONT_PCT, 100)


class TestHomeLegend(tg.GuiCase):
    def test_mini_calendar_has_the_colour_legend(self):
        self.app.stack[:] = self.app.stack[:1]
        home = self.app.stack[0]
        home.enter()
        texts = [lab.text for _r, lab in home.cal.legend]
        for name in ("Ciclismo", "Corrida", "Natação", "Remo", "Ginásio", "Outros"):
            self.assertIn(name, texts)


class TestDuplicate(tg.GuiCase):
    def test_every_kind_duplicates_with_its_extras(self):
        from perennia.core import objectives as ob
        from perennia.core import tags
        db = self.app.db
        wid = db.insert_workout("ERG curto", [], "zwo")
        ob.save_notes(db, "cycling", wid, "come antes")
        tags.set_workout_tags(db, "cycling", wid, ["vo2"])
        new = workout_copy.duplicate(db, "workout", wid)
        self.assertNotEqual(new, str(wid))
        self.assertEqual(db.workout(new)["name"], "ERG curto (cópia)")
        self.assertEqual(ob.notes(db, "cycling", new), "come antes")
        self.assertEqual(tags.workout_tags(db, "cycling", new), ["vo2"])
        gid = gym.save_plan(db, None, "Pernas", "", [], "strength")
        g2 = workout_copy.duplicate(db, "gym_workout", gid)
        self.assertIn("Pernas (cópia)", [w["name"] for w in gym.workouts(db)])
        self.assertEqual(gym.modality(next(w for w in gym.workouts(db)
                                           if w["id"] == g2).get("modality")).key, "strength")
        pid = ls.save_plan(db, None, "Cond", "conditioning",
                           cnd.to_items(db, [cnd.new_block("rest")]))
        p2 = workout_copy.duplicate(db, "lap_plan", pid)
        self.assertEqual(ls.plan(db, p2)["name"], "Cond (cópia)")

    def test_library_buttons_and_brief(self):
        db = self.app.db
        db.insert_workout("Limiar", [], "zwo")
        self.screen().tab_named("Lista de treinos")
        scr = self.screen()
        self.select("Limiar")
        self.pick("Duplicar")
        self.assertIn("Limiar (cópia)", [w["name"] for w in db.workouts()])
        self.assertTrue(scr.list.selected.label.startswith("Limiar (cópia)"))   # a cópia
        self.select("Limiar (cópia)")
        self.pick("Apagar")                                # o botão: pergunta antes
        self.pick("Apagar")
        self.assertNotIn("Limiar (cópia)", [w["name"] for w in db.workouts()])
        # na ficha também
        self.pick("Limiar")
        brief = self.screen()
        labels = [i.label for i in brief.list.items if i.button]
        self.assertIn("Duplicar", labels)
        self.assertIn("Apagar", labels)


class TestGymSessionMenu(tg.GuiCase):
    def test_modality_has_three_and_the_rest_on_top(self):
        from perennia.ui import session_setup as sessetup
        self.press(key.ESCAPE)
        self.pick("Ginásio")
        self.pick("Sessão de treino")
        pop = self.screen()
        self.assertIsInstance(pop, sessetup.SessionModePopup)
        top = [i.label for i in pop.list.items]
        for x in ("Treino livre por blocos", "Do computador", "Challenge", "Testes"):
            self.assertIn(x, top)
        self.pick("HIIT")
        labels = [i.label for i in self.screen().list.items if not i.button]
        self.assertEqual(labels, ["Treino livre", "Treino surpresa", "Carregar treino"])
        self.press(key.ESCAPE)
        self.pick("Treino livre por blocos")
        mods = [i.label for i in self.screen().list.items if not i.button]
        self.assertIn("Força", mods)
        self.assertNotIn("Conditioning", mods)


class TestConditioningBrief(tg.GuiCase):
    def test_brief_like_the_others_and_buttons_on_the_left(self):
        from perennia.ui.brief import ConditioningBrief
        from perennia.ui.conditioning_builder import ConditioningBuilder
        db = self.app.db
        blocks = [cnd.new_block("running", seconds=600), cnd.new_block("rest"),
                  gym_block(db)]
        pid = ls.save_plan(db, None, "Cond A", "conditioning", cnd.to_items(db, blocks))
        from perennia.ui import gym_screens as gs
        gs.open_conditioning(self.app, pid)
        br = self.screen()
        self.assertIsInstance(br, ConditioningBrief)
        labels = [i.label for i in br.list.items if i.button]
        for want in ("Editar", "Duplicar", "Apagar", "Planear", "Exportar",
                     "Configurar sessão de treino"):
            self.assertIn(want, labels)
        self.assertEqual(len(br.brief_data.raw_blocks), 3)
        self.assertEqual(br.brief_data.raw_blocks[0].color, cnd.block_color("running"))
        # exportar (.json) funciona com a Conditioning
        from perennia.core import workout_download as wf
        path = wf.export(db, "conditioning", pid, "json", Path(tempfile.mkdtemp()), "cond")
        self.assertTrue(path.exists())
        self.pick("Editar")
        b = self.screen()
        self.assertIsInstance(b, ConditioningBuilder)
        keys = [k for k, _t, _i, _on in b.actions._items]
        self.assertEqual(keys, ["add", "edit", "dup", "del"])
        x, y, w, k, on = b.actions._rects[2]                 # «Duplicar bloco», com o rato
        self.assertLess(y, 120)                              # em baixo, por cima do Voltar
        n = len(b.blocks)
        b.on_mouse(int(x + 5), int(y + 5))
        self.assertEqual(len(b.blocks), n + 1)

    def test_planned_conditioning_opens_its_brief(self):
        from datetime import date
        from perennia.core import calendar_view as cv
        from perennia.ui.brief import ConditioningBrief
        from perennia.ui.calendar_screens import DayScreen
        db = self.app.db
        pid = ls.save_plan(db, None, "Cond B", "conditioning",
                           cnd.to_items(db, [cnd.new_block("rest")]))
        cv.plan_add(db, date.today(), "conditioning", pid, "Cond B")
        scr = DayScreen(self.app, date.today())
        self.app.push(scr)
        self.pick("Cond B")
        self.assertIsInstance(self.screen(), ConditioningBrief)


class TestConditioningSession(tg.GuiCase):
    def test_strip_and_gym_set_by_set(self):
        from perennia.ui import conditioning_session as cs
        db = self.app.db
        db.set("session_countdown_s", 0)
        blocks = [cnd.new_block("running", seconds=60), cnd.new_block("rest"),
                  gym_block(db, ("Flex",), reps=12)]
        items = cnd.to_items(db, blocks)
        scr = cs.make(self.app, "conditioning", plan=items)
        self.assertIsInstance(scr, cs.ConditioningSessionScreen)
        self.app.push(scr)
        self.app._tick(0.5)
        s = scr.session
        self.assertEqual(scr.block_index(), 0)
        self.assertEqual(scr.rects[0].opacity, 255)               # o atual, destacado
        self.assertEqual(scr.rects[1].opacity, cs.FADED)          # os outros desvanecidos
        self.assertIn("Bloco 1 / 3", scr.info[1].text)
        self.assertIn("Próximo bloco: Descanso", scr.info[2].text)
        self.assertNotIn("Voltar", [i.label for i in scr.list.items])
        self.assertIsNone(scr.back_button)
        self.press(key.SPACE)                                     # → descanso
        self.press(key.SPACE)                                     # → ginásio: série a série
        self.assertTrue(s.gym_q)
        self.assertEqual(scr.ex_set.text, "SÉRIE 1/3")
        self.assertIn("12 repetições", scr.ex_reps.text)
        self.assertIn("Flex", scr.ex_name.text)
        self.app._tick(10)
        self.assertTrue(s.gym_q)                                  # o tempo não o acaba
        self.press(key.SPACE)                                     # acaba a série: descanso
        self.assertTrue(s.gym_rest)
        self.assertEqual(scr.ex_set.text, "DESCANSO")
        sets = [lap for lap in s.laps if lap.kind == "strength"]
        self.assertEqual(sets[0].reps, 12)
        self.assertIn("Flex", sets[0].name)

    def test_gym_queue(self):
        s = sb.empty()
        e = sb.new_exercise({"id": 1, "name": "Flexões"})
        sb.add_block(s, "single", [e])
        q = ls.gym_queue(s)
        self.assertEqual([x["set"] for x in q], [1, 2, 3])
        self.assertEqual({x["sets"] for x in q}, {3})
        self.assertEqual(ls.gym_queue(None), [])


class TestGymSessionHeader(tg.GuiCase):
    def test_name_above_and_set_of_total(self):
        from perennia.ui.sport_screens import StrengthSessionScreen
        db = self.app.db
        db.set("session_countdown_s", 0)
        gym.ensure(db)
        wid = next(w["id"] for w in gym.workouts(db, "strength") if "Força A" in w["name"])
        scr = StrengthSessionScreen(self.app, wid)
        self.app.push(scr)
        self.app._tick(0.5)
        self.assertIsNone(scr.back_button)                       # numa sessão não há «Voltar»
        it = scr.session.items[scr._shown()]
        self.assertIn(it.name, scr.name_label.text)
        self.assertRegex(scr.phase_label.text, r"^SÉRIE 1/\d+$")


class TestBuilderShortcuts(tg.GuiCase):
    def test_shift_keys_in_the_builders(self):
        from perennia.ui import builder_keys as bk
        from perennia.ui.builder_screens import BlockBuilder
        from perennia.ui.conditioning_builder import ConditioningBuilder
        b = BlockBuilder(self.app, "cycling", None, control="manual")
        self.app.push(b)
        n = len(b.blocks)
        self.press_shift(key.R)                                  # bloco de descanso
        self.assertEqual(len(b.blocks), n + 1)
        self.press_shift(key.D)                                  # duplicar
        self.assertEqual(len(b.blocks), n + 2)
        self.assertIn("Shift+A", b.chrome.footer_full)
        self.press_shift(key.H)                                  # a janela dos atalhos
        from perennia.ui.imported_screens import TextViewPopup
        self.assertIsInstance(self.screen(), TextViewPopup)
        self.app.pop()
        c = ConditioningBuilder(self.app, None)
        self.app.push(c)
        self.press_shift(key.A)               # no campo «Nome»: é texto (a maiúscula),
        self.assertIs(self.screen(), c)       # não o atalho
        self.press(key.DOWN)                  # fora do campo de texto: é o atalho
        self.press_shift(key.A)                                  # escolher o desporto
        self.pick("Descanso")
        self.assertEqual(len(c.blocks), 1)
        self.press_shift(key.D)
        self.assertEqual(len(c.blocks), 2)
        self.assertIn("Shift+E", c.chrome.footer_full)
        self.assertEqual(bk.letter_of(key.A, key.MOD_SHIFT | key.MOD_CTRL), None)

    def press_shift(self, symbol: int) -> None:
        self.app._on_key_press(symbol, key.MOD_SHIFT)


if __name__ == "__main__":
    unittest.main()
